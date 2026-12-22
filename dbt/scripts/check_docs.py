"""Fail when a model, seed or source column in the warehouse has no description in the dbt YAML.

    cd dbt && dbt docs generate && python scripts/check_docs.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "target"


def main() -> int:
    manifest = json.loads((TARGET / "manifest.json").read_text(encoding="utf-8"))
    catalog = json.loads((TARGET / "catalog.json").read_text(encoding="utf-8"))
    nodes = {**manifest["nodes"], **manifest["sources"]}
    missing = []
    for uid, entry in {**catalog["nodes"], **catalog["sources"]}.items():
        node = nodes.get(uid)
        if node is None or node["resource_type"] not in ("model", "seed", "source", "snapshot"):
            continue
        if not node.get("description"):
            missing.append(f"{uid}: (no table description)")
        documented = {k.lower(): v.get("description") for k, v in node.get("columns", {}).items()}
        for col in entry["columns"]:
            if not documented.get(col.lower()):
                missing.append(f"{uid}.{col}")
    for m in missing:
        print("undocumented:", m)
    print(f"{len(missing)} undocumented columns/tables")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
