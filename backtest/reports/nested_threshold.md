# Chọn ngưỡng bằng walk-forward lồng (VN30, đánh giá từ 2019)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Danh sách mã là rổ hiện tại áp cho quá khứ (thiên lệch sống sót), giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Mỗi năm Y: ngưỡng được chọn trong [0.45, 0.5, 0.525, 0.55, 0.575, 0.6, 0.625, 0.65, 0.675, 0.7, 0.75] theo lợi nhuận trung bình mỗi lệnh sau phí của các lệnh ngoài mẫu ở các năm trước Y (chỉ lệnh đã bán trước ngày đầu năm Y, tối thiểu 100 lệnh), rồi áp cho Y. Các dòng 'fixed ... (in hindsight)' dùng một ngưỡng cố định chọn khi đã biết kết quả, để so. Dòng '(criterion: total)' chọn theo tổng lợi nhuận thay vì trung bình, chỉ để xem độ bền của cách chọn.

Lưu ý: với HGB, ngưỡng chọn được thường nằm ở biên trên của lưới và số lệnh ít, nên khoảng tin cậy rộng; kết quả từng năm ở bảng dưới.

## So sánh (cùng giai đoạn)

| strategy                                        |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   | total_pnl   |   final_equity | max_drawdown   | cagr    |
|:------------------------------------------------|-----------:|:-----------|:-----------------|:--------------------|:-------------------|:------------|---------------:|:---------------|:--------|
| hgb nested threshold top3                       |        217 | 59.45%     | 1.28%            | 1.23%               | 1.68%              | 273 tr      |          1.323 | -21.04%        | 3.98%   |
| hgb nested threshold top3 (criterion: total)    |       1248 | 51.20%     | 0.24%            | 0.11%               | 0.65%              | 301 tr      |          1.187 | -40.26%        | 2.19%   |
| hgb fixed p>=0.50 top3 (in hindsight)           |       3490 | 49.14%     | 0.06%            | -0.07%              | 0.46%              | 210 tr      |          0.916 | -54.21%        | -1.10%  |
| hgb fixed p>=0.55 top3 (in hindsight)           |       1616 | 51.24%     | 0.31%            | 0.10%               | 0.71%              | 499 tr      |          1.484 | -40.26%        | 5.11%   |
| hgb fixed p>=0.60 top3 (in hindsight)           |        722 | 52.91%     | 0.44%            | 0.42%               | 0.84%              | 313 tr      |          1.243 | -32.23%        | 2.82%   |
| logreg nested threshold top3                    |        244 | 54.10%     | 0.89%            | 0.82%               | 1.29%              | 217 tr      |          1.055 | -24.05%        | 0.82%   |
| logreg nested threshold top3 (criterion: total) |       1735 | 47.61%     | -0.27%           | -0.23%              | 0.13%              | -456 tr     |          0.437 | -72.79%        | -11.77% |
| logreg fixed p>=0.50 top3 (in hindsight)        |       2336 | 49.32%     | 0.02%            | -0.05%              | 0.42%              | 64 tr       |          0.979 | -61.51%        | -0.27%  |
| logreg fixed p>=0.55 top3 (in hindsight)        |        818 | 50.24%     | -0.10%           | 0.13%               | 0.30%              | -70 tr      |          0.65  | -53.10%        | -5.53%  |
| logreg fixed p>=0.60 top3 (in hindsight)        |        269 | 52.04%     | 0.30%            | 0.61%               | 0.70%              | 86 tr       |          0.922 | -34.62%        | -1.23%  |
| rule ma20_breakout_volume                       |        669 | 41.26%     | -0.36%           | -0.70%              | 0.04%              | -240 tr     |          0.481 | -52.77%        | -8.80%  |
| rule rsi_oversold_rebound                       |        233 | 41.63%     | -0.24%           | -0.56%              | 0.16%              | -57 tr      |          0.843 | -26.51%        | -2.13%  |
| rule ma5_over_ma20_trend                        |        575 | 48.35%     | 0.08%            | -0.18%              | 0.48%              | 44 tr       |          0.98  | -19.69%        | -0.25%  |
| benchmark_every_session                         |      55483 | 43.29%     | -0.26%           | -0.40%              | 0.14%              | -14,156 tr  |          0.169 | -84.15%        | -19.98% |

## Ngưỡng được chọn mỗi năm

|   year |   hgb |   hgb (total) |   logreg |   logreg (total) |
|-------:|------:|--------------:|---------:|-----------------:|
|   2019 | 0.700 |         0.625 |    0.575 |            0.575 |
|   2020 | 0.700 |         0.625 |    0.575 |            0.575 |
|   2021 | 0.700 |         0.550 |    0.600 |            0.450 |
|   2022 | 0.700 |         0.550 |    0.600 |            0.450 |
|   2023 | 0.750 |         0.575 |    0.625 |            0.575 |
|   2024 | 0.750 |         0.550 |    0.625 |            0.575 |
|   2025 | 0.750 |         0.550 |    0.625 |            0.575 |
|   2026 | 0.750 |         0.550 |    0.625 |            0.575 |

## HGB ngưỡng lồng: theo năm

|   year |   n | win_rate   | avg_net   |
|-------:|----:|:-----------|:----------|
|   2019 |   3 | 66.67%     | 0.85%     |
|   2020 |  66 | 63.64%     | 2.21%     |
|   2021 |  28 | 60.71%     | 1.54%     |
|   2022 | 112 | 55.36%     | 0.17%     |
|   2023 |   1 | 0.00%      | -1.91%    |
|   2025 |   4 | 100.00%    | 17.28%    |
|   2026 |   3 | 66.67%     | -0.28%    |

Đọc kết quả: phần lớn lệnh rơi vào vài năm; khi ngưỡng lên cao, những năm sau gần như không có tín hiệu. Lợi nhuận trung bình cao vì thế dựa trên ít lệnh và không đều theo thời gian.
