"""Survivorship bias: the same strategies on today's VN30 list vs point-in-time VN30 membership.

    python -m backtest.survivorship

Both runs use the same code, period (signals from 2019) and costs; only the universe differs: "VN30" applies
today's 30 members to the past, "VN30_PIT" uses the membership on each signal date (former members included).
Writes backtest/reports/survivorship.md and .csv. Results come from past data and are not investment advice.
"""
from __future__ import annotations

import pandas as pd

from backtest import engine as E
from backtest.compare import REPORTS, run_all
from backtest.data import connect, load_calendar, load_prices
from backtest.run_rules import DISCLAIMER, fmt

KEY = ["hgb nested threshold top3", "hgb p>=0.55 top3", "logreg nested threshold top3", "rule ma5_over_ma20_trend",
       "rule ma20_breakout_volume", "benchmark_every_session"]


def main():
    rows = []
    with connect() as con:
        cal = load_calendar(con)
        for universe in ("VN30", "VN30_PIT"):
            prices = load_prices(con, universe)
            summary, _, _ = run_all(prices, cal, E.Params())
            summary = summary[summary["strategy"].isin(KEY)].assign(universe=universe,
                                                                     n_symbols=prices["symbol"].nunique())
            rows.append(summary)
    res = pd.concat(rows, ignore_index=True)
    REPORTS.mkdir(exist_ok=True)
    res.to_csv(REPORTS / "survivorship.csv", index=False)
    show = res[["strategy", "universe", "n_symbols", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "cagr"]]
    show = show.sort_values(["strategy", "universe"]).set_index(["strategy", "universe"])
    piv = res.pivot(index="strategy", columns="universe", values="avg_net_return")
    piv["diff"] = piv["VN30"] - piv["VN30_PIT"]
    text = "\n".join([
        "# Thiên lệch sống sót: rổ VN30 hôm nay vs VN30 theo thời gian (tín hiệu từ 2019)", "", f"> {DISCLAIMER}", "",
        "VN30: 30 mã của rổ hôm nay áp cho cả quá khứ. VN30_PIT: chỉ tín hiệu và dòng huấn luyện khi mã thuộc rổ vào ngày "
        "tín hiệu (lịch sử rổ từ thông báo HOSE, gồm mã đã rời rổ hoặc rời sàn). Cùng mã nguồn, giai đoạn và phí.", "",
        fmt(show), "",
        "## Lợi nhuận trung bình mỗi lệnh: chênh lệch do thiên lệch sống sót", "",
        piv.to_markdown(floatfmt=".4f"), ""])
    (REPORTS / "survivorship.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
