# Tiến độ Phiên 1

## Đã xong
- Khởi tạo repo `vn-stock-pipeline` (main), worktree `wt-p1` (p1-data) và `wt-p2` (p2-dbt).
- docs/legacy.md: tóm tắt code vn30-pipeline cũ, phần dùng lại được.
- M0: `ingest/probe_sources.py`, `ingest/http.py` (PoliteSession: cách 3 giây, thử lại, User-Agent thật), docs/data-sources.md.
  Nguồn chính VNDirect dchart, dự phòng Vietcap rồi Entrade. Không dùng Yahoo (điều khoản cấm thu thập tự động).
- contracts/raw_schema.md v1: mỗi mã một file `data/raw/daily_prices/<SYMBOL>.parquet`, giá đồng, đã điều chỉnh.
- `ingest/sources.py`: bộ phân tích phản hồi 3 nguồn + `closed_only`, có test (13 test xanh, ruff sạch).
- Danh sách VN30 hiện tại (30 mã) lấy từ Vietcap, phản hồi gốc ở `data/raw/_responses/vietcap_vn30/`.
- M1: `ingest/store.py`, `ingest/symbols.py`, `ingest/backfill.py` + test (18 test xanh). Đã tải 30/30 mã từ 2015, 74 605 dòng,
  Parquet ở `D:\Projects\Stock\data\raw\daily_prices\`. Số phiên từng mã, điểm lạ và thiên lệch sống sót ghi trong docs/data-sources.md.

## Đang làm
- M2: tải gia tăng hằng ngày.

## Tiếp theo
- M2: viết `ingest/daily.py` (`python -m ingest.daily`): với mỗi mã đọc Parquet, tải từ (ngày cuối - 10 ngày) tới nay từ nguồn chính;
  nếu giá các ngày chồng lấn lệch > 0,1% thì coi là có điều chỉnh mới và tải lại toàn bộ mã đó (dùng `backfill.fetch_rows` từ 2015);
  nếu không thì nối thêm ngày mới, không trùng; log vào `data/logs/ingest.log`. Test với dữ liệu mẫu, không gọi mạng
  (thêm ngày mới, chạy lại không đổi, phát hiện điều chỉnh, mã chưa có file thì tải toàn bộ).

## Vướng mắc
- `python` mặc định trên máy là 3.14 (ngoài khoảng 3.10 đến 3.12). Đã có sẵn 3.12.10 qua `py -3.12`; dùng bản này cho `.venv`, không cài gì thêm. Sora muốn dùng bản khác thì báo.
- Chưa đọc được điều khoản của VNDirect (trang trả 403 với công cụ tự động) và trang chi tiết của DNSE. Sora nên mở bằng trình duyệt để kiểm tra.
