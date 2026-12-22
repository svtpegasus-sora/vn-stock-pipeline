"""Check that incremental runs of fct_daily_prices give the same table as a full refresh (seed data).

    cd dbt && python scripts/check_incremental.py

Builds a temporary DuckDB file: 1) full build with rows up to a cut-off date, 2) incremental build with all
rows, 3) compares fct_daily_prices with a full-refresh build of the same data. Exit code 1 on mismatch.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

DBT_DIR = Path(__file__).resolve().parents[1]
CUT = "2026-03-31"


def build(db: Path, *args: str) -> None:
    os.environ["VN_STOCK_WAREHOUSE"] = str(db)
    common = ["--target", "dev", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR), "--quiet"]
    for cmd in (["seed"], ["run", "--select", "+fct_daily_prices"]):
        res = dbtRunner().invoke(cmd + common + list(args))
        if not res.success:
            raise SystemExit(f"dbt {cmd[0]} failed: {args}")


def table(db: Path):
    with duckdb.connect(str(db)) as con:  # dbt may still hold the file in this process
        return con.execute("select * exclude (ingested_at) from marts.fct_daily_prices order by symbol, trade_date").fetchall()


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        inc, full = Path(tmp) / "inc.duckdb", Path(tmp) / "full.duckdb"
        build(inc, "--vars", f"{{raw_mode: seed, raw_max_date: '{CUT}'}}")
        n_before = len(table(inc))
        build(inc, "--vars", "{raw_mode: seed}")
        build(full, "--vars", "{raw_mode: seed}", "--full-refresh")
        a, b = table(inc), table(full)
    print(f"rows: {n_before} before cut-off, {len(a)} after incremental, {len(b)} full refresh")
    if a != b:
        print("MISMATCH between incremental and full refresh")
        return 1
    print("incremental == full refresh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
