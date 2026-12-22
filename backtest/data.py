"""Read prices and the market calendar from the dbt warehouse (DuckDB, read_only)."""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = Path(os.environ.get("VN_STOCK_WAREHOUSE", ROOT / "warehouse" / "dev.duckdb"))


def connect(path: Path | str = WAREHOUSE, read_only: bool = True) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(path), read_only=read_only)
    con.execute("set threads = 4")
    return con


def load_prices(con, universe: str | None = "VN30", start: str | None = None) -> pd.DataFrame:
    """fct_daily_prices for the symbols in `universe` (today's list: survivorship bias), or all if None."""
    where, args = [], []
    if universe == "VN30":
        where.append("symbol in (select symbol from marts.dim_symbol where in_vn30)")
    elif universe == "HOSE":
        where.append("symbol in (select symbol from marts.dim_symbol where in_hose)")
    elif universe is not None:
        raise ValueError(f"unknown universe {universe}")
    if start:
        where.append("trade_date >= ?")
        args.append(start)
    sql = """select symbol, trade_date, open, high, low, close, volume, prev_close,
                    is_zero_volume, is_extreme_move, missing_sessions_before
             from marts.fct_daily_prices"""
    if where:
        sql += " where " + " and ".join(where)
    df = con.execute(sql + " order by symbol, trade_date", args).df()
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    return df


def load_calendar(con) -> pd.DatetimeIndex:
    d = con.execute("select trade_date from marts.dim_trading_calendar order by 1").df()["trade_date"]
    return pd.DatetimeIndex(pd.to_datetime(d))
