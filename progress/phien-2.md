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
- Gộp mốc A vào main (1371157): ruff sạch, pytest 37 pass, dbt ci 49 pass 1 warn.
- B0: backtest/engine.py: Params/Costs (phí 0,15%/chiều, thuế bán 0,1%, lô 100, vốn mỗi lệnh 100 triệu, exit_after >= 2),
  run() (vào lệnh mở cửa phiên sau ngày tín hiệu, bán ATC phiên D+2, mã tạm ngừng thì bán ở giá đóng cửa kế tiếp; bỏ lệnh khi
  mở cửa chạm trần, KL 0, thiếu dòng), equity_curve (3 phần vốn xoay vòng), summarize (tỉ lệ thắng, lợi nhuận TB sau phí,
  sụt giảm lớn nhất, CAGR). 9 test trong backtest/tests (chạy: pytest backtest).
- B1: backtest/features.py (chỉ báo như mart_indicators + đặc trưng phụ, add_labels là nhãn tương lai có label_date),
  backtest/data.py (đọc warehouse read_only, lọc VN30/HOSE), backtest/rules.py (3 luật). test_no_lookahead: xáo trộn dữ liệu
  sau ngày X không đổi đặc trưng/tín hiệu/lệnh tới X; cắt dữ liệu cho cùng kết quả; vào lệnh đúng phiên sau, bán >= D+2;
  nhãn khớp lợi nhuận engine. 17 test xanh.
- B2: `python -m backtest.run_rules` (VN30, tín hiệu từ 2016) → backtest/reports/rules_summary.md/.csv. Kết quả (quá khứ,
  không phải lời khuyên đầu tư): ma20_breakout_volume 874 lệnh, thắng 42%, TB −0,28%/lệnh sau phí, DD −58%;
  rsi_oversold_rebound 291 lệnh, 41%, −0,15%; ma5_over_ma20_trend 725 lệnh, 48%, +0,11%, DD −22%; mua mọi phiên −0,24%.
  Phí + thuế ~0,4% khứ hồi ăn gần hết lợi nhuận gộp. backtest/requirements-backtest.txt (scikit-learn, tabulate). 18 test xanh.
- B3: `python -m backtest.model` (VN30, walk-forward 2018-2026; LogisticRegression + HistGradientBoosting, 4 luồng, 17 đặc trưng
  gồm 3 đặc trưng thị trường cùng ngày) → backtest/reports/model_summary.md/.csv. AUC ngoài mẫu 0,50-0,56 (yếu).
  HGB p>=0,55 top3: 2126 lệnh, thắng 51%, +0,27%/lệnh sau phí, DD −40%; p>=0,60: +0,42%, DD −32%; tốt hơn cả 3 luật
  (luật tốt nhất ma5_over_ma20_trend +0,09%). Có ghi chú thiên lệch chọn ngưỡng. 22 test xanh (thêm test walk-forward không rò rỉ).
- B4: `python -m signals.tonight` (HGB huấn luyện trên mọi nhãn đã biết, chấm 30 mã VN30 ở phiên cuối) → bảng
  signals.signals_daily (khóa signal_date+symbol, chạy lại thì thay ngày đó) + view signals.signals_tonight (app đọc được, đã thử).
  Cột ghi ở signals/README.md. Luật giữ/cắt dựa trên `python -m backtest.hold_rule` (reports/hold_rule.md): giữ thêm khi lỗ
  không tốt hơn → bán ATC D+2 dù lời hay lỗ; chốt lời/cắt lỗ ±ATR chỉ để tham khảo. Lần chạy 22/12 (dữ liệu tới 21/12):
  không mã nào đạt p >= 0,55. 24 test xanh (backtest + signals).
- Gộp mốc B vào main (8f9496f).
- A4: mô tả cho mọi cột (model, seed, source); exposures streamlit_dashboard và tonight_signals; `dbt docs generate` xanh;
  dbt/scripts/check_docs.py so catalog với YAML: 0 cột thiếu mô tả (11 bảng, 126 cột). dbt/README.md. dbt build không đụng schema signals.
