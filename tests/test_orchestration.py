import pytest

dg = pytest.importorskip("dagster")


def test_definitions_load_and_graph():
    from orchestration.definitions import defs

    repo = defs.get_repository_def()
    keys = {k.to_user_string() for k in repo.asset_graph.get_all_asset_keys()}
    assert {"hose_universe", "raw_daily_prices", "foreign_flows", "signals_tonight", "dashboard_extract", "raw_quality_checks"} <= keys
    assert defs.resolve_job_def("daily_ingest") is not None and defs.resolve_job_def("daily_pipeline") is not None
    sched = defs.get_schedule_def("daily_pipeline_schedule")
    assert sched.cron_schedule == "0 16 * * 1-5" and sched.default_status == dg.DefaultScheduleStatus.STOPPED


def test_raw_daily_prices_asset_runs_without_network(monkeypatch):
    from orchestration import definitions as d

    monkeypatch.setattr(d, "_symbols", lambda: ["FPT", "BAD"])
    monkeypatch.setattr(d.daily, "run", lambda syms, now, session: (["BAD"], {"FPT": ("append", 1)}))
    res = dg.materialize([d.raw_daily_prices], selection=[d.raw_daily_prices])
    assert res.success
    md = res.asset_materializations_for_node("raw_daily_prices")[0].metadata
    assert md["append"].value == 1 and md["failed"].value == 1


def test_signals_asset_fails_when_the_step_fails(monkeypatch):
    from orchestration import definitions as d

    monkeypatch.setattr(d.transform, "run_step", lambda name, cmd, cwd, env: 1)
    res = dg.materialize([d.signals_tonight], selection=[d.signals_tonight], raise_on_error=False)
    assert not res.success
