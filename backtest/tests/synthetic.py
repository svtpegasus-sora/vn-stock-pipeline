"""Synthetic prices for tests (no warehouse needed)."""
import numpy as np
import pandas as pd


def make_prices(n=260, symbols=("AAA", "BBB", "CCC"), seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cal = pd.bdate_range("2023-01-02", periods=n)
    out = []
    for k, s in enumerate(symbols):
        c = 20_000 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, n)))
        o = c * np.exp(rng.normal(0, 0.005, n))
        h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.006, n)))
        lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.006, n)))
        v = (rng.lognormal(13 + k, 0.5, n) // 100 * 100).astype("int64")
        df = pd.DataFrame({"symbol": s, "trade_date": cal, "open": o, "high": h, "low": lo, "close": c, "volume": v})
        df["prev_close"] = df["close"].shift()
        out.append(df)
    return pd.concat(out, ignore_index=True)
