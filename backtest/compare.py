"""Run every strategy on the same test period and collect trades, summaries and equity curves.

    python -m backtest.compare            # writes reports/compare_strategies.csv, equity_curves.csv, yearly_returns.csv

Strategies: HGB and logistic regression with nested thresholds and at fixed thresholds (top 3 per day), the three
rules and the every-session benchmark, VN30, signals from 2019 (2018 only feeds threshold selection). Default costs.
Results come from past data and are not investment advice.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from backtest import engine as E
from backtest.data import connect, load_calendar, load_prices
from backtest.features import add_features
from backtest.model import make_dataset, pick_signals, walk_forward
from backtest.nested import nested_signals
from backtest.rules import RULES, signals_from_rule
from backtest.run_rules import DISCLAIMER

REPORTS = Path(__file__).resolve().parent / "reports"


def strategy_signals(prices, cal=None, first_test_year=2018, thresholds=(0.5, 0.55, 0.6), top_k=3, params=E.Params(),
                     nested: bool = True) -> dict:
    """Signals of every strategy, all from first_test_year + 1 on (the first walk-forward year only feeds the
    nested threshold selection), so every strategy is compared on the same period."""
    d = make_dataset(prices, params.costs, params.exit_after)
    pred = walk_forward(d, first_test_year)
    start = pd.Timestamp(first_test_year + 1, 1, 1)
    out = {}
    if nested and cal is not None:
        for model in ("hgb", "logreg"):
            out[f"{model} nested threshold top{top_k}"] = nested_signals(pred, prices, cal, f"p_{model}", top_k=top_k,
                                                                         params=params)[0]
    ev = pred[pred["trade_date"] >= start]
    for model in ("hgb", "logreg"):
        for th in thresholds:
            out[f"{model} p>={th:.2f} top{top_k}"] = pick_signals(ev, f"p_{model}", th, top_k)
    f = add_features(prices)
    for r in RULES:
        s = signals_from_rule(f, r)
        out[f"rule {r}"] = s[s["signal_date"] >= start]
    out["benchmark_every_session"] = ev[["symbol", "trade_date"]].rename(columns={"trade_date": "signal_date"})
    return out


def run_all(prices, cal, params=E.Params(), **kw):
    """Returns (summary DataFrame, {name: trades}, equity curves DataFrame indexed by exit date)."""
    trades, rows, curves = {}, [], {}
    for name, sig in strategy_signals(prices, cal, params=params, **kw).items():
        t, _ = E.run(prices, sig, cal, params)
        s = E.summarize(t, params)
        s.pop("params")
        rows.append({"strategy": name, "n_signals": len(sig), **s})
        trades[name] = t
        curves[name] = E.equity_curve(t, params)
    eq = pd.DataFrame(curves).sort_index().ffill()
    return pd.DataFrame(rows), trades, eq


def yearly_returns(trades: dict) -> pd.DataFrame:
    """Mean net return per trade, by entry year (rows) and strategy (columns)."""
    cols = {n: t.groupby(t["entry_date"].dt.year)["net_return"].mean() for n, t in trades.items() if len(t)}
    return pd.DataFrame(cols).rename_axis("year")


def main():
    with connect() as con:
        prices = load_prices(con, "VN30")
        cal = load_calendar(con)
    summary, trades, eq = run_all(prices, cal)
    REPORTS.mkdir(exist_ok=True)
    summary.to_csv(REPORTS / "compare_strategies.csv", index=False)
    eq.to_csv(REPORTS / "equity_curves.csv")
    yearly_returns(trades).to_csv(REPORTS / "yearly_returns.csv")
    print(summary.to_string(index=False))
    print(f"\n{DISCLAIMER}")


if __name__ == "__main__":
    main()
