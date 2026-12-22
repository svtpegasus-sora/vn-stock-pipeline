# Cấu hình cho signals.tonight (VN30 theo thời gian, tín hiệu từ 2019)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Cả hai dùng HGB, ngưỡng chọn lồng, tối đa 3 mã mỗi ngày, chỉ mã thuộc rổ VN30 vào ngày tín hiệu. A học trên dòng VN30 theo thời gian (bản hiện tại). B học trên dòng HOSE đủ thanh khoản (giá trị GD TB 20 phiên >= 10 tỉ, giá >= 5 000, không phiên KL 0), đặc trưng thị trường tính trên HOSE đủ thanh khoản. 'ATR (lồng)': biến thể chốt lời/cắt lỗ chọn mỗi năm từ lệnh đã đóng của các năm trước; đường vốn chia theo số phiên giữ tối đa.

Luật quyết định (đặt trước khi chạy): B thay A chỉ khi cả lợi nhuận TB/lệnh sau phí và CAGR cao hơn; ATR thay bán ATC D+2 chỉ khi CAGR của ATR (lồng) cao hơn với mô hình được chọn.

|                           |   avg_hold_sessions |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   |   final_equity | max_drawdown   | cagr   |
|:--------------------------|--------------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|---------------:|:---------------|:-------|
| ('A: VN30', 'ATC D+2')    |             2       |        206 | 54.85%     | 0.29%            | 0.90%               | 0.69%              |          1.066 | -18.15%        | 0.90%  |
| ('A: VN30', 'ATR (lồng)') |             3.3369  |        187 | 53.48%     | 0.15%            | 1.56%               | 0.55%              |          1.022 | -7.38%         | 0.36%  |
| ('B: HOSE', 'ATC D+2')    |             2       |        220 | 57.27%     | 1.14%            | 1.04%               | 1.55%              |          1.281 | -12.52%        | 4.53%  |
| ('B: HOSE', 'ATR (lồng)') |             3.49505 |        202 | 60.89%     | 1.47%            | 1.68%               | 1.87%              |          1.133 | -5.53%         | 2.80%  |

**Quyết định:** mô hình B: HOSE; thoát lệnh bán ATC D+2.

## Bán ATC D+2: theo năm

|   year |   A: VN30 n | A: VN30 win_rate   | A: VN30 avg_net   |   B: HOSE n | B: HOSE win_rate   | B: HOSE avg_net   |
|-------:|------------:|:-------------------|:------------------|------------:|:-------------------|:------------------|
|   2019 |          19 | 47.37%             | -0.86%            |          18 | 33.33%             | 0.06%             |
|   2020 |          78 | 60.26%             | 0.92%             |          72 | 56.94%             | 0.66%             |
|   2021 |          22 | 68.18%             | 1.07%             |          56 | 62.50%             | 1.58%             |
|   2022 |          61 | 47.54%             | -0.91%            |          69 | 57.97%             | 1.47%             |
|   2023 |           6 | 50.00%             | 2.97%             |           3 | 66.67%             | 2.03%             |
|   2024 |             |                    |                   |           2 | 100.00%            | 3.79%             |
|   2025 |          15 | 66.67%             | 3.65%             |             |                    |                   |
|   2026 |           5 | 0.00%              | -7.43%            |             |                    |                   |

Đọc kết quả: ở cả A và B, phần lớn lệnh rơi vào 2019-2022; từ 2023 ngưỡng lồng cao nên rất ít tín hiệu. Lợi thế vì thế dựa trên ít lệnh và không đều theo năm.

## Ngưỡng và biến thể thoát chọn mỗi năm

|   year |   threshold |   selection_score |   selection_trades | config   | variant            |   selection_avg_net |
|-------:|------------:|------------------:|-------------------:|:---------|:-------------------|--------------------:|
|   2019 |      0.6250 |            0.0060 |                126 | A: VN30  | nan                |            nan      |
|   2020 |      0.6500 |            0.0046 |                100 | A: VN30  | ATC D+2 (baseline) |            nan      |
|   2021 |      0.6750 |            0.0083 |                146 | A: VN30  | ATC D+2 (baseline) |            nan      |
|   2022 |      0.6750 |            0.0086 |                168 | A: VN30  | tp 2 / sl 2 / +5   |              0.0164 |
|   2023 |      0.7000 |            0.0068 |                158 | A: VN30  | tp 2 / sl 1 / +5   |              0.0047 |
|   2024 |      0.7000 |            0.0076 |                164 | A: VN30  | nan                |            nan      |
|   2025 |      0.7000 |            0.0076 |                164 | A: VN30  | tp 2 / sl 1 / +5   |              0.0076 |
|   2026 |      0.7000 |            0.0100 |                179 | A: VN30  | tp 2 / sl 1 / +5   |              0.0108 |
|   2019 |      0.6500 |            0.0101 |                131 | B: HOSE  | nan                |            nan      |
|   2020 |      0.6750 |            0.0094 |                119 | B: HOSE  | ATC D+2 (baseline) |            nan      |
|   2021 |      0.6500 |            0.0090 |                228 | B: HOSE  | ATC D+2 (baseline) |            nan      |
|   2022 |      0.7500 |            0.0129 |                124 | B: HOSE  | tp 2 / sl inf / +5 |              0.0173 |
|   2023 |      0.7500 |            0.0135 |                193 | B: HOSE  | tp 2 / sl inf / +5 |              0.0188 |
|   2024 |      0.7500 |            0.0136 |                196 | B: HOSE  | tp 2 / sl inf / +5 |              0.0183 |
|   2025 |      0.7500 |            0.0139 |                198 | B: HOSE  | nan                |            nan      |
|   2026 |      0.7500 |            0.0139 |                198 | B: HOSE  | nan                |            nan      |

Lưu ý: tập huấn luyện của B là cổ phiếu HOSE còn niêm yết hôm nay cộng các mã từng thuộc VN30, nên phần HOSE vẫn có thiên lệch sống sót; phần chấm điểm và giao dịch chỉ dùng VN30 theo thời gian.
