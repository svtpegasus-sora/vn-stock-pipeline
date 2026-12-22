import pandas as pd

from backtest import engine as E
from backtest.rules import RULES
from backtest.run_rules import backtest_rules, by_year, fmt
from backtest.tests.synthetic import make_prices


def test_backtest_rules_smoke():
    p = make_prices(n=300, symbols=tuple(f"S{i}" for i in range(8)))
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    summary, trades = backtest_rules(p, cal, E.Params())
    assert set(summary["strategy"]) == set(RULES) | {"benchmark_every_session"}
    bench = summary.set_index("strategy").loc["benchmark_every_session"]
    assert bench["n_trades"] > 1000 and -1 < bench["max_drawdown"] <= 0
    assert "|" in fmt(summary) and len(by_year(trades["benchmark_every_session"])) >= 1
