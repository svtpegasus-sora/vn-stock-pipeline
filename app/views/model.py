"""Mô hình có kiếm được tiền không?"""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from app import logic as L
from app import ui

CONFIG = "B: HOSE"  # the configuration signals.tonight uses (backtest/reports/tonight_config.md)


def render() -> None:
    ui.setup("Mô hình có kiếm được tiền không?")
    ui.note("Mô hình là một chương trình học từ giá quá khứ để đoán cổ phiếu nào sắp tăng. Trang này cho nó mua bán thử trên "
            "dữ liệu cũ, không dùng tiền thật.")
    eq = ui.report("tonight_config_equity.csv")
    summ = ui.report("tonight_config.csv")
    if eq is None or summ is None:
        st.warning("Chưa có kết quả backtest. Chạy `python -m backtest.tonight_config`.")
        return
    m = ui.load("market")
    index = pd.Series(m["vn30_index"].values, index=pd.to_datetime(m["trade_date"]))
    equity = pd.Series(eq[CONFIG].values, index=pd.to_datetime(eq["exit_date"]))
    g = L.growth_vs_hold(equity, index, index.index.max())
    start, end = g["trade_date"].iloc[0], g["trade_date"].iloc[-1]
    fm, fh = g["model"].iloc[-1], g["hold"].iloc[-1]
    s = summ[(summ["config"] == CONFIG) & (summ["exit"] == "ATC D+2")].iloc[0]

    ui.takeaway(
        f"{'Có lãi, nhưng ít hơn cách đơn giản nhất' if fm < fh else 'Có, và hơn cách đơn giản nhất'}. "
        f"Nếu làm theo mô hình từ {L.day(start)} (đã trừ phí và thuế), 100 triệu đồng thành "
        f"<b>{L.num(fm, 0)} triệu</b> vào {L.day(end)}, trung bình {L.pct(L.per_year(fm / 100, start, end))} mỗi năm. "
        f"Cùng thời gian, mua và giữ cả rổ VN30 thành <b>{L.num(fh, 0)} triệu</b>.")
    st.markdown("Mô hình ít rủi ro hơn giữ cả rổ (vốn giảm sâu nhất {} so với {}), nhưng phần lớn thời gian vốn nằm im chờ "
                "tín hiệu.".format(L.pct(s.max_drawdown, 0), L.pct(_drawdown(g["hold"]), 0)))

    c = st.columns(4)
    c[0].metric("Số lần mua bán", L.num(s.n_trades), help="Mỗi lần: mua sáng hôm sau ngày có tín hiệu, bán 2 phiên sau đó.")
    c[1].metric("Tỉ lệ lần có lãi", L.pct(s.win_rate, 0, sign=False), help="Sau khi trừ phí và thuế.")
    c[2].metric("Lãi trung bình mỗi lần", L.pct(s.avg_net_return, 2), help="Sau phí 0,15% mỗi chiều và thuế bán 0,1%.")
    c[3].metric("Lần sụt giảm sâu nhất", L.pct(s.max_drawdown, 0),
                help="Từ đỉnh cao nhất của số vốn xuống đáy thấp nhất sau đó. Càng gần 0 càng ít rủi ro.")

    st.subheader("100 triệu đồng thay đổi thế nào?")
    long = pd.concat([g.assign(series="Theo mô hình", value=g["model"]),
                      g.assign(series="Mua và giữ cả rổ VN30", value=g["hold"])])
    long["text"] = [f"{L.day(d)}: {L.num(v, 1)} triệu" for d, v in zip(long["trade_date"], long["value"])]
    color = alt.Color("series:N", title=None, scale=alt.Scale(domain=["Theo mô hình", "Mua và giữ cả rổ VN30"],
                                                              range=[ui.MAIN, ui.COMPARE]))
    base = alt.Chart(long).encode(x=alt.X("trade_date:T", title=None, axis=ui.time_axis(long["trade_date"])))
    hover = alt.selection_point(fields=["trade_date"], nearest=True, on="pointerover", empty=False)
    lines = base.mark_line().encode(y=alt.Y("value:Q", title="triệu đồng", scale=alt.Scale(zero=False)), color=color)
    pts = base.mark_point(size=60, filled=True).encode(
        y="value:Q", color=color, opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("series:N", title=""), alt.Tooltip("text:N", title="Ngày: số vốn")]).add_params(hover)
    start_rule = alt.Chart(pd.DataFrame({"y": [100]})).mark_rule(color=ui.MUTED, strokeDash=[4, 4]).encode(y="y:Q")
    ui.chart((start_rule + lines + pts).properties(height=340))
    ui.note("Đường nằm ngang là lúc mô hình không có lệnh nào (tiền để không). Đường đứt nét: số vốn ban đầu.")

    st.subheader("Từng năm")
    y = L.yearly_change(g)
    yl = pd.concat([y.assign(series="Theo mô hình", change=y["model"]), y.assign(series="Mua và giữ cả rổ VN30", change=y["hold"])])
    yl["text"] = yl["change"].map(lambda v: L.pct(v, 0))
    yr = ui.report("tonight_config_yearly.csv")
    if yr is not None:
        n = dict(zip(yr["year"], yr[f"{CONFIG} n"].fillna(0).astype(int)))
        yl["year_label"] = yl["year"].map(lambda v: f"{v} · {n.get(v, 0)} lệnh")
    else:
        yl["year_label"] = yl["year"].astype(str)
    bars = alt.Chart(yl).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("year_label:N", title=None, axis=alt.Axis(labelAngle=0, labelExpr="split(datum.label, ' · ')",
                                                           labelFontSize=11, labelPadding=6)),
        xOffset=alt.XOffset("series:N", sort=["Theo mô hình", "Mua và giữ cả rổ VN30"]),
        y=alt.Y("change:Q", title=None, axis=ui.pct_axis(min(yl["change"].min(), 0), max(yl["change"].max(), 0))),
        color=color,
        tooltip=[alt.Tooltip("year_label:N", title="Năm"), alt.Tooltip("series:N", title=""),
                 alt.Tooltip("text:N", title="Thay đổi")])
    ui.chart(bars.properties(height=260))
    if ui.is_demo():
        ui.note("Một lệnh là một lần mua rồi bán. Giá mẫu có cài sẵn một quy luật để mô hình tìm ra, nên kết quả ở đây không nói "
                "lên điều gì về thị trường thật. Kết quả trên giá thật có trong README của dự án.")
    else:
        ui.note("Mô hình có nhiều lệnh nhất trong 2020-2022; từ 2023 gần như không có lệnh vì yêu cầu xác suất cao. "
                "Một mô hình chỉ đúng vài năm có thể chỉ là may mắn.")

    st.subheader("Bài học: dùng danh sách VN30 của hôm nay để kiểm tra quá khứ là tự lừa mình")
    sv = ui.report("survivorship.csv")
    if sv is not None:
        if ui.is_demo():
            st.info("Riêng biểu đồ này không phải dữ liệu mẫu: đây là kết quả thử nghiệm trên giá thật đã tính sẵn từ trước, "
                    "chỉ gồm số trung bình. Vẫn không phải lời khuyên đầu tư.")
        keep = {"hgb nested threshold top3": "Mô hình (học trên VN30)", "hgb p>=0.55 top3": "Mô hình, ngưỡng cố định 55%",
                "rule ma5_over_ma20_trend": "Luật đơn giản MA5 cắt MA20", "benchmark_every_session": "Mua bất kỳ mỗi phiên"}
        v = sv[sv["strategy"].isin(keep)].assign(name=lambda d: d["strategy"].map(keep))
        v["how"] = v["universe"].map({"VN30": "Danh sách hôm nay (sai)", "VN30_PIT": "Danh sách đúng từng thời điểm"})
        v["text"] = v["avg_net_return"].map(lambda x: L.pct(x, 2))
        ui.chart(alt.Chart(v).mark_bar(cornerRadiusEnd=3).encode(
            y=alt.Y("name:N", title=None, sort=list(keep.values())),
            yOffset=alt.YOffset("how:N", sort=["Danh sách hôm nay (sai)", "Danh sách đúng từng thời điểm"]),
            x=alt.X("avg_net_return:Q", title="lãi trung bình mỗi lần sau phí",
                    axis=alt.Axis(format="+.1%", tickCount=5, tickMinStep=0.001)),
            color=alt.Color("how:N", title=None, legend=alt.Legend(orient="bottom", direction="vertical", rowPadding=6), scale=alt.Scale(
                domain=["Danh sách hôm nay (sai)", "Danh sách đúng từng thời điểm"], range=[ui.MUTED, ui.MAIN])),
            tooltip=[alt.Tooltip("name:N", title=""), alt.Tooltip("how:N", title=""), alt.Tooltip("text:N", title="Lãi TB/lần")],
        ).properties(height=260))
        ui.note("Những công ty còn trong VN30 hôm nay là những công ty đã thành công. Kiểm tra quá khứ chỉ trên chúng sẽ cho "
                "kết quả đẹp hơn thật. Dự án này dùng lịch sử thành phần VN30 từ thông báo của HOSE để tránh lỗi đó "
                "(xanh: cách đúng).")

    with st.expander("Mô hình hoạt động thế nào? (không cần biết lập trình)"):
        st.markdown(
            "1. Mỗi tối, máy đọc lịch sử giá từ 2015 của khoảng 400 cổ phiếu HOSE và học xem những dấu hiệu nào "
            "(giá so với trung bình, khối lượng, biến động, cả thị trường đang lên hay xuống...) hay đi trước một lần tăng giá.\n"
            "2. Nó chấm điểm 30 mã VN30 hôm nay: xác suất giá tăng đủ để có lãi sau phí nếu mua sáng mai và bán sau 2 phiên.\n"
            "3. Chỉ những mã có xác suất vượt một mức yêu cầu mới thành tín hiệu (tối đa 3 mã). Mức này cũng do máy tự chọn, "
            "chỉ dựa trên các lệnh đã kết thúc trong quá khứ.\n"
            "4. Kiểm tra trên quá khứ theo kiểu 'đi tới từng năm': mô hình của năm nào chỉ được học dữ liệu trước năm đó, "
            "như thể đang sống ở thời điểm ấy.\n\n"
            "Chi tiết kỹ thuật: `backtest/reports/` trong mã nguồn.")
    ui.glossary({
        "Backtest": "Thử một cách đầu tư trên dữ liệu quá khứ để xem nó sẽ lời hay lỗ ra sao.",
        "Phí và thuế": "Mỗi lần mua hoặc bán trả phí 0,15%; khi bán trả thêm thuế 0,1%. Tất cả số trên trang đã trừ hai khoản này.",
        "Mua và giữ cả rổ VN30": "Chia đều tiền mua 30 mã VN30 và để yên, thay đổi theo đúng thành phần rổ từng thời điểm.",
        "Sụt giảm sâu nhất": "Số vốn giảm nhiều nhất bao nhiêu phần trăm so với đỉnh trước đó. Đo mức 'đau' khi đầu tư.",
        "T+2": "Ở Việt Nam, cổ phiếu mua hôm nay về tài khoản sau 2 phiên mới bán được. Mô hình vì vậy bán sớm nhất sau 2 phiên.",
    })
    ui.disclaimer()


def _drawdown(v: pd.Series) -> float:
    return float((v / v.cummax() - 1).min())
