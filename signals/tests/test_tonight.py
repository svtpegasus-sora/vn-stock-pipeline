import duckdb
import pandas as pd

from backtest.tests.synthetic import make_prices
from signals.tonight import COLUMNS, score, write


def _score(**kw):
    kw.setdefault("threshold", 0.55)
    kw.setdefault("train", "vn30")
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
    df, _ = _score(threshold=0.55)
    con = duckdb.connect()
    write(con, df)
    write(con, df)
    assert con.execute("select count(*) from signals.signals_daily").fetchone()[0] == len(df)
    older = df.assign(signal_date=pd.Timestamp("2020-01-02").date())
    write(con, older)
    assert con.execute("select count(*) from signals.signals_daily").fetchone()[0] == 2 * len(df)
    latest = con.execute("select distinct signal_date from signals.signals_tonight").fetchall()
    assert latest == [(df["signal_date"].iloc[0],)]


def test_nested_threshold_is_a_candidate_from_closed_trades():
    from backtest.nested import CANDIDATES
    p = make_prices(n=780, symbols=tuple(f"S{i}" for i in range(6)))
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    df = score(p, cal, threshold="nested", train="vn30")
    assert df["threshold"].iloc[0] in CANDIDATES
    assert df["threshold_method"].iloc[0].startswith("nested")
    assert (df["is_signal"] == (df["probability"] >= df["threshold"]) & (df["rank"] <= 3)).all()


def test_write_adds_new_columns_to_an_older_table():
    df, _ = _score(threshold=0.55)
    con = duckdb.connect()
    con.execute("create schema signals")
    old_cols = [c for c in COLUMNS if c != "threshold_method"]
    con.execute("create table signals.signals_daily as select " + ", ".join(f'"{c}"' for c in old_cols) + " from df")
    con.execute("update signals.signals_daily set signal_date = date '2020-01-02'")
    write(con, df)
    assert con.execute("select count(*) from signals.signals_daily where threshold_method = 'fixed'").fetchone()[0] == len(df)
    assert con.execute("select count(*) from signals.signals_daily where threshold_method is null").fetchone()[0] == len(df)


def test_hose_training_scores_only_todays_vn30_members():
    p = make_prices(n=400, symbols=tuple(f"S{i}" for i in range(8)))
    p["in_universe"] = True
    p["in_vn30_pit"] = p["symbol"].isin(["S0", "S1", "S2"])
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    hose = score(p, cal, threshold=0.5, train="hose", min_value=0, min_price=0)
    assert set(hose["symbol"]) == {"S0", "S1", "S2"}
    assert hose["model"].iloc[0] == "hgb_hose_liquid_t2"
    only = score(p[p["in_vn30_pit"]], cal, threshold=0.5, train="vn30")
    assert hose["train_rows"].iloc[0] > only["train_rows"].iloc[0]
