"""After the daily ingest: `dbt build`, then tonight's signals, with the code of the main checkout.

    python -m ingest.transform            # both steps
    python -m ingest.transform --dbt-only

The steps run in REPO (env VN_STOCK_MAIN_REPO, default D:/Projects/Stock/vn-stock-pipeline, the `main` worktree) so
the latest merged dbt models and signal code are used, and write WAREHOUSE (env VN_STOCK_WAREHOUSE, default
<REPO>/warehouse/dev.duckdb). Raw Parquet files are only read. A failed step stops the chain: signals never run on a
warehouse whose build failed. Each step's full output goes to <data>/logs/<step>.log.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from ingest.http import DATA_ROOT

log = logging.getLogger("ingest")

REPO = Path(os.environ.get("VN_STOCK_MAIN_REPO", r"D:\Projects\Stock\vn-stock-pipeline"))
TIMEOUT = 45 * 60
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # scheduled under pythonw: no console flashing


def warehouse(repo: Path = REPO) -> Path:
    return Path(os.environ.get("VN_STOCK_WAREHOUSE", repo / "warehouse" / "dev.duckdb"))


def _env(repo: Path) -> dict[str, str]:
    env = dict(os.environ)
    env.update({"VN_STOCK_WAREHOUSE": str(warehouse(repo)), "DBT_PROFILES_DIR": str(repo / "dbt"),
                "VN_STOCK_DATA": str(DATA_ROOT), "PYTHONIOENCODING": "utf-8"})
    return env


def run_step(name: str, cmd: list[str], cwd: Path, env: dict[str, str], timeout: int = TIMEOUT, run=subprocess.run) -> int:
    """Run one command, append its output to logs/<name>.log, return its exit code (non-zero on timeout/crash)."""
    logfile = DATA_ROOT / "logs" / f"{name}.log"
    logfile.parent.mkdir(parents=True, exist_ok=True)
    start = datetime.now()
    try:
        p = run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, creationflags=NO_WINDOW)
        rc, out = p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as e:
        rc, out = 124, f"timeout after {timeout}s\n{e.stdout or ''}{e.stderr or ''}"
    except OSError as e:
        rc, out = 127, f"cannot start {cmd[0]}: {e}"
    with logfile.open("a", encoding="utf-8") as f:
        f.write(f"===== {start:%Y-%m-%d %H:%M:%S} {' '.join(cmd)} (cwd {cwd}) -> rc {rc}\n{out}\n")
    secs = (datetime.now() - start).total_seconds()
    if rc:
        tail = " | ".join(line.strip() for line in out.strip().splitlines()[-5:])
        log.error("%s failed (rc %d, %.0fs), see %s: %s", name, rc, secs, logfile, tail[:600])
    else:
        log.info("%s ok (%.0fs)", name, secs)
    return rc


def dbt_exe() -> str:
    exe = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    return str(exe) if exe.exists() else "dbt"


def python_exe() -> str:
    exe = Path(sys.executable)   # pythonw.exe under the scheduled task: use the console-less sibling python.exe
    alt = exe.with_name("python.exe")
    return str(alt) if exe.name.lower() == "pythonw.exe" and alt.exists() else str(exe)


def run(repo: Path = REPO, signals: bool = True, run_cmd=run_step) -> int:
    if not (repo / "dbt" / "dbt_project.yml").exists():
        log.error("transform: no dbt project in %s", repo)
        return 1
    warehouse(repo).parent.mkdir(parents=True, exist_ok=True)
    env = _env(repo)
    rc = run_cmd("dbt_build", [dbt_exe(), "build"], repo / "dbt", env)
    if rc:
        log.error("transform: dbt build failed, signals not run")
        return rc
    if signals:
        rc = run_cmd("signals_tonight", [python_exe(), "-m", "signals.tonight"], repo, env)
        if rc:
            log.error("transform: signals.tonight failed, dashboard extract not refreshed")
            return rc
    return run_cmd("app_export", [python_exe(), "-m", "app.export"], repo, env)


def main(argv) -> int:
    from ingest.backfill import setup_logging

    setup_logging()
    return run(signals="--dbt-only" not in argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
