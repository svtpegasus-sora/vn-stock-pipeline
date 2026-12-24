"""Dữ liệu đến từ đâu."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from app import logic as L
from app import ui

VN = pd.Timedelta(hours=7)


def _vn_time(ts) -> str:
    t = pd.Timestamp(ts)
    t = (t.tz_convert("UTC").tz_localize(None) if t.tzinfo else t) + VN
    return t.strftime("%H:%M %d/%m/%Y")


def render() -> None:
    ui.setup("Dữ liệu đến từ đâu?")
    meta = ui.load("meta").iloc[0]
    q = ui.load("quality")
    cal = ui.load("calendar")
    tables = ui.load("tables")
    dbt = ui.load("dbt_results")
    n_rows = int(tables.loc[tables["name"] == "fct_daily_prices", "n_rows"].iloc[0])
    sym = ui.load("symbols")
    allrow = q[q["symbol"] == "_ALL_"]
    clean = float(allrow["share_clean"].iloc[0]) if len(allrow) else float("nan")
    ui.takeaway(f"Dữ liệu đã có đến phiên {L.day(meta.last_session)}, tải lần gần nhất lúc {_vn_time(meta.last_ingested_at)}. "
                f"Gồm {L.num(len(sym))} mã cổ phiếu HOSE và "
                f"{L.num(n_rows / 1e6, 2)} triệu dòng giá từ năm 2015; khoảng {L.pct(clean, int(clean > 0.995), sign=False)} số dòng "
                "không có điểm bất thường nào.")

    st.subheader("Dữ liệu đi qua những bước nào?")
    if ui.is_demo():
        st.info("Đây là các bước của bản chạy thật. Trong bản demo, giá ở bước 1 và 2 do máy tự tạo; các bước sau chạy bằng "
                "đúng mã nguồn của dự án. Bản demo đứng yên ở một ngày, không cập nhật hằng ngày.")
    steps = [
        ("1. Nguồn công khai", "Giá lịch sử từ VNDirect và Vietcap; danh sách VN30 từ thông báo của HOSE. Không đăng nhập."),
        ("2. Lưu bản gốc", "Mỗi mã một file Parquet, giữ nguyên câu trả lời của nguồn để không phải tải lại."),
        ("3. Làm sạch và kiểm tra", "dbt bỏ dòng trùng, sửa giá lỗi, dựng lịch giao dịch, chạy các bài kiểm tra tự động."),
        ("4. Kho dữ liệu", "DuckDB: một file, các bảng đã sạch để phân tích."),
        ("5. Mô hình và tín hiệu", "Python học từ lịch sử, kiểm tra trên quá khứ, chấm điểm VN30 mỗi tối."),
        ("6. Trang này", "Đọc một bản trích nhỏ, nên không cản việc cập nhật hằng ngày."),
    ]
    html = "<div class='flow'>" + "<span class='arrow'>→</span>".join(
        f"<div class='step'><b>{t}</b><span>{d}</span></div>" for t, d in steps) + "</div>"
    st.markdown(html, unsafe_allow_html=True)
    ui.note("Tự động chạy mỗi ngày giao dịch sau 16:00: tải giá → làm sạch và kiểm tra → tín hiệu → cập nhật trang này.")

    c = st.columns(4)
    c[0].metric("Phiên mới nhất", L.day(meta.last_session))
    c[1].metric("Tải giá lần cuối", _vn_time(meta.last_ingested_at))
    c[2].metric("Trang cập nhật lúc", _vn_time(meta.exported_at))
    if not dbt.empty:
        tests = dbt[dbt["kind"] == "test"]
        ok = int(tests.loc[tests["status"] == "pass", "n"].sum())
        c[3].metric("Bài kiểm tra đạt", f"{ok}/{int(tests['n'].sum())}",
                    help=f"Lần chạy dbt gần nhất: {_vn_time(dbt['generated_at'].iloc[0])}. 'Cảnh báo' là điều đã biết "
                         "và chấp nhận (ví dụ: giá vượt biên độ do điều chỉnh cổ tức), không làm dừng pipeline.")
    else:
        c[3].metric("Bài kiểm tra", "50+", help="Kết quả lần chạy dbt trên dữ liệu thật chưa có trong bản trích.")

    st.subheader("Mỗi ngày có bao nhiêu mã được giao dịch?")
    cal["trade_date"] = pd.to_datetime(cal["trade_date"])
    cal["text"] = [f"{L.day(d)}: {n} mã" for d, n in zip(cal["trade_date"], cal["n_symbols_traded"])]
    hover = alt.selection_point(fields=["trade_date"], nearest=True, on="pointerover", empty=False)
    base = alt.Chart(cal).encode(x=alt.X("trade_date:T", title=None, axis=ui.time_axis(cal["trade_date"])))
    ui.chart((base.mark_area(color=ui.MAIN, opacity=0.15) + base.mark_line(color=ui.MAIN, strokeWidth=1.5).encode(
        y=alt.Y("n_symbols_traded:Q", title="số mã")) + base.mark_point(size=50, filled=True, color=ui.MAIN).encode(
        y="n_symbols_traded:Q", opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("text:N", title="")]).add_params(hover)).encode(y=alt.Y("n_symbols_traded:Q", title="số mã"))
        .properties(height=220))
    ui.note("Số mã tăng dần vì có thêm công ty niêm yết. Phiên mới nhất có thể thấp hơn nếu dữ liệu toàn sàn chưa tải xong.")

    st.subheader("Những điểm bất thường đã được phát hiện và xử lý")
    s = L.quality_summary(q)
    s["text"] = s["n_rows"].map(L.num)
    s["tip"] = [f"{L.num(n)} dòng ({L.pct(x, 2, sign=False)} tổng số dòng)" for n, x in zip(s["n_rows"], s["share"])]
    xs = alt.Scale(domain=[0, float(s["n_rows"].max()) * 1.6 or 1])
    base = alt.Chart(s).encode(y=alt.Y("label:N", sort=alt.EncodingSortField("n_rows", order="descending"), title=None,
                                             axis=alt.Axis(labelLimit=300)),
                               x=alt.X("n_rows:Q", title="số dòng", scale=xs, axis=alt.Axis(tickCount=4)))
    ui.chart((base.mark_bar(color=ui.MUTED, cornerRadiusEnd=4, height=14).encode(
        tooltip=[alt.Tooltip("label:N", title=""), alt.Tooltip("tip:N", title="")])
        + base.mark_text(align="left", dx=4, fontSize=11, color=ui.TEXT2).encode(text="text:N")).properties(height=230))
    ui.note("Tỉ lệ tính trên tổng số dòng giá. Các dòng này được đánh dấu chứ không bị xoá, để phân tích có thể bỏ qua hoặc giữ lại.")

    with st.expander("Chi tiết kỹ thuật: các bảng trong kho dữ liệu"):
        names = {"staging": "Lớp làm sạch", "marts": "Lớp dùng để phân tích", "signals": "Tín hiệu", "snapshots": "Lưu vết thay đổi"}
        t = tables.assign(layer=tables["schema"].map(names), rows=tables["n_rows"].map(L.num))
        st.dataframe(t[["layer", "schema", "name", "rows"]].rename(
            columns={"layer": "Lớp", "schema": "Schema", "name": "Bảng", "rows": "Số dòng"}), hide_index=True, width="stretch")
    ui.glossary({
        "Pipeline": "Chuỗi các bước tự động đưa dữ liệu từ nguồn đến nơi sử dụng.",
        "Parquet": "Định dạng file lưu bảng dữ liệu gọn và đọc nhanh.",
        "dbt": "Công cụ viết các bước làm sạch bằng SQL, kèm bài kiểm tra tự động cho từng bảng.",
        "DuckDB": "Cơ sở dữ liệu phân tích nằm trong một file, không cần máy chủ.",
        "Bài kiểm tra dữ liệu": "Điều kiện dữ liệu phải thoả, ví dụ: mỗi mã mỗi ngày chỉ một dòng; VN30 luôn có đúng 30 mã.",
    })
