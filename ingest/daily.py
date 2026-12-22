"""Incremental daily load (M2).

    python -m ingest.daily [SYMBOL | @GROUP ...]     default: every symbol that has a Parquet file, plus VN30

For each symbol: re-fetch the last OVERLAP_DAYS calendar days before the last stored date, from the same source.
- stored prices of the overlapping days still match (within TOLERANCE) -> append only the new sessions;
- they do not match -> the source re-adjusted history (dividend, split...) -> reload the whole symbol from START;
- no file yet, or the stored source is down and another source answered -> reload the whole symbol.
Never writes duplicates; rewrites nothing when there is nothing new. Exit code 1 if any symbol failed.
"""
from __future__ import annotations

import logging
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from ingest.backfill import START, fetch_rows, resolve, setup_logging
from ingest.http import DATA_ROOT, PoliteSession
from ingest.sources import FALLBACKS, PRIMARY, VN_TZ
from ingest.store import prices_dir, read_symbol, to_table, write_symbol
from ingest.symbols import VN30

OVERLAP_DAYS = 10
TOLERANCE = 0.001   # 0.1 % on close
log = logging.getLogger("ingest")


def _order(first: str) -> tuple[str, ...]:
    return (first, *[s for s in (PRIMARY, *FALLBACKS) if s != first])


def changed(old: dict[date, float], new_rows: list[tuple]) -> list[date]:
    """Dates present in both whose close differs by more than TOLERANCE."""
    out = []
    for r in new_rows:
        c0 = old.get(r[1])
        if c0 is not None and abs(r[5] - c0) > TOLERANCE * max(abs(c0), 1e-9):
            out.append(r[1])
    return out


def update_symbol(sym: str, now: datetime, fetch=fetch_rows, session=None, root: Path = DATA_ROOT) -> tuple[str, int]:
    """Returns (action, rows_added_or_written). action: 'full', 'append', 'none'."""
    t = read_symbol(sym, root=root)
    if t is None or t.num_rows == 0:
        name, rows = fetch(session, sym, START, now)
        write_symbol(sym, to_table(rows, now), root=root)
        log.info("%s: no file, full load %d rows from %s", sym, len(rows), name)
        return "full", len(rows)

    old = t.to_pylist()
    src = old[-1]["source"]
    last = max(r["trade_date"] for r in old)
    name, rows = fetch(session, sym, last - timedelta(days=OVERLAP_DAYS), now, order=_order(src))
    diff = changed({r["trade_date"]: r["close"] for r in old}, rows)
    if name != src or diff:
        why = f"source {src} -> {name}" if name != src else f"{len(diff)} adjusted day(s), first {diff[0]}"
        name, rows = fetch(session, sym, START, now, order=_order(name))
        write_symbol(sym, to_table(rows, now), root=root)
        log.info("%s: %s, full reload %d rows from %s", sym, why, len(rows), name)
        return "full", len(rows)

    new = [r for r in rows if r[1] > last]
    if not new:
        log.info("%s: up to date (%s)", sym, last)
        return "none", 0
    cols = ["symbol", "trade_date", "open", "high", "low", "close", "volume", "is_adjusted", "source"]
    keep = [tuple(r[c] for c in cols) for r in old]
    write_symbol(sym, to_table(keep + new, [r["ingested_at"] for r in old] + [now] * len(new)), root=root)
    log.info("%s: +%d rows %s -> %s", sym, len(new), new[0][1], new[-1][1])
    return "append", len(new)


def run(symbols, now: datetime, fetch=fetch_rows, session=None, root: Path = DATA_ROOT):
    failed, result = [], {}
    for sym in symbols:
        try:
            result[sym] = update_symbol(sym, now, fetch=fetch, session=session, root=root)
        except Exception as e:  # one symbol must not stop the run
            log.error("%s: failed: %s", sym, e)
            failed.append(sym)
    return failed, result


def main(argv):
    setup_logging()
    if argv:
        symbols = resolve(argv)
    else:
        symbols = list(dict.fromkeys(list(VN30) + sorted(p.stem for p in prices_dir().glob("*.parquet"))))
    failed, result = run(symbols, datetime.now(VN_TZ), session=PoliteSession(min_interval=3.0))
    acts = {a: sum(1 for x in result.values() if x[0] == a) for a in ("append", "full", "none")}
    log.info("daily done: %s, %d failed%s", acts, len(failed), f" ({' '.join(failed)})" if failed else "")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
