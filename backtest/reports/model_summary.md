# Mô hình xác suất lãi sau phí ở D+2 (VN30, walk-forward từ 2018)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Danh sách mã là rổ hiện tại áp cho quá khứ (thiên lệch sống sót), giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Nhãn: mua mở cửa phiên sau ngày tín hiệu, bán ATC 2 phiên sau đó, lãi sau phí và thuế > 0.
Mỗi năm kiểm tra Y: huấn luyện trên các dòng có nhãn đã biết trước ngày đầu năm Y, rồi dự đoán năm Y.
Đặc trưng (17): ret_1, ret_5, ret_20, dist_ma5, dist_ma20, dist_ma50, ma20_slope5, rsi14, atr14_pct, vol_ratio20, range_pct, close_pos, gap_open, zero_vol_20, mkt_ret_1, mkt_ret_5, mkt_breadth_ma20.
Tín hiệu mô hình: p >= ngưỡng, tối đa 3 mã mỗi ngày (p cao nhất). Luật mốc tính cùng giai đoạn.
Lưu ý: nhiều ngưỡng được so trên cùng giai đoạn kiểm tra, nên chọn ngưỡng tốt nhất ở đây là lạc quan (thiên lệch chọn lựa); AUC quanh 0,5 đến 0,56 nghĩa là khả năng phân biệt yếu.

## So sánh chiến lược (cùng giai đoạn kiểm tra)

| strategy                  |   n_signals |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   | total_pnl   |   final_equity | max_drawdown   | cagr    |
|:--------------------------|------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|:------------|---------------:|:---------------|:--------|
| logreg p>=0.50 top3       |        2862 |       2838 | 49.22%     | 0.04%            | -0.07%              | 0.44%              | 136 tr      |          0.93  | -61.51%        | -0.80%  |
| hgb p>=0.50 top3          |        4132 |       4109 | 48.89%     | 0.07%            | -0.09%              | 0.47%              | 269 tr      |          0.915 | -54.21%        | -0.99%  |
| logreg p>=0.55 top3       |        1075 |       1065 | 49.95%     | -0.02%           | -0.01%              | 0.39%              | -9 tr       |          0.67  | -53.10%        | -4.45%  |
| hgb p>=0.55 top3          |        2139 |       2126 | 50.71%     | 0.27%            | 0.09%               | 0.67%              | 568 tr      |          1.453 | -40.26%        | 4.27%   |
| logreg p>=0.60 top3       |         356 |        350 | 53.14%     | 0.53%            | 0.74%               | 0.93%              | 188 tr      |          1.097 | -34.62%        | 1.06%   |
| hgb p>=0.60 top3          |        1098 |       1091 | 51.97%     | 0.42%            | 0.28%               | 0.82%              | 451 tr      |          1.454 | -32.23%        | 4.33%   |
| rule ma20_breakout_volume |         752 |        749 | 42.72%     | -0.31%           | -0.53%              | 0.09%              | -229 tr     |          0.463 | -56.00%        | -8.23%  |
| rule rsi_oversold_rebound |         244 |        244 | 41.80%     | -0.25%           | -0.54%              | 0.15%              | -64 tr      |          0.824 | -26.73%        | -2.17%  |
| rule ma5_over_ma20_trend  |         634 |        633 | 48.50%     | 0.09%            | -0.14%              | 0.49%              | 60 tr       |          0.991 | -21.89%        | -0.10%  |
| benchmark_every_session   |       62032 |      61788 | 43.32%     | -0.27%           | -0.40%              | 0.13%              | -16,567 tr  |          0.125 | -89.63%        | -20.74% |

## AUC ngoài mẫu theo năm

|     year |        n |   base_rate |   auc_logreg |   auc_hgb |
|---------:|---------:|------------:|-------------:|----------:|
| 2018.000 | 6328.000 |       0.436 |        0.509 |     0.542 |
| 2019.000 | 6750.000 |       0.409 |        0.521 |     0.512 |
| 2020.000 | 6776.000 |       0.501 |        0.533 |     0.500 |
| 2021.000 | 6926.000 |       0.465 |        0.545 |     0.530 |
| 2022.000 | 6972.000 |       0.414 |        0.562 |     0.554 |
| 2023.000 | 6972.000 |       0.434 |        0.510 |     0.545 |
| 2024.000 | 7000.000 |       0.421 |        0.538 |     0.526 |
| 2025.000 | 7138.000 |       0.441 |        0.553 |     0.536 |
| 2026.000 | 7080.000 |       0.380 |        0.546 |     0.535 |
