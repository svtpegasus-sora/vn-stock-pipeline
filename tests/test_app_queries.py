from datetime import date, timedelta

import duckdb
import pytest

from app import queries as q


@pytest.fixture
def wh(tmp_path):
    p = tmp_path / "dev.duckdb"
    con = duckdb.connect(str(p))
    con.execute("create schema dev_raw; create schema marts")
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(60)]
    closes = [100 + (i % 7) - (i % 3) for i in range(60)]
    con.execute("create table dev_raw.daily_prices (symbol varchar, trade_date date, open double, high double, "
                "low double, close double, volume bigint)")
    con.executemany("insert into dev_raw.daily_prices values (?,?,?,?,?,?,?)",
                    [("FPT", d, c, c, c, c, 1000) for d, c in zip(days, closes)])
    con.close()
    return p


def test_missing_warehouse_returns_none(tmp_path):
    assert q.connect(tmp_path / "nope.duckdb") is None


def test_read_only_and_discovery(wh):
    con = q.connect(wh)
    with pytest.raises(duckdb.Error):
        con.execute("create table x (a int)")
    assert q.find_price_table(con) == '"dev_raw"."daily_prices"'
    assert q.symbols(con, q.find_price_table(con)) == ["FPT"]
    assert q.signals(con) is None


def test_mart_preferred_over_dev_view(wh):
    con = duckdb.connect(str(wh))
    con.execute("create table marts.fct_daily_price as select * from dev_raw.daily_prices")
    con.close()
    assert q.find_price_table(q.connect(wh)) == '"marts"."fct_daily_price"'


def test_indicators(wh):
    con = q.connect(wh)
    df = q.prices_with_indicators(con, '"dev_raw"."daily_prices"', "FPT")
    assert len(df) == 60
    closes = df["close"].tolist()
    assert df["sma20"].iloc[-1] == pytest.approx(sum(closes[-20:]) / 20)
    assert df["rsi14"].iloc[:14].isna().all() and df["rsi14"].iloc[20:].between(0, 100).all()
    assert len(q.prices_with_indicators(con, '"dev_raw"."daily_prices"', "FPT", start=date(2026, 2, 20))) == 10   # 20 Feb .. 1 Mar


def test_signals_table_read(wh):
    con = duckdb.connect(str(wh))
    con.execute(f"create table main.{q.SIGNALS_TABLE} as select 'FPT' as symbol, 1 as score")
    con.close()
    assert q.signals(q.connect(wh)).to_dict("records") == [{"symbol": "FPT", "score": 1}]
