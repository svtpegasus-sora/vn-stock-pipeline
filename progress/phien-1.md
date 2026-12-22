# Tiến độ Phiên 1

## Đã xong
- Khởi tạo repo `vn-stock-pipeline` (main), worktree `wt-p1` (p1-data) và `wt-p2` (p2-dbt).
- docs/legacy.md: tóm tắt code vn30-pipeline cũ, phần dùng lại được.

## Đang làm
- M0: thăm dò nguồn dữ liệu.

## Tiếp theo
- M0: tạo `.venv` bằng `py -3.12 -m venv .venv`, viết `ingest/probe_sources.py` thử FPT, VNM, HPG trên Yahoo (yfinance, FPT.VN), Vietcap, VNDirect (và Entrade từ code cũ); ghi docs/data-sources.md, contracts/raw_schema.md.

## Vướng mắc
- `python` mặc định trên máy là 3.14 (ngoài khoảng 3.10 đến 3.12). Đã có sẵn 3.12.10 qua `py -3.12`; dùng bản này cho `.venv`, không cài gì thêm. Sora muốn dùng bản khác thì báo.
