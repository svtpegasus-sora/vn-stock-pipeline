import pandas as pd

from backtest.model import MODEL_FEATURES, make_dataset, pick_signals, walk_forward
from backtest.tests.synthetic import make_prices

SYMS = tuple(f"S{i}" for i in range(6))


def test_walk_forward_trains_only_on_labels_known_before_the_test_year():
    d = make_dataset(make_prices(n=780, symbols=SYMS))
    pred = walk_forward(d, first_test_year=2024)
    assert set(pred["trade_date"].dt.year) == {2024, 2025}
    for y, g in pred.groupby(pred["trade_date"].dt.year):
        assert (g["train_max_label_date"] < pd.Timestamp(y, 1, 1)).all()
    assert pred["p_logreg"].between(0, 1).all() and pred["p_hgb"].between(0, 1).all()


def test_predictions_for_a_year_ignore_later_data():
    p = make_prices(n=780, symbols=SYMS)
    end_2024 = pd.Timestamp("2024-12-31")
    q = p.copy()
    m = q["trade_date"] > end_2024
    q.loc[m, ["open", "high", "low", "close"]] *= 2.5
    a = walk_forward(make_dataset(p), 2024)
    b = walk_forward(make_dataset(q), 2024)
    cols = ["symbol", "trade_date", "p_logreg", "p_hgb"]
    ka = a.loc[a["trade_date"].dt.year == 2024, cols].reset_index(drop=True)
    kb = b.loc[b["trade_date"].dt.year == 2024, cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(ka, kb)


def test_features_exclude_labels():
    assert not any(c.startswith(("fwd", "label")) for c in MODEL_FEATURES)


def test_pick_signals_top_k():
    pred = pd.DataFrame({"symbol": list("ABCD"), "trade_date": pd.Timestamp("2025-01-02"), "p": [0.9, 0.4, 0.7, 0.6]})
    s = pick_signals(pred, "p", threshold=0.5, top_k=2)
    assert s["symbol"].tolist() == ["A", "C"] and s["probability"].tolist() == [0.9, 0.7]
