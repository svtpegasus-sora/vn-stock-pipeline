"""Features per symbol and session, using only data up to and including that session's close.

Same definitions as dbt marts.mart_indicators (MA, simple-average RSI14 and ATR14, volume vs the 20 sessions
before), plus a few returns and distances used by the rules and models. Every column is a function of rows
at or before its own date: rolling windows look back, shift() only with positive periods.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FEATURES = [
    "ret_1", "ret_5", "ret_20", "dist_ma5", "dist_ma20", "dist_ma50", "ma20_slope5", "rsi14", "atr14_pct",
    "vol_ratio20", "range_pct", "close_pos", "gap_open", "zero_vol_20",
]


def _per_symbol(g: pd.DataFrame) -> pd.DataFrame:
    c, h, lo, v = g["close"], g["high"], g["low"], g["volume"].astype(float)
    out = pd.DataFrame(index=g.index)
    prev = c.shift(1)
    out["ma5"] = c.rolling(5).mean()
    out["ma20"] = c.rolling(20).mean()
    out["ma50"] = c.rolling(50).mean()
    chg = c.diff()
    gain = chg.clip(lower=0).rolling(14).mean()
    loss = (-chg).clip(lower=0).rolling(14).mean()
    rsi = 100 - 100 / (1 + gain / loss)
    rsi = rsi.where(loss != 0, np.where(gain == 0, 50.0, 100.0))
    out["rsi14"] = rsi.where(gain.notna())
    tr = pd.concat([h - lo, (h - prev).abs(), (lo - prev).abs()], axis=1).max(axis=1, skipna=False)
    out["atr14"] = tr.rolling(14).mean()
    out["vol_avg20"] = v.shift(1).rolling(20).mean()
    out["ret_1"] = c / prev - 1
    out["ret_5"] = c / c.shift(5) - 1
    out["ret_20"] = c / c.shift(20) - 1
    out["dist_ma5"] = c / out["ma5"] - 1
    out["dist_ma20"] = c / out["ma20"] - 1
    out["dist_ma50"] = c / out["ma50"] - 1
    out["ma20_slope5"] = out["ma20"] / out["ma20"].shift(5) - 1
    out["atr14_pct"] = out["atr14"] / c
    out["vol_ratio20"] = v / out["vol_avg20"].replace(0, np.nan)
    out["range_pct"] = (h - lo) / c
    out["close_pos"] = ((c - lo) / (h - lo)).where(h > lo, 0.5)
    out["gap_open"] = g["open"] / prev - 1
    out["zero_vol_20"] = (v == 0).astype(float).rolling(20).sum()
    return out


def add_features(prices: pd.DataFrame) -> pd.DataFrame:
    """prices: symbol, trade_date, open, high, low, close, volume. Returns prices + feature columns."""
    p = prices.sort_values(["symbol", "trade_date"]).reset_index(drop=True)
    feats = pd.concat([_per_symbol(g) for _, g in p.groupby("symbol", sort=False)])
    return p.join(feats)


def add_labels(df: pd.DataFrame, costs=None, exit_after: int = 2) -> pd.DataFrame:
    """FUTURE-LOOKING label for research and training only: net return of buying the NEXT session's open
    and selling the close `exit_after` sessions after that, after fees and tax (no lots; shifts count the
    symbol's own rows, so a suspension stretches the holding).
    Rows are the signal date S. `label_date` is the date the label becomes known (the exit session)."""
    out = df.sort_values(["symbol", "trade_date"]).copy()
    g = out.groupby("symbol", sort=False)
    entry = g["open"].shift(-1)
    exit_ = g["close"].shift(-(1 + exit_after))
    if costs is None:
        from backtest.engine import Costs
        costs = Costs()
    out["fwd_net_return"] = exit_ * (1 - costs.sell_fee - costs.sell_tax) / (entry * (1 + costs.buy_fee)) - 1
    out["label_date"] = g["trade_date"].shift(-(1 + exit_after))
    out["label_win"] = (out["fwd_net_return"] > 0).astype(float).where(out["fwd_net_return"].notna())
    return out
