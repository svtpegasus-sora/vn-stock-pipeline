"""Demo mode: without a real extract every page renders the committed sample, clearly labelled; with one, nothing changes."""
import subprocess
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app import ui
from app.logic import DEMO_NOTICE

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["overview", "stock", "model", "signals", "data"]


def _page(name: str) -> AppTest:
    return AppTest.from_string(f"from app.views import {name}\n{name}.render()", default_timeout=60).run()


def _charts(at: AppTest) -> int:
    return len(at.get("arrow_vega_lite_chart")) + len(at.get("vega_lite_chart"))


@pytest.mark.parametrize("page, charts", list(zip(PAGES, [3, 2, 3, 1, 2])))
def test_every_page_renders_the_sample_with_the_notice(page, charts, monkeypatch, tmp_path):
    monkeypatch.setattr(ui, "DASHBOARD", tmp_path)
    at = _page(page)
    assert not at.exception
    assert [w.value for w in at.warning if DEMO_NOTICE in w.value] and len(at.warning) == 1
    assert _charts(at) == charts
    assert any("takeaway" in m.value for m in at.markdown)


@pytest.mark.parametrize("page", PAGES)
def test_real_extract_shows_no_demo_notice(page, monkeypatch, tmp_path):
    for f in ui.SAMPLE.glob("*.parquet"):
        (tmp_path / f.name).write_bytes(f.read_bytes())
    monkeypatch.setattr(ui, "DASHBOARD", tmp_path)
    at = _page(page)
    assert not at.exception and not at.warning and not at.info


def test_real_extract_wins_over_the_sample(monkeypatch, tmp_path):
    pd.DataFrame({"x": [1]}).to_parquet(tmp_path / "meta.parquet")
    monkeypatch.setattr(ui, "DASHBOARD", tmp_path)
    assert ui.load("meta")["x"].tolist() == [1]
    assert ui.report("tonight_config.csv").equals(pd.read_csv(ui.REPORTS / "tonight_config.csv"))


def test_sample_holds_only_imaginary_stocks_and_small_files():
    fake = {f"M{i:02d}" for i in range(1, 41)}
    for name in ("prices", "symbols", "signals", "foreign_flows", "vn30_membership"):
        assert set(pd.read_parquet(ui.SAMPLE / f"{name}.parquet")["symbol"]) <= fake
    s = pd.read_parquet(ui.SAMPLE / "signals.parquet")
    assert s.loc[s["signal_date"] == s["signal_date"].max(), "is_signal"].any()   # the demo shows a pick
    assert max(f.stat().st_size for f in ui.SAMPLE.iterdir()) < 500_000
    # git ignores nothing here: a clean clone must get every file
    assert subprocess.run(["git", "check-ignore", *map(str, ui.SAMPLE.iterdir())], cwd=ROOT, capture_output=True).returncode == 1


def test_dashboard_requirements_match_the_main_ones():
    main = (ROOT / "requirements.txt").read_text().split()
    pins = [x for x in (ROOT / "app" / "requirements.txt").read_text().splitlines() if x and not x.startswith("#")]
    assert pins and set(pins) <= set(main)
