"""Point-in-time universe: no signal or training row for a symbol outside the index on that day."""
import pandas as pd

from backtest import engine as E
from backtest.features import add_features
from backtest.model import add_market_features, make_dataset
from backtest.rules import signals_from_rule
from backtest.run_rules import all_sessions_signals
from backtest.tests.synthetic import make_prices

JOIN = pd.Timestamp("2023-07-03")  # S5 joins the index on this day


def pit_prices():
    p = make_prices(n=300, symbols=tuple(f"S{i}" for i in range(6)))
    p["in_universe"] = (p["symbol"] != "S5") | (p["trade_date"] >= JOIN)
    return p


def test_signals_only_for_members_on_signal_date():
    p = pit_prices()
    f = add_features(p)
    bench = all_sessions_signals(f)
    s5 = bench[bench["symbol"] == "S5"]
    assert len(s5) > 0 and (s5["signal_date"] >= JOIN).all()
    for rule in ("ma5_over_ma20_trend", "ma20_breakout_volume"):
        sig = signals_from_rule(f, rule)
        assert (sig.loc[sig["symbol"] == "S5", "signal_date"] >= JOIN).all()


def test_dataset_rows_only_for_members_but_labels_use_later_prices():
    p = pit_prices()
    # S0 leaves the index after JOIN: its last member rows still get labels from prices after it left
    p.loc[(p["symbol"] == "S0") & (p["trade_date"] >= JOIN), "in_universe"] = False
    d = make_dataset(p)
    assert (d.loc[d["symbol"] == "S5", "trade_date"] >= JOIN).all()
    assert (d.loc[d["symbol"] == "S0", "trade_date"] < JOIN).all()
    last_s0 = d[d["symbol"] == "S0"].iloc[-1]
    assert pd.notna(last_s0["fwd_net_return"]) and last_s0["label_date"] >= JOIN


def test_market_features_use_members_only():
    p = pit_prices()
    f = add_features(p)
    before = f[f["trade_date"] < JOIN]
    with_s5 = add_market_features(f.assign(in_universe=True))
    pit = add_market_features(f)
    day = before["trade_date"].iloc[-1]
    members = before[(before["trade_date"] == day) & (before["symbol"] != "S5")]
    assert pit.loc[pit["trade_date"] == day, "mkt_ret_1"].iloc[0] == members["ret_1"].mean()
    assert with_s5.loc[with_s5["trade_date"] == day, "mkt_ret_1"].iloc[0] != members["ret_1"].mean()


def test_trade_exits_even_after_symbol_leaves():
    p = pit_prices()
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    s = cal[cal < JOIN][-1]  # last day before S5 joins: S0 member, signal there exits after JOIN
    p.loc[(p["symbol"] == "S0") & (p["trade_date"] > s), "in_universe"] = False
    t, _ = E.run(p, pd.DataFrame({"symbol": ["S0"], "signal_date": [s]}), cal)
    assert len(t) == 1 and t.iloc[0].exit_date > s
