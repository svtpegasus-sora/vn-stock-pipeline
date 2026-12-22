"""B4: score the last session and write tonight's signals to DuckDB.

    python -m signals.tonight [--threshold 0.55] [--top-k 3] [--dry-run]

Trains HistGradientBoosting on every label known so far (point-in-time VN30: rows of symbols that were in the
index on that day, including former members), scores each current member's row on the last market session S
(data up to S's close) and writes signals.signals_daily (one row per symbol and signal date; a rerun
replaces that date) plus view signals.signals_tonight (latest date). Columns: signals/README.md.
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
from backtest.model import MAX_THREADS, MODEL_FEATURES, make_dataset, make_models

DISCLAIMER = "Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư."
TP_ATR = 1.5
SL_ATR = 1.0
MODEL = "hgb_vn30_t2"

COLUMNS = {
    "signal_date": "DATE", "symbol": "VARCHAR", "rank": "INTEGER", "probability": "DOUBLE", "is_signal": "BOOLEAN",
    "ref_price": "DOUBLE", "atr14": "DOUBLE", "take_profit": "DOUBLE", "stop_loss": "DOUBLE",
    "max_entry_price": "DOUBLE", "entry_date": "DATE", "earliest_exit_date": "DATE", "hold_rule": "VARCHAR",
    "model": "VARCHAR", "threshold": "DOUBLE", "train_rows": "BIGINT", "train_until": "DATE",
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


def score(prices: pd.DataFrame, cal: pd.DatetimeIndex, threshold: float = 0.55, top_k: int = 3,
          params: E.Params = E.Params()) -> pd.DataFrame:
    d = make_dataset(prices, params.costs, params.exit_after)
    last = cal.max()
    train = d[d["label_date"].notna() & (d["label_date"] <= last)]
    today = d[d["trade_date"] == last].copy()
    if today.empty:
        raise SystemExit(f"no rows on the last session {last.date()}")
    model = make_models()["hgb"]
    with threadpool_limits(MAX_THREADS):
        model.fit(train[MODEL_FEATURES], train["label_win"].astype(int))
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
    out["model"] = MODEL
    out["threshold"] = threshold
    out["train_rows"] = len(train)
    out["train_until"] = train["label_date"].max().date()
    out["run_at"] = pd.Timestamp.now(tz="UTC")
    out["disclaimer"] = DISCLAIMER
    return out[list(COLUMNS)]


def write(con, df: pd.DataFrame) -> None:
    cols = ", ".join(f'"{c}" {t}' for c, t in COLUMNS.items())
    con.execute("create schema if not exists signals")
    con.execute(f"create table if not exists signals.signals_daily ({cols}, primary key (signal_date, symbol))")
    con.execute("begin")
    try:
        con.register("new_signals", df)
        con.execute("delete from signals.signals_daily where signal_date in (select distinct signal_date from new_signals)")
        con.execute(f"insert into signals.signals_daily select {', '.join(chr(34) + c + chr(34) for c in COLUMNS)} from new_signals")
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
    ap.add_argument("--threshold", type=float, default=0.55)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true", help="print only, do not write to the warehouse")
    a = ap.parse_args(argv)
    with connect() as con:
        prices = load_prices(con)  # point-in-time VN30
        cal = load_calendar(con)
    df = score(prices, cal, a.threshold, a.top_k)
    if not a.dry_run:
        with connect(read_only=False) as con:
            write(con, df)
    show = df[["rank", "symbol", "probability", "is_signal", "ref_price", "take_profit", "stop_loss"]]
    print(f"Tín hiệu cho phiên {df['entry_date'].iloc[0]} (dữ liệu tới hết {df['signal_date'].iloc[0]}), "
          f"chạy lúc {dt.datetime.now():%d/%m/%Y %H:%M}")
    print(show.head(10).to_string(index=False, float_format=lambda x: f"{x:,.2f}"))
    print(f"\n{df['hold_rule'].iloc[0]}\n{DISCLAIMER}")


if __name__ == "__main__":
    main()
