"""Scheduled daily job: incremental prices for every stored symbol, the foreign-flow snapshot, then `dbt build`,
tonight's signals and the dashboard extract (ingest.transform, code of the main checkout).

    python -m ingest.run_all                 # everything
    python -m ingest.run_all --ingest-only   # prices and foreign flows only

The chain stops at the first failed step that later steps depend on: no dbt build if the price update had a
failure, no signals if dbt build failed, no
dashboard extract (app.export) if the signals failed. The foreign-flow snapshot is not used by dbt or the signals, so its
failure is reported but does not stop them. Exit code 1 if any step failed (<data>/logs/ingest.log says which).
Finally the raw-layer quality checks (ingest.quality) write <data>/quality/; they report and never stop anything.
"""
from __future__ import annotations

import logging
import sys

from ingest import daily, foreign, quality, transform

log = logging.getLogger("ingest")


def main(argv) -> int:
    rc_prices = daily.main([])          # sets up logging
    try:
        rc_foreign = foreign.main([])
    except Exception as e:  # never let the snapshot hide the price result
        log.exception("foreign snapshot crashed: %s", e)
        rc_foreign = 1
    if "--ingest-only" in argv:
        rc_transform = 0
    elif rc_prices:
        log.error("prices had failures: dbt build and signals not run")
        rc_transform = 1
    else:
        try:
            rc_transform = transform.run()
        except Exception as e:
            log.exception("transform crashed: %s", e)
            rc_transform = 1
    log.info("run_all done: prices rc=%d, foreign rc=%d, dbt+signals+export rc=%d", rc_prices, rc_foreign, rc_transform)
    try:  # report only: the checks read what the steps above wrote and never change the exit code
        quality.main([])
    except Exception as e:
        log.exception("quality checks crashed: %s", e)
    return 1 if (rc_prices or rc_foreign or rc_transform) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
