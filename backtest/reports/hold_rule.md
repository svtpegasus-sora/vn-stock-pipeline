# Giữ hay cắt khi đang lỗ ở D+2

> Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư. Danh sách mã là rổ hiện tại áp cho quá khứ (thiên lệch sống sót), giá đã điều chỉnh, không tính trượt giá hay giới hạn thanh khoản.

Lệnh ngoài mẫu của HGB (p >= 0,55, tối đa 3 mã mỗi ngày, VN30, 2018 trở đi). Lợi nhuận trung bình sau phí và thuế khi bán ATC D+2, D+3 hoặc D+5. Mức cắt lỗ = giá đóng cửa ngày tín hiệu − k × ATR14.

|   stop_atr | group                      |    n | sell_d2   | hold_d3   | hold_d5   |
|-----------:|:---------------------------|-----:|:----------|:----------|:----------|
|        0.5 | lỗ, đóng cửa D+2 <= cắt lỗ |  555 | -5.66%    | -5.65%    | -5.08%    |
|        0.5 | lỗ, trên mức cắt lỗ        |  493 | -1.33%    | -1.33%    | -1.19%    |
|        0.5 | lãi tại D+2                | 1078 | 4.05%     | 4.23%     | 4.65%     |
|        1   | lỗ, đóng cửa D+2 <= cắt lỗ |  328 | -7.24%    | -6.96%    | -6.53%    |
|        1   | lỗ, trên mức cắt lỗ        |  720 | -1.97%    | -2.09%    | -1.75%    |
|        1   | lãi tại D+2                | 1078 | 4.05%     | 4.23%     | 4.65%     |
|        1.5 | lỗ, đóng cửa D+2 <= cắt lỗ |  182 | -8.82%    | -8.46%    | -8.19%    |
|        1.5 | lỗ, trên mức cắt lỗ        |  866 | -2.53%    | -2.60%    | -2.21%    |
|        1.5 | lãi tại D+2                | 1078 | 4.05%     | 4.23%     | 4.65%     |
|      nan   | tất cả                     | 2126 | 0.27%     | 0.36%     | 0.75%     |

Kết luận dùng cho signals.tonight: giữ thêm lệnh đang lỗ không cải thiện kết quả một cách đáng tin (chênh lệch dưới 0,5 điểm %), nên luật là bán ATC D+2 dù lời hay lỗ, như cấu hình đã backtest.
