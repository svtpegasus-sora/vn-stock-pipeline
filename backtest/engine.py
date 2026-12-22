"""Backtest engine for T+2 swing trades (pandas).

Rules (see backtest/README.md):
- A signal on date S uses data up to and including the close of S (S = D-1 in the brief).
- Entry: open of D, the first market session after S. Skipped when the symbol has no row on D, no matched
  volume on D, or opens at the ceiling (open >= prev_close * (1 + price_limit) * (1 - ceiling_tolerance)).
- Exit: close (ATC) of the session `exit_after` sessions after D (default 2: shares bought on D arrive on the
  afternoon of D+2, so the ATC of D+2 is the first possible sale). If the symbol has no row that day
  (suspension), exit at the next close available.
- Size: whole lots of `lot_size` shares bought with at most `capital_per_trade` VND, fee included.
- Costs: `buy_fee` on the buy value, `sell_fee` + `sell_tax` on the sell value.
Results come from past data and are not investment advice.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Costs:
    buy_fee: float = 0.0015
    sell_fee: float = 0.0015
    sell_tax: float = 0.001

    @property
    def round_trip(self) -> float:
        return self.buy_fee + self.sell_fee + self.sell_tax


@dataclass(frozen=True)
class Params:
    costs: Costs = Costs()
    exit_after: int = 2
    lot_size: int = 100
    capital_per_trade: float = 100_000_000.0
    price_limit: float = 0.07
    ceiling_tolerance: float = 0.005
    # capital is split in sleeves so that overlapping trades never use more than the account (T+2 holding
    # plus settlement): the equity curve applies each entry day's mean return to 1/n_sleeves of the equity
    n_sleeves: int = 3

    def __post_init__(self):
        if self.exit_after < 2:
            raise ValueError("exit_after must be >= 2: shares bought on D can be sold from the ATC of D+2")


NS = "datetime64[ns]"  # one resolution everywhere: merges on dates need matching units
TRADE_COLUMNS = ["symbol", "signal_date", "entry_date", "exit_date", "entry_price", "exit_price", "shares",
                 "cost_basis", "proceeds", "pnl", "net_return", "gross_return"]


def session_offsets(calendar: pd.Series | np.ndarray | list) -> pd.Series:
    """Map each session date to its index in the market calendar."""
    cal = pd.DatetimeIndex(sorted(pd.to_datetime(pd.Series(calendar)).unique())).astype(NS)
    return pd.Series(np.arange(len(cal)), index=cal)


def run(prices: pd.DataFrame, signals: pd.DataFrame, calendar, params: Params = Params()) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate one trade per (symbol, signal_date).

    prices: symbol, trade_date, open, close, prev_close, volume (one row per symbol and session).
    signals: symbol, signal_date (+ any extra columns, carried into the trades).
    calendar: market session dates.
    Returns (trades, skipped) where skipped has symbol, signal_date, reason.
    """
    idx = session_offsets(calendar)
    cal = idx.index
    p = prices.copy()
    p["trade_date"] = pd.to_datetime(p["trade_date"]).astype(NS)
    p = p.sort_values(["symbol", "trade_date"])
    s = signals.copy()
    s["signal_date"] = pd.to_datetime(s["signal_date"]).astype(NS)
    s = s.drop_duplicates(["symbol", "signal_date"])

    sig_pos = s["signal_date"].map(idx)
    if sig_pos.isna().any():
        bad = s.loc[sig_pos.isna(), "signal_date"].iloc[0]
        raise ValueError(f"signal_date {bad.date()} is not a market session")
    entry_pos = sig_pos.astype(int) + 1
    exit_pos = entry_pos + params.exit_after
    n = len(cal)
    # pd.to_datetime keeps a datetime dtype even when there are no signals
    s["entry_date"] = pd.to_datetime([cal[i] if i < n else pd.NaT for i in entry_pos]).astype(NS)
    s["planned_exit"] = pd.to_datetime([cal[i] if i < n else pd.NaT for i in exit_pos]).astype(NS)

    skipped = []

    def skip(mask, reason):
        nonlocal s
        if mask.any():
            skipped.append(s.loc[mask, ["symbol", "signal_date"]].assign(reason=reason))
            s = s.loc[~mask]

    skip(s["planned_exit"].isna(), "no exit session yet")

    entry = p[["symbol", "trade_date", "open", "prev_close", "volume"]].rename(columns={"trade_date": "entry_date"})
    s = s.merge(entry, on=["symbol", "entry_date"], how="left")
    skip(s["open"].isna(), "no row on entry day")
    skip(s["volume"].fillna(0) <= 0, "no volume on entry day")
    ceiling = s["prev_close"] * (1 + params.price_limit) * (1 - params.ceiling_tolerance)
    skip(s["prev_close"].notna() & (s["open"] >= ceiling), "opened at ceiling")

    # exit: first row of the symbol on or after the planned exit session
    ex = p[["symbol", "trade_date", "close"]].rename(columns={"trade_date": "exit_date", "close": "exit_price"})
    s = s.sort_values("planned_exit")
    s = pd.merge_asof(s, ex.sort_values("exit_date"), left_on="planned_exit", right_on="exit_date", by="symbol",
                      direction="forward")
    skip(s["exit_price"].isna(), "no exit price")

    c = params.costs
    s["entry_price"] = s["open"]
    s["shares"] = (np.floor(params.capital_per_trade / (s["entry_price"] * (1 + c.buy_fee)) / params.lot_size)
                   * params.lot_size).astype("int64")
    skip(s["shares"] <= 0, "price above capital per lot")
    s["cost_basis"] = s["shares"] * s["entry_price"] * (1 + c.buy_fee)
    s["proceeds"] = s["shares"] * s["exit_price"] * (1 - c.sell_fee - c.sell_tax)
    s["pnl"] = s["proceeds"] - s["cost_basis"]
    s["net_return"] = s["pnl"] / s["cost_basis"]
    s["gross_return"] = s["exit_price"] / s["entry_price"] - 1

    extra = [col for col in signals.columns if col not in ("symbol", "signal_date")]
    trades = s[TRADE_COLUMNS + [col for col in extra if col in s.columns]].sort_values(["entry_date", "symbol"])
    skipped_df = (pd.concat(skipped, ignore_index=True) if skipped
                  else pd.DataFrame(columns=["symbol", "signal_date", "reason"]))
    return trades.reset_index(drop=True), skipped_df


