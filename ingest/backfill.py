"""Full history load (M1): for each symbol fetch everything since START from the primary source, falling back
in order, save the raw response, and replace the symbol's Parquet file.

    python -m ingest.backfill [SYMBOL | @GROUP ...] [--missing]     default: VN30

@GROUP expands to a universe saved by `python -m ingest.universe GROUP` (e.g. @HOSE).
--missing skips symbols that already have a Parquet file (to resume an interrupted run).

Exit code 1 if any symbol failed.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import date, datetime

from ingest.http import DATA_ROOT, PoliteSession
from ingest.sources import FALLBACKS, PRIMARY, SOURCES, VN_TZ, closed_only
from ingest.store import prices_dir, save_raw, to_table, write_symbol
from ingest.symbols import VN30

START = date(2015, 1, 1)
log = logging.getLogger("ingest")


def fetch_rows(session, symbol: str, start: date, now: datetime, order=(PRIMARY, *FALLBACKS), save=save_raw):
    """Try sources in order; return (source_name, rows). Raises the last error if every source fails."""
    err = None
    begin = datetime(start.year, start.month, start.day, tzinfo=VN_TZ)
    for name in order:
        src = SOURCES[name]
        try:
            r = session.request(src.method, src.url, **src.build(symbol, begin, now))
            save(name, symbol, r.content, now)
            rows = closed_only(src.parse(json.loads(r.content), symbol), now, start)
            if not rows:
                raise ValueError("no rows")
            return name, rows
        except Exception as e:  # any source problem -> next source
            log.warning("%s %s: %s: %s", symbol, name, type(e).__name__, str(e)[:200])
            err = e
    raise RuntimeError(f"{symbol}: all sources failed") from err


def run(symbols, session, now: datetime, write=write_symbol, start: date = START):
    failed, counts = [], {}
    for sym in symbols:
        try:
            name, rows = fetch_rows(session, sym, start, now)
            write(sym, to_table(rows, now))
            counts[sym] = (len(rows), rows[0][1], rows[-1][1], name)
            log.info("%s: %d rows %s -> %s from %s", sym, len(rows), rows[0][1], rows[-1][1], name)
        except Exception as e:  # one symbol must not stop the run
            log.error("%s: failed: %s", sym, e)
            failed.append(sym)
    return failed, counts


def setup_logging():
    (DATA_ROOT / "logs").mkdir(parents=True, exist_ok=True)
    handlers = [logging.FileHandler(DATA_ROOT / "logs" / "ingest.log", encoding="utf-8")]
    if sys.stderr is not None:          # pythonw (Task Scheduler) has no console
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)


def resolve(argv, root=DATA_ROOT) -> list[str]:
    """Symbols from argv: plain codes and @GROUP universes, de-duplicated, order kept. Empty -> VN30."""
    from ingest.universe import read

    out = []
    for a in argv:
        if a.startswith("@"):
            syms = read(a[1:], root=root)
            if syms is None:
                raise SystemExit(f"no universe file for {a[1:]}: run python -m ingest.universe {a[1:]}")
            out += syms
        elif not a.startswith("--"):
            out.append(a.upper())
    return list(dict.fromkeys(out)) or list(VN30)


def main(argv):
    setup_logging()
    symbols = resolve(argv)
    if "--missing" in argv:
        symbols = [s for s in symbols if not (prices_dir() / f"{s}.parquet").exists()]
    failed, counts = run(symbols, PoliteSession(min_interval=3.0), datetime.now(VN_TZ))
    log.info("done: %d/%d ok%s", len(counts), len(symbols), f", failed: {' '.join(failed)}" if failed else "")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