- Gộp A4 vào main. Hết các mốc; bắt đầu Việc thêm.
- Việc thêm 1: fct_daily_prices incremental (delete+insert theo symbol, trade_date; mỗi mã lấy dòng sau phiên cuối đã nạp
  hoặc có ingested_at mới hơn, nên bắt được cả lúc tải lại toàn bộ lịch sử). dbt/scripts/check_incremental.py (seed, DuckDB tạm):
  build tới 31/3/2026 rồi incremental = full refresh (1198 dòng). Dev: lần chạy lại thêm 0 dòng; 1 061 764 dòng.
- Việc thêm 2: snapshot snapshots.snap_universe (check trên symbol+grp, hard_deletes invalidate): lưu lịch sử thành phần
  VN30/HOSE từ lần chạy đầu (22/12/2026: 30 + 412 dòng); chạy lại không tạo trùng. check_docs kiểm cả snapshot: 0 thiếu.
- Việc thêm 3: `python -m backtest.sensitivity` → reports/fee_sensitivity.md. HGB p>=0,55 top3: +0,39%/lệnh khi phí 0,
  +0,27% ở 0,15%, ~0 ở 0,25%, âm ở 0,35%; luật ma5_over_ma20_trend hết lãi từ phí 0,15%. Hòa vốn của mô hình ≈ phí 0,25%/chiều.
- Việc thêm 4: backtest/compare.py (`python -m backtest.compare`): 10 chiến lược cùng giai đoạn 2018+ (HGB/logreg × 3 ngưỡng,
  3 luật, mốc) → reports/compare_strategies.csv, equity_curves.csv, yearly_returns.csv.
- Việc thêm 5: `python -m backtest.report_html` → backtest/reports/index.html (tự chứa, không thư viện ngoài): đường vốn thang log
  4 chiến lược (chú giải, nhãn cuối đường, tooltip, số kiểu Việt Nam), bảng số liệu, so sánh, theo năm, độ nhạy phí; sáng/tối.
  Kiểm tra bằng Edge không giao diện (chỉ DOM, không chụp ảnh): 0 lỗi JS, nhãn không tràn.
- Gộp vào main (2160227). Toàn bộ: ruff sạch, pytest 63 pass (tests + backtest + signals), dbt ci 52 pass 1 warn.
- Đề xuất 3 (Sora duyệt 22/12 15:17): `python -m backtest.nested` → reports/nested_threshold.md/.csv. Ngưỡng năm Y chọn trong
  0,45-0,75 theo lợi nhuận TB/lệnh của lệnh ngoài mẫu đã đóng trước Y (tối thiểu 100 lệnh); đánh giá 2019-2026 (2018 chỉ để chọn).
  HGB lồng: 217 lệnh, thắng 59%, +1,28%/lệnh, DD −21%, CAGR 4,0%; ngưỡng 0,70 (2019-22) rồi 0,75 (2023-26, chạm biên lưới).
  Nhưng 209/217 lệnh rơi vào 2020-2022; 2023-2026 chỉ 8 lệnh, nên con số dựa trên ít lệnh, không đều theo năm.
  Tiêu chí tổng lãi (để xem độ bền): HGB 1248 lệnh +0,24%; logreg lồng +0,89% (244 lệnh) nhưng theo tổng lãi thì âm.
  So cùng giai đoạn: HGB ngưỡng cố định 0,55 (chọn khi đã biết) +0,31%; luật tốt nhất +0,08%; mốc −0,26%.
  Báo cáo HTML: thêm "HGB ngưỡng lồng", mọi chiến lược tính từ 2019. Engine: chuẩn hoá ngày về ns (pandas 3), xử lý không có tín hiệu. 29 test xanh.
