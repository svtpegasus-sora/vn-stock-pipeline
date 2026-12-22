# Giữ hay cắt khi đang lỗ ở D+2

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Lệnh ngoài mẫu của HGB (p >= 0,55, tối đa 3 mã mỗi ngày, VN30, 2018 trở đi). Lợi nhuận trung bình sau phí và thuế khi bán ATC D+2, D+3 hoặc D+5. Mức cắt lỗ = giá đóng cửa ngày tín hiệu − k × ATR14.

|   stop_atr | group                      |    n | sell_d2   | hold_d3   | hold_d5   |
|-----------:|:---------------------------|-----:|:----------|:----------|:----------|
|        0.5 | lỗ, đóng cửa D+2 <= cắt lỗ |  428 | -5.69%    | -5.77%    | -5.53%    |
|        0.5 | lỗ, trên mức cắt lỗ        |  338 | -1.23%    | -1.05%    | -1.18%    |
|        0.5 | lãi tại D+2                |  754 | 3.66%     | 3.78%     | 4.02%     |
|        1   | lỗ, đóng cửa D+2 <= cắt lỗ |  274 | -7.09%    | -7.09%    | -7.01%    |
|        1   | lỗ, trên mức cắt lỗ        |  492 | -1.84%    | -1.79%    | -1.72%    |
|        1   | lãi tại D+2                |  754 | 3.66%     | 3.78%     | 4.02%     |
|        1.5 | lỗ, đóng cửa D+2 <= cắt lỗ |  150 | -8.73%    | -8.58%    | -8.20%    |
|        1.5 | lỗ, trên mức cắt lỗ        |  616 | -2.50%    | -2.49%    | -2.50%    |
|        1.5 | lãi tại D+2                |  754 | 3.66%     | 3.78%     | 4.02%     |
|      nan   | tất cả                     | 1520 | -0.06%    | 0.02%     | 0.17%     |

Kết luận dùng cho signals.tonight: giữ thêm lệnh đang lỗ không cải thiện kết quả một cách đáng tin (chênh lệch dưới 0,5 điểm %), nên luật là bán ATC D+2 dù lời hay lỗ, như cấu hình đã backtest.
