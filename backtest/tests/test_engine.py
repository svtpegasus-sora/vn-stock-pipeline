import pandas as pd
import pytest

from backtest import engine as E

CAL = pd.bdate_range("2025-01-06", periods=10)


def prices(sym="AAA", opens=None, closes=None, volumes=None):
    n = len(CAL)
    opens = opens or [10_000.0] * n
    closes = closes or [10_000.0] * n
    volumes = volumes or [1_000] * n
    df = pd.DataFrame({"symbol": sym, "trade_date": CAL, "open": opens, "close": closes, "volume": volumes})
    df["prev_close"] = df["close"].shift()
    return df


def test_entry_next_open_exit_close_two_sessions_later():
    closes = [10_000.0] * 10
    closes[3] = 11_000.0  # D+2 for a signal on CAL[0]
    p = prices(closes=closes)
    trades, skipped = E.run(p, pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL)
    t = trades.iloc[0]
    assert t.entry_date == CAL[1] and t.exit_date == CAL[3]
    assert t.entry_price == 10_000 and t.exit_price == 11_000
    assert skipped.empty


def test_costs_lots_and_net_return():
    closes = [10_000.0] * 10
    closes[3] = 11_000.0
    params = E.Params(capital_per_trade=10_000_000)
    trades, _ = E.run(prices(closes=closes), pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL, params)
    t = trades.iloc[0]
    assert t.shares == 900  # 10M / (10_000 * 1.0015) = 998.5 shares -> 9 lots
    cost = 900 * 10_000 * 1.0015
    proceeds = 900 * 11_000 * (1 - 0.0015 - 0.001)
    assert t.cost_basis == pytest.approx(cost)
    assert t.net_return == pytest.approx(proceeds / cost - 1)
    # flat price loses exactly the costs
    trades, _ = E.run(prices(), pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL, params)
    assert trades.iloc[0].net_return == pytest.approx((1 - 0.0025) / 1.0015 - 1)


def test_fees_are_parameters():
    params = E.Params(costs=E.Costs(buy_fee=0, sell_fee=0, sell_tax=0))
    trades, _ = E.run(prices(), pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL, params)
    assert trades.iloc[0].net_return == 0


def test_skip_when_open_at_ceiling():
    opens = [10_000.0] * 10
    opens[1] = 10_700.0
    trades, skipped = E.run(prices(opens=opens), pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL)
    assert trades.empty and skipped.reason.tolist() == ["opened at ceiling"]
    opens[1] = 10_500.0  # +5%: still tradable
    trades, _ = E.run(prices(opens=opens), pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL)
    assert len(trades) == 1


def test_skip_zero_volume_missing_row_and_no_exit_yet():
    vols = [1_000] * 10
    vols[1] = 0
    p = prices(volumes=vols)
    sig = pd.DataFrame({"symbol": ["AAA", "AAA"], "signal_date": [CAL[0], CAL[8]]})
    trades, skipped = E.run(p, sig, CAL)
    assert trades.empty
    assert sorted(skipped.reason) == ["no exit session yet", "no volume on entry day"]
    p = prices().drop(index=1)
    trades, skipped = E.run(p, pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL)
    assert skipped.reason.tolist() == ["no row on entry day"]


def test_suspended_on_exit_day_sells_at_next_close():
    p = prices().drop(index=3)
    trades, _ = E.run(p, pd.DataFrame({"symbol": ["AAA"], "signal_date": [CAL[0]]}), CAL)
    assert trades.iloc[0].exit_date == CAL[4]


def test_exit_before_t2_is_refused():
    with pytest.raises(ValueError):
        E.Params(exit_after=1)


def test_signal_date_must_be_a_session():
    with pytest.raises(ValueError):
        E.run(prices(), pd.DataFrame({"symbol": ["AAA"], "signal_date": [pd.Timestamp("2025-01-11")]}), CAL)


def test_summary_and_drawdown():
    trades = pd.DataFrame({
        "entry_date": pd.to_datetime(["2025-01-07", "2025-01-08", "2025-01-09"]),
        "exit_date": pd.to_datetime(["2025-01-09", "2025-01-10", "2025-01-13"]),
        "net_return": [0.03, -0.06, 0.03], "gross_return": [0.035, -0.055, 0.035], "pnl": [3.0, -6.0, 3.0],
    })
    s = E.summarize(trades, E.Params(n_sleeves=1))
    assert s["n_trades"] == 3 and s["win_rate"] == pytest.approx(2 / 3)
    assert s["max_drawdown"] == pytest.approx(-0.06)
    assert s["final_equity"] == pytest.approx(1.03 * 0.94 * 1.03)


def test_no_signals_gives_empty_trades():
    trades, skipped = E.run(prices(), pd.DataFrame({"symbol": pd.Series(dtype=str), "signal_date": pd.Series(dtype="datetime64[ns]")}), CAL)
    assert trades.empty and skipped.empty
    assert E.summarize(trades)["n_trades"] == 0
