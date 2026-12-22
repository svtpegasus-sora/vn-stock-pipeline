import pandas as pd

from backtest import engine as E
from backtest.compare import run_all
from backtest.report_html import build
from backtest.tests.synthetic import make_prices


def test_report_builds_self_contained_html():
    p = make_prices(n=780, symbols=tuple(f"S{i}" for i in range(6)))
    cal = pd.DatetimeIndex(sorted(p["trade_date"].unique()))
    summary, trades, eq = run_all(p, cal, E.Params(), first_test_year=2023, thresholds=(0.0, 0.55, 0.6))
    assert {"hgb nested threshold top3", "hgb p>=0.55 top3", "benchmark_every_session"} <= set(summary["strategy"])
    page = build(summary, trades, eq, 6, "test")
    assert page.startswith("<!DOCTYPE html>") and "không phải lời khuyên đầu tư" in page
    assert "<script src" not in page and "<link" not in page and "url(http" not in page and "https://" not in page
