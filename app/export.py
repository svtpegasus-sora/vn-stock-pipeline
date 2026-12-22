"""Write the small Parquet extract the dashboard reads, so the app never holds warehouse/dev.duckdb open.

    python -m app.export                 # after dbt build and signals.tonight (see signals/README.md, Daily run)

Opens the warehouse read-only, copies what the pages need into warehouse/dashboard/*.parquet (atomic replace),
closes it. Foreign flows come straight from the raw Parquet files (read-only). Takes a few seconds.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = Path(os.environ.get("VN_STOCK_WAREHOUSE", ROOT / "warehouse" / "dev.duckdb"))
OUT = Path(os.environ.get("VN_STOCK_DASHBOARD", ROOT / "warehouse" / "dashboard"))
DATA = Path(os.environ.get("DATA_DIR", os.environ.get("VN_STOCK_DATA", "D:/Projects/Stock/data")))

PRICES = """
select i.symbol, i.trade_date, i.open, i.high, i.low, i.close, i.volume, i.ma20, i.ma50, i.rsi14,
       f.pct_change, f.is_zero_volume, f.is_extreme_move
from marts.mart_indicators i join marts.fct_daily_prices f using (symbol, trade_date)
"""

# Equal-weight indices (base 100 on the first session): mean daily change of the members that traded that day.
# VN30: members on that day (point-in-time). HOSE: every symbol with volume. Extreme moves (data errors) skipped.
MARKET = """
with d as (
    select f.trade_date, f.symbol, f.pct_change, f.close * f.volume as value,
           exists (select 1 from marts.dim_vn30_membership m where m.symbol = f.symbol and m.valid_from <= f.trade_date
                   and (m.valid_to is null or f.trade_date < m.valid_to)) as in_vn30
    from marts.fct_daily_prices f
    where f.pct_change is not null and not f.is_zero_volume and not f.is_extreme_move
)
select trade_date,
       avg(pct_change) filter (where in_vn30) as vn30_change,
       avg(pct_change) as hose_change,
       count(*) filter (where pct_change > 0) as n_up,
       count(*) filter (where pct_change < 0) as n_down,
       count(*) filter (where pct_change = 0) as n_flat,
       count(*) filter (where in_vn30 and pct_change > 0) as vn30_up,
       count(*) filter (where in_vn30 and pct_change < 0) as vn30_down,
       sum(value) as value_traded
from d group by 1 order by 1
"""
# A session counts for HOSE-wide numbers only when most listed symbols have a row (the last day can be partial).
COMPLETE_SHARE = 0.8


def build(con) -> dict[str, pd.DataFrame]:
    t = {
        "prices": con.sql(PRICES).df(),
        "symbols": con.sql("select * from marts.dim_symbol").df(),
        "vn30_membership": con.sql("select * from marts.dim_vn30_membership").df(),
        "market": con.sql(MARKET).df(),
        "quality": con.sql("select * from marts.mart_data_quality").df(),
        "calendar": con.sql("select trade_date, n_symbols_traded, n_symbols_listed from marts.dim_trading_calendar").df(),
    }
    m = t["market"]
    n = m[["n_up", "n_down", "n_flat"]].sum(axis=1)
    m["hose_complete"] = n >= COMPLETE_SHARE * n.rolling(20, min_periods=1).max()
    m.loc[~m["hose_complete"], "hose_change"] = None
    for c in ("vn30", "hose"):
        m[f"{c}_index"] = 100 * (1 + m[f"{c}_change"].fillna(0)).cumprod()
    has_signals = con.sql("select count(*) from information_schema.tables where table_schema = 'signals' "
                          "and table_name = 'signals_daily'").fetchall()[0][0]
    t["signals"] = con.sql("select * from signals.signals_daily").df() if has_signals else pd.DataFrame()
    names = con.sql("""select schema_name, table_name from duckdb_tables()
                       where schema_name in ('staging', 'marts', 'signals', 'snapshots') order by 1, 2""").fetchall()
    t["tables"] = pd.DataFrame([{"schema": s, "name": n, "n_rows": con.sql(f'select count(*) from "{s}"."{n}"').fetchall()[0][0]}
                                for s, n in names])
    t["meta"] = pd.DataFrame([{
        "exported_at": pd.Timestamp.now(tz="UTC"),
        "last_session": con.sql("select max(trade_date) from marts.dim_trading_calendar").fetchall()[0][0],
        "last_ingested_at": con.sql("select max(ingested_at) from marts.fct_daily_prices").fetchall()[0][0],
        "warehouse_modified": pd.Timestamp(WAREHOUSE.stat().st_mtime, unit="s", tz="UTC"),
    }])
    return t


def dbt_results(path: Path = ROOT / "dbt" / "target" / "run_results.json") -> pd.DataFrame:
    """Status counts of the last dbt run, if it ran against the real data (target dev)."""
    if not path.exists():
        return pd.DataFrame()
    r = json.loads(path.read_text(encoding="utf-8"))
    if r.get("args", {}).get("target") not in (None, "dev"):
        return pd.DataFrame()
    rows = [{"kind": x["unique_id"].split(".")[0], "status": x["status"]} for x in r["results"]]
    out = pd.DataFrame(rows).value_counts().rename("n").reset_index()
    out["generated_at"] = pd.Timestamp(r["metadata"]["generated_at"])
    return out


def foreign_flows(data: Path = DATA) -> pd.DataFrame:
    files = sorted((data / "raw" / "foreign_flows").glob("*.parquet"))
    if not files:
        return pd.DataFrame()
    return duckdb.sql(f"select * from read_parquet({json.dumps([str(f) for f in files])})").df()


def write(tables: dict[str, pd.DataFrame], out: Path = OUT) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / ".gitignore").write_text("# generated by python -m app.export\n*\n", encoding="utf-8")
    for name, df in tables.items():
        tmp = out / f"{name}.parquet.tmp"
        df.to_parquet(tmp, index=False)
        os.replace(tmp, out / f"{name}.parquet")


def main():
    if not WAREHOUSE.exists():
        raise SystemExit(f"no warehouse at {WAREHOUSE}: run dbt build first")
    with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
        tables = build(con)
    tables["foreign_flows"] = foreign_flows()
    tables["dbt_results"] = dbt_results()
    write(tables)
    print(f"Wrote {len(tables)} files to {OUT}: " + ", ".join(f"{k} {len(v):,}" for k, v in tables.items()))


if __name__ == "__main__":
    main()
