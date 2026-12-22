"""Tổng quan thị trường."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from app import logic as L
from app import ui


def render() -> None:
    ui.setup("Thị trường hôm nay")
    m = ui.load("market")
    prices = ui.load("prices")
    sym = ui.load("symbols")
    m["trade_date"] = pd.to_datetime(m["trade_date"])
    ui.takeaway(L.market_takeaway(m))

    last = m.iloc[-1]
    c = st.columns(4)
    for col, (label, start) in zip(c, [("Hôm nay", None), ("1 tháng", 31), ("Từ đầu năm", "ytd"), ("1 năm", 365)]):
        if start is None:
            v = last.vn30_change
        elif start == "ytd":
            v = L.change_since(m["vn30_index"], m["trade_date"], pd.Timestamp(last.trade_date.year, 1, 1))
        else:
            v = L.change_since(m["vn30_index"], m["trade_date"], last.trade_date - pd.Timedelta(days=start))
        col.metric(f"VN30 · {label}", L.pct(v), help="Thay đổi của chỉ số VN30 tự tính (xem 'Nghĩa là gì?' bên dưới).")

    st.subheader("VN30 qua thời gian")
    days = ui.period_picker("overview_period", "5 năm")
    v = m if days is None else m[m["trade_date"] >= last.trade_date - pd.Timedelta(days=days)]
    v = v.assign(level=v["vn30_index"] / v["vn30_index"].iloc[0] * 100,
                 label=[f"{L.day(d)}: {L.num(x, 1)}" for d, x in zip(v["trade_date"], v["vn30_index"] / v["vn30_index"].iloc[0] * 100)])
    base = alt.Chart(v).encode(x=alt.X("trade_date:T", title=None, axis=alt.Axis(format="%m/%Y", labelAngle=0)))
    area = base.mark_area(color=ui.MAIN, opacity=0.08).encode(
        y=alt.Y("level:Q", title=None, scale=alt.Scale(zero=False), axis=alt.Axis(labelFlush=True)))
    line = base.mark_line(color=ui.MAIN).encode(y="level:Q")
    rule = alt.Chart(pd.DataFrame({"y": [100]})).mark_rule(color=ui.MUTED, strokeDash=[4, 4]).encode(y="y:Q")
    hover = alt.selection_point(fields=["trade_date"], nearest=True, on="pointerover", empty=False)
    pts = base.mark_point(size=60, filled=True, color=ui.MAIN).encode(
        y="level:Q", opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("label:N", title="Ngày: mức")]).add_params(hover)
    ui.chart((area + line + rule + pts).properties(height=320))
    ui.note(f"Mức 100 = đầu khoảng thời gian đang xem. Trên 100 là cao hơn lúc đó. Số liệu đến {L.day(last.trade_date)}.")

    st.subheader("Mã nào tăng, mã nào giảm nhiều nhất trong VN30?")
    span = st.segmented_control("Khoảng", ["Phiên gần nhất", "1 tháng (21 phiên)"], default="Phiên gần nhất",
                                key="movers_span", label_visibility="collapsed")
    members = sym.loc[sym["in_vn30"], "symbol"].tolist()
    mv = L.movers(prices, members, 1 if span != "1 tháng (21 phiên)" else 21)
    mv["dir"] = mv["change"].map(lambda x: "Tăng" if x > 0 else ("Giảm" if x < 0 else "Đứng giá"))
    mv["text"] = mv["change"].map(L.pct)
    lo, hi = min(mv["change"].min(), 0), max(mv["change"].max(), 0)
    pad = 0.22 * (hi - lo or 0.01)  # room for the value labels at the bar ends
    xs = alt.Scale(domain=[lo - (pad if lo < 0 else 0), hi + (pad if hi > 0 else 0)], nice=False)
    bars = alt.Chart(mv).mark_bar(cornerRadiusEnd=4, height=13).encode(
        y=alt.Y("symbol:N", sort=alt.EncodingSortField("change", order="descending"), title=None),
        x=alt.X("change:Q", title=None, axis=alt.Axis(format="+.0%"), scale=xs),
        color=alt.Color("dir:N", scale=alt.Scale(domain=["Tăng", "Giảm", "Đứng giá"], range=[ui.UP, ui.DOWN, ui.MUTED]),
                        legend=alt.Legend(title=None)),
        tooltip=[alt.Tooltip("symbol:N", title="Mã"), alt.Tooltip("text:N", title="Thay đổi"),
                 alt.Tooltip("close:Q", title="Giá đóng cửa (đồng)", format=",.0f")])
    ysort = alt.EncodingSortField("change", order="descending")
    labels = alt.Chart(mv).mark_text(fontSize=11, color=ui.TEXT2, dx=4, align="left").encode(
        y=alt.Y("symbol:N", sort=ysort, axis=None), x=alt.X("change:Q", axis=None, scale=xs),
        text="text:N").transform_filter("datum.change >= 0")
    labels_neg = alt.Chart(mv).mark_text(fontSize=11, color=ui.TEXT2, dx=-4, align="right").encode(
        y=alt.Y("symbol:N", sort=ysort, axis=None), x=alt.X("change:Q", axis=None, scale=xs),
        text="text:N").transform_filter("datum.change < 0")
    ui.chart((bars + labels + labels_neg).properties(height=max(300, 17 * len(mv))))
    top, bottom = mv.iloc[-1], mv.iloc[0]
    ui.note(f"Tăng nhiều nhất: {top.symbol} ({L.pct(top.change)}). Giảm nhiều nhất: {bottom.symbol} ({L.pct(bottom.change)}). "
            "Đã tính cả cổ tức và chia tách (giá điều chỉnh).")

    st.subheader("Toàn sàn HOSE: bao nhiêu mã tăng mỗi ngày?")
    b = m[m["hose_complete"]].tail(60).copy()
    b["n"] = b["n_up"] + b["n_down"] + b["n_flat"]
    long = pd.concat([b.assign(kind="Tăng", count=b["n_up"]), b.assign(kind="Đứng giá", count=b["n_flat"]),
                      b.assign(kind="Giảm", count=b["n_down"])])
    long["share"] = long["count"] / long["n"]
    long["day"] = long["trade_date"].map(L.day)
    ui.chart(alt.Chart(long).mark_bar(stroke="white", strokeWidth=1).encode(
        x=alt.X("trade_date:T", title=None, axis=alt.Axis(format="%d/%m", labelAngle=0)),
        y=alt.Y("share:Q", title=None, stack="normalize", axis=alt.Axis(format=".0%")),
        color=alt.Color("kind:N", scale=alt.Scale(domain=["Tăng", "Đứng giá", "Giảm"], range=[ui.UP, "#d9d9d9", ui.DOWN]),
                        legend=alt.Legend(title=None), sort=["Tăng", "Đứng giá", "Giảm"]),
        order=alt.Order("kind_order:Q"),
        tooltip=[alt.Tooltip("day:N", title="Ngày"), alt.Tooltip("kind:N", title=""), alt.Tooltip("count:Q", title="Số mã")],
    ).transform_calculate(kind_order="datum.kind == 'Tăng' ? 0 : datum.kind == 'Đứng giá' ? 1 : 2").properties(height=220))
    ui.note("60 phiên gần nhất có đủ dữ liệu. Phần xanh càng cao, càng nhiều mã tăng giá trong ngày.")

    ui.glossary({
        "HOSE": "Sở Giao dịch Chứng khoán TP.HCM, sàn lớn nhất Việt Nam, khoảng 400 cổ phiếu.",
        "VN30": "30 cổ phiếu lớn và giao dịch nhiều nhất trên HOSE. Danh sách được xét lại mỗi 6 tháng.",
        "Chỉ số VN30 tự tính": "Trung bình thay đổi giá mỗi ngày của 30 mã đang thuộc VN30 vào ngày đó, mỗi mã nặng như nhau "
                              "và tính cả cổ tức. Vì vậy con số khác chỉ số VN30 chính thức (tính theo vốn hoá) một chút.",
        "Giá điều chỉnh": "Giá quá khứ được điều chỉnh theo cổ tức và chia tách cổ phiếu, để so sánh các thời điểm cho công bằng.",
        "Phiên": "Một ngày giao dịch (thứ Hai đến thứ Sáu, trừ ngày lễ).",
    })
