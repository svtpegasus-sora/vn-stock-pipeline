# Chốt lời / cắt lỗ theo ATR so với bán ATC D+2 (VN30, 2019+)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Danh sách mã là rổ hiện tại áp cho quá khứ (thiên lệch sống sót), giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Mức từ ngày tín hiệu S: chốt lời = đóng cửa S + tp × ATR14, cắt lỗ = đóng cửa S − sl × ATR14 (inf = không đặt). Ở D+2 chỉ dùng giá ATC (cổ phiếu về buổi chiều, dữ liệu ngày không tách sáng/chiều); từ D+3 xét mở cửa, cao, thấp; chạm cả hai trong một phiên thì coi như cắt lỗ trước. Hết +N phiên sau D+2 thì bán ATC. Lưới gồm nhiều biến thể so trên cùng giai đoạn (lạc quan); dòng 'lồng' chọn biến thể mỗi năm chỉ từ lệnh đã đóng của các năm trước. Đường vốn chia 3 + N phần (N = số phiên giữ thêm tối đa) để giữ lâu hơn không thành dùng đòn bẩy; so sánh công bằng nhất là lợi nhuận mỗi lệnh cùng với số phiên giữ trung bình. Thiên lệch sống sót (rổ VN30 hôm nay) làm việc giữ lâu hơn trông đẹp hơn thực tế.

## Lệnh từ HGB ngưỡng lồng (217 lệnh)

| variant              |   avg_hold_sessions |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   |   final_equity | max_drawdown   | cagr   |
|:---------------------|--------------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|---------------:|:---------------|:-------|
| ATC D+2 (baseline)   |             2       |        217 | 59.45%     | 1.28%            | 1.23%               | 1.68%              |          1.323 | -21.04%        | 3.98%  |
| lồng (chọn mỗi năm)  |             2.08411 |        214 | 58.88%     | 1.22%            | 1.15%               | 1.62%              |          1.107 | -8.35%         | 1.70%  |
| tp 2 / sl 2 / +5     |             5.11521 |        217 | 53.92%     | 1.61%            | 1.99%               | 2.02%              |          1.178 | -13.93%        | 2.31%  |
| tp 1.5 / sl 2 / +5   |             4.67281 |        217 | 56.22%     | 1.51%            | 2.86%               | 1.92%              |          1.154 | -12.79%        | 2.01%  |
| tp 2 / sl 1.5 / +5   |             4.7235  |        217 | 50.69%     | 1.42%            | 0.27%               | 1.83%              |          1.14  | -11.48%        | 1.84%  |
| tp 2 / sl 1.5 / +3   |             3.92166 |        217 | 53.92%     | 1.41%            | 0.97%               | 1.82%              |          1.181 | -12.34%        | 2.34%  |
| tp 3 / sl 2 / +5     |             5.77419 |        217 | 51.61%     | 1.39%            | 0.27%               | 1.79%              |          1.141 | -17.05%        | 1.85%  |
| tp 1.5 / sl 1.5 / +5 |             4.28571 |        217 | 53.00%     | 1.38%            | 2.02%               | 1.79%              |          1.123 | -10.07%        | 1.63%  |
| tp 2 / sl 2 / +3     |             4.14747 |        217 | 54.84%     | 1.36%            | 1.30%               | 1.77%              |          1.188 | -15.75%        | 2.43%  |
| tp 2 / sl inf / +5   |             6.04608 |        217 | 56.22%     | 1.34%            | 2.24%               | 1.75%              |          1.147 | -15.23%        | 1.92%  |

Biến thể chọn mỗi năm (lồng):

|   year | variant            |   selection_avg_net |
|-------:|:-------------------|--------------------:|
|   2020 | ATC D+2 (baseline) |            nan      |
|   2021 | ATC D+2 (baseline) |            nan      |
|   2022 | ATC D+2 (baseline) |            nan      |
|   2023 | tp 2 / sl 2 / +5   |              0.0142 |
|   2025 | tp 2 / sl 2 / +5   |              0.0138 |
|   2026 | tp 2 / sl 2 / +5   |              0.0170 |

## Lệnh từ HGB p>=0.55 (1616 lệnh)

| variant              |   avg_hold_sessions |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   |   final_equity | max_drawdown   | cagr   |
|:---------------------|--------------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|---------------:|:---------------|:-------|
| ATC D+2 (baseline)   |             2       |       1616 | 51.24%     | 0.31%            | 0.10%               | 0.71%              |          1.484 | -40.26%        | 5.11%  |
| lồng (chọn mỗi năm)  |             6.65441 |       1441 | 54.13%     | 0.89%            | 0.56%               | 1.29%              |          1.691 | -39.62%        | 7.85%  |
| tp 3 / sl inf / +5   |             6.64109 |       1616 | 53.90%     | 0.88%            | 0.51%               | 1.28%              |          1.84  | -39.62%        | 7.99%  |
| tp 2 / sl inf / +5   |             6.10334 |       1616 | 55.45%     | 0.82%            | 0.83%               | 1.23%              |          1.783 | -37.78%        | 7.56%  |
| tp 1.5 / sl inf / +5 |             5.66399 |       1616 | 57.80%     | 0.78%            | 1.61%               | 1.18%              |          1.664 | -34.50%        | 6.63%  |
| tp 3 / sl inf / +3   |             4.86572 |       1616 | 52.91%     | 0.74%            | 0.36%               | 1.14%              |          1.973 | -38.96%        | 8.94%  |
| tp 2 / sl inf / +3   |             4.60396 |       1616 | 53.77%     | 0.69%            | 0.49%               | 1.09%              |          1.846 | -38.54%        | 8.04%  |
| tp 1 / sl inf / +5   |             5.01795 |       1616 | 62.31%     | 0.65%            | 2.09%               | 1.05%              |          1.534 | -32.95%        | 5.55%  |
| tp inf / sl 2 / +3   |             4.70792 |       1616 | 51.92%     | 0.64%            | 0.26%               | 1.04%              |          1.75  | -40.49%        | 7.31%  |

Biến thể chọn mỗi năm (lồng):

|   year | variant            |   selection_avg_net |
|-------:|:-------------------|--------------------:|
|   2020 | tp 3 / sl inf / +5 |              0.0071 |
|   2021 | tp 3 / sl inf / +5 |              0.0176 |
|   2022 | tp 3 / sl inf / +5 |              0.0170 |
|   2023 | tp 3 / sl inf / +5 |              0.0058 |
|   2024 | tp 3 / sl inf / +5 |              0.0065 |
|   2025 | tp 3 / sl inf / +5 |              0.0069 |
|   2026 | tp 3 / sl inf / +5 |              0.0103 |

Lý do thoát của biến thể được chọn nhiều nhất: time 86%, tp 11%, tp gap open 2%, tp at D+2 ATC 2%.

## Kết luận

Tính theo vốn bị chiếm (CAGR, đường vốn chia theo số phiên giữ), cắt lỗ theo ATR không cải thiện kết quả ở cả hai nhóm lệnh. Với nhóm HGB ngưỡng lồng, bán ATC D+2 vẫn tốt nhất. Với nhóm rộng HGB p >= 0,55, giữ lâu hơn (tới +3 đến +5 phiên, chốt lời xa, không cắt lỗ) cho CAGR cao hơn, chủ yếu do giữ lâu hơn, và kết quả này dễ bị thiên lệch sống sót thổi phồng. signals.tonight giữ luật bán ATC D+2.
