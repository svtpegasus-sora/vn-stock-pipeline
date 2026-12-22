# Chốt lời / cắt lỗ theo ATR so với bán ATC D+2 (VN30, 2019+)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Mức từ ngày tín hiệu S: chốt lời = đóng cửa S + tp × ATR14, cắt lỗ = đóng cửa S − sl × ATR14 (inf = không đặt). Ở D+2 chỉ dùng giá ATC (cổ phiếu về buổi chiều, dữ liệu ngày không tách sáng/chiều); từ D+3 xét mở cửa, cao, thấp; chạm cả hai trong một phiên thì coi như cắt lỗ trước. Hết +N phiên sau D+2 thì bán ATC. Lưới gồm nhiều biến thể so trên cùng giai đoạn (lạc quan); dòng 'lồng' chọn biến thể mỗi năm chỉ từ lệnh đã đóng của các năm trước. Đường vốn chia 3 + N phần (N = số phiên giữ thêm tối đa) để giữ lâu hơn không thành dùng đòn bẩy; so sánh công bằng nhất là lợi nhuận mỗi lệnh cùng với số phiên giữ trung bình. Thiên lệch sống sót (rổ VN30 hôm nay) làm việc giữ lâu hơn trông đẹp hơn thực tế.

## Lệnh từ HGB ngưỡng lồng (206 lệnh)

| variant             |   avg_hold_sessions |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   |   final_equity | max_drawdown   | cagr   |
|:--------------------|--------------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|---------------:|:---------------|:-------|
| ATC D+2 (baseline)  |             2       |        206 | 54.85%     | 0.29%            | 0.90%               | 0.69%              |          1.066 | -18.15%        | 0.90%  |
| lồng (chọn mỗi năm) |             3.3369  |        187 | 53.48%     | 0.15%            | 1.56%               | 0.55%              |          1.022 | -7.38%         | 0.36%  |
| tp 2 / sl 1 / +5    |             4.18932 |        206 | 48.54%     | 0.87%            | -0.47%              | 1.27%              |          1.078 | -9.21%         | 1.04%  |
| tp 2 / sl 0.5 / +5  |             3.8301  |        206 | 47.09%     | 0.81%            | -0.75%              | 1.22%              |          1.069 | -8.48%         | 0.93%  |
| tp 3 / sl 1 / +5    |             4.64078 |        206 | 47.09%     | 0.80%            | -1.05%              | 1.20%              |          1.071 | -9.55%         | 0.95%  |
| tp 3 / sl 0.5 / +5  |             4.25728 |        206 | 46.12%     | 0.79%            | -1.03%              | 1.19%              |          1.075 | -9.00%         | 1.01%  |
| tp 2 / sl 1 / +3    |             3.57282 |        206 | 50.97%     | 0.63%            | 0.08%               | 1.03%              |          1.087 | -10.67%        | 1.16%  |
| tp 3 / sl 0.5 / +3  |             3.56311 |        206 | 48.54%     | 0.61%            | -0.34%              | 1.02%              |          1.085 | -10.39%        | 1.15%  |
| tp 2 / sl 0.5 / +3  |             3.34951 |        206 | 49.03%     | 0.61%            | -0.24%              | 1.01%              |          1.077 | -9.89%         | 1.04%  |
| tp inf / sl 1 / +5  |             5.00485 |        206 | 46.60%     | 0.60%            | -1.16%              | 1.00%              |          1.037 | -11.02%        | 0.51%  |

Biến thể chọn mỗi năm (lồng):

|   year | variant            |   selection_avg_net |
|-------:|:-------------------|--------------------:|
|   2020 | ATC D+2 (baseline) |            nan      |
|   2021 | ATC D+2 (baseline) |            nan      |
|   2022 | tp 2 / sl 2 / +5   |              0.0164 |
|   2023 | tp 2 / sl 1 / +5   |              0.0047 |
|   2025 | tp 2 / sl 1 / +5   |              0.0076 |
|   2026 | tp 2 / sl 1 / +5   |              0.0108 |

