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

- M2: `python -m ingest.daily` (tải gia tăng, cửa sổ chồng 10 ngày; lệch > 0,1% thì tải lại toàn bộ mã; đổi nguồn thì tải lại toàn bộ),
  8 test không gọi mạng (26 test xanh). Chạy thật 22/12 13:40: 30/30 mã đã cập nhật, không báo điều chỉnh sai.

- M3: `app/streamlit_app.py` (giá + SMA20/50 + RSI14 + khối lượng; trang Tín hiệu tối nay), `app/queries.py` (DuckDB read_only,
  tự tìm bảng giá: ưu tiên mart của Phiên 2, rồi `dev_raw.daily_prices`), `app/dev_warehouse.py` (view tạm trên Parquet khi dbt chưa chạy).
  31 test xanh; chạy thử bằng Streamlit AppTest: không lỗi, FPT và TCX hiện đúng, trang tín hiệu báo chưa có bảng.
  Chạy: `streamlit run app/streamlit_app.py`.

- M4: `.github/workflows/ci.yml` (Python 3.12, ruff, pytest với thư mục dữ liệu trống; dbt build target `ci` chỉ khi có `dbt/dbt_project.yml`).
  requirements ghim đúng phiên bản; đã thử cài vào venv mới: 31 test xanh, ruff sạch.

- M5: README.md tiếng Anh (bài toán, kiến trúc mermaid, cách chạy, giới hạn), docs/architecture.md (sơ đồ mermaid, bảng thành phần,
  lý do thiết kế). Còn thiếu ảnh demo (xem Vướng mắc).

## Đang làm
- Việc thêm: viết sẵn docker-compose.yml PostgreSQL và profile dbt-postgres (chỉ viết file, không chạy).

## Tiếp theo
- Việc thêm, theo thứ tự: (1) `deploy/postgres/docker-compose.yml` + `deploy/postgres/profiles.example.yml` (dbt-postgres), chỉ viết
  file; (2) mở rộng ra toàn HOSE: lấy danh sách mã HOSE (Vietcap getByGroup?group=HOSE), backfill chạy nền, ước tính ~400 mã x 3 s;
  (3) dữ liệu khối ngoại: thăm dò nguồn trước, ghi vào docs/data-sources.md; (4) Dagster: chỉ làm khi Sora đồng ý thêm phụ thuộc lớn.

## Vướng mắc
- Ảnh demo cho README: quy tắc không cho mở ảnh trên máy, nên mình không tự chụp rồi kiểm tra được. Sora chụp màn hình
  `streamlit run app/streamlit_app.py` và lưu vào `docs/img/demo.png`, hoặc cho phép mình chụp bằng trình duyệt không giao diện.
- Cần Phiên 2: CI chạy `dbt build --target ci` trong `dbt/` với `DBT_PROFILES_DIR=dbt`, nên `dbt/profiles.yml` cần target `ci`
  chỉ dùng seed (không đọc Parquet thật, không gọi mạng). Gói dbt ghi vào `dbt/requirements-dbt.txt` nếu muốn ghim phiên bản.
- Cần Phiên 2: tên bảng giá ở mart (app ưu tiên `fct_daily_price`) và tên bảng tín hiệu trong `signals/README.md`
  (app đang chờ `signals_tonight`, đổi được bằng biến môi trường `VN_STOCK_SIGNALS_TABLE`). Bảng tín hiệu nên có ít nhất `symbol`.
- `python` mặc định trên máy là 3.14 (ngoài khoảng 3.10 đến 3.12). Đã có sẵn 3.12.10 qua `py -3.12`; dùng bản này cho `.venv`, không cài gì thêm. Sora muốn dùng bản khác thì báo.
- Chưa đọc được điều khoản của VNDirect (trang trả 403 với công cụ tự động) và trang chi tiết của DNSE. Sora nên mở bằng trình duyệt để kiểm tra.