- Đề xuất 2: `python -m backtest.hose_model` → reports/hose_model.md/.csv (+ mục mới trong index.html). Huấn luyện trên dòng HOSE đủ
  thanh khoản (giá trị GD TB 20 phiên >= 10 tỉ, giá >= 5 000, không phiên KL 0 trong 20 phiên), chấm và backtest chỉ VN30 2019+.
  AUC TB: HGB HOSE 0,533 vs VN30 0,521; logreg 0,534 vs 0,538. Ngưỡng lồng: HGB HOSE 304 lệnh +0,70%/lệnh DD −17%
  vs HGB VN30 306 lệnh +1,10% DD −22%; logreg HOSE +0,47% vs VN30 +1,31% (184 lệnh). Kết luận: HOSE không thắng rõ;
  giữ mô hình tín hiệu tối nay là HGB học trên VN30. walk_forward có thêm train_mask/test_mask. 31 test xanh.
- Đề xuất 4: `python -m backtest.exits` → reports/atr_exits.md/.csv (+ mục trong index.html). Chốt lời/cắt lỗ theo ATR từ giá
  đóng cửa S; D+2 chỉ dùng ATC (không tách sáng/chiều), từ D+3 xét mở cửa/cao/thấp, chạm cả hai thì cắt lỗ trước; lưới tp
  {1;1,5;2;3;không} × sl {0,5;1;1,5;2;không} × giữ thêm {3;5}, kèm chọn lồng theo năm; đường vốn chia 3 + N phần (không đòn bẩy).
  HGB ngưỡng lồng: bán ATC D+2 vẫn tốt nhất (CAGR 4,0% vs ≤ 2,4%). HGB p>=0,55: giữ lâu hơn, chốt lời xa, không cắt lỗ cho
  CAGR 7,9% vs 5,1% (lồng), DD tương đương; chủ yếu do giữ lâu hơn (86% thoát vì hết hạn), dễ bị thiên lệch sống sót thổi phồng.
  Cắt lỗ ATR không giúp ở cả hai nhóm. signals.tonight giữ luật bán ATC D+2, câu hold_rule và README trỏ tới atr_exits.md. 73 test xanh.
- Đề xuất 1, phần dbt: merge main (giao kèo v4). source raw.vn30_history + seed sample_vn30_history (VNM rời, AAA vào 2026);
  stg_universe lọc grp not null; stg_vn30_history; marts.dim_vn30_membership (79 khoảng, 71 mã, số phiên, ngày giá đầu/cuối);
  dim_symbol.ever_in_vn30. Test: đúng 30 mã mỗi phiên (3 với seed), không chồng khoảng, thành viên có giá (warn, so từ 5/1/2015):
  tất cả qua. dev 64 pass 2 warn cũ; ci 65 pass 1 warn; check_docs 0 thiếu.
- Đề xuất 1, phần backtest: vũ trụ mặc định "VN30_PIT" (backtest/data.py): giá của 71 mã từng thuộc VN30 + cột in_universe
  (thuộc rổ ngày đó). Tín hiệu, dòng huấn luyện và đặc trưng thị trường chỉ dùng dòng thuộc rổ ngày tín hiệu; nhãn và lệnh bán
  vẫn dùng giá sau khi mã rời rổ. hose_model chấm VN30 theo thời gian; signals.tonight huấn luyện theo rổ thời gian, chấm 30 mã
  hiện tại. `python -m backtest.refresh` chạy lại mọi báo cáo (~2 phút); mới: reports/survivorship.md (rổ hôm nay vs theo thời gian).
  Kết quả VN30_PIT, tín hiệu 2019+ (quá khứ, không phải lời khuyên đầu tư):
  - HGB ngưỡng lồng: 206 lệnh, thắng 55%, +0,29%/lệnh (rổ hôm nay: +1,28%), DD −18%, CAGR 0,9%.
  - HGB p>=0,55: −0,09%/lệnh (rổ hôm nay +0,31%); logreg lồng −1,23% (rổ hôm nay +0,89%); luật tốt nhất −0,06%; mốc −0,34%.
    Thiên lệch sống sót thổi phồng 0,1 đến 2 điểm %/lệnh.
  - Phí: HGB p>=0,55 hòa vốn khoảng phí 0,1%/chiều.
  - HOSE: HGB học trên HOSE (ngưỡng lồng) +1,14%/lệnh, DD −13%, CAGR 4,5% vs học trên VN30 +0,83%, DD −20%, CAGR 3,4%
    (cùng đặc trưng thị trường HOSE): với rổ theo thời gian, HOSE nhỉnh hơn.
  - ATR (kết luận giờ sinh từ số liệu): thoát theo ATR chọn lồng giảm DD rõ (−18% → −7%; −48% → −23%) nhưng CAGR lẫn lộn
    (0,9% → 0,4%; −6,4% → −1,4%). Giữ lệnh lỗ thêm vẫn không giúp. signals.tonight giữ luật bán ATC D+2, sửa câu hold_rule.
  86 test xanh; tín hiệu 22/12: không mã nào đạt p >= 0,55.
