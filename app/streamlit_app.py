"""Vietnam stock pipeline dashboard.  Run from the repository root:

    python -m app.export                  # refresh the extract (after dbt build and signals.tonight)
    streamlit run app/streamlit_app.py

Reads only warehouse/dashboard/*.parquet and backtest/reports/*.csv, never warehouse/dev.duckdb, so it can stay open
while the daily run writes the warehouse."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.views import data, model, overview, signals, stock  # noqa: E402

st.set_page_config(page_title="Chứng khoán Việt Nam: dữ liệu và mô hình", page_icon="📈", layout="wide")
nav = st.navigation([
    st.Page(overview.render, title="Thị trường hôm nay", icon="🏠", default=True),
    st.Page(stock.render, title="Một mã cổ phiếu", icon="🔎", url_path="ma-co-phieu"),
    st.Page(model.render, title="Mô hình có kiếm được tiền không?", icon="🧪", url_path="mo-hinh"),
    st.Page(signals.render, title="Tín hiệu hôm nay", icon="🎯", url_path="tin-hieu"),
    st.Page(data.render, title="Dữ liệu đến từ đâu?", icon="🗂️", url_path="du-lieu"),
])
nav.run()
