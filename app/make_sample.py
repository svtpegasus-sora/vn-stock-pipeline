"""Regenerate app/sample/, the made-up data the dashboard shows when there is no real extract (demo mode).

    pip install -r requirements.txt -r backtest/requirements-backtest.txt -r dbt/requirements-dbt.txt
    python -m app.make_sample        # about a minute; needs no network and no real data

Invents prices for 40 imaginary stocks (M01 to M40) with a fixed random seed, then runs the project's own steps on them
in a temporary folder: dbt build, the backtest, the signals and app.export. The sample therefore always has the schema
of the real extract. The dbt seeds are too small for this: 4 stocks, 300 sessions, no history before 2019.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from app import export
from backtest import tonight_config as T
from backtest.data import load_calendar, load_prices
from ingest import foreign, universe
from ingest.store import to_table, write_symbol
from signals import tonight

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "sample"
SEED = 1   # the sample backtest must choose "B: HOSE", like the real one (checked in api/tests/test_api.py)
SYMBOLS = [f"M{i:02d}" for i in range(1, 41)]
START, END = "2015-01-05", "2026-12-22"
NOW = datetime(2026, 12, 22, 9, 20, tzinfo=timezone.utc)   # fixed, so a rerun changes nothing
# VN30 of the sample: M01..M30, then two swaps
SWAPS = [("M29", "M31", "2021-08-02"), ("M30", "M32", "2024-02-05")]
PRICE_YEARS = 2       # history kept per stock, so that no committed file passes 500 KB
SIGNAL_NIGHTS = 5


def sessions() -> pd.DatetimeIndex:
    d = pd.bdate_range(START, END)
    return d[~d.strftime("%m-%d").isin(["01-01", "04-30", "05-01", "09-02"])]


def make_prices(days: pd.DatetimeIndex) -> pd.DataFrame:
    """Random walks with a shared market move. Now and then a stock drops on heavy volume and partly recovers over the
    next sessions: a planted pattern, so that the model has something to find and the pages are not empty."""
    rng = np.random.default_rng(SEED)
    n = len(days)
    market = rng.normal(0.0004, 0.008, n)
    frames = []
    for i, sym in enumerate(SYMBOLS):
        drop = rng.random(n) < 0.002
        if sym in ("M07", "M12"):
            drop[{"M07": -1, "M12": -5}[sym]] = True   # one pick tonight, one a few nights ago
        drift = np.zeros(n)
        for k in (1, 2, 3):
            drift[k:] += 0.009 * drop[:-k]
        ret = market + rng.normal(0, 0.012, n) + drift
        ret[drop] = rng.uniform(-0.06, -0.045, drop.sum())
        close = rng.uniform(20_000, 90_000) * np.exp(np.cumsum(np.clip(ret, -0.065, 0.065)))
        close = (close / 50).round() * 50
        prev = np.r_[close[0], close[:-1]]
        open_ = (prev * (1 + rng.normal(0, 0.003, n)) / 50).round() * 50
        high = (np.maximum(open_, close) * (1 + abs(rng.normal(0, 0.005, n))) / 50).round() * 50
        low = (np.minimum(open_, close) * (1 - abs(rng.normal(0, 0.005, n))) / 50).round() * 50
        volume = (rng.uniform(1e6, 6e6) * rng.lognormal(0, 0.35, n) * np.where(drop, 2.5, 1) / 1000).round() * 1000
        f = pd.DataFrame({"symbol": sym, "trade_date": days, "open": open_, "high": high, "low": low, "close": close,
                          "volume": volume.astype("int64")})
        if i >= 32:   # the flaws the data page reports, on stocks outside VN30
            f.loc[rng.choice(n, 12, replace=False), "volume"] = 0
            bad = rng.choice(n, 4, replace=False)
            f.loc[bad, "high"] = f.loc[bad, "close"] - 50
            f = f.drop(index=rng.choice(np.arange(1, n - 1), 3, replace=False))
        if i in (38, 39):   # listed later, and an adjustment gap (12%, and 45%: flagged as a data error)
            f = f[f["trade_date"] >= f"{2016 + i - 35}-03-01"].reset_index(drop=True)
            f.loc[200:, ["open", "high", "low", "close"]] = (
                f.loc[200:, ["open", "high", "low", "close"]] * {38: 0.88, 39: 0.55}[i] / 50).round() * 50
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


def write_raw(prices: pd.DataFrame, data: Path) -> None:
    """The raw Parquet files of contracts/raw_schema.md."""
    for sym, f in prices.groupby("symbol"):
        rows = [(sym, d.date(), o, h, lo, c, v, True, "sample") for d, o, h, lo, c, v in
                f[["trade_date", "open", "high", "low", "close", "volume"]].itertuples(index=False)]
        write_symbol(sym, to_table(rows, NOW), data)
    day = pd.Timestamp(END).date()
    first = pd.Timestamp("2014-07-28").date()
    periods = [{"symbol": s, "valid_from": first, "valid_to": None, "added_kind": "first list"} for s in SYMBOLS[:30]]
    for i, (out, new, when) in enumerate(SWAPS, 1):
        when = pd.Timestamp(when).date()
        next(p for p in periods if p["symbol"] == out).update(valid_to=when, removed_by_news=i)
        periods.append({"symbol": new, "valid_from": when, "valid_to": None, "added_kind": "review", "added_by_news": i})
    folder = universe.universe_dir(data)
    folder.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(periods, schema=pa.schema([
        ("symbol", pa.string()), ("valid_from", pa.date32()), ("valid_to", pa.date32()), ("added_kind", pa.string()),
        ("added_by_news", pa.int64()), ("removed_by_news", pa.int64())])), folder / "vn30_history.parquet")
    for grp, members in {"VN30": [p["symbol"] for p in periods if p["valid_to"] is None], "HOSE": SYMBOLS}.items():
        pq.write_table(pa.Table.from_pylist([{"symbol": s, "grp": grp, "as_of": day} for s in members],
                                            schema=universe.SCHEMA), folder / f"{grp}.parquet")

    rng = np.random.default_rng(SEED + 1)
    flows = []
    for r in prices[prices["trade_date"] == END].itertuples():
        buy, sell = (int(r.volume * x) // 100 * 100 for x in rng.uniform(0.02, 0.2, 2))
        listed = int(rng.integers(500, 4000)) * 1_000_000
        room = listed * 49 // 100
        flows.append({"symbol": r.symbol, "trade_date": day, "foreign_buy_volume": buy, "foreign_sell_volume": sell,
                      "foreign_buy_value": buy * r.close, "foreign_sell_value": sell * r.close,
                      "current_room": int(room * rng.uniform(0.1, 0.9)), "total_room": room, "listed_share": listed,
                      "source": "sample", "ingested_at": NOW})
    foreign.flows_dir(data).mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(flows, schema=foreign.SCHEMA), foreign.flows_dir(data) / f"{END}.parquet")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        write_raw(make_prices(sessions()), tmp)
        db = tmp / "sample.duckdb"
        subprocess.run([Path(sys.executable).with_name("dbt"), "build", "--target", "dev", "--target-path", tmp / "target",
                        "--log-path", tmp / "logs"], cwd=ROOT / "dbt", check=True,
                       env={**os.environ, "DATA_DIR": str(tmp), "VN_STOCK_WAREHOUSE": str(db), "DBT_PROFILES_DIR": "."})
        with duckdb.connect(str(db)) as con:
            cal, prices = load_calendar(con), load_prices(con, "HOSE")
            for last in cal[-SIGNAL_NIGHTS:]:
                tonight.write(con, tonight.score(prices[prices["trade_date"] <= last], cal[cal <= last]))
            preds, _ = T.predictions(con)
            res, _, yearly, equity = T.evaluate(preds, prices, cal)
            export.WAREHOUSE = db
            tables = export.build(con)
        tables["foreign_flows"] = export.foreign_flows(tmp)
        tables["dbt_results"] = export.dbt_results(tmp / "target" / "run_results.json")

    tables["meta"][["exported_at", "warehouse_modified"]] = pd.Timestamp(NOW)
    tables["signals"]["run_at"] = tables["dbt_results"]["generated_at"] = pd.Timestamp(NOW)
    for name in ("symbols", "quality"):   # dbt gives these no fixed row order
        tables[name] = tables[name].sort_values("symbol", ignore_index=True)
    p = tables["prices"]
    p = p[p["trade_date"] > pd.Timestamp(END) - pd.DateOffset(years=PRICE_YEARS)]
    tables["prices"] = p.sort_values(["symbol", "trade_date"], ignore_index=True).round(
        {"ma20": 0, "ma50": 0, "rsi14": 1, "pct_change": 4})
    export.write(tables, OUT)
    tables["prices"].to_parquet(OUT / "prices.parquet", index=False, compression="zstd")   # smaller than the default
    (OUT / ".gitignore").unlink()   # app.export hides its folder from git; this one is committed
    res.to_csv(OUT / "tonight_config.csv", index=False)
    equity.to_csv(OUT / "tonight_config_equity.csv")
    yearly.sort_index().to_csv(OUT / "tonight_config_yearly.csv")

    s = tables["signals"]
    print(res[["config", "exit", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "final_equity"]].to_string())
    print(s[s["is_signal"]][["signal_date", "symbol", "probability", "threshold"]].to_string())
    for f in sorted(OUT.iterdir()):
        print(f"{f.name:32}{f.stat().st_size / 1024:8.0f} KB")


if __name__ == "__main__":
    main()
