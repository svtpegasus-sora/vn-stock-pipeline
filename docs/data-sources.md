# Nguồn dữ liệu giá ngày (M0)

Thăm dò ngày 22/12/2026 lúc 13:26 giờ VN bằng `python -m ingest.probe_sources` với FPT, VNM, HPG, lịch sử từ 1/1/2015.
Mỗi lần gọi cách nhau ít nhất 3 giây, User-Agent `vn-stock-pipeline/0.1 (...)`, không đăng nhập.
Phản hồi gốc lưu ở `D:\Projects\Stock\data\raw\_probe\<nguồn>\`, tóm tắt ở `report_20261222_1326.json`.

## Kết quả

| Nguồn | Endpoint | Có dữ liệu | Từ ngày | Số phiên 2015 → nay | Đơn vị | Đã điều chỉnh | Ghi chú |
|---|---|---|---|---|---|---|---|
| VNDirect dchart | `GET dchart-api.vndirect.com.vn/dchart/history` (kiểu TradingView UDF) | Có | 5/1/2015 (theo `from` yêu cầu) | 2986 | nghìn đồng | Có | Có nến hôm nay khi phiên chưa đóng |
| Vietcap | `POST trading.vietcap.com.vn/api/chart/OHLCChart/gap-chart` | Có | 11/6/2009 (từ lúc niêm yết) | 2988 từ 2015 (4378 tổng) | đồng | Có | Có thêm giá trị giao dịch tích lũy; có nến hôm nay |
| Entrade (DNSE) | `GET services.entrade.com.vn/chart-api/v2/ohlcs/stock` | Có | 5/1/2015 | 2985 | nghìn đồng | Có | Chỉ tới phiên hôm trước; hệ số điều chỉnh hơi khác hai nguồn trên |
| VNDirect finfo | `GET finfo-api.vndirect.com.vn/v4/stock_prices` | Không | | | | | Hết thời gian kết nối cả 3 lần thử |
| Yahoo Finance | `query1.finance.yahoo.com/v8/finance/chart/FPT.VN` | Có | 1/1/2015 | 3105 | đồng | `close` chỉ điều chỉnh tách cổ phiếu; có thêm `adjclose` | Có khoảng 180 dòng ngày nghỉ khối lượng 0 và vài dòng giá rỗng; điều khoản cấm truy cập tự động |

Đối chiếu giá đóng cửa (đồng), cho thấy cả ba nguồn VN đều đã điều chỉnh lùi theo cổ tức và chia tách:

| Mã, ngày | VNDirect dchart | Vietcap | Entrade | Yahoo `close` | Yahoo `adjclose` |
|---|---|---|---|---|---|
| FPT 1/6/2015 | 6 892 | 6 892 | 7 090 | 9 974 | 6 845 |
| VNM 1/6/2015 | 27 821 | 27 836 | 28 060 | 51 119 | 27 842 |
| HPG 1/6/2015 | 2 349 | 2 349 | 2 350 | 2 575 | 2 332 |

- VNDirect dchart và Vietcap trùng nhau 2986/2986 ngày; giá đóng cửa lệch quá 2% chỉ 1 ngày (VNM 13/5/2025); khối lượng lệch trên 1% ở 3 đến 8 ngày mỗi mã.
- Không nguồn nào trả giá chưa điều chỉnh, trừ Yahoo (không dùng). Giao kèo vì thế chỉ có giá đã điều chỉnh (`is_adjusted = true`).

## Giới hạn tốc độ
Không nguồn nào công bố giới hạn. Lúc thăm dò, các lần gọi cách nhau 3 giây không gặp HTTP 429 nào.
Pipeline giữ tối thiểu 3 giây mỗi lần gọi, thử lại tối đa 3 lần (chờ 10, 20 giây), không thử lại lỗi 4xx trừ 429.

## Điều khoản sử dụng (đọc ngày 22/12/2026, không phải ý kiến pháp lý)
- **Vietcap** (vietcap.com.vn/dieu-khoan-su-dung-chinh-sach-bao-mat): cho tải xuống và in "để sử dụng cho mục đích cá nhân";
  cấm sao chép, phân phối, kinh doanh nội dung "dưới bất kỳ hình thức nào". Không nói về truy cập tự động hay giới hạn tốc độ.
  Điều khoản riêng của trang bảng giá trading.vietcap.com.vn chưa đọc.
- **VNDirect**: trang vndirect.com.vn trả HTTP 403 với công cụ đọc tự động, chưa đọc được điều khoản. Cần Sora mở bằng trình duyệt để kiểm tra.
- **Entrade / DNSE** (dnse.com.vn/dieu-khoan-dich-vu): trang tổng hợp không nói về truy cập tự động hay phân phối lại;
  điều khoản chi tiết nằm trong file PDF và trang developers.dnse.com.vn, chưa đọc.
- **Yahoo** (legal.yahoo.com, điều 2(d)(9)): cấm thu thập dữ liệu "using any automated means ... robots, spiders, scrapers"
  khi chưa có phép trước; cấm dùng cho mục đích thương mại. **Không dùng Yahoo trong pipeline.**

Hệ quả cho dự án: chỉ dùng cho nghiên cứu cá nhân, không phân phối lại dữ liệu gốc. Repo không commit file dữ liệu
(`data/` nằm trong `.gitignore`); CI dùng dữ liệu mẫu tự tạo (seed).

## Lựa chọn
- **Nguồn chính: VNDirect dchart.** Gọi GET đơn giản theo khoảng ngày `from`/`to`, hợp với tải gia tăng; khớp Vietcap.
- **Dự phòng 1: Vietcap.** Cùng giá trị điều chỉnh, đơn vị đồng; dùng khi dchart lỗi và để đối chiếu chéo.
- **Dự phòng 2: Entrade.** Hệ số điều chỉnh hơi khác, chỉ dùng khi cả hai nguồn trên lỗi; cột `source` ghi rõ nguồn từng dòng.
- Một mã chỉ lấy từ một nguồn trong một lần ghi (không trộn nguồn trong cùng lịch sử một mã), để chuỗi giá điều chỉnh nhất quán.

## Rủi ro
- Đây là API phục vụ biểu đồ trên web, không có cam kết ổn định; có thể đổi định dạng hoặc chặn bất cứ lúc nào.
- Giá đã điều chỉnh thay đổi sau mỗi sự kiện doanh nghiệp: bộ tải phải phát hiện và ghi lại toàn bộ lịch sử mã đó.
- Danh sách VN30 lấy từ `trading.vietcap.com.vn/api/price/symbols/getByGroup?group=VN30` (30 mã, 22/12/2026).

## Kết quả tải lịch sử (M1, 22/12/2026 13:37)
`python -m ingest.backfill`: 30/30 mã, tất cả từ VNDirect dchart, 74 605 dòng, 5/1/2015 → 21/12/2026
(tải trước 15h nên chưa có phiên 22/12). Không trùng khóa, không thiếu khối lượng.

| Nhóm | Mã | Số phiên |
|---|---|---|
| Đủ từ 2015 | ACB, BID, CTG, FPT, GAS, HPG, MBB, MSN, MWG, SHB, SSI, STB, VCB, VIC, VNM | 2982 đến 2985 |
| Niêm yết sau 2015 | SAB (12/2016), MCH, VIB, VJC (2017), VPB, LPB, VRE (2017), HDB, BSR, GVR, VHM, TCB (2018), SSB (2021), VPL (5/2025), TCX (10/2025) | 291 đến 2505 |

Điểm lạ để Phiên 2 kiểm tra ở staging:
- 23 và 24/1/2018 chỉ có ACB, SHB, VIB, MCH, LPB (khi đó còn ở HNX/UPCoM); các mã HOSE không có hai phiên này.
- 2 dòng có high/low không bao open/close: GAS 19/12/2019, VNM 13/5/2025 (ngày này dchart và Vietcap cũng lệch nhau).
- Một số phiên khối lượng 0: MCH 8, VRE 3, VHM 2, VIB 1.
- Ngày niêm yết lấy từ dữ liệu nguồn; mã chuyển sàn (ACB, SHB từ HNX; MCH, VIB, LPB, BSR, GVR từ UPCoM) có lịch sử cả trước khi lên HOSE.

## Thiên lệch sống sót
Danh sách là rổ VN30 tại 22/12/2026, áp cho toàn bộ quá khứ. Các mã từng trong rổ nhưng đã rời rổ hoặc hủy niêm yết
không có trong dữ liệu, và các mã mới niêm yết chỉ có lịch sử ngắn. Mọi kết quả backtest trên tập này vì thế có xu hướng
đẹp hơn thực tế. Muốn khắc phục cần lịch sử thành phần rổ (HOSE công bố mỗi kỳ rà soát tháng 1 và tháng 7).
Đã có từ 22/12/2026: `universe/vn30_history.parquet` (mục Lịch sử thành phần VN30 bên dưới), và giá của 5 mã từng
thuộc VN30 đã rời HOSE.

## Toàn HOSE (Việc thêm, 22/12/2026 13:45 → 14:05)
`python -m ingest.universe VN30 HOSE` rồi `python -m ingest.backfill @HOSE --missing`: 412 mã cổ phiếu HOSE
(bỏ 25 ETF và chứng chỉ quỹ), 382 mã mới, 0 lỗi, tất cả từ VNDirect dchart. Tổng cộng 1 061 856 dòng,
Parquet 19 MB, phản hồi gốc 50 MB.

| Số phiên mỗi mã | Số mã |
|---|---|
| ≥ 2900 (đủ từ 2015) | 259 |
| 2000 đến 2899 | 95 |
| 1000 đến 1999 | 34 |
| 250 đến 999 | 17 |
| < 250 (mới niêm yết 2026: AMY, DVV, LPS, DMX, AAN, HPA, GEL) | 7 |

Kiểm tra: không trùng khóa, không giá đóng cửa ≤ 0, mã nào cũng có dữ liệu tới 21/12/2026.
Để Phiên 2 xử lý ở staging: 356 dòng high/low không bao open/close, 68 163 dòng khối lượng 0 (mã ít thanh khoản),
4 phiên giá đổi hơn 40% trong một ngày (biên độ HOSE là 7%, nên đây có thể là phiên chào sàn hoặc điều chỉnh lệch).
Thiên lệch sống sót nặng hơn VN30: chỉ có các mã còn niêm yết hôm nay.

## Khối ngoại (Việc thêm 3, thăm dò 22/12/2026 14:06)
`POST trading.vietcap.com.vn/api/price/symbols/getList` với `{"symbols": [...]}` (bảng giá công khai, 1 lần gọi cho FPT và HPG;
phản hồi gốc ở `data/raw/_probe/vietcap_board/`). Mục `matchPrice` có:
`foreignBuyVolume`, `foreignSellVolume`, `foreignBuyValue`, `foreignSellValue` (lũy kế trong phiên), `currentRoom`, `totalRoom`
(room ngoại còn lại và tổng), cùng `listedShare`, trần/sàn/tham chiếu và khối lượng khớp lũy kế.

- **Chỉ có số liệu của phiên hiện tại**, không có lịch sử. Nguồn có lịch sử khối ngoại đã biết (VNDirect finfo) đang không kết nối được.
- Đề xuất (chưa làm, chờ Sora duyệt vì phải thêm bảng vào giao kèo): mỗi ngày sau 15:00 chụp bảng giá cho cả danh sách
  (có thể gộp nhiều mã trong một lần gọi), lưu `data/raw/foreign_flows/<YYYY-MM-DD>.parquet` với cột symbol, trade_date,
  foreign_buy_volume, foreign_sell_volume, foreign_buy_value, foreign_sell_value, current_room, total_room, listed_share,
  ingested_at. Lịch sử bắt đầu từ ngày chạy đầu tiên; không lấp được quá khứ.

## Lịch sử thành phần VN30 (Việc thêm, 22/12/2026 15:10 → 15:50)
Nguồn: thông báo công khai của HOSE trên www.hsx.vn, lấy qua API JSON mà chính trang web dùng
(`api.hsx.vn/n/api/v1/1/news`, `/news/cate`, file đính kèm ở `staticfile.hsx.vn`). Không đăng nhập. robots.txt của
hsx.vn cho phép tất cả; trang "Điều khoản sử dụng" trả về rỗng qua API, chưa đọc được điều khoản. Cách 3 giây/lần gọi,
User-Agent thật, mọi phản hồi lưu nén ở `data/raw/_responses/hose_news/` (danh sách tin, file đính kèm PDF).

Cách làm (`python -m ingest.vn30_history scan | files <id...> | build`):
1. Quét danh sách tin chung 2014-07 → 2022-01 theo quý (500 tin/lần gọi, 325 lần gọi) và chuyên mục
   "Các bộ chỉ số / Tin tức" (từ 2022). Lọc theo tiêu đề: 654 tin.
2. Tải file đính kèm của 150 tin về VN30/HOSE-Index (150 lần hỏi danh sách file, 85 PDF).
3. Đọc PDF: trang có chữ "VN30", dãy đánh số 1..30 đầu tiên là rổ chính (sau đó là danh sách dự phòng).
   Ngày hiệu lực lấy từ chữ trong tin ("có hiệu lực vào ngày", "Từ ... đến ..."); nếu tin không ghi thì lấy từ
   tin đăng kèm trong 30 ngày sau ("Ngày 26/01/2015, HOSE chính thức thay đổi định kỳ ... đã công bố ngày 19/01/2015",
   "chính thức áp dụng từ 05/08/2024"). Thay đổi giữa kỳ đọc từ tin "Loại bỏ và thay thế" (bảng chỉ số, mã loại, mã thêm, ngày hiệu lực).

Kết quả: `data/raw/universe/vn30_history.parquet`, 79 khoảng thành viên, 71 mã, từ 2014-07-28.
- 25 kỳ rà soát định kỳ (tháng 1 và 7, kỳ 2/2014 đến kỳ 2/2026) và 20 bản đăng lại danh mục (tháng 4 và 10, hoặc tin
  đăng kèm); bản đăng lại nào cũng trùng với rổ đang chạy (dùng để kiểm tra).
- 2 lần thay giữa kỳ: OGC → SJS (hiệu lực 14/07/2015, OGC vào diện kiểm soát); DGC → BSR (13/05/2026, DGC vào diện kiểm soát).
- Kiểm tra: mỗi ngày từ 2014-07-28 đến nay đúng 30 mã; rổ dựng cho hôm nay trùng VN30 lấy từ Vietcap (`universe/VN30.parquet`).
- 5 mã từng thuộc VN30 đã rời HOSE và chưa có giá: đã tải thêm (FLC, HNG, ITA từ VNDirect; HVG đến 2024-07-25 và ROS đến
  2022-08-11 từ Vietcap vì VNDirect không còn dữ liệu). Lần chạy hằng ngày báo "up to date" cho các mã này, không lỗi.

Chưa xác minh được:
- Trước 2014-07-28 (không cần cho dữ liệu giá từ 2015).
- Ngày hiệu lực kỳ 2/2014, 1/2015, 2/2015, 1/2016 lấy từ tin đăng kèm, không phải từ chính tin công bố danh mục.
- Bản cập nhật tháng 10/2016 không ghi ngày hiệu lực; chỉ dùng để đối chiếu (trùng rổ đang chạy hôm đăng).
- Nếu HOSE có thay đổi giữa kỳ mà tiêu đề tin không có "loại", "thay thế", "thay đổi thành phần" thì sẽ bị bỏ sót; các bản
  cập nhật quý không cho thấy thay đổi nào bị sót, nhưng giữa hai bản cập nhật (khoảng 3 tháng) vẫn có thể có.
- Đọc PDF bằng pypdf: kết quả mỗi kỳ là 30 mã khác nhau, nhưng chưa so tay với bản PDF gốc từng kỳ.
