# Kế hoạch: vn-stock-pipeline

Pipeline dữ liệu giá ngày cổ phiếu VN30 cho portfolio Data Engineering, kèm tín hiệu T+2 rút ra từ backtest.
Không dùng Docker. Kết quả tín hiệu là kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư.

## Lưu trữ
- Dữ liệu gốc: Parquet dùng chung ở `D:\Projects\Stock\data\raw\daily_prices\` (chỉ Phiên 1 ghi).
- Mỗi worktree có `warehouse\dev.duckdb` riêng (không commit), dựng lại từ Parquet bằng dbt-duckdb.
- Giao kèo dữ liệu: `contracts/raw_schema.md` (Phiên 1 giữ). Cột: symbol, trade_date, open, high, low,
  close, volume, is_adjusted, source, ingested_at; khóa (symbol, trade_date).

## Luồng 1: dữ liệu và ứng dụng (Phiên 1, nhánh `p1-data`, worktree `wt-p1`)
- M0: thăm dò nguồn (Yahoo, Vietcap, VNDirect), chọn nguồn chính và dự phòng, viết giao kèo.
- M1: tải lịch sử VN30 từ 2015, lưu phản hồi gốc, ghi Parquet.
- M2: `python -m ingest.daily` tải gia tăng, pytest không gọi mạng.
- M3: ứng dụng Streamlit đọc DuckDB read_only, trang Tín hiệu tối nay.
- M4: CI GitHub Actions (ruff, pytest, dbt build với seed).
- M5: README, docs/architecture.md.

## Luồng 2: biến đổi và tín hiệu (Phiên 2, nhánh `p2-dbt`, worktree `wt-p2`)
- Dự án dbt-duckdb đọc Parquet theo giao kèo: staging, mart, chỉ báo, kiểm thử dữ liệu.
- Backtest tín hiệu T+2, bảng tín hiệu và `signals/README.md` mô tả bảng cho ứng dụng.

## Cách gộp
Xong một mốc và test xanh: `git merge main` vào nhánh mình, chạy lại test, rồi
`git -C D:\Projects\Stock\vn-stock-pipeline merge --ff-only <nhánh>`.