- Đề xuất 6 (Sora chọn 22/12 16:24 "Đổi sang ngưỡng lồng"): signals.tonight mặc định `--threshold nested`: mỗi lần chạy
  walk-forward như backtest, chọn ngưỡng trong 0,45-0,75 từ lệnh ngoài mẫu đã đóng trước ngày tín hiệu (tối thiểu 100 lệnh);
  vẫn cho số cố định. Cột mới threshold_method (bảng cũ tự thêm cột, insert theo tên cột). Chạy 22/12: ngưỡng 0,70, 0 mã đạt.
  README, báo cáo HTML cập nhật. Test mới: ngưỡng lồng là ứng viên hợp lệ, thêm cột vào bảng cũ.
- Đề xuất 7 (Sora đồng ý 22/12 16:43): backtest/tonight_config.py so 4 cấu hình (HGB, ngưỡng lồng, VN30 theo thời gian, 2019+),
  luật quyết định đặt trước. Kết quả (quá khứ, không phải lời khuyên đầu tư):
  - A học VN30: 206 lệnh, +0,29%/lệnh, DD −18%, CAGR 0,9%; ATR lồng: +0,15%, DD −7%, CAGR 0,4%.
  - B học HOSE đủ thanh khoản: 220 lệnh, +1,14%/lệnh, DD −13%, CAGR 4,5%; ATR lồng: +1,47%, DD −6%, CAGR 2,8%.
  - Quyết định: B (cả TB/lệnh và CAGR cao hơn); giữ bán ATC D+2 (ATR làm CAGR thấp hơn). Lệnh dồn vào 2019-2022.
  - signals.tonight: mặc định `--train hose` (model hgb_hose_liquid_t2), vẫn có `--train vn30`. Chạy 22/12: ngưỡng 0,75, 0 mã đạt.
  - Đề xuất 5: README ghi mục "Daily run" (dbt build rồi signals.tonight) cho Phiên 1 gắn vào lịch. refresh thêm bước tonight_config.