Lý do thoát của biến thể được chọn nhiều nhất: sl at D+2 ATC 26%, time 22%, tp 18%, sl 17%, tp at D+2 ATC 7%, sl gap open 6%, tp gap open 4%.

## Lệnh từ HGB p>=0.55 (1197 lệnh)

| variant             |   avg_hold_sessions |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   |   final_equity | max_drawdown   | cagr   |
|:--------------------|--------------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|---------------:|:---------------|:-------|
| ATC D+2 (baseline)  |             2       |       1197 | 50.04%     | -0.09%           | 0.00%               | 0.31%              |          0.592 | -48.19%        | -6.38% |
| lồng (chọn mỗi năm) |             5.41193 |       1073 | 48.09%     | 0.18%            | -0.40%              | 0.58%              |          0.91  | -22.84%        | -1.35% |
| tp 2 / sl inf / +5  |             6.14787 |       1197 | 54.64%     | 0.33%            | 0.64%               | 0.73%              |          0.978 | -33.34%        | -0.27% |
| tp 2 / sl 1 / +5    |             4.57143 |       1197 | 47.79%     | 0.30%            | -0.40%              | 0.71%              |          1.005 | -19.81%        | 0.06%  |
| tp 2 / sl 2 / +5    |             5.4152  |       1197 | 52.88%     | 0.30%            | 0.44%               | 0.70%              |          0.982 | -23.12%        | -0.23% |
| tp 3 / sl inf / +5  |             6.68588 |       1197 | 52.80%     | 0.29%            | 0.33%               | 0.69%              |          0.931 | -33.53%        | -0.90% |
| tp inf / sl 1 / +5  |             5.38931 |       1197 | 45.20%     | 0.26%            | -0.86%              | 0.67%              |          0.942 | -23.05%        | -0.75% |
| tp 2 / sl 0.5 / +5  |             3.93985 |       1197 | 41.94%     | 0.26%            | -1.34%              | 0.66%              |          1.022 | -16.55%        | 0.27%  |
| tp inf / sl 2 / +5  |             6.25063 |       1197 | 50.38%     | 0.25%            | 0.06%               | 0.65%              |          0.921 | -24.38%        | -1.03% |
| tp 3 / sl 1 / +5    |             5.08855 |       1197 | 45.70%     | 0.25%            | -0.78%              | 0.65%              |          0.938 | -23.13%        | -0.80% |

Biến thể chọn mỗi năm (lồng):

|   year | variant            |   selection_avg_net |
|-------:|:-------------------|--------------------:|
|   2020 | tp 2 / sl inf / +5 |              0.0019 |
|   2021 | tp inf / sl 1 / +5 |              0.0090 |
|   2022 | tp inf / sl 1 / +5 |              0.0100 |
|   2023 | tp 2 / sl 1 / +5   |              0.0023 |
|   2024 | tp 2 / sl 1 / +5   |              0.0034 |
|   2025 | tp 2 / sl 1 / +5   |              0.0039 |
|   2026 | tp 2 / sl inf / +5 |              0.0050 |

Lý do thoát của biến thể được chọn nhiều nhất: time 27%, sl 21%, tp 21%, sl at D+2 ATC 18%, tp at D+2 ATC 5%, sl gap open 4%, tp gap open 4%.

## Kết luận (sinh từ số liệu)

- HGB ngưỡng lồng: bán ATC D+2 có CAGR 0.90%, sụt giảm lớn nhất -18%; biến thể chọn lồng mỗi năm (không thiên lệch) CAGR 0.36% (kém hơn), sụt giảm -7%, giữ trung bình 3.3 phiên. Biến thể tốt nhất khi đã biết kết quả: tp 2 / sl 1 / +3 (CAGR 1.16%, sụt giảm -11%).
- HGB p>=0.55: bán ATC D+2 có CAGR -6.38%, sụt giảm lớn nhất -48%; biến thể chọn lồng mỗi năm (không thiên lệch) CAGR -1.35% (tốt hơn), sụt giảm -23%, giữ trung bình 5.4 phiên. Biến thể tốt nhất khi đã biết kết quả: tp 2 / sl 1.5 / +3 (CAGR 0.33%, sụt giảm -22%).
