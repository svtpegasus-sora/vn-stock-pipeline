# vn-stock-pipeline

**Một data pipeline nhỏ nhưng đầy đủ cho cổ phiếu Việt Nam:** tự thu thập giá hằng ngày của toàn sàn HOSE, kiểm tra
chất lượng, biến đổi bằng dbt trên DuckDB, chạy backtest và đưa ra "tín hiệu tối nay" cho rổ VN30, mỗi ngày tự động lúc
16:00. Làm như một dự án portfolio Data Engineering / Data Analytics.

> Mọi kết quả tín hiệu và backtest là **kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư**.

*English summary at the [end of this page](#in-english).*

![Dashboard, trang "Thị trường hôm nay": VN30 qua thời gian, mã tăng/giảm nhiều nhất, số mã tăng mỗi ngày](docs/img/demo.png)

## Live demo

**Link:** <https://vn-stock-pipeline-r8nsg3x8uxtgxnhlyqtvjm.streamlit.app/>

Bản demo chạy bằng **dữ liệu mẫu do máy tự tạo** (40 cổ phiếu tưởng tượng M01 đến M40): không phải giá thật, không phải
lời khuyên đầu tư. Mỗi trang đều ghi rõ điều này.

Chạy demo trên máy (Python 3.12, không cần tải dữ liệu, không cần tài khoản):

```bash
git clone https://github.com/svtpegasus-sora/vn-stock-pipeline.git
cd vn-stock-pipeline
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

Dashboard tự dùng bộ mẫu trong `app/sample/` khi chưa có bản trích thật ở `warehouse/dashboard/`; có bản trích thật thì
dùng bản đó. Cách tạo lại bộ mẫu và cách đưa lên Streamlit Community Cloud: [app/README.md](app/README.md).

## Đọc trong 2 phút

| | |
|---|---|
| **Làm gì** | Mỗi ngày giao dịch, lúc 16:00: tải giá của 417 mã và số liệu mua/bán của nhà đầu tư nước ngoài, dựng lại kho dữ liệu, chấm điểm các mã VN30 cho phiên mai, rồi tự kiểm tra chất lượng dữ liệu. Không cần ai bấm nút. |
| **Dữ liệu** | 1,07 triệu dòng giá ngày (2015 → nay): 412 mã HOSE + 5 mã từng thuộc VN30 đã rời sàn; lịch sử thành phần rổ VN30 từ 2014, dựng lại từ thông báo công khai của HOSE. |
| **Công nghệ** | Python, Parquet, DuckDB, dbt, Dagster, Windows Task Scheduler, scikit-learn, Streamlit, FastAPI, pytest, GitHub Actions. |
| **Kiểm soát chất lượng** | 145 test tự động (không cần mạng), 51 dbt tests, 9 kiểm tra chất lượng dữ liệu sau mỗi lần nạp, giao kèo dữ liệu (data contract) có số phiên bản. |
| **Dashboard và API** | Dashboard 5 trang cho người không rành chứng khoán: mỗi trang một câu kết luận, một biểu đồ, giải thích thuật ngữ ngay tại chỗ ([xem](#dashboard)). API chỉ đọc 14 endpoint, có Swagger ([xem](#api)). |
| **Bài học đáng giá nhất** | Dùng rổ VN30 *hôm nay* để backtest cho *quá khứ* làm kết quả đẹp hơn thực tế hơn 4 lần (+1,28% so với +0,29% mỗi lệnh). Phải dựng lại rổ theo từng thời điểm mới đo đúng ([chi tiết](#kết-quả)). |

## Bài toán

Dữ liệu chứng khoán Việt Nam xem thì dễ nhưng phân tích thì khó:

- Nguồn miễn phí là API biểu đồ của các công ty chứng khoán, không có tài liệu, nơi tính bằng đồng, nơi bằng nghìn đồng.
- Giá được **điều chỉnh lại** sau mỗi lần chia cổ tức, nên lịch sử của hôm qua có thể khác đi vào hôm nay.
- Danh sách VN30 đổi mỗi 6 tháng; mã bị loại hay hủy niêm yết "biến mất" khỏi các trang miễn phí.

Mục tiêu: **một bảng giá sạch, dựng lại được từ đầu bất cứ lúc nào**, có kiểm tra tự động, để phân tích và mô hình phía
sau tin được.

## Kiến trúc

```mermaid
flowchart LR
    subgraph SRC["Nguồn công khai (không đăng nhập)"]
        A1["API giá ngày<br/>VNDirect · Vietcap · Entrade"]
        A2["Bảng giá Vietcap<br/>(khối ngoại)"]
        A3["Thông báo HOSE<br/>(thành phần VN30)"]
    end

    subgraph ING["ingest/ (Python)"]
        I1["Tải lịch sự<br/>≥3 giây/lần, thử lại,<br/>lưu phản hồi gốc"]
        I2["Nạp gia tăng<br/>+ phát hiện điều chỉnh giá"]
    end

    subgraph LAKE["Kho file Parquet"]
        L1["daily_prices/<br/>1 file / mã"]
        L2["foreign_flows/<br/>1 file / phiên"]
        L3["universe/<br/>VN30 theo thời gian"]
    end

    subgraph WH["Kho dữ liệu DuckDB"]
        D1["dbt: staging → marts<br/>+ dbt tests"]
        D2["Backtest và tín hiệu T+2<br/>(scikit-learn)"]
    end

    Q["Kiểm tra chất lượng<br/>9 câu hỏi"]
    EX["Bản trích nhỏ<br/>warehouse/dashboard/*.parquet"]
    UI["Dashboard<br/>Streamlit"]
    API["API chỉ đọc<br/>FastAPI + Swagger"]
    ORC["Task Scheduler 16:00 (chạy thật)<br/>Dagster (đồ thị asset)"]

    A1 & A2 & A3 --> I1 --> I2
    I2 --> L1 & L2 & L3
    L1 & L3 --> D1 --> D2
    L1 & L2 & L3 --> Q
    D1 & D2 & L2 --> EX
    EX --> UI & API
    ORC -.-> ING
    ORC -.-> WH
    ORC -.-> Q
    ORC -.-> EX
```

| Thành phần | Công nghệ | Vì sao chọn |
|---|---|---|
| Thu thập | Python + `requests` | Ba nguồn, tự chuyển sang nguồn dự phòng khi nguồn chính lỗi; mọi phản hồi gốc được lưu để chạy lại (replay). Yahoo Finance bị loại vì điều khoản cấm thu thập tự động. |
| Lưu trữ thô | Parquet (zstd) | Gọn (19 MB cho 1,07 triệu dòng), DuckDB đọc trực tiếp, ghi nguyên khối (tmp → rename) nên không bao giờ có file ghi dở. |
| Biến đổi | dbt + DuckDB | SQL có version, test và tài liệu đi kèm; DuckDB chạy ngay trong máy, không cần server, build toàn bộ khoảng 10 giây. |
| Điều phối | Task Scheduler + Dagster | Task Scheduler có sẵn trên Windows, nhẹ, chạy thật mỗi ngày; Dagster cho đồ thị phụ thuộc và lịch sử chạy khi cần xem. |
| Mô hình | scikit-learn (HistGradientBoosting) | Walk-forward theo năm, không "nhìn trước tương lai" (có test riêng cho việc này). |
| Hiển thị | Streamlit | Viết bằng Python; đọc bản trích Parquet nhỏ, không bao giờ mở kho DuckDB nên không chặn lượt build 16:00. |
| API | FastAPI + Pydantic | Tài liệu Swagger tự sinh từ code, kiểu dữ liệu kiểm tra sẵn; đọc cùng bản trích với dashboard. |
| Chất lượng | pytest, dbt tests, `ingest/quality.py`, GitHub Actions | Test không gọi mạng; CI dùng dữ liệu mẫu (seed), không bao giờ đụng dữ liệu thật. |

Chi tiết thiết kế: [docs/architecture.md](docs/architecture.md). Đánh giá nguồn dữ liệu: [docs/data-sources.md](docs/data-sources.md).
Giao kèo dữ liệu giữa hai luồng công việc: [contracts/raw_schema.md](contracts/raw_schema.md).

## Kết quả

### Dữ liệu (22/12/2026)

- 417 mã, 1 074 340 dòng giá ngày từ 05/01/2015 (hoặc ngày niêm yết) đến 22/12/2026.
- Lịch sử thành phần VN30: 25 kỳ rà soát và 2 lần thay giữa kỳ, 71 mã từng thuộc rổ; ngày nào cũng đúng 30 mã, và rổ
  dựng cho hôm nay trùng với danh sách hiện hành.
- Khối ngoại: chụp mỗi ngày từ 22/12/2026 (nguồn miễn phí không có lịch sử).

### Tín hiệu và backtest (luồng công việc thứ hai, [signals/README.md](signals/README.md))

Quy ước: mua giá mở cửa phiên sau ngày tín hiệu, bán ở phiên ATC ngày T+2 (khi cổ phiếu về tài khoản), tính phí
0,15%/chiều và thuế bán 0,1%. Giai đoạn kiểm tra 2019 → 2026, mỗi năm mô hình chỉ học từ dữ liệu các năm trước.

| Chiến lược (rổ VN30 đúng theo từng thời điểm) | Số lệnh | Tỉ lệ thắng | Lãi TB mỗi lệnh sau phí | Sụt giảm lớn nhất |
|---|---:|---:|---:|---:|
| Mô hình đang dùng: học trên HOSE đủ thanh khoản, ngưỡng chọn từ các năm trước | 220 | 57,3% | **+1,14%** | −13% |
| Cùng mô hình nhưng chỉ học trên VN30 | 206 | 54,9% | +0,29% | −18% |
| Mô hình, ngưỡng cố định 0,55 | 1 197 | 50,0% | −0,09% | −48% |
| Luật đơn giản tốt nhất (MA5 trên MA20) | 628 | 47,1% | −0,06% | −25% |
| Mua mọi mã mọi phiên (mốc so sánh) | 59 460 | 42,9% | −0,34% | −90% |

Dù vậy, 100 triệu theo mô hình thành 128 triệu (2019 → 22/12/2026), còn mua và giữ cả rổ VN30 thành 185 triệu: mô hình
ít rủi ro hơn (sụt giảm −13% so với −41%) nhưng phần lớn thời gian không có lệnh, và từ 2023 gần như không có tín hiệu
([backtest/reports/tonight_config.md](backtest/reports/tonight_config.md)).

**Thiên lệch sống sót, đo được:** với mô hình chỉ học trên VN30, nếu dùng rổ VN30 *hôm nay* cho cả quá khứ thì lãi trung bình là
+1,28% mỗi lệnh, hơn 4 lần con số đúng (+0,29%), vì tập dữ liệu chỉ còn các mã "sống sót"
([backtest/reports/survivorship.md](backtest/reports/survivorship.md)). Kết luận thẳng thắn: lợi thế sau phí mỏng, dựa trên
ít lệnh và không đều giữa các năm (AUC khoảng 0,50–0,56). Đây là bài tập kỹ thuật dữ liệu, không phải chiến lược để giao dịch.

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư.

### Chất lượng dữ liệu (sau mỗi lần nạp, `python -m ingest.quality`)

Mỗi kiểm tra là một câu hỏi bằng lời thường; kết quả ghi ra `data/quality/raw_checks.parquet` để dashboard hiển thị
(thống kê theo từng mã có thêm ở bảng dbt `marts.mart_data_quality`).

| Câu hỏi | Kết quả 22/12/2026 |
|---|---|
| Mọi file giá có đúng cấu trúc đã cam kết không? | Đạt (417 file) |
| Có ngày nào của một mã bị ghi hai lần không? | Đạt (0) |
| Giá đã cập nhật tới phiên gần nhất chưa? | Đạt (tới 22/12, đủ 30 mã VN30) |
| Mã VN30 nào bị thiếu phiên trong 250 phiên gần nhất? | Cảnh báo: MCH thiếu 5 phiên (12/2025), đã ghi nhận |
| Giá có hợp lý không (dương, cao ≥ thấp, nằm trong biên độ ngày)? | Cảnh báo: 471 dòng lệch rất nhẹ do làm tròn giá điều chỉnh; 0 lỗi nặng |
| Mã VN30 nào tăng/giảm quá biên độ ±7%? | Đạt (0 trong 250 phiên gần nhất) |
| Đã có số liệu khối ngoại phiên gần nhất chưa? | Đạt (414 mã) |
| Rổ VN30 lịch sử có đủ 30 mã và khớp hôm nay không? | Đạt |
| Lần chạy tự động gần nhất có thành công không? | Đạt |

### Dashboard

Năm trang, mỗi trang mở đầu bằng một câu kết luận bằng lời thường rồi mới đến biểu đồ; thuật ngữ được giải thích ngay
dưới trang ("Nghĩa là gì?"). Dashboard chỉ đọc bản trích nhỏ do `python -m app.export` ghi sau mỗi lượt chạy, không bao
giờ mở kho DuckDB ([app/README.md](app/README.md)).

| Trang | Trả lời câu hỏi | Ảnh |
|---|---|---|
| Thị trường hôm nay | Hôm nay và từ đầu năm VN30 thế nào? Mã nào tăng/giảm nhiều nhất? | [ảnh](docs/img/demo.png) |
| Một mã cổ phiếu | Giá mã này đang đi đâu, giao dịch bao nhiêu, khối ngoại mua hay bán? | [ảnh](docs/img/dashboard-stock.png) |
| Mô hình có kiếm được tiền không? | 100 triệu theo mô hình so với giữ cả rổ VN30; bài học thiên lệch sống sót | [ảnh](docs/img/dashboard-model.png) |
| Tín hiệu hôm nay | Tối nay mô hình chọn mã nào; nếu không chọn thì vì sao | [ảnh](docs/img/dashboard-signals.png) |
| Dữ liệu đến từ đâu? | Dữ liệu đi qua những bước nào, mới tới đâu, đã phát hiện và xử lý gì | [ảnh](docs/img/dashboard-data.png) |

### API

API chỉ đọc (14 endpoint GET) trên cùng dữ liệu với dashboard: giá từng mã, rổ VN30 vào một ngày bất kỳ, tổng quan
thị trường, tín hiệu, kết quả backtest, độ mới và chất lượng dữ liệu. Có chia trang, giới hạn 60 lượt/phút mỗi máy, lỗi
luôn cùng một dạng `{"error": {"code", "message", "details"}}`. Chỉ chạy trong máy, chưa triển khai lên mạng
([api/README.md](api/README.md)).

```powershell
uvicorn api.main:app --port 8000     # tài liệu Swagger: http://localhost:8000/docs
```

```bash
curl "http://localhost:8000/health"
# {"status":"ok","last_session":"2026-12-22","exported_at":"2026-12-22T10:31:47.150049Z"}

curl "http://localhost:8000/v1/prices/FPT?page_size=1"
# {"items":[{"trade_date":"2026-12-22","open":47050.0,"high":48100.0,"low":47000.0,"close":47800.0,"volume":6344800,
#   "pct_change":0.0159,"ma20":46735.65,"ma50":49578.48,"rsi14":66.27,...}],"page":1,"page_size":1,"total":2986,...}

curl "http://localhost:8000/v1/vn30?date=2015-07-14"     # 30 mã của rổ VN30 vào đúng ngày đó
curl "http://localhost:8000/v1/backtest"                 # các cấu hình đã thử và cấu hình đang dùng
curl "http://localhost:8000/v1/prices/XYZ"
# {"error":{"code":"symbol_not_found","message":"Không có mã XYZ trong dữ liệu HOSE.","details":{"symbol":"XYZ"}}}
```

![Swagger của API: các nhóm Hệ thống, Cổ phiếu, Thị trường, Tín hiệu, Backtest, Chất lượng dữ liệu](docs/img/api-swagger.png)

## Chạy thử (Windows, Python 3.12)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
pip install -r dbt/requirements-dbt.txt -r backtest/requirements-backtest.txt

$env:VN_STOCK_DATA = "D:\Projects\Stock\data"   # nơi chứa Parquet và phản hồi gốc (mặc định)

python -m ingest.backfill @HOSE      # lịch sử toàn sàn từ 2015 (khoảng 20 phút, 3 giây/lần gọi)
python -m ingest.run_all             # việc hằng ngày: giá → khối ngoại → dbt build → tín hiệu → dữ liệu dashboard → kiểm tra chất lượng
python -m ingest.quality             # chỉ kiểm tra chất lượng
streamlit run app/streamlit_app.py   # dashboard
uvicorn api.main:app --port 8000     # API, Swagger ở http://localhost:8000/docs

pytest                               # 145 test, không cần mạng
ruff check .
```

### Lịch tự động

- **Windows Task Scheduler** (đang chạy thật): tác vụ `VnStock_DailyIngest` chạy `python -m ingest.run_all` lúc 16:00
  các ngày trong tuần. Bước nào lỗi thì dừng các bước phụ thuộc vào nó (giá lỗi thì không build; build lỗi thì không ra
  tín hiệu); log từng bước ở `<VN_STOCK_DATA>\logs\`. Tắt: `schtasks /Change /TN VnStock_DailyIngest /DISABLE`.
- **Dagster** (tùy chọn, `pip install -r requirements-orchestration.txt`): `dagster dev -m orchestration.definitions`
  hiện đồ thị asset (danh sách mã → giá → khối ngoại → kiểm tra chất lượng; giá → các model dbt → tín hiệu → dữ liệu dashboard) và lịch sử
  chạy. Job `daily_pipeline` làm đúng việc của tác vụ hằng ngày; lịch của Dagster tắt sẵn để không chạy trùng.
- Đừng mở dashboard lúc 16:00: DuckDB khóa file khi đang đọc, làm `dbt build` không ghi được.

## Giới hạn

- **Chỉ có giá đã điều chỉnh**: không nguồn miễn phí nào ở đây cho giá gốc; một mã không bao giờ trộn hai nguồn.
- **API không chính thức**: có thể đổi hoặc chặn bất cứ lúc nào. Dữ liệu dùng cho nghiên cứu cá nhân, không phân phối lại
  (`data/` không có trong git; CI dùng dữ liệu mẫu).
- **Lịch giao dịch**: ngày nghỉ suy ra từ dữ liệu, chưa có lịch chính thức của sở.
- **Chỉ có nến ngày**, không có dữ liệu trong phiên. Khối ngoại chỉ có từ 22/12/2026.
- **Lịch sử VN30** trước 28/07/2014 chưa có; các điểm chưa xác minh được ghi rõ ở [docs/data-sources.md](docs/data-sources.md).

## Thuật ngữ

| Từ | Nghĩa |
|---|---|
| VN30 | 30 cổ phiếu lớn và thanh khoản nhất sàn HOSE, xét lại mỗi 6 tháng |
| Giá điều chỉnh | Giá quá khứ được tính lại sau chia cổ tức/thưởng cổ phiếu để biểu đồ liền mạch |
| T+2, ATC | Cổ phiếu mua hôm nay về tài khoản sau 2 phiên; ATC là đợt khớp lệnh cuối ngày |
| Backtest, walk-forward | Thử chiến lược trên dữ liệu cũ; mỗi năm chỉ học từ các năm trước để không "nhìn trước tương lai" |
| Thiên lệch sống sót | Chỉ nhìn các mã còn tồn tại hôm nay nên bỏ sót các mã đã thua lỗ và bị loại |
| Data contract | Bản cam kết về cấu trúc dữ liệu giữa bên ghi và bên đọc, có số phiên bản |

## Cấu trúc thư mục

```
ingest/         thu thập: http lịch sự, nguồn, backfill, daily, khối ngoại, lịch sử VN30, kiểm tra chất lượng, run_all
orchestration/  Dagster assets và jobs
contracts/      giao kèo dữ liệu thô (schema Parquet, cam kết)
dbt/            dự án dbt-duckdb: staging → marts, tests
backtest/       backtest, mô hình, báo cáo (backtest/reports/)
signals/        bảng tín hiệu tối nay
app/            dashboard Streamlit
api/            API chỉ đọc (FastAPI)
docs/           kiến trúc, nguồn dữ liệu, kế hoạch
tests/          pytest, không cần mạng
progress/       nhật ký hai luồng công việc song song (tiếng Việt)
```

Dự án được xây bằng hai luồng song song trên hai git worktree (dữ liệu và ứng dụng / biến đổi và tín hiệu), gặp nhau qua
data contract và gộp vào `main` bằng fast-forward sau khi test xanh.

## In English

**vn-stock-pipeline** is an end-to-end data pipeline for Vietnamese equities, built as a data engineering portfolio project.
Every trading day at 16:00 it ingests daily prices for 417 HOSE stocks and foreign-investor flows from public APIs (polite
rate limits, every raw response stored for replay), lands them as Parquet under a versioned data contract, rebuilds a
DuckDB warehouse with dbt (51 tests), scores tomorrow's VN30 candidates with a walk-forward HistGradientBoosting model,
runs nine plain-language data-quality checks, and refreshes a five-page Streamlit dashboard written for readers who do
not follow stocks, plus a read-only FastAPI service (14 GET endpoints, Swagger docs, paging, rate limit) over the same
data. Windows Task Scheduler runs
it in production, with a Dagster asset graph alongside; 145 pytest tests run offline in GitHub Actions.

A point-in-time VN30 membership history, rebuilt from public HOSE notices back to 2014, shows how much survivorship bias
flatters a backtest: a model trained on VN30 only earns +1.28% per trade on today's index members but only +0.29% on
the members of each day. The model now in use (trained on liquid HOSE stocks) earns +1.14% per trade, yet 100 million VND
would have grown to 128 million against 185 million for simply holding VN30. The edge after costs is thin; results come
from historical data and are not investment advice.
