# Tiến độ Phiên 2

## Đã xong
- Đã merge main (giao kèo v2, 412 mã HOSE, ghi chú điểm lạ ở docs/data-sources.md).
- A0: .venv (py -3.12; dbt-duckdb 1.12, scikit-learn 1.10). Dự án dbt `vn_stock` trong dbt/:
  - profile `dev` ghi `../warehouse/dev.duckdb` (đổi bằng VN_STOCK_WAREHOUSE), `ci` chạy `:memory:` chỉ với seed; 4 luồng.
  - source `raw.daily_prices`, `raw.universe` đọc bằng read_parquet theo DATA_DIR (dự phòng VN_STOCK_DATA, rồi D:/Projects/Stock/data).
  - biến `raw_mode` (parquet/seed, mặc định seed khi target ci), macro `raw_relation`.
  - seed sinh bằng `dbt/scripts/make_sample_seed.py`: 4 mã (3 VN30 + AAA), 300 phiên, cài sẵn 1 dòng trùng, 1 nến lỗi high/low, 1 phiên KL 0, 2 phiên tạm ngừng.
  - base_daily_prices (bỏ trùng, giữ ingested_at mới nhất), stg_universe. `dbt build` xanh cả ci và dev (1 061 856 dòng, 412 mã).
- Ghi chú: một phiên khác lỡ ghi vào wt-p2 lúc 14:40; đã dọn, chỉ còn commit merge main 118eae3 của nó (không ảnh hưởng).

## Đang làm
- (không có)

## Tiếp theo
- A1: stg_trading_calendar (ngày có ≥ 50% mã đang niêm yết giao dịch) và stg_daily_prices: sửa nến high/low lỗi
  (cờ is_ohlc_repaired), cờ KL 0, cờ phiên ngoài lịch (23-24/1/2018), số phiên thiếu trước dòng, % thay đổi, cờ vượt biên độ 7%.

## Vướng mắc
- (chưa có)
