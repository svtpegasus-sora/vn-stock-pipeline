import subprocess

from ingest import run_all, transform


def make_repo(tmp_path):
    (tmp_path / "dbt").mkdir()
    (tmp_path / "dbt" / "dbt_project.yml").write_text("name: x\n")
    return tmp_path


def test_signals_not_run_when_dbt_fails(tmp_path):
    calls = []

    def fake(name, cmd, cwd, env):
        calls.append(name)
        return 1 if name == "dbt_build" else 0

    assert transform.run(make_repo(tmp_path), run_cmd=fake) == 1
    assert calls == ["dbt_build"]


def test_both_steps_share_the_warehouse(tmp_path, monkeypatch):
    monkeypatch.delenv("VN_STOCK_WAREHOUSE", raising=False)
    seen = []

    def fake(name, cmd, cwd, env):
        seen.append((name, cwd, env["VN_STOCK_WAREHOUSE"], env["DBT_PROFILES_DIR"]))
        return 0

    repo = make_repo(tmp_path)
    assert transform.run(repo, run_cmd=fake) == 0
    wh = str(repo / "warehouse" / "dev.duckdb")
    assert seen == [("dbt_build", repo / "dbt", wh, str(repo / "dbt")), ("signals_tonight", repo, wh, str(repo / "dbt")),
                    ("app_export", repo, wh, str(repo / "dbt"))]
    assert (repo / "warehouse").is_dir()


def test_export_not_run_when_signals_fail(tmp_path):
    calls = []

    def fake(name, cmd, cwd, env):
        calls.append(name)
        return 2 if name == "signals_tonight" else 0

    assert transform.run(make_repo(tmp_path), run_cmd=fake) == 2
    assert calls == ["dbt_build", "signals_tonight"]


def test_missing_dbt_project_is_an_error(tmp_path):
    assert transform.run(tmp_path, run_cmd=lambda *a: 0) == 1


def test_run_step_logs_and_reports_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(transform, "DATA_ROOT", tmp_path)

    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    assert transform.run_step("dbt_build", ["dbt", "build"], tmp_path, {}, timeout=1, run=boom) == 124
    assert "timeout after 1s" in (tmp_path / "logs" / "dbt_build.log").read_text(encoding="utf-8")


def test_run_all_stops_before_transform_when_prices_fail(monkeypatch):
    called = []
    monkeypatch.setattr(run_all.quality, "main", lambda argv: 0)
    monkeypatch.setattr(run_all.daily, "main", lambda argv: 1)
    monkeypatch.setattr(run_all.foreign, "main", lambda argv: 0)
    monkeypatch.setattr(run_all.transform, "run", lambda: called.append(1) or 0)
    assert run_all.main([]) == 1 and called == []


def test_run_all_foreign_failure_does_not_block_signals(monkeypatch):
    called = []
    monkeypatch.setattr(run_all.quality, "main", lambda argv: 1 / 0)   # a crash in the checks changes nothing
    monkeypatch.setattr(run_all.daily, "main", lambda argv: 0)
    monkeypatch.setattr(run_all.foreign, "main", lambda argv: 1)
    monkeypatch.setattr(run_all.transform, "run", lambda: called.append(1) or 0)
    assert run_all.main([]) == 1 and called == [1]
