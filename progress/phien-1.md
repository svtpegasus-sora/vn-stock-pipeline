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

- Việc thêm 1: `docs/postgres/` (docker-compose PostgreSQL 16, `.env.example`, profile dbt-postgres mẫu, hướng dẫn). Chỉ viết file, chưa chạy.
- Việc thêm 2 (phần code): `ingest/universe.py` (danh sách VN30, HOSE từ Vietcap; 412 mã cổ phiếu HOSE, bỏ ETF và chứng chỉ quỹ),
  `@GROUP` trong backfill/daily, `--missing` để chạy tiếp khi bị ngắt. Giao kèo lên v2 (thư mục `daily_prices` có thể có mã ngoài VN30,
  thêm `data/raw/universe/<GROUP>.parquet`). 33 test xanh.

- Việc thêm 2: đã tải toàn HOSE: 412 mã, 1 061 856 dòng, 0 lỗi (tóm tắt và điểm lạ ở docs/data-sources.md, mục Toàn HOSE).
  `python -m ingest.daily` không tham số giờ cập nhật mọi mã đã có file (412 mã, khoảng 21 phút mỗi lần vì 3 giây/lần gọi).

- Việc thêm 3: thăm dò khối ngoại. Bảng giá Vietcap có mua/bán khối ngoại và room, nhưng chỉ của phiên hiện tại; không có lịch sử.
  Ghi ở docs/data-sources.md (mục Khối ngoại) kèm đề xuất chụp hằng ngày.

- Ảnh demo (Sora cho phép chụp bằng trình duyệt không giao diện): `docs/img/demo.png` (FPT, 2 năm), chụp bằng `app/screenshot.py`
  qua Edge có sẵn (Playwright, không tải trình duyệt). Đã xem lại ảnh: đủ chỉ số và 3 biểu đồ. README đã gắn ảnh.

- Sora đồng ý 3 đề xuất (22/12 14:34):
  - Khối ngoại: `ingest/foreign.py` (bảng giá Vietcap, lô 50 mã/lần gọi, chỉ ghi khi phiên đã đóng), giao kèo v3
    (`data/raw/foreign_flows/<ngày>.parquet`), 4 test. Lịch sử bắt đầu từ lần chạy đầu.
  - Task Scheduler `VnStock_DailyIngest`: T2 đến T6 16:00, chỉ khi Sora đăng nhập, quyền thường, tối đa 2 giờ; chạy
    `wt-p1\.venv\Scripts\pythonw.exe -m ingest.run_all` (giá 412 mã rồi khối ngoại), log `D:\Projects\Stock\data\logs\ingest.log`.
    Tắt: `schtasks /Change /TN VnStock_DailyIngest /DISABLE`. Không đụng SoiChip_DangVideo.
  - Dagster: `orchestration/definitions.py` (asset hose_universe → raw_daily_prices → foreign_flows, tự thêm model dbt khi có
    `dbt/target/manifest.json`; lịch Dagster tắt sẵn để không chạy trùng Task Scheduler), `requirements-orchestration.txt`, 2 test.
    .venv wt-p1 giờ khoảng 1,2 GB.

