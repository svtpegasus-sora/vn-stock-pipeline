"""Dagster definitions for vn-stock-pipeline.

    dagster dev -m orchestration.definitions          # web UI on http://127.0.0.1:3000 (only while it runs)

Assets: hose_universe -> raw_daily_prices -> foreign_flows; raw_daily_prices -> dbt models -> signals_tonight -> dashboard_extract.
The dbt models and signals use the main checkout (ingest.transform.REPO, the same code and warehouse as the daily
task); the dbt models appear once that project has been parsed (`dbt parse` or `dbt build` writes
dbt/target/manifest.json). The Windows task VnStock_DailyIngest stays the production scheduler; the schedule below is
defined but off by default, so the two never run the same job twice.
"""

import os
from datetime import datetime
from pathlib import Path

import dagster as dg

from ingest import daily, foreign, quality, transform, universe
from ingest.http import PoliteSession
from ingest.sources import VN_TZ
from ingest.store import prices_dir
from ingest.symbols import VN30

DBT_DIR = Path(os.environ.get("VN_STOCK_DBT_DIR", transform.REPO / "dbt"))
os.environ.setdefault("VN_STOCK_WAREHOUSE", str(transform.warehouse()))  # dbt (profiles.yml) and signals share it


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


assets: list = [hose_universe, raw_daily_prices, foreign_flows]
resources: dict = {}
signal_deps: list = [raw_daily_prices]

manifest = DBT_DIR / "target" / "manifest.json"
if manifest.exists():
    from dagster_dbt import DbtCliResource, dbt_assets

    @dbt_assets(manifest=manifest)
    def dbt_models(context: dg.AssetExecutionContext, dbt: DbtCliResource):
        yield from dbt.cli(["build"], context=context).stream()

    assets.append(dbt_models)
    signal_deps = [dbt_models]
    resources["dbt"] = DbtCliResource(project_dir=str(DBT_DIR), profiles_dir=str(DBT_DIR), dbt_executable=transform.dbt_exe())


@dg.asset(group_name="signals", deps=signal_deps,
          description="Tonight's T+2 signals (signals.signals_daily) from the main checkout. Past data, not advice.")
def signals_tonight(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    repo = transform.REPO
    rc = transform.run_step("signals_tonight", [transform.python_exe(), "-m", "signals.tonight"], repo,
                            transform._env(repo))
    if rc:
        raise dg.Failure(f"signals.tonight failed (rc {rc}), see data/logs/signals_tonight.log")
    return dg.MaterializeResult(metadata={"warehouse": str(transform.warehouse(repo))})


@dg.asset(group_name="ingest", deps=[raw_daily_prices, foreign_flows],
          description="Raw-layer data-quality checks (data/quality/raw_checks.parquet, contract v5).")
def raw_quality_checks(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    now = datetime.now(VN_TZ)
    checks = quality.run_checks(now=now)
    quality.write(checks, now)
    return dg.MaterializeResult(metadata={c.check_id: f"{c.status}: {c.detail}" for c in checks})


@dg.asset(group_name="signals", deps=[signals_tonight],
          description="Dashboard extract (warehouse/dashboard/*.parquet) written by app.export in the main checkout.")
def dashboard_extract(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    repo = transform.REPO
    rc = transform.run_step("app_export", [transform.python_exe(), "-m", "app.export"], repo, transform._env(repo))
    if rc:
        raise dg.Failure(f"app.export failed (rc {rc}), see data/logs/app_export.log")
    return dg.MaterializeResult(metadata={"out": str(repo / "warehouse" / "dashboard")})


assets += [signals_tonight, dashboard_extract, raw_quality_checks]
ingest_job = dg.define_asset_job("daily_ingest", selection=[raw_daily_prices, foreign_flows])
# everything the daily task does; a failed asset stops the ones downstream of it
pipeline_job = dg.define_asset_job("daily_pipeline", selection=dg.AssetSelection.all() - dg.AssetSelection.assets(hose_universe))
daily_schedule = dg.ScheduleDefinition(job=pipeline_job, cron_schedule="0 16 * * 1-5", execution_timezone="Asia/Ho_Chi_Minh",
                                       default_status=dg.DefaultScheduleStatus.STOPPED)

defs = dg.Definitions(assets=assets, jobs=[ingest_job, pipeline_job], schedules=[daily_schedule], resources=resources)
