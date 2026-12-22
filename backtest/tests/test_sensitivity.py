import pandas as pd

from backtest.sensitivity import sensitivity
from backtest.tests.synthetic import make_prices


def test_more_fees_never_help():
    p = make_prices(n=780, symbols=tuple(f"S{i}" for i in range(6)))
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    res = sensitivity(p, cal, [0.0, 0.003], first_test_year=2024, threshold=0.0)
    for name, g in res.groupby("strategy"):
        g = g.sort_values("fee_per_side")
        if name.startswith("rule") or name.startswith("benchmark"):  # same trades, only costs differ
            assert g["avg_net_return"].iloc[1] < g["avg_net_return"].iloc[0]
            assert g["avg_gross_return"].iloc[1] == g["avg_gross_return"].iloc[0]