- Portfolio UI (Sora 22/12 17:00): dashboard Streamlit 5 trang cho người không rành chứng khoán (app/README.md):
  Thị trường hôm nay · Một mã cổ phiếu · Mô hình có kiếm được tiền không? · Tín hiệu hôm nay · Dữ liệu đến từ đâu?
  Mỗi trang: một câu kết luận tiếng Việt sinh từ số liệu, biểu đồ, mục "Nghĩa là gì?". Một hệ màu (xanh chính/tăng, cam
  so sánh, đỏ giảm, xám nền), số kiểu Việt. App chỉ đọc warehouse/dashboard/*.parquet do `python -m app.export` ghi (mở
  warehouse read_only vài giây rồi đóng), nên mở dashboard lúc 16:00 không làm hỏng dbt build. Kiểm tra bằng trình duyệt
  không giao diện (DOM, không chụp ảnh): 5 trang × 2 khổ (1280, 420 px), không lỗi, không nhãn tràn/chồng.
  Kết luận trang Mô hình (quá khứ, không phải lời khuyên đầu tư): 100 triệu → 128 triệu (2019-2026, +3,2%/năm) vs giữ cả
  rổ VN30 → 185 triệu; mô hình ít sụt giảm hơn (−13%) nhưng lãi ít hơn.
  Mới: backtest/reports/tonight_config_equity.csv, _yearly.csv; tests/test_app_export.py, tests/test_app_logic.py
  (trong tests/ cạnh test app cũ của Phiên 1); .streamlit/config.toml (theme). 106 test xanh.
- Sửa lỗi nhỏ giao diện (Sora xem dashboard, 22/12): (1) trục % biểu đồ "Mã nào tăng, mã nào giảm" lặp nhãn
  (−5%, −5%, −4%...) vì vạch 0,5% mà nhãn làm tròn: `ui.pct_axis` đặt tickMinStep theo số chữ số của nhãn. (2) trục năm
  biểu đồ "100 triệu đồng thay đổi thế nào?" lặp (2019 ba lần): `ui.time_axis` chọn khoảng vạch đúng đơn vị của nhãn
  (năm/tháng/ngày); cùng lỗi có ở trục tháng trang Thị trường và Một mã khi chọn "1 tháng" (11/2026 lặp), đã sửa luôn.
  (3) ô số bị cắt chữ (dấu …), đo bằng DOM ở 1280/1000/800/700/420 px: máy tính 1280 px: "Thấp nhất / cao nhất" (trang
  Một mã), "Tải giá lần cuối" và "Trang cập nhật lúc" (trang Dữ liệu); cửa sổ hẹp 700-1000 px thêm "Giá đóng cửa",
  "Thay đổi · Tất cả", "Giao dịch mỗi ngày", "Phiên mới nhất", nhãn "VN30 · Hôm nay / Từ đầu năm", "Số lần mua bán",
  "Lãi trung bình mỗi lần", "Lần sụt giảm sâu nhất", "Bài kiểm tra đạt"; điện thoại 420 px: không ô nào. Sửa bằng CSS:
  cỡ chữ ô số theo bề rộng cửa sổ và cho xuống dòng thay vì cắt. Thêm: nhãn trục "Biến động bất thường (nghi lỗi dữ…)"
  trang Dữ liệu bị cắt, đã nới labelLimit. Sau sửa: 0 nhãn lặp, 0 ô cắt ở cả 5 khổ. tests/test_app_ui.py mới; 113 test xanh.
- API chỉ đọc (Sora chọn "Làm API chứng khoán", 23/12): api/ FastAPI, 14 endpoint GET (health, freshness, symbols,
  prices theo mã, VN30 theo ngày, market, signals latest/theo ngày, backtest, equity, yearly, quality tổng và theo mã).
  Đọc bản trích Parquet của dashboard và backtest/reports/*.csv, không mở DuckDB; tự đọc lại khi file đổi. Schema Pydantic
  mô tả tiếng Việt (Swagger /docs), phân trang, lỗi một dạng {error: {code, message, details}} (404/405/422/429/503), giới
  hạn 60 lượt/phút/máy (VN_STOCK_API_RATE_LIMIT). `decide` chuyển sang backtest/decision.py (chỉ pandas) để API không nạp
  sklearn. api/tests/test_api.py 16 test (bản trích tự dựng + 1 test trên dữ liệu thật). Đo trên uvicorn thật: giá một mã
  ~5 ms/lượt sau lần đọc đầu; lượt 61 trong phút trả 429. Thêm gói: fastapi 0.168.4, uvicorn 0.58.0 (đã có sẵn), httpx 0.29.0
  (dev, cho TestClient). 130 test xanh.
- Sửa 2 lỗi API Phiên 1 báo (Sora giao, 23/12): (1) /v1/signals/latest lấy hold_rule của mã hạng 1 (VJC) làm luật chung
  nên đêm không mã nào đạt vẫn hiện giá mua/chốt lời/cắt lỗ không rõ của mã nào: giờ luật chung `rule` không kèm giá, giá
  mua tối đa/chốt lời/cắt lỗ/hold_rule chỉ có ở mã đạt, thêm `notes` ("Không mã nào đạt ngưỡng 70%: không mua phiên tới").
  CLI signals.tonight cũng in luật của từng mã đạt thay vì của mã hạng 1. (2) model hgb_vn30_t2: không phải lỗi code, tín
  hiệu 22/12 trong kho repo chính chạy lúc 16:47 bằng code cũ, mặc định HOSE vào main lúc 16:49; lượt chạy 16:00 sau sẽ dùng
  HOSE. API giờ ghi `training_set`, `config_in_use`, `matches_config_in_use` và một ghi chú khi lệch. 131 test xanh.
- Ghi chú: một phiên khác lỡ ghi vào wt-p2 lúc 14:40; đã dọn, chỉ còn commit merge main 118eae3 của nó (không ảnh hưởng).
- Chế độ demo cho link công khai (24/12): không có `warehouse/dashboard/meta.parquet` thì dashboard đọc `app/sample/` (40 mã
  tưởng tượng, seed cố định, tạo bằng `python -m app.make_sample` qua đúng dbt, backtest, tín hiệu và app.export) và ghi rõ
  là dữ liệu mẫu. `app/requirements.txt` riêng cho Streamlit Community Cloud; CI thêm job `dashboard-demo`. Sửa thứ tự cột ở
  hai biểu đồ xếp hạng (trước đây xếp theo tên mã). Sora cần deploy và điền link vào README.

## Đang làm
- (không có) Xong API chỉ đọc (api/). Dừng ở mốc tự nhiên, chờ Sora.

## Tiếp theo
- Chờ Sora. Ý tưởng nếu muốn mở rộng API: endpoint khối ngoại (foreign_flows đã có trong bản trích), ETag/Cache-Control
  theo exported_at, kết quả thực tế của tín hiệu cũ.

## Vướng mắc / nhờ Phiên 1
- API (api/README.md): nhờ Phiên 1 thêm vào CI (`pytest` đã gồm `api` vì pytest.ini testpaths có thêm `api`; cần cài
  `requirements.txt` có fastapi, uvicorn và `requirements-dev.txt` có httpx), mục API trong README gốc và lệnh chạy
  `uvicorn api.main:app --port 8000` (Swagger ở /docs). API đọc bản trích của dashboard nên chỉ cần `python -m app.export`
  đã có trong lượt chạy hằng ngày.
- docs/img/dashboard-*.png chụp trước bản sửa trục và ô số (23/12): nên chụp lại.

## Đề xuất (1, 2, 3, 4, 6, 7 đã làm; 5 giao Phiên 1)
1. Backtest không thiên lệch sống sót: dùng snapshots.snap_universe (bắt đầu từ 22/12/2026) và thêm lịch sử rổ VN30 từ
   thông báo rà soát của HOSE (cần Phiên 1 tải và thêm vào giao kèo).
2. Huấn luyện trên toàn HOSE (412 mã) rồi lọc VN30 khi ra tín hiệu: nhiều dữ liệu hơn, có thể ổn định AUC; cần lọc thanh khoản.
3. Chọn ngưỡng xác suất bằng walk-forward lồng (ngưỡng chọn trên năm trước) để bỏ thiên lệch chọn ngưỡng trong báo cáo.
4. Backtest riêng chốt lời/cắt lỗ theo ATR trong phiên chiều D+2 (hiện chỉ để tham khảo).
5. Giao Phiên 1 (22/12): lịch chạy hằng ngày `dbt build` rồi `python -m signals.tonight` sau lượt tải 16:00; lệnh ghi ở signals/README.md.
6. Đã làm (22/12): signals.tonight dùng ngưỡng chọn lồng làm mặc định.
7. Đã làm (22/12): tín hiệu tối nay học trên HOSE đủ thanh khoản; ATR không dùng (CAGR thấp hơn).

## Vướng mắc
- (không có) Yêu cầu testpaths/CI cho test Phiên 2 đã được Phiên 1 xử lý (57b538d).
