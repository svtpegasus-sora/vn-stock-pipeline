"""Một mã cổ phiếu."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from app import logic as L
from app import ui


def render() -> None:
    ui.setup("Một mã cổ phiếu")
    ui.note("Mỗi công ty trên sàn chứng khoán có một mã ngắn. Chọn một mã để xem giá của nó tăng hay giảm.")
    prices = ui.load("prices")
    sym = ui.load("symbols")
    ff = ui.load("foreign_flows")
    last_session = pd.Timestamp(prices["trade_date"].max())

    vn30 = sorted(sym.loc[sym["in_vn30"], "symbol"])
    others = sorted(set(sym["symbol"]) - set(vn30))
    options = vn30 + others
    want = st.query_params.get("ma", "FPT")
    c1, c2 = st.columns([1, 2])
    choice = c1.selectbox("Chọn mã", options, index=options.index(want) if want in options else 0,
                          format_func=lambda s: f"{s} · VN30" if s in vn30 else s,
                          help="30 mã đầu danh sách thuộc VN30 hôm nay; sau đó là các mã khác trên HOSE.")
    st.query_params["ma"] = choice
    with c2:
        days = ui.period_picker("stock_period", "1 năm", skip="5 năm" if ui.is_demo() else None)  # sample: 2 years
    label = next(k for k, v in ui.PERIODS.items() if v == days)
    p = prices[prices["symbol"] == choice].sort_values("trade_date")
    p["trade_date"] = pd.to_datetime(p["trade_date"])
    if days is not None:
        p = p[p["trade_date"] >= p["trade_date"].max() - pd.Timedelta(days=days)]
    if len(p) < 2:
        st.info("Không đủ dữ liệu cho mã này.")
        return
    ui.takeaway(L.stock_takeaway(choice, p, label.lower() if label != "Tất cả" else "toàn bộ lịch sử", last_session))

    last = p.iloc[-1]
    value = (p["close"] * p["volume"]).tail(20).mean()
    m = st.columns(4)
    m[0].metric("Giá đóng cửa", f"{L.num(last.close)} đ", L.pct(last.close / p.iloc[-2].close - 1),
                help="Giá cuối phiên gần nhất, đơn vị đồng cho một cổ phiếu.")
    m[1].metric(f"Thay đổi · {label}", L.pct(last.close / p.iloc[0].close - 1))
    m[2].metric(f"Thấp nhất / cao nhất · {label}", f"{L.num(p['close'].min())} / {L.num(p['close'].max())}")
    m[3].metric("Giao dịch mỗi ngày", L.money(value), help="Trung bình giá trị cổ phiếu được mua bán mỗi ngày, 20 phiên gần nhất.")

    st.subheader("Giá qua thời gian")
    long = pd.concat([p.assign(series="Giá đóng cửa", value=p["close"]),
                      p.assign(series="Trung bình 50 phiên", value=p["ma50"])]).dropna(subset=["value"])
    long["text"] = [f"{L.day(d)}: {L.num(v)} đ" for d, v in zip(long["trade_date"], long["value"])]
    hover = alt.selection_point(fields=["trade_date"], nearest=True, on="pointerover", empty=False)
    base = alt.Chart(long).encode(x=alt.X("trade_date:T", title=None, axis=ui.time_axis(p["trade_date"])))
    color = alt.Color("series:N", title=None, scale=alt.Scale(domain=["Giá đóng cửa", "Trung bình 50 phiên"],
                                                              range=[ui.MAIN, ui.COMPARE]))
    lines = base.mark_line().encode(y=alt.Y("value:Q", title="đồng", scale=alt.Scale(zero=False),
                                            axis=alt.Axis(format=",.0f", labelFlush=True)), color=color,
                                    strokeWidth=alt.condition("datum.series == 'Giá đóng cửa'", alt.value(2), alt.value(1.5)))
    pts = base.mark_point(size=60, filled=True).encode(
        y="value:Q", color=color, opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("series:N", title=""), alt.Tooltip("text:N", title="Ngày: giá")]).add_params(hover)
    ui.chart((lines + pts).properties(height=320))

    vol = p.assign(value_traded=p["close"] * p["volume"])
    vol["text"] = [f"{L.day(d)}: {L.money(v)}" for d, v in zip(vol["trade_date"], vol["value_traded"])]
    ui.chart(alt.Chart(vol).mark_bar(color=ui.MUTED).encode(
        x=alt.X("trade_date:T", title=None, axis=ui.time_axis(p["trade_date"])),
        y=alt.Y("value_traded:Q", title="tỉ đồng/ngày", axis=alt.Axis(labelExpr="replace(format(datum.value / 1e9, ',.0f'), /,/g, '.')")),
        tooltip=[alt.Tooltip("text:N", title="Giá trị giao dịch")]).properties(height=120))
    ui.note("Cột xám: giá trị cổ phiếu được mua bán mỗi ngày. Cột cao là ngày nhiều người quan tâm.")

    ui.note("Đường xanh: giá mỗi ngày. Đường cam: giá trung bình của 50 ngày giao dịch gần nhất, cho thấy xu hướng chung.")

    st.subheader("Mức độ tăng nóng (RSI)")
    st.markdown(f"RSI 14 phiên hiện là **{L.num(last.rsi14) if pd.notna(last.rsi14) else '-'}**: {L.rsi_words(last.rsi14)}.")
    ui.note("RSI là thang điểm từ 0 đến 100: trên 70 là giá vừa lên rất nhanh, dưới 30 là vừa xuống rất nhanh.")

    st.subheader("Nhà đầu tư nước ngoài")
    row = ff[ff["symbol"] == choice].sort_values("trade_date").tail(1)
    if row.empty:
        st.markdown("Chưa có số liệu khối ngoại cho mã này.")
    else:
        st.markdown(L.foreign_words(row.iloc[0]))
        ui.note("Mua ròng: họ mua nhiều hơn bán. Bán ròng: họ bán nhiều hơn mua.")
    ui.note("Số liệu khối ngoại mới được thu thập từ 22/12/2026 nên chưa có lịch sử để vẽ biểu đồ.")

    ui.glossary({
        "Giá đóng cửa": "Giá khớp lệnh cuối cùng của phiên. Giá quá khứ đã điều chỉnh theo cổ tức và chia tách.",
        "Trung bình 50 phiên": "Giá trung bình của 50 phiên gần nhất (khoảng 2,5 tháng). Giá nằm trên đường này thường "
                               "nghĩa là xu hướng gần đây đi lên, nằm dưới là đi xuống.",
        "Giá trị giao dịch": "Tổng số tiền cổ phiếu được mua bán trong ngày (giá × số cổ phiếu khớp).",
        "RSI": "Chỉ báo từ 0 đến 100 đo giá tăng hay giảm nhanh thế nào trong 14 phiên. Trên 70: tăng nóng; dưới 30: giảm mạnh.",
        "Mua ròng / bán ròng": "Tiền mua trừ tiền bán của một nhóm nhà đầu tư. Dương là mua ròng, âm là bán ròng.",
        "Giới hạn sở hữu nước ngoài (room)": "Tỉ lệ cổ phiếu tối đa người nước ngoài được nắm giữ ở một công ty.",
    })