def equity_curve(trades: pd.DataFrame, params: Params = Params()) -> pd.Series:
    """Equity (start 1.0) by exit date: each entry day's trades share one sleeve (1/n_sleeves of equity)
    equally; the sleeve's mean net return is booked on that cohort's exit day."""
    if trades.empty:
        return pd.Series(dtype=float)
    cohort = trades.groupby("entry_date").agg(ret=("net_return", "mean"), exit_date=("exit_date", "max"))
    daily = cohort.groupby("exit_date")["ret"].apply(lambda r: np.prod(1 + r / params.n_sleeves))
    return daily.sort_index().cumprod()


def max_drawdown(equity: pd.Series) -> float:
    if equity.empty:
        return 0.0
    e = pd.concat([pd.Series([1.0]), equity.reset_index(drop=True)])
    return float((e / e.cummax() - 1).min())


def summarize(trades: pd.DataFrame, params: Params = Params()) -> dict:
    """Win rate, mean / median net return per trade, max drawdown of the sleeve equity curve."""
    eq = equity_curve(trades, params)
    n = len(trades)
    out = {
        "n_trades": n,
        "win_rate": float((trades["net_return"] > 0).mean()) if n else float("nan"),
        "avg_net_return": float(trades["net_return"].mean()) if n else float("nan"),
        "median_net_return": float(trades["net_return"].median()) if n else float("nan"),
        "avg_gross_return": float(trades["gross_return"].mean()) if n else float("nan"),
        "total_pnl": float(trades["pnl"].sum()) if n else 0.0,
        "final_equity": float(eq.iloc[-1]) if len(eq) else 1.0,
        "max_drawdown": max_drawdown(eq),
    }
    if n:
        years = (trades["exit_date"].max() - trades["entry_date"].min()).days / 365.25
        out["cagr"] = float(out["final_equity"] ** (1 / years) - 1) if years > 0 else float("nan")
    out["params"] = {**asdict(params)}
    return out
