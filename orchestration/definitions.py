"""Dagster definitions for vn-stock-pipeline.

    dagster dev -m orchestration.definitions          # web UI on http://127.0.0.1:3000 (only while it runs)

Assets: hose_universe -> raw_daily_prices -> foreign_flows, and the dbt models (when dbt/ exists and has been
parsed: `dbt parse` writes dbt/target/manifest.json). The Windows task VnStock_DailyIngest stays the production
scheduler; the schedule below is defined but off by default, so the two never run the same job twice.
"""

import os
from datetime import datetime
from pathlib import Path

import dagster as dg

from ingest import daily, foreign, universe
from ingest.http import PoliteSession
from ingest.sources import VN_TZ
from ingest.store import prices_dir
from ingest.symbols import VN30

REPO = Path(__file__).resolve().parents[1]
DBT_DIR = Path(os.environ.get("VN_STOCK_DBT_DIR", REPO / "dbt"))


def _symbols() -> list[str]:
    return list(dict.fromkeys(list(VN30) + sorted(p.stem for p in prices_dir().glob("*.parquet"))))


@dg.asset(group_name="ingest", description="HOSE and VN30 stock lists (data/raw/universe/*.parquet).")
def hose_universe(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    counts = universe.refresh(["VN30", "HOSE"], PoliteSession(min_interval=3.0), datetime.now(VN_TZ))
    return dg.MaterializeResult(metadata={k: v for k, v in counts.items()})


@dg.asset(group_name="ingest", deps=[hose_universe],
          description="Adjusted daily prices, one Parquet file per symbol (contract: contracts/raw_schema.md).")
def raw_daily_prices(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    failed, result = daily.run(_symbols(), datetime.now(VN_TZ), session=PoliteSession(min_interval=3.0))
    acts = {a: sum(1 for x in result.values() if x[0] == a) for a in ("append", "full", "none")}
    if failed:
        context.log.warning(f"failed symbols: {failed}")
    return dg.MaterializeResult(metadata={**acts, "failed": len(failed), "failed_symbols": ", ".join(failed)})


@dg.asset(group_name="ingest", deps=[raw_daily_prices],
          description="Foreign-investor flows, one Parquet file per closed session (contract v3).")
def foreign_flows(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    failed, paths = foreign.run(_symbols(), PoliteSession(min_interval=3.0), datetime.now(VN_TZ))
    return dg.MaterializeResult(metadata={"files": ", ".join(p.name for p in paths) or "none (session open)",
                                          "failed": len(failed)})


ingest_job = dg.define_asset_job("daily_ingest", selection=[raw_daily_prices, foreign_flows])
daily_schedule = dg.ScheduleDefinition(job=ingest_job, cron_schedule="0 16 * * 1-5", execution_timezone="Asia/Ho_Chi_Minh",
                                       default_status=dg.DefaultScheduleStatus.STOPPED)

assets: list = [hose_universe, raw_daily_prices, foreign_flows]
resources: dict = {}

manifest = DBT_DIR / "target" / "manifest.json"
if manifest.exists():
    from dagster_dbt import DbtCliResource, dbt_assets

    @dbt_assets(manifest=manifest)
    def dbt_models(context: dg.AssetExecutionContext, dbt: DbtCliResource):
        yield from dbt.cli(["build"], context=context).stream()

    assets.append(dbt_models)
    resources["dbt"] = DbtCliResource(project_dir=str(DBT_DIR), profiles_dir=str(DBT_DIR))

defs = dg.Definitions(assets=assets, jobs=[ingest_job], schedules=[daily_schedule], resources=resources)
