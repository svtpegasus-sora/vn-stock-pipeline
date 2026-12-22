import duckdb
import pandas as pd

from backtest.tests.synthetic import make_prices
from signals.tonight import COLUMNS, score, write


def _score(**kw):
    p = make_prices(n=400, symbols=tuple(f"S{i}" for i in range(6)))
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    return score(p, cal, **kw), cal


def test_score_last_session_only_and_columns():
    df, cal = _score(threshold=0.0, top_k=2)
    assert list(df.columns) == list(COLUMNS)
    assert (df["signal_date"] == cal.max().date()).all() and len(df) == 6
    assert df["rank"].tolist() == list(range(1, 7))
    assert df["is_signal"].sum() == 2
    assert (df["stop_loss"] < df["ref_price"]).all() and (df["take_profit"] > df["ref_price"]).all()
    assert (pd.to_datetime(df["entry_date"]) > cal.max()).all()
    assert (pd.to_datetime(df["train_until"]) <= cal.max()).all()
    assert df["disclaimer"].str.contains("không phải lời khuyên đầu tư").all()


def test_write_replaces_same_date_and_view_shows_latest():
    df, _ = _score()
    con = duckdb.connect()
    write(con, df)
    write(con, df)
    assert con.execute("select count(*) from signals.signals_daily").fetchone()[0] == len(df)
    older = df.assign(signal_date=pd.Timestamp("2020-01-02").date())
    write(con, older)
    assert con.execute("select count(*) from signals.signals_daily").fetchone()[0] == 2 * len(df)
    latest = con.execute("select distinct signal_date from signals.signals_tonight").fetchall()
    assert latest == [(df["signal_date"].iloc[0],)]
