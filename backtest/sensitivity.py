"""Fee sensitivity: how the model and the rules hold up as the broker fee changes.

    python -m backtest.sensitivity [--fees 0,0.001,0.0015,0.0025,0.0035]

For each fee per side (sales tax fixed at 0.1%), retrains the HGB walk-forward with labels at that fee, then
backtests HGB p >= 0.55 top 3, the rule ma5_over_ma20_trend and the every-session benchmark (VN30, 2018+).
Writes backtest/reports/fee_sensitivity.md. Results come from past data and are not investment advice.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from backtest import engine as E
from backtest.data import connect, load_calendar, load_prices
from backtest.features import add_features
from backtest.model import make_dataset, make_models, pick_signals, walk_forward
from backtest.rules import signals_from_rule
from backtest.run_rules import DISCLAIMER, fmt

REPORTS = Path(__file__).resolve().parent / "reports"


def sensitivity(prices, cal, fees, first_test_year=2018, threshold=0.55, top_k=3) -> pd.DataFrame:
    f = add_features(prices)
    start = pd.Timestamp(first_test_year, 1, 1)
    rule_sig = signals_from_rule(f, "ma5_over_ma20_trend")
    rule_sig = rule_sig[rule_sig["signal_date"] >= start]
    rows = []
    for fee in fees:
        params = E.Params(costs=E.Costs(buy_fee=fee, sell_fee=fee, sell_tax=0.001))
        d = make_dataset(prices, params.costs, params.exit_after)
        pred = walk_forward(d, first_test_year, {"hgb": make_models()["hgb"]})
        bench = pred[["symbol", "trade_date"]].rename(columns={"trade_date": "signal_date"})
        for name, sig in [(f"hgb p>={threshold} top{top_k}", pick_signals(pred, "p_hgb", threshold, top_k)),
                          ("rule ma5_over_ma20_trend", rule_sig), ("benchmark_every_session", bench)]:
            trades, _ = E.run(prices, sig, cal, params)
            s = E.summarize(trades, params)
            s.pop("params")
            rows.append({"fee_per_side": fee, "round_trip": params.costs.round_trip, "strategy": name, **s})
    return pd.DataFrame(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fees", default="0,0.001,0.0015,0.0025,0.0035")
    a = ap.parse_args(argv)
    fees = [float(x) for x in a.fees.split(",")]
    with connect() as con:
        prices = load_prices(con, "VN30")
        cal = load_calendar(con)
    res = sensitivity(prices, cal, fees)
    REPORTS.mkdir(exist_ok=True)
    res.to_csv(REPORTS / "fee_sensitivity.csv", index=False)
    show = res[["fee_per_side", "round_trip", "strategy", "n_trades", "win_rate", "avg_net_return", "avg_gross_return",
                "max_drawdown", "cagr"]].copy()
    show["fee_per_side"] = show["fee_per_side"].map(lambda x: f"{x:.2%}")
    show["round_trip"] = show["round_trip"].map(lambda x: f"{x:.2%}")
    text = "\n".join([
        "# Độ nhạy theo phí (VN30, walk-forward từ 2018)", "", f"> {DISCLAIMER}", "",
        "Thuế bán cố định 0,1%. Với mỗi mức phí, mô hình được huấn luyện lại với nhãn lãi sau đúng mức phí đó.", "",
        fmt(show), ""])
    (REPORTS / "fee_sensitivity.md").write_text(text, encoding="utf-8")
    print(show.to_string(index=False))
    print(f"\n{DISCLAIMER}")


if __name__ == "__main__":
    main()