- 22/12 14:40: phiên này lỡ bắt đầu viết dbt vào wt-p2 đúng lúc phiên "Pipeline VN30 phiên 2" (Sora mở riêng) làm A0.
  Đã chuyển file của mình ra `D:\Projects\Stock\_ban-giao-p2-tu-phien1\` (có README liệt kê file cần phiên 2 kiểm tra lại),
  không xóa, không commit gì của phiên 2. Đã bàn giao wt-p2; từ nay Phiên 1 không đụng wt-p2.

- Sora đồng ý giao thêm (22/12 15:02):
  - `pytest.ini`: `testpaths = tests backtest signals` (thư mục chưa có thì pytest bỏ qua); CI cài thêm
    `backtest/requirements-backtest.txt` nếu có. 63 test xanh (gồm test của Phiên 2), ruff sạch. Đã gộp vào main.
  - Lịch sử thành phần VN30: `ingest/vn30_history.py` (quét tin công khai của HOSE, tải PDF, dựng bảng), giao kèo v4,
    `data/raw/universe/vn30_history.parquet`: 79 khoảng, 71 mã, từ 2014-07-28; mỗi ngày đúng 30 mã; hôm nay trùng VN30 của
    Vietcap; 25 kỳ rà soát, 2 lần thay giữa kỳ (OGC → SJS 14/07/2015, DGC → BSR 13/05/2026). Đã tải giá 5 mã từng thuộc VN30
    đã rời HOSE (FLC, HNG, HVG, ITA, ROS). Chi tiết và phần chưa xác minh: docs/data-sources.md. 72 test xanh.
  - Sơ suất: gõ `python -m ingest.backfill --help` (lệnh không có tùy chọn này) nên đã tải lại toàn bộ 30 mã VN30
    (90 giây, 30/30, cùng nguồn, ghi đè nguyên khối, không mất dữ liệu).

- Lần chạy đầu `VnStock_DailyIngest` 22/12 16:00 (kiểm lúc 16:35): kết quả 0, xong 16:21. Giá: 382 mã thêm phiên 22/12,
  35 mã không đổi (mã tạm ngừng, đã hủy niêm yết), 0 lỗi, không tải lại toàn bộ mã nào. Khối ngoại: `foreign_flows/2026-12-22.parquet`
  414 mã (gồm HNG, ITA nay ở UPCoM). Lỗi tìm thấy: FLC và HVG (đã hủy niêm yết, thêm vào lúc 15:47) làm sinh 2 file 1 dòng
  `2025-12-30.parquet`, `2026-01-08.parquet` (phiên cuối của chúng). Đã sửa `ingest/foreign.py`: chỉ ghi phiên mới nhất, dòng ngày
  cũ chỉ ghi log (tránh ghi đè một ngày đầy đủ bằng 1 dòng); test cập nhật; đã xóa 2 file sai. 84 test xanh.

- Sora đồng ý (22/12 16:43, "đề xuất 7"): gắn `dbt build` và tín hiệu tối nay vào sau lượt tải 16:00, không tạo tác vụ mới.
  `ingest/transform.py`: chạy `dbt build` rồi `python -m signals.tonight` bằng code và warehouse của thư mục main
  (`vn-stock-pipeline`, `warehouse/dev.duckdb`); `run_all` gọi sau giá và khối ngoại. Giá lỗi thì không build; build lỗi thì
  không chạy tín hiệu; khối ngoại lỗi không chặn (tín hiệu không dùng). Log từng bước ở `data/logs/dbt_build.log`,
  `signals_tonight.log`. Dagster: asset `signals_tonight` sau các model dbt (15 model cha), job `daily_pipeline`, lịch vẫn tắt;
  sửa thêm: DbtCliResource trỏ thẳng `dbt.exe` của .venv (trước đó lỗi khi manifest có mà .venv không nằm trong PATH).
  Chạy thử 16:45 (python) và 16:47 (pythonw như tác vụ): dbt PASS 64, WARN 2, ERROR 0 (12 giây); tín hiệu phiên 23/12:
  ngưỡng 0,70, 0 mã đạt (9 giây). 97 test xanh.
- 22/12 Portfolio (phần Phiên 1):
  - `ingest/quality.py`: 9 kiểm tra chất lượng tầng thô, mỗi kiểm tra là một câu hỏi bằng lời thường (cấu trúc, trùng,
    độ mới, thiếu phiên VN30, giá hợp lý, vượt biên độ, khối ngoại, rổ VN30 lịch sử, lần chạy gần nhất). Kết quả ở
    `data/quality/raw_checks.parquet` và `raw_issues.parquet` (contract v5) để dashboard đọc; chạy sau `run_all` và là asset
    Dagster `raw_quality_checks`. Lần chạy 22/12: 7 đạt, 2 cảnh báo (MCH thiếu 5 phiên 12/2025; 471 dòng lệch nhẹ do làm
    tròn giá điều chỉnh, 0 lỗi nặng); 1,4 giây.
  - README viết lại cho nhà tuyển dụng: bảng "đọc trong 2 phút", sơ đồ Mermaid, lý do chọn công nghệ, kết quả backtest
    (có thiên lệch sống sót +1,28% so với +0,29%), bảng chất lượng, cách chạy, giới hạn, thuật ngữ, tóm tắt tiếng Anh.
    Ảnh `docs/img/demo.png` vẫn là ảnh cũ; chụp lại sau khi Phiên 2 làm xong dashboard. 105 test xanh, ruff sạch.
- 22/12 Hai việc Phiên 2 nhờ (Sora giao qua điều phối, sau khi dashboard 5 trang vào main 4555869):
  - Lượt chạy hằng ngày thêm `python -m app.export` sau `signals.tonight` (ingest.transform, log `app_export.log`; tín hiệu
    lỗi thì không xuất). Dòng log đổi thành `dbt+signals+export rc=`. Dagster: asset `dashboard_extract` sau
    `signals_tonight`. Chạy thử 17:31: rc 0, 11 file ở `warehouse/dashboard/` của main.
  - Chụp lại 5 trang bằng Edge không giao diện (streamlit của main, cổng 8599, đã tắt): `docs/img/demo.png` (Thị trường hôm
    nay) và `dashboard-{stock,model,signals,data}.png`; 0 lỗi JS, 0 ô lỗi. README: mục Dashboard, bảng kết quả thêm dòng
    mô hình đang dùng (HOSE đủ thanh khoản: 220 lệnh, +1,14%/lệnh, −13%) cho khớp trang "Mô hình", và so sánh 128 triệu
    với 185 triệu nếu giữ cả rổ VN30. 115 test xanh.
  - Góp ý giao diện cho Phiên 2 (không sửa app/): ô số liệu bị cắt chữ ("93.0…", "16:00 22/12/…"); trục % trang Thị trường
    lặp nhãn (−5%, −5%); trục năm trang Mô hình lặp năm.
- 22/12 Chụp lại 5 ảnh dashboard sau bản sửa giao diện của Phiên 2 (main 8b0f576, Sora nhờ qua điều phối): trục không
  còn lặp nhãn, ô số không bị cắt; 0 lỗi JS, 0 ô lỗi. README không cần sửa chữ.
- 22/12 Kiểm tra trước khi công khai repo (Sora chọn tài khoản svtpegasus-sora, công khai): 79 commit, không blob nào
  > 500 KB, không Parquet/DuckDB/.env thật, không token hay khóa; tác giả commit `noreply@localhost`. Tôi báo nhầm file mẫu
  `dbt/seeds/sample_daily_prices.csv` là giá thật: thật ra là số tự tạo (dbt/scripts/make_sample_seed.py, seed 42; so với
  Parquet thật FPT 02/06/2025 đóng 86 842, file mẫu 96 400), chỉ có một phiên bản trong lịch sử. CSV ở backtest/reports chỉ
  là số tổng hợp và đường vốn, không có giá từng mã. Không cần sửa hay viết lại lịch sử. Chờ Sora tạo repo trống để đẩy.
- 22/12 Đẩy lên GitHub (Sora tạo repo trống công khai svtpegasus-sora/vn-stock-pipeline và nhắn "Đã tạo repo"): remote
  `origin`, đẩy nhánh `main` (305c829). CI lần đầu trên GitHub Actions: xanh. Chỉ đẩy `main`; p1-data, p2-dbt ở máy.
  Commit này (ghi nhật ký) chưa đẩy: lần đẩy sau cần Sora đồng ý.
- 23/12 Nối API của Phiên 2 (api/, main 216f444; Sora chọn "Làm API chứng khoán"):
  - CI: test API đã chạy sẵn (pytest.ini có `api`, requirements có fastapi/uvicorn/httpx); thêm bước khói: bật uvicorn,
    gọi /health, /docs, kiểm tra openapi.json có ≥ 10 đường dẫn (thử trong máy không có bản trích: no_data, 14 đường dẫn).
  - README: mục API (cách chạy, ví dụ curl lấy từ API thật, lỗi mẫu), ảnh Swagger `docs/img/api-swagger.png` (Edge không
    giao diện, cổng 8010, đã tắt), sơ đồ Mermaid thêm "Bản trích nhỏ" → Dashboard và API, bảng công nghệ thêm FastAPI,
    lệnh `uvicorn api.main:app --port 8000` cạnh lệnh dashboard, tóm tắt tiếng Anh. 133 test (132 đạt, 1 bỏ qua).
  - Cổng 8000 trên máy đang có một tiến trình khác giữ (có lẽ của Phiên 2): không đụng tới.
  - Góp ý cho Phiên 2: /v1/signals/latest khi 0 mã vẫn trả `hold_rule` có giá mua/chốt lời/cắt lỗ (144 154, 141 121,
    131 586) mà không nói của mã nào; `model` ghi `hgb_vn30_t2` trong khi cấu hình đang dùng là "B: HOSE".

## Đang làm
- Không có. Lần chạy tự động kế tiếp (lần đầu có dbt và tín hiệu): 23/12 16:00.

## Tiếp theo
- 23/12 sau 16:00: kiểm tra `ingest.log` có `run_all done ... dbt+signals rc=0` và bảng `signals.signals_tonight` có phiên 24/12.
- Nếu ứng dụng Streamlit đang mở trên warehouse của thư mục main lúc 16:00, dbt có thể không ghi được (DuckDB khóa file):
  bước dbt sẽ báo lỗi trong log, chạy lại tay `python -m ingest.transform` sau khi tắt ứng dụng.

## Đề xuất
- Dựng lại lịch sử thành phần mỗi kỳ (chạy `scan` cho khoảng mới, `files` các tin mới, `build`) sau mỗi kỳ rà soát
  tháng 1 và 7; chưa đưa vào lịch tự động.

## Vướng mắc
- Báo Phiên 2 (để backtest bớt thiên lệch sống sót): dùng `data/raw/universe/vn30_history.parquet`, mã thuộc VN30 ngày d khi
  `valid_from <= d` và (`valid_to` null hoặc `d < valid_to`). Giao kèo v4 trong `contracts/raw_schema.md`. Ví dụ DuckDB:
  `select p.* from prices p join read_parquet('.../universe/vn30_history.parquet') h on p.symbol = h.symbol
  and p.trade_date >= h.valid_from and (h.valid_to is null or p.trade_date < h.valid_to)`.
  Lọc theo ngày tín hiệu (ngày D), không theo ngày bán. `daily_prices/` giờ có thêm 5 mã ngoài HOSE (FLC, HNG, HVG, ITA, ROS).
- Báo Phiên 2: giao kèo lên v2. `daily_prices/` sẽ có ~412 mã HOSE, cần lọc theo `data/raw/universe/VN30.parquet` nếu chỉ muốn VN30.
- Cần Phiên 2: CI chạy `dbt build --target ci` trong `dbt/` với `DBT_PROFILES_DIR=dbt`, nên `dbt/profiles.yml` cần target `ci`
  chỉ dùng seed (không đọc Parquet thật, không gọi mạng). Gói dbt ghi vào `dbt/requirements-dbt.txt` nếu muốn ghim phiên bản.
- Cần Phiên 2: tên bảng giá ở mart (app ưu tiên `fct_daily_price`) và tên bảng tín hiệu trong `signals/README.md`
  (app đang chờ `signals_tonight`, đổi được bằng biến môi trường `VN_STOCK_SIGNALS_TABLE`). Bảng tín hiệu nên có ít nhất `symbol`.
- `python` mặc định trên máy là 3.14 (ngoài khoảng 3.10 đến 3.12). Đã có sẵn 3.12.10 qua `py -3.12`; dùng bản này cho `.venv`, không cài gì thêm. Sora muốn dùng bản khác thì báo.
- Chưa đọc được điều khoản của VNDirect (trang trả 403 với công cụ tự động) và trang chi tiết của DNSE. Sora nên mở bằng trình duyệt để kiểm tra.
