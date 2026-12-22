import math

import pandas as pd
import pytest

from backtest import engine as E
from backtest.exits import Paths, apply_exits, nested_variant, simulate

CAL = pd.bdate_range("2025-01-06", periods=12)


def path(opens, highs, lows, closes):
    return pd.DataFrame({"symbol": "AAA", "trade_date": CAL[:len(closes)], "open": opens, "high": highs, "low": lows,
                         "close": closes, "volume": 1000, "prev_close": pd.Series(closes).shift().tolist()})


class T:  # minimal trade row
    symbol = "AAA"
    exit_date = CAL[3]  # D+2 for a signal on CAL[0]


def test_d2_uses_close_only_then_intraday_from_d3():
    n = 8
    p = path([100.0] * n, [100.0] * n, [100.0] * n, [100.0] * n)
    p.loc[3, "high"] = 200  # D+2 morning spike: not tradable
    p.loc[4, ["open", "high", "low", "close"]] = [100, 106, 99, 101]  # TP 105 hit on D+3
    d, px, why = simulate(T, ref=100, atr=5, tp=1, sl=1, extra=3, paths=Paths(p))
    assert d == CAL[4] and px == 105 and why == "tp"


def test_stop_first_when_both_hit_and_gap_open():
    n = 8
    p = path([100.0] * n, [100.0] * n, [100.0] * n, [100.0] * n)
    p.loc[4, ["high", "low"]] = [110, 90]
    assert simulate(T, 100, 5, 1, 1, 3, Paths(p))[1:] == (95, "sl")
    p.loc[4, ["open", "high", "low", "close"]] = [90, 92, 88, 91]
    assert simulate(T, 100, 5, 1, 1, 3, Paths(p))[1:] == (90, "sl gap open")


def test_close_at_d2_beyond_level_and_time_exit():
    n = 8
    p = path([100.0] * n, [100.0] * n, [100.0] * n, [100.0] * n)
    p.loc[3, "close"] = 94
    assert simulate(T, 100, 5, 1, 1, 3, Paths(p))[2] == "sl at D+2 ATC"
    p.loc[3, "close"] = 100
    p.loc[6, "close"] = 103
    d, px, why = simulate(T, 100, 5, math.inf, math.inf, 3, Paths(p))
    assert (d, px, why) == (CAL[6], 103, "time")


def test_apply_exits_reprices_with_costs():
    n = 8
    p = path([100.0] * n, [100.0] * n, [100.0] * n, [100.0] * n)
    p.loc[4, "high"] = 110
    params = E.Params(capital_per_trade=1e6)
    trades, _ = E.run(p, pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL, params)
    lv = pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]], "ref": [100.0], "atr14": [5.0]})
    lv["signal_date"] = lv["signal_date"].astype(E.NS)
    t = apply_exits(trades, lv, Paths(p), 1, 1, 3, params)
    assert t.iloc[0].exit_price == 105
    assert t.iloc[0].net_return == pytest.approx(105 * (1 - 0.0025) / (100 * 1.0015) - 1)


def test_nested_variant_uses_closed_trades_only():
    def tr(year_rets):
        rows = []
        for y, r in year_rets:
            rows.append({"entry_date": pd.Timestamp(y, 6, 1), "exit_date": pd.Timestamp(y, 6, 5), "net_return": r})
        return pd.DataFrame(rows)
    a = tr([(2020, 0.01)] * 3 + [(2021, -0.05)] * 3)
    b = tr([(2020, 0.02)] * 3 + [(2021, 0.09)] * 3)
    picked, choice = nested_variant({"ATC D+2 (baseline)": a, "b": b}, min_trades=2)
    assert choice["variant"].tolist() == ["b"] and len(picked) == 3
