"""Read prices and the market calendar from the dbt warehouse (DuckDB, read_only).

Universes:
- "VN30_PIT" (default): point-in-time VN30. Prices of every symbol that was ever in VN30 (marts.dim_vn30_membership,
  from 2014-07-28) with `in_universe` = member on that session. Signals and training rows use only in_universe
  rows; trades still exit on later prices even if the symbol left the index.
- "VN30": today's list applied to the whole past (survivorship bias); in_universe is always true.
- "HOSE": today's HOSE stocks plus every former VN30 member; in_universe is always true.
Every load also carries `in_vn30_pit` (member of VN30 on that session).
"""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = Path(os.environ.get("VN_STOCK_WAREHOUSE", ROOT / "warehouse" / "dev.duckdb"))
DEFAULT_UNIVERSE = "VN30_PIT"

_SYMBOLS = {
    "VN30": "select symbol from marts.dim_symbol where in_vn30",
    "VN30_PIT": "select symbol from marts.dim_symbol where ever_in_vn30",
    "HOSE": "select symbol from marts.dim_symbol where in_hose or ever_in_vn30",
}


def connect(path: Path | str = WAREHOUSE, read_only: bool = True) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(path), read_only=read_only)
    con.execute("set threads = 4")
    return con


def load_prices(con, universe: str | None = DEFAULT_UNIVERSE, start: str | None = None) -> pd.DataFrame:
    """fct_daily_prices for the symbols of `universe` (see module doc), or all symbols if None."""
    where, args = [], []
    if universe is not None:
        if universe not in _SYMBOLS:
            raise ValueError(f"unknown universe {universe}")
        where.append(f"p.symbol in ({_SYMBOLS[universe]})")
    if start:
        where.append("p.trade_date >= ?")
        args.append(start)
    sql = """select p.symbol, p.trade_date, p.open, p.high, p.low, p.close, p.volume, p.prev_close,
                    p.is_zero_volume, p.is_extreme_move, p.missing_sessions_before,
                    exists (select 1 from marts.dim_vn30_membership m
                            where m.symbol = p.symbol and p.trade_date >= m.valid_from
                              and (m.valid_to is null or p.trade_date < m.valid_to)) as in_vn30_pit
             from marts.fct_daily_prices p"""
    if where:
        sql += " where " + " and ".join(where)
    df = con.execute(sql + " order by p.symbol, p.trade_date", args).df()
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df["in_universe"] = df["in_vn30_pit"] if universe == "VN30_PIT" else True
    return df


def load_calendar(con) -> pd.DatetimeIndex:
    d = con.execute("select trade_date from marts.dim_trading_calendar order by 1").df()["trade_date"]
    return pd.DatetimeIndex(pd.to_datetime(d))
