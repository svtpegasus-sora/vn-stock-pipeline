"""B1: nothing computed for date S may depend on data after S."""
import numpy as np
import pandas as pd
import pytest

from backtest import engine as E
from backtest.features import FEATURES, add_features, add_labels
from backtest.rules import RULES, signals_from_rule
from backtest.tests.synthetic import make_prices

CUT = pd.Timestamp("2023-09-01")
MANY = tuple(f"S{i:02d}" for i in range(12))


def scramble_after(p: pd.DataFrame, cut: pd.Timestamp, seed=1) -> pd.DataFrame:
    """Replace every price and volume after `cut` with garbage."""
    rng = np.random.default_rng(seed)
    q = p.copy()
    m = q["trade_date"] > cut
    for col in ["open", "high", "low", "close"]:
        q.loc[m, col] = q.loc[m, col] * rng.uniform(0.3, 3.0, m.sum())
    q.loc[m, "volume"] = (q.loc[m, "volume"] * rng.uniform(0, 10, m.sum())).astype("int64")
    return q


def test_features_ignore_the_future():
    p = make_prices()
    a = add_features(p)
    b = add_features(scramble_after(p, CUT))
    c = add_features(p[p["trade_date"] <= CUT])
    cols = ["symbol", "trade_date"] + FEATURES + ["ma20", "ma50", "atr14", "vol_avg20"]
    ka = a.loc[a["trade_date"] <= CUT, cols].reset_index(drop=True)
    kb = b.loc[b["trade_date"] <= CUT, cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(ka, kb)
    pd.testing.assert_frame_equal(ka, c[cols].reset_index(drop=True))
    # sanity: the scramble does change later rows
    assert not a.loc[a["trade_date"] > CUT, "ma20"].equals(b.loc[b["trade_date"] > CUT, "ma20"])


@pytest.mark.parametrize("rule", sorted(RULES))
def test_rule_signals_ignore_the_future(rule):
    p = make_prices(symbols=MANY)
    sa = signals_from_rule(add_features(p), rule)
    sb = signals_from_rule(add_features(scramble_after(p, CUT)), rule)
    keep = lambda s: s[s["signal_date"] <= CUT].reset_index(drop=True)
    pd.testing.assert_frame_equal(keep(sa), keep(sb))
    assert len(keep(sa)) > 0


def test_features_have_no_label_columns():
    for name in FEATURES:
        assert not name.startswith(("fwd", "label", "ret_t"))


def test_trades_enter_after_signal_and_exit_two_sessions_later():
    p = make_prices()
    f = add_features(p)
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    trades, _ = E.run(p, signals_from_rule(f, "ma5_over_ma20_trend"), cal)
    assert len(trades) > 0
    pos = pd.Series(range(len(cal)), index=cal)
    assert (trades["entry_date"].map(pos) == trades["signal_date"].map(pos) + 1).all()
    assert (trades["exit_date"].map(pos) >= trades["entry_date"].map(pos) + 2).all()


def test_trade_only_depends_on_prices_up_to_exit():
    """Scrambling data strictly after a trade's exit leaves that trade unchanged."""
    p = make_prices()
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    sig = signals_from_rule(add_features(p), "ma5_over_ma20_trend")
    sig = sig[sig["signal_date"] <= CUT - pd.Timedelta(days=10)]
    ta, _ = E.run(p, sig, cal)
    tb, _ = E.run(scramble_after(p, CUT), sig, cal)
    pd.testing.assert_frame_equal(ta, tb)


def test_label_is_known_only_after_exit():
    p = make_prices()
    lab = add_labels(add_features(p))
    ok = lab["label_date"].notna()
    assert (lab.loc[ok, "label_date"] > lab.loc[ok, "trade_date"]).all()
    # label equals the engine's net return before lot rounding
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    row = lab[ok].iloc[100]
    t, _ = E.run(p, pd.DataFrame({"symbol": [row.symbol], "signal_date": [row.trade_date]}), cal)
    assert t.iloc[0].net_return == pytest.approx(row.fwd_net_return, rel=1e-9, abs=1e-12)
