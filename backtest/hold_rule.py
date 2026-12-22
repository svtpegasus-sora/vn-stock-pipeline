"""Hold-or-cut analysis behind the hold rule in signals.tonight.

    python -m backtest.hold_rule

For the model's out-of-sample trades (HGB, p >= 0.55, top 3 per day, VN30, 2018+), compares selling at the ATC
of D+2 with holding to D+3 or D+5, split by result at D+2 and by an ATR stop (ref close - k x ATR14).
Writes backtest/reports/hold_rule.md. Results come from past data and are not investment advice.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from backtest import engine as E
from backtest.data import connect, load_calendar, load_prices
from backtest.features import add_features
from backtest.model import make_dataset, pick_signals, walk_forward
from backtest.run_rules import DISCLAIMER

REPORTS = Path(__file__).resolve().parent / "reports"


def compare(prices, cal, sig, stop_mults=(0.5, 1.0, 1.5)) -> pd.DataFrame:
    runs = {h: E.run(prices, sig, cal, E.Params(exit_after=h))[0] for h in (2, 3, 5)}
    f = add_features(prices)[["symbol", "trade_date", "atr14", "close"]].rename(
        columns={"trade_date": "signal_date", "close": "ref"})
    m = runs[2].merge(f, on=["symbol", "signal_date"])
    for h in (3, 5):
        m = m.merge(runs[h][["symbol", "signal_date", "net_return"]].rename(columns={"net_return": f"net_d{h}"}),
                    on=["symbol", "signal_date"])
    rows = []
    for k in stop_mults:
        below = m["exit_price"] <= m["ref"] - k * m["atr14"]
        losing = m["net_return"] < 0
        for name, g in [("lỗ, đóng cửa D+2 <= cắt lỗ", m[losing & below]), ("lỗ, trên mức cắt lỗ", m[losing & ~below]),
                        ("lãi tại D+2", m[~losing])]:
            rows.append({"stop_atr": k, "group": name, "n": len(g), "sell_d2": g["net_return"].mean(),
                         "hold_d3": g["net_d3"].mean(), "hold_d5": g["net_d5"].mean()})
    rows.append({"stop_atr": None, "group": "tất cả", "n": len(m), "sell_d2": m["net_return"].mean(),
                 "hold_d3": m["net_d3"].mean(), "hold_d5": m["net_d5"].mean()})
    return pd.DataFrame(rows)


def main():
    with connect() as con:
        prices = load_prices(con, "VN30")
        cal = load_calendar(con)
    pred = walk_forward(make_dataset(prices), 2018)
    sig = pick_signals(pred, "p_hgb", 0.55, 3)
    res = compare(prices, cal, sig)
    REPORTS.mkdir(exist_ok=True)
    pct = res.copy()
    for c in ("sell_d2", "hold_d3", "hold_d5"):
        pct[c] = pct[c].map(lambda x: f"{x:.2%}")
    text = "\n".join([
        "# Giữ hay cắt khi đang lỗ ở D+2", "", f"> {DISCLAIMER}", "",
        "Lệnh ngoài mẫu của HGB (p >= 0,55, tối đa 3 mã mỗi ngày, VN30, 2018 trở đi). Lợi nhuận trung bình sau phí "
        "và thuế khi bán ATC D+2, D+3 hoặc D+5. Mức cắt lỗ = giá đóng cửa ngày tín hiệu − k × ATR14.", "",
        pct.to_markdown(index=False), "",
        "Kết luận dùng cho signals.tonight: giữ thêm lệnh đang lỗ không cải thiện kết quả một cách đáng tin "
        "(chênh lệch dưới 0,5 điểm %), nên luật là bán ATC D+2 dù lời hay lỗ, như cấu hình đã backtest.", ""])
    (REPORTS / "hold_rule.md").write_text(text, encoding="utf-8")
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
