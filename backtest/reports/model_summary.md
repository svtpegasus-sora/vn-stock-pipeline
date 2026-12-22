# Mô hình xác suất lãi sau phí ở D+2 (VN30_PIT, walk-forward từ 2018)

Vũ trụ: VN30 theo thời gian (chỉ tín hiệu khi mã thuộc rổ vào ngày tín hiệu, theo lịch sử rổ từ thông báo HOSE; gồm cả mã đã rời rổ hoặc rời sàn), giảm thiên lệch sống sót.

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Nhãn: mua mở cửa phiên sau ngày tín hiệu, bán ATC 2 phiên sau đó, lãi sau phí và thuế > 0.
Mỗi năm kiểm tra Y: huấn luyện trên các dòng có nhãn đã biết trước ngày đầu năm Y, rồi dự đoán năm Y.
Đặc trưng (17): ret_1, ret_5, ret_20, dist_ma5, dist_ma20, dist_ma50, ma20_slope5, rsi14, atr14_pct, vol_ratio20, range_pct, close_pos, gap_open, zero_vol_20, mkt_ret_1, mkt_ret_5, mkt_breadth_ma20.
Tín hiệu mô hình: p >= ngưỡng, tối đa 3 mã mỗi ngày (p cao nhất). Luật mốc tính cùng giai đoạn.
Lưu ý: nhiều ngưỡng được so trên cùng giai đoạn kiểm tra, nên chọn ngưỡng tốt nhất ở đây là lạc quan (thiên lệch chọn lựa); AUC quanh 0,5 đến 0,56 nghĩa là khả năng phân biệt yếu.

## So sánh chiến lược (cùng giai đoạn kiểm tra)

| strategy                  |   n_signals |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   | total_pnl   |   final_equity | max_drawdown   | cagr    |
|:--------------------------|------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|:------------|---------------:|:---------------|:--------|
| logreg p>=0.50 top3       |        2250 |       2230 | 47.35%     | -0.44%           | -0.40%              | -0.04%             | -949 tr     |          0.241 | -76.86%        | -14.66% |
| hgb p>=0.50 top3          |        3498 |       3481 | 48.89%     | -0.14%           | -0.09%              | 0.26%              | -467 tr     |          0.496 | -60.86%        | -7.54%  |
| logreg p>=0.55 top3       |         736 |        730 | 47.81%     | -0.61%           | -0.40%              | -0.21%             | -421 tr     |          0.309 | -72.91%        | -12.55% |
| hgb p>=0.55 top3          |        1532 |       1521 | 49.57%     | -0.07%           | -0.04%              | 0.34%              | -92 tr      |          0.535 | -51.49%        | -6.74%  |
| logreg p>=0.60 top3       |         247 |        242 | 50.83%     | -0.53%           | 0.09%               | -0.13%             | -119 tr     |          0.692 | -40.22%        | -4.16%  |
| hgb p>=0.60 top3          |         665 |        659 | 51.44%     | -0.01%           | 0.25%               | 0.39%              | -0 tr       |          0.821 | -41.65%        | -2.21%  |
| rule ma20_breakout_volume |         803 |        799 | 39.17%     | -0.49%           | -0.81%              | -0.09%             | -390 tr     |          0.329 | -67.80%        | -11.66% |
| rule rsi_oversold_rebound |         261 |        259 | 41.31%     | -0.13%           | -0.56%              | 0.27%              | -36 tr      |          0.909 | -23.31%        | -1.07%  |
| rule ma5_over_ma20_trend  |         692 |        691 | 46.74%     | -0.03%           | -0.24%              | 0.37%              | -21 tr      |          0.769 | -31.21%        | -2.90%  |
| benchmark_every_session   |       67110 |      66883 | 42.89%     | -0.36%           | -0.40%              | 0.04%              | -23,335 tr  |          0.065 | -93.84%        | -26.29% |

## AUC ngoài mẫu theo năm

|     year |        n |   base_rate |   auc_logreg |   auc_hgb |
|---------:|---------:|------------:|-------------:|----------:|
| 2018.000 | 7440.000 |       0.430 |        0.517 |     0.532 |
| 2019.000 | 7500.000 |       0.416 |        0.518 |     0.507 |
| 2020.000 | 7560.000 |       0.485 |        0.537 |     0.524 |
| 2021.000 | 7500.000 |       0.464 |        0.561 |     0.531 |
| 2022.000 | 7470.000 |       0.411 |        0.545 |     0.509 |
| 2023.000 | 7470.000 |       0.425 |        0.541 |     0.520 |
| 2024.000 | 7500.000 |       0.408 |        0.548 |     0.564 |
| 2025.000 | 7470.000 |       0.441 |        0.544 |     0.525 |
| 2026.000 | 7110.000 |       0.377 |        0.551 |     0.558 |
