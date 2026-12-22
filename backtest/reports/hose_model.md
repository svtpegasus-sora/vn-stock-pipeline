# Huấn luyện trên HOSE, tín hiệu cho VN30 (đánh giá từ 2019)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Lọc thanh khoản cho dòng huấn luyện HOSE: giá trị giao dịch trung bình 20 phiên >= 10 tỉ đồng, giá >= 5,000 đồng, không có phiên khối lượng 0 trong 20 phiên (28% số dòng từ 2019 đạt). Cả hai mô hình được chấm trên cùng các dòng VN30; đặc trưng thị trường tính trên các mã HOSE đạt thanh khoản. 'nested' là ngưỡng chọn lồng (không thiên lệch chọn ngưỡng); 'fixed' là ngưỡng cố định chọn khi đã biết kết quả. Dòng VN30 là VN30 theo thời gian (thuộc rổ vào ngày tín hiệu). Tập huấn luyện HOSE là các mã còn niêm yết hôm nay cộng các mã từng thuộc VN30 (phần HOSE vẫn có thiên lệch sống sót).

## Kết quả trên VN30

|                                                 |   train_rows_last_year |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   |   final_equity | max_drawdown   | cagr    |
|:------------------------------------------------|-----------------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|---------------:|:---------------|:--------|
| ('vn30', 'hgb', 'nested')                       |                  81720 |        265 | 56.60%     | 0.83%            | 0.88%               | 1.24%              |          1.257 | -19.64%        | 3.42%   |
| ('vn30', 'hgb', 'fixed 0.50 (in hindsight)')    |                  81720 |       2832 | 48.94%     | -0.09%           | -0.13%              | 0.31%              |          0.529 | -56.87%        | -7.68%  |
| ('vn30', 'hgb', 'fixed 0.55 (in hindsight)')    |                  81720 |       1362 | 53.23%     | 0.17%            | 0.22%               | 0.57%              |          1.102 | -29.03%        | 1.24%   |
| ('vn30', 'hgb', 'fixed 0.60 (in hindsight)')    |                  81720 |        674 | 53.56%     | 0.46%            | 0.35%               | 0.86%              |          1.23  | -24.27%        | 2.65%   |
| ('vn30', 'logreg', 'nested')                    |                  81720 |        324 | 47.22%     | -0.74%           | -0.40%              | -0.34%             |          0.727 | -35.95%        | -4.02%  |
| ('vn30', 'logreg', 'fixed 0.50 (in hindsight)') |                  81720 |       1844 | 47.51%     | -0.43%           | -0.28%              | -0.03%             |          0.311 | -70.04%        | -13.65% |
| ('vn30', 'logreg', 'fixed 0.55 (in hindsight)') |                  81720 |        595 | 46.89%     | -0.76%           | -0.40%              | -0.36%             |          0.352 | -65.41%        | -12.54% |
| ('vn30', 'logreg', 'fixed 0.60 (in hindsight)') |                  81720 |        206 | 50.00%     | -0.73%           | -0.16%              | -0.33%             |          0.901 | -33.78%        | -1.41%  |
| ('hose', 'hgb', 'nested')                       |                 216072 |        220 | 57.27%     | 1.14%            | 1.04%               | 1.55%              |          1.281 | -12.52%        | 4.53%   |
| ('hose', 'hgb', 'fixed 0.50 (in hindsight)')    |                 216072 |       2651 | 50.25%     | 0.11%            | 0.02%               | 0.51%              |          1.321 | -36.56%        | 3.56%   |
| ('hose', 'hgb', 'fixed 0.55 (in hindsight)')    |                 216072 |       1310 | 52.29%     | 0.33%            | 0.18%               | 0.74%              |          2.133 | -23.11%        | 10.03%  |
| ('hose', 'hgb', 'fixed 0.60 (in hindsight)')    |                 216072 |        658 | 52.89%     | 0.47%            | 0.18%               | 0.87%              |          1.454 | -17.21%        | 4.85%   |
| ('hose', 'logreg', 'nested')                    |                 216072 |        357 | 50.98%     | -0.03%           | 0.16%               | 0.37%              |          1.124 | -20.88%        | 1.60%   |
| ('hose', 'logreg', 'fixed 0.50 (in hindsight)') |                 216072 |       1464 | 47.68%     | -0.29%           | -0.21%              | 0.11%              |          0.625 | -52.02%        | -5.73%  |
| ('hose', 'logreg', 'fixed 0.55 (in hindsight)') |                 216072 |        366 | 48.91%     | -0.35%           | -0.08%              | 0.05%              |          0.792 | -30.39%        | -3.43%  |
| ('hose', 'logreg', 'fixed 0.60 (in hindsight)') |                 216072 |         88 | 51.14%     | -0.11%           | 0.05%               | 0.29%              |          0.854 | -16.14%        | -2.58%  |

## AUC ngoài mẫu trên VN30 theo năm

|   year |   auc_hgb_hose |   auc_hgb_vn30 |   auc_logreg_hose |   auc_logreg_vn30 |
|-------:|---------------:|---------------:|------------------:|------------------:|
|   2019 |          0.521 |          0.530 |             0.520 |             0.522 |
|   2020 |          0.556 |          0.544 |             0.517 |             0.524 |
|   2021 |          0.526 |          0.504 |             0.537 |             0.556 |
|   2022 |          0.507 |          0.527 |             0.555 |             0.545 |
|   2023 |          0.546 |          0.534 |             0.508 |             0.536 |
|   2024 |          0.532 |          0.523 |             0.537 |             0.543 |
|   2025 |          0.532 |          0.548 |             0.530 |             0.539 |
|   2026 |          0.563 |          0.535 |             0.556 |             0.549 |

AUC trung bình các năm: auc_hgb_hose 0.535, auc_hgb_vn30 0.530, auc_logreg_hose 0.532, auc_logreg_vn30 0.539.
