# Chọn ngưỡng bằng walk-forward lồng (VN30_PIT, đánh giá từ 2019)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Mỗi năm Y: ngưỡng được chọn trong [0.45, 0.5, 0.525, 0.55, 0.575, 0.6, 0.625, 0.65, 0.675, 0.7, 0.75] theo lợi nhuận trung bình mỗi lệnh sau phí của các lệnh ngoài mẫu ở các năm trước Y (chỉ lệnh đã bán trước ngày đầu năm Y, tối thiểu 100 lệnh), rồi áp cho Y. Các dòng 'fixed ... (in hindsight)' dùng một ngưỡng cố định chọn khi đã biết kết quả, để so. Dòng '(criterion: total)' chọn theo tổng lợi nhuận thay vì trung bình, chỉ để xem độ bền của cách chọn.

Lưu ý: với HGB, ngưỡng chọn được thường nằm ở biên trên của lưới và số lệnh ít, nên khoảng tin cậy rộng; kết quả từng năm ở bảng dưới.

## So sánh (cùng giai đoạn)

| strategy                                        |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   | total_pnl   |   final_equity | max_drawdown   | cagr    |
|:------------------------------------------------|-----------:|:-----------|:-----------------|:--------------------|:-------------------|:------------|---------------:|:---------------|:--------|
| hgb nested threshold top3                       |        206 | 54.85%     | 0.29%            | 0.90%               | 0.69%              | 60 tr       |          1.066 | -18.15%        | 0.90%   |
| hgb nested threshold top3 (criterion: total)    |        644 | 50.93%     | -0.29%           | 0.08%               | 0.11%              | -182 tr     |          0.688 | -49.72%        | -4.94%  |
| hgb fixed p>=0.50 top3 (in hindsight)           |       2947 | 49.10%     | -0.14%           | -0.08%              | 0.26%              | -396 tr     |          0.6   | -61.14%        | -6.21%  |
| hgb fixed p>=0.55 top3 (in hindsight)           |       1197 | 50.04%     | -0.09%           | 0.00%               | 0.31%              | -104 tr     |          0.592 | -48.19%        | -6.38%  |
| hgb fixed p>=0.60 top3 (in hindsight)           |        480 | 51.04%     | -0.20%           | 0.07%               | 0.20%              | -91 tr      |          0.737 | -41.65%        | -3.81%  |
| logreg nested threshold top3                    |        251 | 45.82%     | -1.23%           | -0.69%              | -0.84%             | -296 tr     |          0.546 | -45.67%        | -7.51%  |
| logreg nested threshold top3 (criterion: total) |        251 | 45.82%     | -1.23%           | -0.69%              | -0.84%             | -296 tr     |          0.546 | -45.67%        | -7.51%  |
| logreg fixed p>=0.50 top3 (in hindsight)        |       1927 | 47.43%     | -0.41%           | -0.32%              | -0.01%             | -762 tr     |          0.341 | -67.99%        | -12.64% |
| logreg fixed p>=0.55 top3 (in hindsight)        |        609 | 45.98%     | -0.77%           | -0.67%              | -0.38%             | -451 tr     |          0.338 | -66.53%        | -12.98% |
| logreg fixed p>=0.60 top3 (in hindsight)        |        193 | 49.22%     | -0.95%           | -0.40%              | -0.55%             | -173 tr     |          0.695 | -40.22%        | -4.84%  |
| rule ma20_breakout_volume                       |        707 | 38.76%     | -0.47%           | -0.82%              | -0.07%             | -331 tr     |          0.399 | -61.49%        | -10.94% |
| rule rsi_oversold_rebound                       |        244 | 40.57%     | -0.18%           | -0.58%              | 0.22%              | -46 tr      |          0.882 | -23.31%        | -1.57%  |
| rule ma5_over_ma20_trend                        |        628 | 47.13%     | -0.06%           | -0.23%              | 0.35%              | -34 tr      |          0.799 | -25.39%        | -2.78%  |
| benchmark_every_session                         |      59460 | 42.87%     | -0.34%           | -0.40%              | 0.06%              | -19,480 tr  |          0.102 | -90.17%        | -24.95% |

## Ngưỡng được chọn mỗi năm

|   year |   hgb |   hgb (total) |   logreg |   logreg (total) |
|-------:|------:|--------------:|---------:|-----------------:|
|   2019 | 0.625 |         0.600 |    0.550 |            0.550 |
|   2020 | 0.650 |         0.600 |    0.550 |            0.550 |
|   2021 | 0.675 |         0.600 |    0.575 |            0.575 |
|   2022 | 0.675 |         0.525 |    0.600 |            0.600 |
|   2023 | 0.700 |         0.650 |    0.600 |            0.600 |
|   2024 | 0.700 |         0.650 |    0.600 |            0.600 |
|   2025 | 0.700 |         0.650 |    0.600 |            0.600 |
|   2026 | 0.700 |         0.650 |    0.600 |            0.600 |

## HGB ngưỡng lồng: theo năm

|   year |   n | win_rate   | avg_net   |
|-------:|----:|:-----------|:----------|
|   2019 |  19 | 47.37%     | -0.86%    |
|   2020 |  78 | 60.26%     | 0.92%     |
|   2021 |  22 | 68.18%     | 1.07%     |
|   2022 |  61 | 47.54%     | -0.91%    |
|   2023 |   6 | 50.00%     | 2.97%     |
|   2025 |  15 | 66.67%     | 3.65%     |
|   2026 |   5 | 0.00%      | -7.43%    |

Đọc kết quả: phần lớn lệnh rơi vào vài năm; khi ngưỡng lên cao, những năm sau gần như không có tín hiệu. Lợi nhuận trung bình cao vì thế dựa trên ít lệnh và không đều theo thời gian.
