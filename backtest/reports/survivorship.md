# Thiên lệch sống sót: rổ VN30 hôm nay vs VN30 theo thời gian (tín hiệu từ 2019)

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

VN30: 30 mã của rổ hôm nay áp cho cả quá khứ. VN30_PIT: chỉ tín hiệu và dòng huấn luyện khi mã thuộc rổ vào ngày tín hiệu (lịch sử rổ từ thông báo HOSE, gồm mã đã rời rổ hoặc rời sàn). Cùng mã nguồn, giai đoạn và phí.

|                                              |   n_symbols |   n_trades | win_rate   | avg_net_return   | max_drawdown   | cagr    |
|:---------------------------------------------|------------:|-----------:|:-----------|:-----------------|:---------------|:--------|
| ('benchmark_every_session', 'VN30')          |          30 |      55513 | 43.27%     | -0.26%           | -84.29%        | -20.07% |
| ('benchmark_every_session', 'VN30_PIT')      |          71 |      59460 | 42.87%     | -0.34%           | -90.17%        | -24.95% |
| ('hgb nested threshold top3', 'VN30')        |          30 |        217 | 59.45%     | 1.28%            | -21.04%        | 3.98%   |
| ('hgb nested threshold top3', 'VN30_PIT')    |          71 |        206 | 54.85%     | 0.29%            | -18.15%        | 0.90%   |
| ('hgb p>=0.55 top3', 'VN30')                 |          30 |       1616 | 51.24%     | 0.31%            | -40.26%        | 5.11%   |
| ('hgb p>=0.55 top3', 'VN30_PIT')             |          71 |       1197 | 50.04%     | -0.09%           | -48.19%        | -6.38%  |
| ('logreg nested threshold top3', 'VN30')     |          30 |        244 | 54.10%     | 0.89%            | -24.05%        | 0.82%   |
| ('logreg nested threshold top3', 'VN30_PIT') |          71 |        251 | 45.82%     | -1.23%           | -45.67%        | -7.51%  |
| ('rule ma20_breakout_volume', 'VN30')        |          30 |        670 | 41.19%     | -0.36%           | -53.15%        | -8.89%  |
| ('rule ma20_breakout_volume', 'VN30_PIT')    |          71 |        707 | 38.76%     | -0.47%           | -61.49%        | -10.94% |
| ('rule ma5_over_ma20_trend', 'VN30')         |          30 |        575 | 48.35%     | 0.08%            | -19.69%        | -0.25%  |
| ('rule ma5_over_ma20_trend', 'VN30_PIT')     |          71 |        628 | 47.13%     | -0.06%           | -25.39%        | -2.78%  |

## Lợi nhuận trung bình mỗi lệnh: chênh lệch do thiên lệch sống sót

| strategy                     |    VN30 |   VN30_PIT |   diff |
|:-----------------------------|--------:|-----------:|-------:|
| benchmark_every_session      | -0.0026 |    -0.0034 | 0.0007 |
| hgb nested threshold top3    |  0.0128 |     0.0029 | 0.0099 |
| hgb p>=0.55 top3             |  0.0031 |    -0.0009 | 0.0040 |
| logreg nested threshold top3 |  0.0089 |    -0.0123 | 0.0212 |
| rule ma20_breakout_volume    | -0.0036 |    -0.0047 | 0.0011 |
| rule ma5_over_ma20_trend     |  0.0008 |    -0.0006 | 0.0013 |
