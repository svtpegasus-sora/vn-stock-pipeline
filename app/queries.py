"""Read-only queries used by the Streamlit app. No Streamlit import here, so it is testable.

Price table: the first table/view in the warehouse that has columns symbol, trade_date, close, picked by
PRICE_TABLE_PREFERENCE, then by name. Signals table: SIGNALS_TABLE (agreed in signals/README.md, Phiên 2).
"""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = Path(os.environ.get("VN_STOCK_WAREHOUSE", ROOT / "warehouse" / "dev.duckdb"))
PRICE_TABLE_PREFERENCE = ["fct_daily_price", "fct_daily_prices", "stg_daily_prices", "daily_prices"]
SIGNALS_TABLE = os.environ.get("VN_STOCK_SIGNALS_TABLE", "signals_tonight")


def connect(path: Path = WAREHOUSE) -> duckdb.DuckDBPyConnection | None:
    if not Path(path).exists():
        return None
    return duckdb.connect(str(path), read_only=True)


def _tables(con) -> list[tuple[str, str, set[str]]]:
    rows = con.execute("""select table_schema, table_name, list(lower(column_name))
                          from information_schema.columns group by 1, 2""").fetchall()
    return [(s, t, set(c)) for s, t, c in rows]


def find_price_table(con) -> str | None:
    cands = [(s, t) for s, t, c in _tables(con) if {"symbol", "trade_date", "close"} <= c]
    if not cands:
        return None
    rank = {n: i for i, n in enumerate(PRICE_TABLE_PREFERENCE)}
    s, t = min(cands, key=lambda x: (rank.get(x[1], len(rank)), x[0], x[1]))
    return f'"{s}"."{t}"'


def find_table(con, name: str) -> str | None:
    hits = sorted((s, t) for s, t, _ in _tables(con) if t == name)
    return f'"{hits[0][0]}"."{hits[0][1]}"' if hits else None


def symbols(con, table: str) -> list[str]:
    return [r[0] for r in con.execute(f"select distinct symbol from {table} order by 1").fetchall()]


def prices_with_indicators(con, table: str, symbol: str, start=None):
    """Daily prices + SMA20, SMA50 and RSI14 (Wilder-style approximated with simple averages)."""
    sql = f"""
    with p as (
      select trade_date, open, high, low, close, volume from {table} where symbol = ? order by trade_date
    ), d as (
      select *, close - lag(close) over w as chg from p window w as (order by trade_date)
    )
    select trade_date, open, high, low, close, volume,
      avg(close) over (order by trade_date rows 19 preceding) as sma20,
      avg(close) over (order by trade_date rows 49 preceding) as sma50,
      case when count(chg) over w14 < 14 then null
           else 100 - 100 / (1 + avg(greatest(chg, 0)) over w14 / nullif(avg(greatest(-chg, 0)) over w14, 0)) end as rsi14
    from d
    window w14 as (order by trade_date rows 13 preceding)
    order by trade_date
    """
    df = con.execute(sql, [symbol]).df()
    if start is not None:
        df = df[df["trade_date"] >= pd.Timestamp(start)]
    return df


def signals(con):
    t = find_table(con, SIGNALS_TABLE)
    return None if t is None else con.execute(f"select * from {t}").df()
