"""Tín hiệu hôm nay."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from app import logic as L
from app import ui


def render() -> None:
    ui.setup("Tín hiệu hôm nay")
    ui.note("Tín hiệu là khi mô hình đoán một cổ phiếu có khả năng cao sẽ lãi nếu mua sáng mai và bán sau 2 ngày giao dịch. "
            "Đây là phép thử, không phải lời khuyên mua bán.")
    allsig = ui.load("signals")
    if allsig.empty:
        st.info("Chưa có tín hiệu nào. Chạy `python -m signals.tonight`.")
        return
    allsig["signal_date"] = pd.to_datetime(allsig["signal_date"])
    sig = allsig[allsig["signal_date"] == allsig["signal_date"].max()].sort_values("rank")
    ui.takeaway(L.signal_takeaway(sig))
    th = float(sig["threshold"].iloc[0])

    st.subheader("Khả năng có lãi của từng mã VN30, theo mô hình")
    v = sig.assign(text=sig["probability"].map(lambda x: L.pct(x, 0, sign=False)),
                   kind=["Đủ điều kiện" if s else "Chưa đủ" for s in sig["is_signal"]])
    xs = alt.Scale(domain=[0, max(1.0, th + 0.05)])
    base = alt.Chart(v).encode(y=alt.Y("symbol:N", sort=alt.EncodingSortField("probability", order="descending"), title=None),
                               x=alt.X("probability:Q", title=None, scale=xs, axis=alt.Axis(format=".0%", tickMinStep=0.01)))
    bars = base.mark_bar(cornerRadiusEnd=4, height=12).encode(
        color=alt.Color("kind:N", title=None, scale=alt.Scale(domain=["Đủ điều kiện", "Chưa đủ"], range=[ui.MAIN, "#b6d5f8"])),
        tooltip=[alt.Tooltip("symbol:N", title="Mã"), alt.Tooltip("text:N", title="Khả năng có lãi")])
    text = base.mark_text(align="left", dx=4, fontSize=11, color=ui.TEXT2).encode(text="text:N")
    rule = alt.Chart(pd.DataFrame({"x": [th], "label": [f"Mức yêu cầu {L.pct(th, 0, sign=False)}"]}))
    line = rule.mark_rule(color=ui.TEXT, strokeDash=[4, 3]).encode(x=alt.X("x:Q", scale=xs))
    lab = rule.mark_text(align="right", dx=-4, dy=-6, fontSize=11, color=ui.TEXT, baseline="bottom").encode(
        x=alt.X("x:Q", scale=xs), y=alt.value(0), text="label:N")
    ui.chart((bars + text + line + lab).properties(height=max(300, 21 * len(v))))
    ui.note("Thanh dài hơn = mô hình tin nhiều hơn rằng mua sáng mai, bán sau 2 phiên sẽ có lãi sau phí. "
            "Chỉ mã vượt vạch đứt nét (tối đa 3 mã) mới thành tín hiệu.")

    buy = sig[sig["is_signal"]]
    for r in buy.itertuples():
        with st.container(border=True):
            st.markdown(f"**{r.symbol}** · khả năng có lãi {L.pct(r.probability, 0, sign=False)}")
            st.markdown(f"- Mua: giá mở cửa ngày {L.day(r.entry_date)}; bỏ qua nếu mở cửa từ {L.num(r.max_entry_price)} đ trở lên "
                        f"(sát giá trần, khó mua được).\n- Bán: cuối phiên ngày {L.day(r.earliest_exit_date)} dù lời hay lỗ.\n"
                        f"- Tham khảo: chốt lời quanh {L.num(r.take_profit)} đ, cắt lỗ quanh {L.num(r.stop_loss)} đ.")

    st.subheader("Các tối trước")
    h = allsig.groupby("signal_date").agg(n=("is_signal", "sum"), top=("probability", "max"), th=("threshold", "first"))
    h = h.sort_index(ascending=False).head(20).reset_index()
    picks = allsig[allsig["is_signal"]].groupby("signal_date")["symbol"].apply(", ".join)
    st.dataframe(pd.DataFrame({
        "Ngày": h["signal_date"].map(L.day), "Số mã được chọn": h["n"].astype(int),
        "Mã": h["signal_date"].map(picks).fillna("không có"),
        "Khả năng cao nhất": h["top"].map(lambda x: L.pct(x, 0, sign=False)),
        "Mức yêu cầu": h["th"].map(lambda x: L.pct(x, 0, sign=False))}), hide_index=True, width="stretch")
    ui.note(f"Tín hiệu được lưu từ {L.day(allsig['signal_date'].min())}. "
            "Kết quả thực tế của các tín hiệu cũ sẽ được theo dõi khi có đủ dữ liệu.")

    ui.glossary({
        "Khả năng có lãi": "Mô hình ước tính xác suất mua ở giá mở cửa sáng mai rồi bán sau 2 phiên sẽ lãi sau phí và thuế. "
                           "Mô hình chỉ đúng hơn đoán ngẫu nhiên một chút, nên đây không phải lời hứa.",
        "Mức yêu cầu": "Xác suất tối thiểu để thành tín hiệu. Mức này được chọn tự động từ kết quả quá khứ của chính mô hình.",
        "Giá mở cửa": "Giá khớp lệnh đầu tiên buổi sáng.",
        "Giá trần": "Mỗi phiên, giá trên HOSE chỉ được tăng tối đa 7% so với hôm trước. Mở cửa ở giá trần thường không mua được.",
        "T+2": "Cổ phiếu mua hôm nay về tài khoản sau 2 phiên mới bán được, nên sớm nhất là bán sau 2 phiên.",
        "Chốt lời / cắt lỗ tham khảo": "Mức giá dựa trên biến động bình thường của mã (ATR). Chỉ để tham khảo; quy tắc của "
                                       "mô hình là bán cuối phiên thứ 2.",
    })
    ui.disclaimer()
