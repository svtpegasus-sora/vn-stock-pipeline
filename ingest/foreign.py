"""Daily snapshot of foreign-investor flows from Vietcap's public price board (contract v3).

    python -m ingest.foreign [SYMBOL | @GROUP ...]      default: every symbol that has a price file, plus VN30

The board only shows the current (or last) session, so history starts on the first run. A snapshot is kept only
when the session it shows is closed: its trading date is before today, or it is today and it is 15:00 VN or later.
Output: data/raw/foreign_flows/<YYYY-MM-DD>.parquet (one file per session, replaced atomically).
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ingest.backfill import resolve, setup_logging
from ingest.http import DATA_ROOT, PoliteSession
from ingest.sources import CLOSE_HOUR, VN_TZ
from ingest.store import prices_dir, save_raw
from ingest.symbols import VN30

URL = "https://trading.vietcap.com.vn/api/price/symbols/getList"
BATCH = 50
log = logging.getLogger("ingest")

SCHEMA = pa.schema([
    ("symbol", pa.string()), ("trade_date", pa.date32()),
    ("foreign_buy_volume", pa.int64()), ("foreign_sell_volume", pa.int64()),
    ("foreign_buy_value", pa.float64()), ("foreign_sell_value", pa.float64()),
    ("current_room", pa.int64()), ("total_room", pa.int64()), ("listed_share", pa.int64()),
    ("source", pa.string()), ("ingested_at", pa.timestamp("us", tz="UTC")),
])


def flows_dir(root: Path = DATA_ROOT) -> Path:
    return root / "raw" / "foreign_flows"


def _float(x):
    return None if x is None else float(x)


def _int(x):
    return None if x is None else int(x)


def parse(payload) -> list[dict]:
    """Board JSON (list of {listingInfo, matchPrice, ...}) -> rows without ingested_at. Skips non-stock items."""
    if not isinstance(payload, list):
        raise ValueError("expected a list")
    out = []
    for x in payload:
        li, mp = x.get("listingInfo") or {}, x.get("matchPrice") or {}
        if not li.get("symbol") or not li.get("tradingDate") or (li.get("stockType") or "STOCK") != "STOCK":
            continue
        out.append({
            "symbol": li["symbol"].upper(), "trade_date": date.fromisoformat(li["tradingDate"][:10]),
            "foreign_buy_volume": _int(mp.get("foreignBuyVolume")), "foreign_sell_volume": _int(mp.get("foreignSellVolume")),
            "foreign_buy_value": _float(mp.get("foreignBuyValue")), "foreign_sell_value": _float(mp.get("foreignSellValue")),
            "current_room": _int(mp.get("currentRoom")), "total_room": _int(mp.get("totalRoom")),
            "listed_share": _int(li.get("listedShare")), "source": "vietcap_board",
        })
    return out


def is_closed(trade_date: date, now: datetime) -> bool:
    now = now.astimezone(VN_TZ)
    return trade_date < now.date() or (trade_date == now.date() and now.hour >= CLOSE_HOUR)


def write(rows: list[dict], now: datetime, root: Path = DATA_ROOT) -> list[Path]:
    """Write the latest closed session only (one file per day). Rows of an open session are dropped, and so are
    rows dated earlier than the latest session: a suspended or delisted stock still shows its last trading day, and
    writing that day would replace a complete older file with one row. Returns written paths."""
    closed = [r for r in rows if is_closed(r["trade_date"], now)]
    latest = max((r["trade_date"] for r in closed), default=None)
    stale = sorted({(r["symbol"], str(r["trade_date"])) for r in closed if r["trade_date"] != latest})
    if stale:
        log.info("foreign: ignored %d stale row(s) (suspended or delisted): %s", len(stale), stale[:20])
    by_day: dict[date, dict[str, dict]] = {}
    for r in closed:
        if r["trade_date"] == latest:
            by_day.setdefault(r["trade_date"], {})[r["symbol"]] = r    # last one wins: no duplicate symbol
    d = flows_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    paths = []
    for day, recs in sorted(by_day.items()):
        recs = [dict(v, ingested_at=now.astimezone(timezone.utc)) for _, v in sorted(recs.items())]
        t = pa.Table.from_pylist(recs, schema=SCHEMA)
        final, tmp = d / f"{day}.parquet", d / f"{day}.parquet.tmp"
        pq.write_table(t, tmp, compression="zstd")
        tmp.replace(final)
        paths.append(final)
    return paths


def run(symbols, session, now: datetime, root: Path = DATA_ROOT):
    rows, failed = [], []
    for i in range(0, len(symbols), BATCH):
        part = symbols[i:i + BATCH]
        try:
            r = session.post(URL, json={"symbols": part})
            save_raw("vietcap_board", f"batch{i // BATCH:02d}", r.content, now, root=root)
            rows += parse(json.loads(r.content))
        except Exception as e:  # one batch must not stop the others
            log.error("foreign batch %d (%s..%s): %s", i // BATCH, part[0], part[-1], e)
            failed += part
    paths = write(rows, now, root=root)
    days = sorted({r["trade_date"] for r in rows})
    skipped = [d for d in days if not is_closed(d, now)]
    log.info("foreign: %d rows for %s; written %s%s", len(rows), [str(d) for d in days], [p.name for p in paths],
             f"; skipped open session {skipped}" if skipped else "")
    return failed, paths


def main(argv):
    setup_logging()
    symbols = resolve(argv) if argv else list(dict.fromkeys(list(VN30) + sorted(p.stem for p in prices_dir().glob("*.parquet"))))
    failed, _ = run(symbols, PoliteSession(min_interval=3.0), datetime.now(VN_TZ))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
