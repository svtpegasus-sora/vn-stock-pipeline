"""Rebuild every backtest report in order (point-in-time VN30 by default).

    python -m backtest.refresh

Order: rules, model, nested thresholds, fee sensitivity, hold rule, ATR exits, HOSE model, survivorship,
tonight config, HTML.
Results come from past data and are not investment advice.
"""
from __future__ import annotations

import time


def main():
    from backtest import exits, hold_rule, hose_model, model, nested, report_html, run_rules, sensitivity, survivorship, tonight_config
    steps = [("run_rules", lambda: run_rules.main([])), ("model", lambda: model.main([])),
             ("nested", lambda: nested.main([])), ("sensitivity", lambda: sensitivity.main([])),
             ("hold_rule", hold_rule.main), ("exits", exits.main), ("hose_model", lambda: hose_model.main([])),
             ("survivorship", survivorship.main), ("tonight_config", tonight_config.main),
             ("report_html", report_html.main)]
    for name, fn in steps:
        t = time.time()
        print(f"== {name}", flush=True)
        fn()
        print(f"== {name} done in {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
