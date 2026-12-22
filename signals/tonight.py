"""B4: score the last session and write tonight's signals to DuckDB.

    python -m signals.tonight [--threshold nested|0.55] [--top-k 3] [--train hose|vn30] [--dry-run]

Trains HistGradientBoosting on every label known so far: by default on liquid HOSE rows (--train hose, chosen by
the rule in backtest/tonight_config.py), or on point-in-time VN30 rows (--train vn30), and scores each current VN30
member's row on the last market session S
(data up to S's close) and writes signals.signals_daily (one row per symbol and signal date; a rerun
replaces that date) plus view signals.signals_tonight (latest date). Columns: signals/README.md.
Threshold (default "nested", chosen by Sora on 22/12/2026): picked like backtest/nested.py, from the walk-forward
out-of-sample trades of every candidate that were already closed before S (best mean net return per trade, at least
100 trades). A number instead fixes the threshold.
Results come from past data and are not investment advice.
"""
from __future__ import annotations

import argparse
import datetime as dt

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from backtest import engine as E
from backtest.data import connect, load_calendar, load_prices
from backtest.hose_model import make_hose_dataset
from backtest.model import MAX_THREADS, MODEL_FEATURES, make_dataset, make_models, pick_signals, walk_forward
from backtest.nested import CANDIDATES, choose_threshold
from backtest.tonight_config import MIN_PRICE, MIN_VALUE

DISCLAIMER = "Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư."
TP_ATR = 1.5
SL_ATR = 1.0
MODELS = {"hose": "hgb_hose_liquid_t2", "vn30": "hgb_vn30_t2"}

COLUMNS = {
    "signal_date": "DATE", "symbol": "VARCHAR", "rank": "INTEGER", "probability": "DOUBLE", "is_signal": "BOOLEAN",
    "ref_price": "DOUBLE", "atr14": "DOUBLE", "take_profit": "DOUBLE", "stop_loss": "DOUBLE",
    "max_entry_price": "DOUBLE", "entry_date": "DATE", "earliest_exit_date": "DATE", "hold_rule": "VARCHAR",
    "model": "VARCHAR", "threshold": "DOUBLE", "threshold_method": "VARCHAR", "train_rows": "BIGINT",
    "train_until": "DATE",
    "run_at": "TIMESTAMP WITH TIME ZONE", "disclaimer": "VARCHAR",
}


def next_weekdays(d: pd.Timestamp, n: int) -> list[pd.Timestamp]:
    """The next n weekdays after d (expected sessions; public holidays are not known in advance)."""
    return list(pd.bdate_range(d + pd.Timedelta(days=1), periods=n))


def hold_rule(entry: pd.Timestamp, exit_: pd.Timestamp, tp: float, sl: float, max_entry: float) -> str:
    return (f"Mua giá mở cửa {entry:%d/%m}, bỏ nếu mở cửa >= {max_entry:,.0f} (sát trần). "
            f"Bán ATC {exit_:%d/%m} (D+2) dù lời hay lỗ: giữ thêm khi đang lỗ không cải thiện kết quả quá khứ "
            f"(backtest/reports/hold_rule.md). Chốt lời tham khảo {tp:,.0f}, cắt lỗ tham khảo {sl:,.0f} "
            f"(±ATR14): backtest (backtest/reports/atr_exits.md) cho thấy thoát theo ATR giảm sụt giảm nhưng lợi nhuận "
            f"năm không cải thiện ổn định, nên chưa dùng.")


def nested_threshold(d: pd.DataFrame, prices: pd.DataFrame, cal: pd.DatetimeIndex, top_k: int = 3,
                     first_test_year: int = 2018, min_trades: int = 100, params: E.Params = E.Params(),
                     train_mask: pd.Series | None = None, test_mask: pd.Series | None = None) -> tuple[float, str]:
    """Threshold from walk-forward out-of-sample HGB trades closed before the last session (no look-ahead)."""
    pred = walk_forward(d, first_test_year, {"hgb": make_models()["hgb"]}, train_mask=train_mask, test_mask=test_mask)
    last = cal.max()
    hist = {}
    for th in CANDIDATES:
        t, _ = E.run(prices, pick_signals(pred, "p_hgb", th, top_k), cal, params)
        hist[th] = t[t["exit_date"] < last]
    th, avg, n = choose_threshold(hist, min_trades)
    # the selection score is optimistic (best of several candidates); the honest result is in nested_threshold.md
    return th, f"nested: chosen on {n} closed out-of-sample trades (see backtest/reports/nested_threshold.md)"


