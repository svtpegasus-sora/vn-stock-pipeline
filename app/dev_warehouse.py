"""Build a throwaway warehouse/dev.duckdb for the app when dbt (Phiên 2) has not run yet.

    python -m app.dev_warehouse

Creates only view dev_raw.daily_prices over the raw Parquet files. dbt owns every other schema; running
`dbt build` later in the same file is fine (this view stays and is ranked after dbt's tables by the app)."""
from __future__ import annotations

import duckdb

from app.queries import WAREHOUSE
from ingest.store import prices_dir


def main():
    WAREHOUSE.parent.mkdir(parents=True, exist_ok=True)
    glob = (prices_dir() / "*.parquet").as_posix()
    with duckdb.connect(str(WAREHOUSE)) as con:
        con.execute("create schema if not exists dev_raw")
        con.execute(f"create or replace view dev_raw.daily_prices as select * from read_parquet('{glob}')")
        n = con.execute("select count(*) from dev_raw.daily_prices").fetchall()[0][0]
    print(f"{WAREHOUSE}: dev_raw.daily_prices, {n} rows")


if __name__ == "__main__":
    main()
