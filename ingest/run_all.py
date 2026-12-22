"""Scheduled daily job: incremental prices for every stored symbol, then the foreign-flow snapshot.

    python -m ingest.run_all

Exit code 1 if either step had a failure (the log in <data>/logs/ingest.log says which)."""
from __future__ import annotations

import logging
import sys

from ingest import daily, foreign

log = logging.getLogger("ingest")


def main(argv) -> int:
    rc_prices = daily.main([])          # sets up logging
    try:
        rc_foreign = foreign.main([])
    except Exception as e:  # never let the snapshot hide the price result
        log.exception("foreign snapshot crashed: %s", e)
        rc_foreign = 1
    log.info("run_all done: prices rc=%d, foreign rc=%d", rc_prices, rc_foreign)
    return 1 if (rc_prices or rc_foreign) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
