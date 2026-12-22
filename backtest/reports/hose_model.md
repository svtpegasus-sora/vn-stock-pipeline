# Huấn luyện trên HOSE, tín hiệu cho VN30 (đánh giá từ 2019)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Danh sách mã là rổ hiện tại áp cho quá khứ (thiên lệch sống sót), giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Lọc thanh khoản cho dòng huấn luyện HOSE: giá trị giao dịch trung bình 20 phiên >= 10 tỉ đồng, giá >= 5,000 đồng, không có phiên khối lượng 0 trong 20 phiên (28% số dòng từ 2019 đạt). Cả hai mô hình được chấm trên cùng các dòng VN30; đặc trưng thị trường tính trên các mã HOSE đạt thanh khoản. 'nested' là ngưỡng chọn lồng (không thiên lệch chọn ngưỡng); 'fixed' là ngưỡng cố định chọn khi đã biết kết quả. Danh sách HOSE là các mã còn niêm yết hôm nay (thiên lệch sống sót).

## Kết quả trên VN30

|                                                 |   train_rows_last_year |   n_trades | win_rate   | avg_net_return   | median_net_return   | avg_gross_return   |   final_equity | max_drawdown   | cagr   |
|:------------------------------------------------|-----------------------:|-----------:|:-----------|:-----------------|:--------------------|:-------------------|---------------:|:---------------|:-------|
| ('vn30', 'hgb', 'nested')                       |                  66765 |        306 | 56.21%     | 1.10%            | 1.03%               | 1.50%              |          1.613 | -22.16%        | 6.52%  |
| ('vn30', 'hgb', 'fixed 0.50 (in hindsight)')    |                  66765 |       3596 | 48.78%     | 0.05%            | -0.12%              | 0.45%              |          0.984 | -51.85%        | -0.20% |
| ('vn30', 'hgb', 'fixed 0.55 (in hindsight)')    |                  66765 |       1788 | 49.44%     | 0.10%            | -0.05%              | 0.51%              |          0.982 | -48.84%        | -0.23% |
| ('vn30', 'hgb', 'fixed 0.60 (in hindsight)')    |                  66765 |        879 | 51.42%     | 0.31%            | 0.20%               | 0.71%              |          1.085 | -32.79%        | 1.06%  |
| ('vn30', 'logreg', 'nested')                    |                  66765 |        184 | 59.24%     | 1.31%            | 1.50%               | 1.72%              |          1.533 | -22.87%        | 6.72%  |
| ('vn30', 'logreg', 'fixed 0.50 (in hindsight)') |                  66765 |       2247 | 48.87%     | -0.03%           | -0.14%              | 0.38%              |          0.72  | -60.84%        | -4.06% |
| ('vn30', 'logreg', 'fixed 0.55 (in hindsight)') |                  66765 |        803 | 49.81%     | -0.09%           | -0.01%              | 0.31%              |          0.594 | -58.94%        | -6.47% |
| ('vn30', 'logreg', 'fixed 0.60 (in hindsight)') |                  66765 |        261 | 55.56%     | 0.78%            | 1.10%               | 1.18%              |          1.204 | -33.41%        | 2.86%  |
| ('hose', 'hgb', 'nested')                       |                 210797 |        304 | 56.25%     | 0.70%            | 0.85%               | 1.11%              |          1.305 | -16.99%        | 4.34%  |
| ('hose', 'hgb', 'fixed 0.50 (in hindsight)')    |                 210797 |       2709 | 49.69%     | 0.03%            | -0.02%              | 0.43%              |          1.028 | -52.29%        | 0.34%  |
| ('hose', 'hgb', 'fixed 0.55 (in hindsight)')    |                 210797 |       1356 | 50.52%     | 0.08%            | 0.06%               | 0.48%              |          0.884 | -48.10%        | -1.54% |
| ('hose', 'hgb', 'fixed 0.60 (in hindsight)')    |                 210797 |        652 | 54.60%     | 0.44%            | 0.52%               | 0.85%              |          1.466 | -27.71%        | 5.19%  |
| ('hose', 'logreg', 'nested')                    |                 210797 |        413 | 53.03%     | 0.47%            | 0.50%               | 0.87%              |          1.415 | -33.22%        | 4.89%  |
| ('hose', 'logreg', 'fixed 0.50 (in hindsight)') |                 210797 |       1667 | 48.47%     | -0.10%           | -0.19%              | 0.30%              |          0.784 | -54.39%        | -3.01% |
| ('hose', 'logreg', 'fixed 0.55 (in hindsight)') |                 210797 |        447 | 50.34%     | 0.14%            | 0.06%               | 0.54%              |          0.854 | -33.22%        | -2.01% |
| ('hose', 'logreg', 'fixed 0.60 (in hindsight)') |                 210797 |        109 | 66.06%     | 3.00%            | 3.05%               | 3.41%              |          1.691 | -14.39%        | 9.02%  |

## AUC ngoài mẫu trên VN30 theo năm

|   year |   auc_hgb_hose |   auc_hgb_vn30 |   auc_logreg_hose |   auc_logreg_vn30 |
|-------:|---------------:|---------------:|------------------:|------------------:|
|   2019 |          0.500 |          0.505 |             0.522 |             0.522 |
|   2020 |          0.540 |          0.521 |             0.515 |             0.529 |
|   2021 |          0.526 |          0.502 |             0.545 |             0.549 |
|   2022 |          0.521 |          0.530 |             0.560 |             0.563 |
|   2023 |          0.535 |          0.521 |             0.505 |             0.509 |
|   2024 |          0.539 |          0.525 |             0.538 |             0.538 |
|   2025 |          0.537 |          0.542 |             0.530 |             0.549 |
|   2026 |          0.565 |          0.526 |             0.557 |             0.546 |

AUC trung bình các năm: auc_hgb_hose 0.533, auc_hgb_vn30 0.521, auc_logreg_hose 0.534, auc_logreg_vn30 0.538.
