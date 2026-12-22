# Code cũ: vn30-pipeline (giai đoạn 1)

Nằm ở `D:\Projects\Stock\vn30-pipeline-giai-doan-1\vn30-pipeline\` (và bản zip cùng tên). Chỉ đọc, không sửa.

## Có gì
| File | Nội dung |
|---|---|
| `ingest.py` | Tải giá ngày từ API biểu đồ Entrade (`services.entrade.com.vn/chart-api/v2/ohlcs/stock`, JSON `t,o,h,l,c,v`), từ 2018; thử lại 3 lần; đổi unix giây sang ngày giờ VN; bỏ nến hôm nay nếu trước 15h; upsert vào PostgreSQL |
| `symbols.py` | 28/30 mã VN30 (rổ hiệu lực 3/8/2026), thiếu 2 mã chưa xác nhận |
| `sql/001_raw_prices_daily.sql` | Bảng `raw.prices_daily` (symbol, trading_date, OHLC numeric, volume, source, ingested_at) |
| `docker-compose.yml`, `.env.example` | PostgreSQL 16 trong Docker |
| `tests/test_ingest.py` | 9 test không cần mạng + 1 test cần Postgres |
| `README.md` | Mô tả luồng và hạn chế |

## Dùng lại được
- Logic `parse()`: đổi mốc thời gian sang ngày giờ VN (đúng cả khi API trả 00:00 UTC hay 00:00 UTC+7), bỏ trùng ngày, giữ bản sau.
- `drop_unclosed()`: bỏ nến chưa đóng trước 15h giờ VN.
- Mẫu `fetch()` có thử lại với opener và sleep tiêm vào được, nên test không gọi mạng.
- `run()`: một mã lỗi không làm dừng cả lượt, exit code 1 nếu có mã lỗi.
- Các test tương ứng (chuyển sang giao kèo mới: `trade_date`, `is_adjusted`).
- Entrade là một nguồn ứng viên thêm cho M0.

## Không dùng lại
- PostgreSQL, Docker, psycopg, upsert SQL: dự án mới lưu Parquet + DuckDB.
- Tải lại toàn bộ lịch sử mỗi lần: thay bằng tải gia tăng (M2) và lưu phản hồi gốc.
- Nghỉ 0,3 giây mỗi mã: quy tắc mới là ít nhất 3 giây mỗi lần gọi.
- `symbols.py` thiếu 2 mã: cần lấy lại danh sách VN30 đầy đủ.
