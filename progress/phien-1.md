# Tiến độ Phiên 1

## Đã xong
- Khởi tạo repo `vn-stock-pipeline` (main), worktree `wt-p1` (p1-data) và `wt-p2` (p2-dbt).
- docs/legacy.md: tóm tắt code vn30-pipeline cũ, phần dùng lại được.
- M0: `ingest/probe_sources.py`, `ingest/http.py` (PoliteSession: cách 3 giây, thử lại, User-Agent thật), docs/data-sources.md.
  Nguồn chính VNDirect dchart, dự phòng Vietcap rồi Entrade. Không dùng Yahoo (điều khoản cấm thu thập tự động).
- contracts/raw_schema.md v1: mỗi mã một file `data/raw/daily_prices/<SYMBOL>.parquet`, giá đồng, đã điều chỉnh.
- `ingest/sources.py`: bộ phân tích phản hồi 3 nguồn + `closed_only`, có test (13 test xanh, ruff sạch).
- Danh sách VN30 hiện tại (30 mã) lấy từ Vietcap, phản hồi gốc ở `data/raw/_responses/vietcap_vn30/`.

## Đang làm
- M1: tải lịch sử VN30 từ 2015.

## Tiếp theo
- M1: viết `ingest/symbols.py` (30 mã VN30, ghi ngày lấy), `ingest/store.py` (ghi Parquet theo giao kèo: file tạm rồi đổi tên;
  lưu phản hồi gốc vào `data/raw/_responses/<source>/<SYMBOL>/`), `ingest/backfill.py` (mỗi mã thử nguồn chính rồi dự phòng),
  test ghi/đọc Parquet không gọi mạng; chạy backfill 30 mã (khoảng 2 phút); kiểm tra số dòng mỗi mã; ghi thiên lệch sống sót vào docs.

## Vướng mắc
- `python` mặc định trên máy là 3.14 (ngoài khoảng 3.10 đến 3.12). Đã có sẵn 3.12.10 qua `py -3.12`; dùng bản này cho `.venv`, không cài gì thêm. Sora muốn dùng bản khác thì báo.
- Chưa đọc được điều khoản của VNDirect (trang trả 403 với công cụ tự động) và trang chi tiết của DNSE. Sora nên mở bằng trình duyệt để kiểm tra.
