"""Which configuration the nightly signals use, from reports/tonight_config.csv (pandas only, so the API can import it)."""
from __future__ import annotations

import pandas as pd


def decide(res: pd.DataFrame) -> dict:
    atc = res[res["exit"] == "ATC D+2"].set_index("config")
    a, b = atc.loc["A: VN30"], atc.loc["B: HOSE"]
    use_hose = bool(b["avg_net_return"] > a["avg_net_return"] and b["cagr"] > a["cagr"])
    model = "B: HOSE" if use_hose else "A: VN30"
    m = res[res["config"] == model].set_index("exit")
    use_atr = bool(m.loc["ATR (lồng)", "cagr"] > m.loc["ATC D+2", "cagr"])
    return {"use_hose": use_hose, "use_atr": use_atr, "model": model}
