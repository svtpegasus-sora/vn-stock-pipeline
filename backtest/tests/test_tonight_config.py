import pandas as pd

from backtest.tonight_config import decide


def _res(a_avg, a_cagr, b_avg, b_cagr, atr_cagr_b, atr_cagr_a=0.0):
    return pd.DataFrame([
        {"config": "A: VN30", "exit": "ATC D+2", "avg_net_return": a_avg, "cagr": a_cagr},
        {"config": "A: VN30", "exit": "ATR (lồng)", "avg_net_return": 0.0, "cagr": atr_cagr_a},
        {"config": "B: HOSE", "exit": "ATC D+2", "avg_net_return": b_avg, "cagr": b_cagr},
        {"config": "B: HOSE", "exit": "ATR (lồng)", "avg_net_return": 0.0, "cagr": atr_cagr_b},
    ])


def test_hose_needs_both_mean_and_cagr_higher():
    assert decide(_res(0.003, 0.01, 0.011, 0.045, 0.02))["use_hose"]
    assert not decide(_res(0.003, 0.05, 0.011, 0.045, 0.02))["use_hose"]
    assert not decide(_res(0.012, 0.01, 0.011, 0.045, 0.02))["use_hose"]


def test_atr_judged_on_the_chosen_model():
    d = decide(_res(0.003, 0.01, 0.011, 0.045, 0.05, atr_cagr_a=0.0))
    assert d["model"] == "B: HOSE" and d["use_atr"]
    d = decide(_res(0.012, 0.05, 0.011, 0.045, 0.09, atr_cagr_a=0.01))
    assert d["model"] == "A: VN30" and not d["use_atr"]