def score(prices: pd.DataFrame, cal: pd.DatetimeIndex, threshold: float | str = "nested", top_k: int = 3,
          params: E.Params = E.Params(), train: str = "hose", min_value: float = MIN_VALUE,
          min_price: float = MIN_PRICE) -> pd.DataFrame:
    """train='hose': prices are the HOSE load (with in_vn30_pit); the model learns on liquid HOSE rows and scores
    today's VN30 members. train='vn30': prices are the point-in-time VN30 load; learns and scores on VN30 rows."""
    if train == "hose":
        d = make_hose_dataset(prices, set(), min_value, min_price, params)
        tr_ok, te_ok = d["is_liquid"], d["is_vn30"]
    elif train == "vn30":
        d = make_dataset(prices, params.costs, params.exit_after)
        tr_ok = te_ok = pd.Series(True, index=d.index)
    else:
        raise ValueError(f"unknown train set {train}")
    if threshold == "nested":
        threshold, method = nested_threshold(d, prices, cal, top_k, params=params, train_mask=tr_ok, test_mask=te_ok)
    else:
        threshold, method = float(threshold), "fixed"
    last = cal.max()
    train_rows = d[tr_ok & d["label_date"].notna() & (d["label_date"] <= last)]
    today = d[te_ok & (d["trade_date"] == last)].copy()
    if today.empty:
        raise SystemExit(f"no rows on the last session {last.date()}")
    model = make_models()["hgb"]
    with threadpool_limits(MAX_THREADS):
        model.fit(train_rows[MODEL_FEATURES], train_rows["label_win"].astype(int))
        today["probability"] = model.predict_proba(today[MODEL_FEATURES])[:, 1]
    today = today.sort_values("probability", ascending=False).reset_index(drop=True)
    today["rank"] = np.arange(1, len(today) + 1)
    today["is_signal"] = (today["probability"] >= threshold) & (today["rank"] <= top_k)
    entry, _, exit_ = next_weekdays(last, 1 + params.exit_after)
    out = pd.DataFrame({
        "signal_date": last.date(),
        "symbol": today["symbol"],
        "rank": today["rank"],
        "probability": today["probability"],
        "is_signal": today["is_signal"],
        "ref_price": today["close"],
        "atr14": today["atr14"],
        "take_profit": today["close"] + TP_ATR * today["atr14"],
        "stop_loss": today["close"] - SL_ATR * today["atr14"],
        "max_entry_price": today["close"] * (1 + params.price_limit) * (1 - params.ceiling_tolerance),
        "entry_date": entry.date(),
        "earliest_exit_date": exit_.date(),
    })
    out["hold_rule"] = [hold_rule(entry, exit_, r.take_profit, r.stop_loss, r.max_entry_price) for r in out.itertuples()]
    out["model"] = MODELS[train]
    out["threshold"] = threshold
    out["threshold_method"] = method
    out["train_rows"] = len(train_rows)
    out["train_until"] = train_rows["label_date"].max().date()
    out["run_at"] = pd.Timestamp.now(tz="UTC")
    out["disclaimer"] = DISCLAIMER
    return out[list(COLUMNS)]


def write(con, df: pd.DataFrame) -> None:
    cols = ", ".join(f'"{c}" {t}' for c, t in COLUMNS.items())
    con.execute("create schema if not exists signals")
    con.execute(f"create table if not exists signals.signals_daily ({cols}, primary key (signal_date, symbol))")
    have = {r[0] for r in con.execute("select column_name from information_schema.columns "
                                      "where table_schema = 'signals' and table_name = 'signals_daily'").fetchall()}
    for c, t in COLUMNS.items():  # columns added after the table was first created (older rows get null)
        if c not in have:
            con.execute(f'alter table signals.signals_daily add column "{c}" {t}')
    con.execute("begin")
    try:
        con.register("new_signals", df)
        con.execute("delete from signals.signals_daily where signal_date in (select distinct signal_date from new_signals)")
        names = ", ".join(f'"{c}"' for c in COLUMNS)  # by name: added columns sit at the end of older tables
        con.execute(f"insert into signals.signals_daily ({names}) select {names} from new_signals")
        con.execute("""create or replace view signals.signals_tonight as
                       select * from signals.signals_daily
                       where signal_date = (select max(signal_date) from signals.signals_daily)
                       order by rank""")
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    finally:
        con.unregister("new_signals")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", default="nested",
                    help="'nested' (default): chosen from closed out-of-sample trades before S; or a fixed number")
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--train", choices=["hose", "vn30"], default="hose",
                    help="'hose' (default since 22/12/2026, backtest/reports/tonight_config.md): learn on liquid HOSE "
                         "stocks; 'vn30': learn on point-in-time VN30 only")
    ap.add_argument("--dry-run", action="store_true", help="print only, do not write to the warehouse")
    a = ap.parse_args(argv)
    with connect() as con:
        prices = load_prices(con, "HOSE" if a.train == "hose" else "VN30_PIT")
        cal = load_calendar(con)
    df = score(prices, cal, a.threshold, a.top_k, train=a.train)
    if not a.dry_run:
        with connect(read_only=False) as con:
            write(con, df)
    show = df[["rank", "symbol", "probability", "is_signal", "ref_price", "take_profit", "stop_loss"]]
    print(f"Tín hiệu cho phiên {df['entry_date'].iloc[0]} (dữ liệu tới hết {df['signal_date'].iloc[0]}), "
          f"chạy lúc {dt.datetime.now():%d/%m/%Y %H:%M}")
    print(show.head(10).to_string(index=False, float_format=lambda x: f"{x:,.2f}"))
    print(f"\nNgưỡng {df['threshold'].iloc[0]:.3f} ({df['threshold_method'].iloc[0]}); "
          f"{int(df['is_signal'].sum())} mã đạt.")
    picks = df[df["is_signal"]]
    for r in picks.itertuples():
        print(f"{r.symbol}: {r.hold_rule}")
    if picks.empty:
        print("Không mã nào đạt ngưỡng: không mua phiên tới.")
    print(DISCLAIMER)


if __name__ == "__main__":
    main()
