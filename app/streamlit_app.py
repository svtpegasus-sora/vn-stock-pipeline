"""VN30 prices and tonight's signals.  Run:  streamlit run app/streamlit_app.py

Reads warehouse/dev.duckdb in read_only mode (built by dbt in Phiên 2, or by `python -m app.dev_warehouse`)."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import altair as alt
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import queries as q  # noqa: E402

DISCLAIMER = "Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư."

st.set_page_config(page_title="VN30 pipeline", layout="wide")
con = q.connect()
if con is None:
    st.warning(f"Chưa có warehouse ở `{q.WAREHOUSE}`. Chạy `dbt build` (Phiên 2) hoặc `python -m app.dev_warehouse`.")
    st.stop()

page = st.sidebar.radio("Trang", ["Giá và chỉ báo", "Tín hiệu tối nay"])

if page == "Giá và chỉ báo":
    table = q.find_price_table(con)
    if table is None:
        st.warning("Warehouse chưa có bảng giá (cột symbol, trade_date, close).")
        st.stop()
    syms = q.symbols(con, table)
    sym = st.sidebar.selectbox("Mã", syms, index=syms.index("FPT") if "FPT" in syms else 0)
    years = st.sidebar.slider("Số năm", 1, 12, 2)
    df = q.prices_with_indicators(con, table, sym, start=date.today() - timedelta(days=365 * years))
    st.title(f"{sym}")
    st.caption(f"Nguồn bảng: {table}. Giá đã điều chỉnh, đơn vị đồng. {len(df)} phiên.")
    if df.empty:
        st.info("Không có dữ liệu trong khoảng này.")
        st.stop()
    last = df.iloc[-1]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Đóng cửa", f"{last.close:,.0f}", f"{(last.close / df.iloc[-2].close - 1) * 100:+.2f}%" if len(df) > 1 else None)
    c2.metric("SMA20", f"{last.sma20:,.0f}")
    c3.metric("SMA50", f"{last.sma50:,.0f}")
    c4.metric("RSI14", "-" if last.rsi14 != last.rsi14 else f"{last.rsi14:.0f}")

    long = df.melt("trade_date", ["close", "sma20", "sma50"], "series", "value")
    price = alt.Chart(long).mark_line().encode(
        x=alt.X("trade_date:T", title=None), y=alt.Y("value:Q", title="Giá (đồng)", scale=alt.Scale(zero=False)),
        color=alt.Color("series:N", title=None), tooltip=["trade_date:T", "series:N", alt.Tooltip("value:Q", format=",.0f")])
    vol = alt.Chart(df).mark_bar().encode(x=alt.X("trade_date:T", title=None), y=alt.Y("volume:Q", title="Khối lượng"))
    rsi = alt.Chart(df).mark_line().encode(x=alt.X("trade_date:T", title=None), y=alt.Y("rsi14:Q", title="RSI14",
                                                                                         scale=alt.Scale(domain=[0, 100])))
    st.altair_chart(price.properties(height=320), width="stretch")
    st.altair_chart(vol.properties(height=110), width="stretch")
    st.altair_chart(rsi.properties(height=130), width="stretch")
else:
    st.title("Tín hiệu tối nay (T+2)")
    st.caption(DISCLAIMER)
    df = q.signals(con)
    if df is None:
        st.info(f"Chưa có bảng `{q.SIGNALS_TABLE}`. Bảng này do Phiên 2 tạo theo signals/README.md.")
    elif df.empty:
        st.info("Không có tín hiệu nào cho phiên gần nhất.")
    else:
        st.dataframe(df, width="stretch", hide_index=True)
