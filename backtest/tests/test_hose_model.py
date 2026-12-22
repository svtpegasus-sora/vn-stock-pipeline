import pandas as pd

from backtest.hose_model import liquid_mask, make_hose_dataset
from backtest.model import walk_forward
from backtest.tests.synthetic import make_prices


def test_liquid_mask_uses_past_20_sessions_only():
    p = make_prices(n=60, symbols=("AAA",))
    from backtest.features import add_features
    f = add_features(p)
    m = liquid_mask(f, min_value=0, min_price=0)
    assert not m.iloc[:19].any() and m.iloc[19:].all()  # needs 20 sessions of history


def test_train_on_all_score_subset_only():
    p = make_prices(n=520, symbols=tuple(f"S{i}" for i in range(6)))
    d = make_hose_dataset(p, {"S0", "S1"}, min_value=0, min_price=0)
    pred = walk_forward(d, 2024, train_mask=d["is_liquid"], test_mask=d["is_vn30"])
    assert set(pred["symbol"]) == {"S0", "S1"}
    assert (pred["train_max_label_date"] < pd.Timestamp("2024-01-01")).all()
    only = walk_forward(d, 2024, train_mask=d["is_vn30"], test_mask=d["is_vn30"])
    assert (pred["train_rows"] > only["train_rows"]).all()
