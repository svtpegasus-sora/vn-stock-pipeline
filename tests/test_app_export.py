"""app.export (Phiên 2): the dashboard extract, built from a tiny in-memory warehouse."""
import duckdb
import pandas as pd

from app import export


def _warehouse():
    con = duckdb.connect()
    con.execute("create schema marts; create schema signals")
    days = pd.bdate_range("2026-01-05", periods=4)
    rows = []
    for sym, chg in [("AAA", 0.01), ("BBB", -0.02), ("CCC", 0.0)]:
        for i, d in enumerate(days):
            rows.append({"symbol": sym, "trade_date": d, "close": 100 * (1 + chg) ** i, "volume": 1000,
                         "pct_change": None if i == 0 else chg, "is_zero_volume": False, "is_extreme_move": False})
    f = pd.DataFrame(rows)
    f.loc[(f.symbol != "AAA") & (f.trade_date == days[-1]), "symbol"] = None  # last day: only AAA traded
    f = f.dropna(subset=["symbol"])
    con.register("f", f)
    con.execute("create table marts.fct_daily_prices as select *, close as open, close as high, close as low, "
                "timestamp '2026-01-09 10:00' as ingested_at from f")
    con.execute("create table marts.mart_indicators as select symbol, trade_date, open, high, low, close, volume, "
                "close as ma20, close as ma50, 50.0 as rsi14 from marts.fct_daily_prices")
    con.execute("create table marts.dim_symbol as select distinct symbol from f")
    con.execute("create table marts.dim_vn30_membership as select 'AAA' as symbol, date '2026-01-01' as valid_from, "
                "null::date as valid_to union all select 'BBB', date '2026-01-01', date '2026-01-07'")
    con.execute("create table marts.mart_data_quality as select distinct symbol from f")
    con.register("days", pd.DataFrame({"trade_date": days, "n_symbols_traded": [3, 3, 3, 1], "n_symbols_listed": 3}))
    con.execute("create table marts.dim_trading_calendar as select * from days")
    return con


def test_market_index_point_in_time_and_partial_day(monkeypatch, tmp_path):
    w = tmp_path / "dev.duckdb"
    w.write_bytes(b"")
    monkeypatch.setattr(export, "WAREHOUSE", w)
    t = export.build(_warehouse())
    m = t["market"].set_index("trade_date")
    d = m.index  # first session has no change, so d[0] is 2026-01-06
    assert abs(m.loc[d[0], "vn30_change"] - (0.01 - 0.02) / 2) < 1e-12  # AAA and BBB members
    assert abs(m.loc[d[1], "vn30_change"] - 0.01) < 1e-12               # BBB left the index on 2026-01-07
    assert not m.loc[d[2], "hose_complete"]                              # only 1 of 3 symbols traded
    assert m.loc[d[2], "hose_index"] == m.loc[d[1], "hose_index"]
    assert t["signals"].empty and set(t["tables"]["name"]) >= {"fct_daily_prices", "dim_symbol"}


def test_write_replaces_files(tmp_path):
    export.write({"x": pd.DataFrame({"a": [1]})}, tmp_path)
    export.write({"x": pd.DataFrame({"a": [2]})}, tmp_path)
    assert pd.read_parquet(tmp_path / "x.parquet")["a"].tolist() == [2]
    assert not list(tmp_path.glob("*.tmp"))
