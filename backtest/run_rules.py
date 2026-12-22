"""B2: backtest the rule-based baselines on the warehouse.

    python -m backtest.run_rules [--universe VN30] [--start 2016-01-01]

Writes backtest/reports/rules_summary.md and rules_summary.csv.
Results come from past data and are not investment advice.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from backtest import engine as E
from backtest.data import connect, load_calendar, load_prices
from backtest.features import add_features
from backtest.rules import RULES, signals_from_rule

REPORTS = Path(__file__).resolve().parent / "reports"
DISCLAIMER = ("Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay "
              "giới hạn thanh khoản.")
UNIVERSE_NOTE = {
    "VN30_PIT": "Vũ trụ: VN30 theo thời gian (chỉ tín hiệu khi mã thuộc rổ vào ngày tín hiệu, theo lịch sử rổ từ thông báo "
                "HOSE; gồm cả mã đã rời rổ hoặc rời sàn), giảm thiên lệch sống sót.",
    "VN30": "Vũ trụ: rổ VN30 hôm nay áp cho toàn bộ quá khứ (thiên lệch sống sót).",
    "HOSE": "Vũ trụ: cổ phiếu HOSE còn niêm yết hôm nay và các mã từng thuộc VN30 (thiên lệch sống sót cho phần HOSE).",
}


def all_sessions_signals(f: pd.DataFrame) -> pd.DataFrame:
    """Benchmark: a signal for every symbol on every session (what buying blindly would give)."""
    m = f["ma20"].notna()
    if "in_universe" in f:
        m &= f["in_universe"].astype(bool)
    return f.loc[m, ["symbol", "trade_date"]].rename(columns={"trade_date": "signal_date"})


def backtest_rules(prices: pd.DataFrame, cal, params: E.Params = E.Params(), start=None) -> tuple[pd.DataFrame, dict]:
    f = add_features(prices)
    sets = {name: signals_from_rule(f, name) for name in RULES}
    sets["benchmark_every_session"] = all_sessions_signals(f)
    rows, trades_by = [], {}
    for name, sig in sets.items():
        if start is not None:
            sig = sig[sig["signal_date"] >= pd.Timestamp(start)]
        trades, skipped = E.run(prices, sig, cal, params)
        s = E.summarize(trades, params)
        s.pop("params")
        rows.append({"strategy": name, "n_signals": len(sig), "n_skipped": len(skipped), **s})
        trades_by[name] = trades
    return pd.DataFrame(rows), trades_by


def by_year(trades: pd.DataFrame) -> pd.DataFrame:
    t = trades.assign(year=trades["entry_date"].dt.year)
    return t.groupby("year").agg(n=("net_return", "size"), win_rate=("net_return", lambda r: (r > 0).mean()),
                                 avg_net=("net_return", "mean"))


def fmt(df: pd.DataFrame) -> str:
    d = df.copy()
    for c in d.columns:
        if c in ("win_rate", "avg_net_return", "median_net_return", "avg_gross_return", "max_drawdown", "cagr",
                 "avg_net"):
            d[c] = d[c].map(lambda x: f"{x:.2%}")
        elif c == "final_equity":
            d[c] = d[c].map(lambda x: f"{x:.3f}")
        elif c == "total_pnl":
            d[c] = d[c].map(lambda x: f"{x / 1e6:,.0f} tr")
    return d.to_markdown(index=not isinstance(df.index, pd.RangeIndex))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="VN30_PIT", choices=["VN30_PIT", "VN30", "HOSE"])
    ap.add_argument("--start", default="2016-01-01", help="first signal date (earlier data only warms up indicators)")
    a = ap.parse_args(argv)
    with connect() as con:
        prices = load_prices(con, a.universe)
        cal = load_calendar(con)
    params = E.Params()
    summary, trades = backtest_rules(prices, cal, params, a.start)
    REPORTS.mkdir(exist_ok=True)
    summary.to_csv(REPORTS / "rules_summary.csv", index=False)
    lines = [
        f"# Backtest luật mốc ({a.universe}, tín hiệu từ {a.start})", "",
        f"> {DISCLAIMER}", "", UNIVERSE_NOTE.get(a.universe, ""), "",
        f"Dữ liệu: {prices['symbol'].nunique()} mã, {prices['trade_date'].min():%d/%m/%Y} → {prices['trade_date'].max():%d/%m/%Y}.",
        f"Luật: tín hiệu tính tới hết phiên S, mua giá mở cửa phiên kế tiếp D, bán ATC phiên D+{params.exit_after}; "
        f"phí {params.costs.buy_fee:.2%} mỗi chiều, thuế bán {params.costs.sell_tax:.2%}; lô {params.lot_size}; "
        f"tối đa {params.capital_per_trade / 1e6:.0f} triệu mỗi lệnh; bỏ lệnh khi mở cửa chạm trần.",
        f"Sụt giảm lớn nhất tính trên đường vốn chia {params.n_sleeves} phần (mỗi ngày vào lệnh dùng một phần, chia đều cho các mã).",
        "", "## Tổng hợp", "", fmt(summary.set_index("strategy")), "",
    ]
    for name in RULES:
        if len(trades[name]):
            lines += [f"## {name}: theo năm", "", fmt(by_year(trades[name])), ""]
    (REPORTS / "rules_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(summary.to_string(index=False))
    print(f"\n{DISCLAIMER}\nWrote {REPORTS / 'rules_summary.md'}")


if __name__ == "__main__":
    main()
