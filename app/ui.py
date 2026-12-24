"""Shared look and data loading for the dashboard pages."""
from __future__ import annotations

import math
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from app.logic import DEMO_NOTICE, DISCLAIMER

ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = Path(os.environ.get("VN_STOCK_DASHBOARD", ROOT / "warehouse" / "dashboard"))
REPORTS = ROOT / "backtest" / "reports"
SAMPLE = ROOT / "app" / "sample"   # made-up data for demo mode, written by python -m app.make_sample

# One colour system (validated default categorical slots; diverging blue/red for up/down; gray for context).
MAIN, COMPARE, UP, DOWN, MUTED, GRID = "#257de0", "#f47230", "#257de0", "#ec4647", "#a3a3a3", "#ececec"
TEXT, TEXT2 = "#191919", "#666666"

CSS = f"""
<style>
.block-container {{max-width: 1180px; padding-top: 2.2rem;}}
.takeaway {{font-size: 1.3rem; line-height: 1.5; font-weight: 500; color: {TEXT}; background: #f3f7fd;
            border-left: 4px solid {MAIN}; border-radius: 6px; padding: .9rem 1.1rem; margin: .2rem 0 1.1rem;}}
.note {{color: {TEXT2}; font-size: .9rem;}}
.pill {{display: inline-block; padding: .1rem .55rem; border-radius: 999px; font-size: .8rem; background: #eef1f5;
        color: {TEXT2}; margin-right: .3rem;}}
.flow {{display: flex; flex-wrap: wrap; align-items: stretch; gap: .5rem; margin: .4rem 0 1rem;}}
.flow .step {{flex: 1 1 150px; border: 1px solid #e3e6ea; border-radius: 8px; padding: .6rem .7rem; background: #fff;}}
.flow .step b {{display: block; color: {TEXT}; margin-bottom: .2rem;}}
.flow .step span {{color: {TEXT2}; font-size: .85rem;}}
.flow .arrow {{align-self: center; color: {MUTED}; font-size: 1.2rem;}}
/* metric boxes: size follows the window (4 boxes share a row down to ~640 px), and labels and values wrap at
   spaces instead of being cut with an ellipsis */
[data-testid="stMetricValue"] {{font-size: clamp(1.1rem, 2vw, 1.85rem) !important;}}
[data-testid="stMetricValue"] div, [data-testid="stMetricValue"] p,
[data-testid="stMetricLabel"] div, [data-testid="stMetricLabel"] p {{white-space: normal !important;
  overflow: visible !important; text-overflow: clip !important; line-height: 1.25;}}
</style>
"""


@alt.theme.register("dashboard", enable=True)
def _theme() -> alt.theme.ThemeConfig:
    return {
        "config": {
            "font": "Source Sans Pro, sans-serif",
            "view": {"stroke": None},
            "background": "#ffffff",
            # Vietnamese separators on number axes: 1.234,5 (axes with their own labelExpr keep theirs)
            "axisQuantitative": {"labelExpr": "replace(replace(replace(datum.label, /,/g, '~'), /[.]/g, ','), /~/g, '.')"},
            "axis": {"labelColor": TEXT2, "titleColor": TEXT2, "gridColor": GRID, "domainColor": "#d6d6d6",
                     "tickColor": "#d6d6d6", "labelFontSize": 12, "titleFontSize": 12, "titleFontWeight": "normal"},
            "legend": {"labelColor": TEXT, "titleColor": TEXT2, "labelFontSize": 12, "orient": "top"},
            "line": {"strokeWidth": 2},
            "range": {"category": [MAIN, COMPARE, "#00b894", "#f2a600"]},
        }
    }


def is_demo() -> bool:
    """No real extract here (a fresh clone, the public link): every page shows the sample instead."""
    return not (DASHBOARD / "meta.parquet").exists()


def setup(title: str) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    if is_demo():
        st.warning(f"**Bản demo.** {DEMO_NOTICE} Các mã M01 đến M40 là cổ phiếu tưởng tượng.", icon="🧪")
    st.title(title)


def takeaway(text: str) -> None:
    st.markdown(f"<div class='takeaway'>{text}</div>", unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f"<p class='note'>{text}</p>", unsafe_allow_html=True)


def glossary(terms: dict[str, str]) -> None:
    with st.expander("Nghĩa là gì? Giải thích các từ trên trang này"):
        for k, v in terms.items():
            st.markdown(f"**{k}**: {v}")


def chart(c: alt.Chart) -> None:
    st.altair_chart(c, width="stretch", theme=None)


def time_axis(dates, max_ticks: int = 8) -> alt.Axis:
    """Date axis whose tick interval matches its label format (year, month or day), so no label repeats."""
    d = pd.to_datetime(pd.Series(dates))
    days = (d.max() - d.min()).days if len(d) else 0
    if days > 3 * 365:
        fmt, unit, n = "%Y", "year", days / 365.25
    elif days > 92:
        fmt, unit, n = "%m/%Y", "month", days / 30.44
    else:
        fmt, unit, n = "%d/%m", "day", days
    return alt.Axis(format=fmt, labelAngle=0, tickCount={"interval": unit, "step": max(1, math.ceil(n / max_ticks))})


def pct_axis(lo: float, hi: float, sign: bool = True, **kw) -> alt.Axis:
    """Percent axis: no tick finer than the labels show (0,5% steps would print as -5%, -5%, -4%...)."""
    digits = 0 if hi - lo >= 0.04 else 1
    return alt.Axis(format=f"{'+' if sign else ''}.{digits}%", tickMinStep=10 ** -(2 + digits), **kw)


def disclaimer() -> None:
    note(f"⚠️ {DISCLAIMER}")


@st.cache_data(show_spinner=False)
def _read(path: str, mtime: float) -> pd.DataFrame:
    return pd.read_parquet(path)


def load(name: str) -> pd.DataFrame:
    p = (SAMPLE if is_demo() else DASHBOARD) / f"{name}.parquet"
    if not p.exists():
        st.warning(f"Chưa có dữ liệu cho dashboard ({p}). Chạy `python -m app.export` sau `dbt build`.")
        st.stop()
    return _read(str(p), p.stat().st_mtime)


@st.cache_data(show_spinner=False)
def _read_csv(path: str, mtime: float) -> pd.DataFrame:
    return pd.read_csv(path)


def report(name: str) -> pd.DataFrame | None:
    p = SAMPLE / name
    if not (is_demo() and p.exists()):   # reports without a sample version are real, computed results
        p = REPORTS / name
    return _read_csv(str(p), p.stat().st_mtime) if p.exists() else None


PERIODS = {"1 tháng": 31, "6 tháng": 183, "1 năm": 365, "5 năm": 5 * 365, "Tất cả": None}


def period_picker(key: str, default: str = "1 năm", skip: str | None = None) -> int | None:
    choice = st.segmented_control("Khoảng thời gian", [p for p in PERIODS if p != skip], default=default, key=key,
                                  label_visibility="collapsed")
    return PERIODS[choice or default]
