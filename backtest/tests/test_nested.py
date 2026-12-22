import pandas as pd

from backtest import engine as E
from backtest.model import make_dataset, walk_forward
from backtest.nested import choose_threshold, nested_signals
from backtest.tests.synthetic import make_prices


def _t(rets):
    return pd.DataFrame({"net_return": rets})


def test_choose_threshold_best_mean_with_enough_trades():
    hist = {0.5: _t([0.01] * 5), 0.6: _t([0.03] * 5), 0.7: _t([0.09] * 2)}
    assert choose_threshold(hist, min_trades=3)[0] == 0.6
    assert choose_threshold(hist, min_trades=10)[0] == 0.5  # nobody qualifies: lowest candidate


def test_nested_selection_uses_only_trades_closed_before_the_year():
    p = make_prices(n=1040, symbols=tuple(f"S{i}" for i in range(6)))
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    pred = walk_forward(make_dataset(p), 2024)
    sig, ch = nested_signals(pred, p, cal, "p_hgb", candidates=(0.3, 0.5, 0.6), min_trades=5)
    assert ch["year"].tolist() == [2025, 2026]
    assert sig["signal_date"].dt.year.min() == 2025
    # selection for 2025 must not change when 2025+ outcomes are scrambled
    q = p.copy()
    late = q["trade_date"] >= pd.Timestamp("2025-01-01")
    q.loc[late, ["open", "high", "low", "close"]] *= 3
    _, ch2 = nested_signals(pred, q, cal, "p_hgb", candidates=(0.3, 0.5, 0.6), min_trades=5)
    assert ch2.loc[ch2["year"] == 2025, "threshold"].item() == ch.loc[ch["year"] == 2025, "threshold"].item()
    assert E.Params().exit_after == 2
