"""Symbol universes (contract v2): data/raw/universe/<group>.parquet with columns symbol, grp, as_of.

    python -m ingest.universe VN30 HOSE

Lists come from Vietcap's public getByGroup endpoint (raw response kept). Only 3-letter stock codes are kept:
ETFs and fund certificates (8-letter codes such as E1VFVN30, FUEVFVND) are dropped.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ingest.http import DATA_ROOT, PoliteSession
from ingest.sources import VN_TZ
from ingest.store import save_raw

URL = "https://trading.vietcap.com.vn/api/price/symbols/getByGroup"
SCHEMA = pa.schema([("symbol", pa.string()), ("grp", pa.string()), ("as_of", pa.date32())])


def universe_dir(root: Path = DATA_ROOT) -> Path:
    return root / "raw" / "universe"


def parse(payload, group: str) -> list[str]:
    if not isinstance(payload, list):
        raise ValueError(f"{group}: expected a list")
    syms = sorted({x["symbol"].upper() for x in payload if isinstance(x, dict) and x.get("symbol")})
    stocks = [s for s in syms if len(s) == 3 and s.isalnum()]   # stock codes may hold digits (C32, L10)
    if not stocks:
        raise ValueError(f"{group}: no stock symbols")
    return stocks


def write(group: str, symbols: list[str], as_of: date, root: Path = DATA_ROOT) -> Path:
    d = universe_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    t = pa.table({"symbol": symbols, "grp": [group] * len(symbols), "as_of": [as_of] * len(symbols)}, schema=SCHEMA)
    final, tmp = d / f"{group}.parquet", d / f"{group}.parquet.tmp"
    pq.write_table(t, tmp)
    tmp.replace(final)
    return final


def read(group: str, root: Path = DATA_ROOT) -> list[str] | None:
    p = universe_dir(root) / f"{group.upper()}.parquet"
    return pq.read_table(p).column("symbol").to_pylist() if p.exists() else None


def refresh(groups, session, now: datetime, root: Path = DATA_ROOT) -> dict[str, int]:
    out = {}
    for g in groups:
        g = g.upper()
        r = session.get(URL, params={"group": g})
        save_raw(f"vietcap_universe_{g.lower()}", g, r.content, now, root=root)
        syms = parse(json.loads(r.content), g)
        write(g, syms, now.date(), root=root)
        out[g] = len(syms)
    return out


def main(argv):
    groups = argv or ["VN30"]
    print(refresh(groups, PoliteSession(min_interval=3.0), datetime.now(VN_TZ)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
