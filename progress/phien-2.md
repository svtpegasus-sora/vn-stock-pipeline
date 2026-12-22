# Tiến độ Phiên 2

## Đã xong
- Đã merge main (giao kèo v2, 412 mã HOSE, ghi chú điểm lạ ở docs/data-sources.md).
- A0: .venv (py -3.12; dbt-duckdb 1.12, scikit-learn 1.10). Dự án dbt `vn_stock` trong dbt/:
  - profile `dev` ghi `../warehouse/dev.duckdb` (đổi bằng VN_STOCK_WAREHOUSE), `ci` chạy `:memory:` chỉ với seed; 4 luồng.
  - source `raw.daily_prices`, `raw.universe` đọc bằng read_parquet theo DATA_DIR (dự phòng VN_STOCK_DATA, rồi D:/Projects/Stock/data).
  - biến `raw_mode` (parquet/seed, mặc định seed khi target ci), macro `raw_relation`.
  - seed sinh bằng `dbt/scripts/make_sample_seed.py`: 4 mã (3 VN30 + AAA), 300 phiên, cài sẵn 1 dòng trùng, 1 nến lỗi high/low, 1 phiên KL 0, 2 phiên tạm ngừng.
  - base_daily_prices (bỏ trùng, giữ ingested_at mới nhất), stg_universe. `dbt build` xanh cả ci và dev (1 061 856 dòng, 412 mã).
- A1: stg_trading_calendar (ngày là phiên khi ≥ 50% mã đang niêm yết có dòng; 2985 phiên, loại 23-24/1/2018),
  stg_daily_prices (sửa high/low, giữ raw_high/raw_low; cờ is_ohlc_repaired 356, is_zero_volume 68 163, is_on_calendar
  (92 dòng ngoài lịch), missing_sessions_before (729 phiên thiếu), is_limit_breach (> 7,5%), is_extreme_move (> 30%)).
  Test chung tự viết (không cần dbt deps): unique_combination_of_columns, expression_is_true. 19 test xanh cả ci và dev.
- A2: marts.fct_daily_prices (chỉ dòng trong lịch), dim_trading_calendar (session_idx, năm/quý/tháng/thứ, phiên D+1..D+3),
  dim_symbol (412 mã, in_vn30 30 mã), mart_indicators (MA5/20/50, RSI14 và ATR14 kiểu trung bình đơn giản, vol_ratio20 so với
  20 phiên trước, ret_t2/ret_t3 là nhãn tương lai). Đã đối chiếu FPT với pandas: lệch 0. 41 test xanh cả ci và dev.
- A3: test error trên fct: high >= low và bao open/close, giá > 0, KL >= 0; test warn: vượt biên độ 7% (5026 phiên, phần lớn
  là phiên chào sàn, thời gian ở HNX/UPCoM), khoảng trống phiên (117), mã VN30 chậm cập nhật. marts.mart_data_quality theo mã
  + dòng `_ALL_` (93% dòng sạch; 31 phiên > 30%). ci: 49 pass 1 warn; dev: 48 pass 2 warn.
- Ghi chú: một phiên khác lỡ ghi vào wt-p2 lúc 14:40; đã dọn, chỉ còn commit merge main 118eae3 của nó (không ảnh hưởng).

## Đang làm
- (không có)

## Tiếp theo
- Gộp mốc A (A0-A3) vào main theo quy tắc 13.
- B0: backtest/engine.py (pandas) + tests/…: tín hiệu tới D-1, mua mở cửa D, bán ATC (đóng cửa) D+2; phí 0,15%/chiều,
  thuế bán 0,1%; lô 100; bỏ lệnh khi mở cửa >= trần (prev_close * 1,07, xấp xỉ vì giá đã điều chỉnh).

## Vướng mắc
- (chưa có)
