"""Axis helpers: tick spacing must match the label format, so labels never repeat."""
import pandas as pd

from app import ui


def _axis(start, end):
    return ui.time_axis(pd.date_range(start, end)).to_dict()


def test_time_axis_one_label_per_year_month_or_day():
    years = _axis("2019-01-02", "2026-12-22")
    assert years["format"] == "%Y" and years["tickCount"] == {"interval": "year", "step": 1}
    assert _axis("2014-07-28", "2026-12-22")["tickCount"] == {"interval": "year", "step": 2}
    months = _axis("2025-12-22", "2026-12-22")
    assert months["format"] == "%m/%Y" and months["tickCount"]["interval"] == "month"
    days = _axis("2026-11-21", "2026-12-22")
    assert days["format"] == "%d/%m" and days["tickCount"]["interval"] == "day"


def test_pct_axis_ticks_no_finer_than_labels():
    wide = ui.pct_axis(-0.06, 0.05).to_dict()
    assert wide["format"] == "+.0%" and wide["tickMinStep"] == 0.01
    narrow = ui.pct_axis(-0.01, 0.015, sign=False).to_dict()
    assert narrow["format"] == ".1%" and abs(narrow["tickMinStep"] - 0.001) < 1e-12
