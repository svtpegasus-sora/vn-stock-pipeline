"""Rule-based baseline signals. A signal on date S uses only features at S (data up to S's close).
Results come from past data and are not investment advice."""
from __future__ import annotations

import pandas as pd


def ma20_breakout_volume(f: pd.DataFrame, vol_mult: float = 1.5) -> pd.Series:
    """Close crosses above MA20 today, with volume >= vol_mult x the mean of the 20 sessions before."""
    g = f.groupby("symbol", sort=False)
    above = f["close"] > f["ma20"]
    was_above = g["close"].shift(1) > g["ma20"].shift(1)
    return above & ~was_above & (f["vol_ratio20"] >= vol_mult) & f["ma20"].notna()


def rsi_oversold_rebound(f: pd.DataFrame, level: float = 30.0) -> pd.Series:
    """RSI14 crosses back above `level` while the close is above MA50 (pullback in an uptrend)."""
    g = f.groupby("symbol", sort=False)
    return (f["rsi14"] > level) & (g["rsi14"].shift(1) <= level) & (f["close"] > f["ma50"])


def ma5_over_ma20_trend(f: pd.DataFrame) -> pd.Series:
    """MA5 crosses above MA20 while MA20 is rising."""
    g = f.groupby("symbol", sort=False)
    return (f["ma5"] > f["ma20"]) & (g["ma5"].shift(1) <= g["ma20"].shift(1)) & (f["ma20_slope5"] > 0)


RULES = {
    "ma20_breakout_volume": ma20_breakout_volume,
    "rsi_oversold_rebound": rsi_oversold_rebound,
    "ma5_over_ma20_trend": ma5_over_ma20_trend,
}


def signals_from_rule(f: pd.DataFrame, rule: str = "ma20_breakout_volume", **kw) -> pd.DataFrame:
    """Signal rows (symbol, signal_date). Rows flagged as extreme moves, or outside the universe on that day
    (column in_universe, point-in-time VN30), are ignored."""
    mask = RULES[rule](f, **kw).fillna(False)
    if "in_universe" in f:
        mask &= f["in_universe"].astype(bool)
    if "is_extreme_move" in f:
        mask &= ~f["is_extreme_move"].fillna(False).astype(bool)
    return f.loc[mask, ["symbol", "trade_date"]].rename(columns={"trade_date": "signal_date"}).reset_index(drop=True)
