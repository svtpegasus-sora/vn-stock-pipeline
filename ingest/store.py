"""Storage per contracts/raw_schema.md: one Parquet file per symbol, atomic replace; raw responses kept for replay."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ingest.http import DATA_ROOT

SCHEMA = pa.schema([
    ("symbol", pa.string()), ("trade_date", pa.date32()),
    ("open", pa.float64()), ("high", pa.float64()), ("low", pa.float64()), ("close", pa.float64()),
    ("volume", pa.int64()), ("is_adjusted", pa.bool_()), ("source", pa.string()),
    ("ingested_at", pa.timestamp("us", tz="UTC")),
])
NOT_NULL = {"symbol", "trade_date", "close", "is_adjusted", "source", "ingested_at"}


def prices_dir(root: Path = DATA_ROOT) -> Path:
    return root / "raw" / "daily_prices"


def save_raw(source: str, symbol: str, content: bytes, now: datetime, root: Path = DATA_ROOT) -> Path:
    p = root / "raw" / "_responses" / source / symbol / f"{now.astimezone(timezone.utc):%Y%m%d_%H%M%S}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return p


def to_table(rows: list[tuple], ingested_at: datetime | list[datetime]) -> pa.Table:
    """rows: (symbol, trade_date, open, high, low, close, volume, is_adjusted, source) sorted or not."""
    rows = sorted(rows, key=lambda r: r[1])
    keys = [(r[0], r[1]) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate (symbol, trade_date)")
    cols = list(zip(*rows)) if rows else [[] for _ in range(9)]
    ing = ingested_at if isinstance(ingested_at, list) else [ingested_at] * len(rows)
    data = {f.name: list(c) for f, c in zip(SCHEMA, cols)}
    data["ingested_at"] = [x.astimezone(timezone.utc) for x in ing]
    t = pa.table(data, schema=SCHEMA)
    for name in NOT_NULL:
        if t.column(name).null_count:
            raise ValueError(f"null in {name}")
    return t


def write_symbol(symbol: str, table: pa.Table, root: Path = DATA_ROOT) -> Path:
    if table.num_rows and set(table.column("symbol").to_pylist()) != {symbol}:
        raise ValueError(f"table holds other symbols than {symbol}")
    d = prices_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    final, tmp = d / f"{symbol}.parquet", d / f"{symbol}.parquet.tmp"
    pq.write_table(table.cast(SCHEMA), tmp, compression="zstd")
    os.replace(tmp, final)
    return final


def read_symbol(symbol: str, root: Path = DATA_ROOT) -> pa.Table | None:
    p = prices_dir(root) / f"{symbol}.parquet"
    return pq.read_table(p, schema=SCHEMA) if p.exists() else None
