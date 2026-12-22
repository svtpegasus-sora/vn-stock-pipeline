"""Response models. Descriptions are in Vietnamese: they are what readers see in the Swagger page (/docs)."""
from __future__ import annotations

import datetime as dt
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(Model, Generic[T]):
    items: list[T] = Field(description="Các dòng của trang này.")
    page: int = Field(description="Số trang hiện tại, bắt đầu từ 1.")
    page_size: int = Field(description="Số dòng tối đa mỗi trang.")
    total: int = Field(description="Tổng số dòng khớp điều kiện lọc (mọi trang).")
    total_pages: int = Field(description="Tổng số trang.")


class ErrorBody(Model):
    code: str = Field(description="Mã lỗi ngắn, cố định, để chương trình xử lý (ví dụ `symbol_not_found`).")
    message: str = Field(description="Giải thích bằng tiếng Việt.")
    details: list | dict | None = Field(None, description="Chi tiết thêm, ví dụ tham số nào sai.")


class Error(Model):
    error: ErrorBody


class Health(Model):
    status: str = Field(description="`ok` khi có dữ liệu; `no_data` khi chưa chạy `python -m app.export`.")
    last_session: dt.date | None = Field(None, description="Phiên giao dịch mới nhất có trong dữ liệu.")
    exported_at: dt.datetime | None = Field(None, description="Lúc bản trích dữ liệu được ghi (UTC).")


class Freshness(Model):
    last_session: dt.date = Field(description="Phiên giao dịch mới nhất có trong dữ liệu.")
    last_ingested_at: dt.datetime | None = Field(None, description="Lần cuối tải giá từ nguồn (giờ Việt Nam).")
    exported_at: dt.datetime = Field(description="Lúc bản trích cho dashboard và API được ghi (UTC).")
    warehouse_modified: dt.datetime | None = Field(None, description="Lần cuối kho DuckDB thay đổi (UTC).")
    n_symbols: int = Field(description="Số mã có dữ liệu giá.")
    n_price_rows: int = Field(description="Tổng số dòng giá (mã × phiên).")


class Symbol(Model):
    symbol: str = Field(description="Mã chứng khoán, ví dụ `FPT`.")
    in_vn30: bool = Field(description="Hiện đang thuộc rổ VN30 (30 mã lớn, thanh khoản cao nhất).")
    ever_in_vn30: bool = Field(description="Đã từng thuộc rổ VN30.")
    in_hose: bool = Field(description="Còn niêm yết trên sàn HOSE.")
    first_date: dt.date = Field(description="Phiên đầu tiên có giá.")
    last_date: dt.date = Field(description="Phiên gần nhất có giá.")
    n_sessions: int = Field(description="Số phiên có giá.")
    last_close: float | None = Field(None, description="Giá đóng cửa gần nhất (đồng, đã điều chỉnh cổ tức và chia tách).")


class Price(Model):
    trade_date: dt.date = Field(description="Ngày giao dịch.")
    open: float = Field(description="Giá mở cửa (đồng, đã điều chỉnh).")
    high: float = Field(description="Giá cao nhất trong phiên.")
    low: float = Field(description="Giá thấp nhất trong phiên.")
    close: float = Field(description="Giá đóng cửa.")
    volume: int = Field(description="Khối lượng cổ phiếu khớp lệnh.")
    pct_change: float | None = Field(None, description="Thay đổi so với phiên trước (0,01 = 1%).")
    ma20: float | None = Field(None, description="Trung bình giá đóng cửa 20 phiên.")
    ma50: float | None = Field(None, description="Trung bình giá đóng cửa 50 phiên.")
    rsi14: float | None = Field(None, description="RSI 14 phiên (0-100): trên 70 là tăng nóng, dưới 30 là giảm mạnh.")
    is_zero_volume: bool = Field(description="Phiên không có giao dịch.")
    is_extreme_move: bool = Field(description="Biến động bất thường, nghi lỗi dữ liệu (nên bỏ qua khi phân tích).")


class Vn30Member(Model):
    symbol: str = Field(description="Mã chứng khoán.")
    valid_from: dt.date = Field(description="Ngày bắt đầu thuộc rổ VN30 (lần này).")
    valid_to: dt.date | None = Field(None, description="Ngày rời rổ; trống nếu vẫn còn trong rổ.")


class Vn30(Model):
    date: dt.date = Field(description="Ngày được hỏi.")
    n_members: int = Field(description="Số mã trong rổ vào ngày đó (thường là 30).")
    members: list[Vn30Member]


class MarketDay(Model):
    trade_date: dt.date = Field(description="Ngày giao dịch.")
    vn30_change: float | None = Field(None, description="Thay đổi trung bình của các mã VN30 (mỗi mã nặng như nhau).")
    vn30_index: float | None = Field(None, description="Chỉ số VN30 tự tính, 100 = phiên đầu tiên có dữ liệu.")
    hose_change: float | None = Field(None, description="Thay đổi trung bình toàn sàn HOSE; trống nếu ngày đó thiếu dữ liệu.")
    n_up: int = Field(description="Số mã tăng giá trên HOSE.")
    n_down: int = Field(description="Số mã giảm giá.")
    n_flat: int = Field(description="Số mã đứng giá.")
    value_traded: float | None = Field(None, description="Tổng giá trị giao dịch (đồng).")
    hose_complete: bool = Field(description="Ngày đó đã có giá của gần đủ các mã HOSE.")


class SignalRow(Model):
    signal_date: dt.date = Field(description="Ngày tính tín hiệu (dùng dữ liệu đến hết ngày này).")
    symbol: str = Field(description="Mã chứng khoán.")
    rank: int = Field(description="Thứ hạng theo xác suất, 1 = cao nhất.")
    probability: float = Field(description="Xác suất có lãi sau phí mà mô hình ước tính (0-1).")
    is_signal: bool = Field(description="Đủ điều kiện mua: xác suất đạt ngưỡng và nằm trong số mã tốt nhất.")
    ref_price: float | None = Field(None, description="Giá đóng cửa ngày tín hiệu (đồng).")
    max_entry_price: float | None = Field(None, description="Chỉ với mã đạt: không mua nếu giá mở cửa phiên tới từ mức này "
                                                            "trở lên (sát giá trần).")
    take_profit: float | None = Field(None, description="Chỉ với mã đạt: mức chốt lời tham khảo (giá đóng cửa + ATR14), chưa dùng.")
    stop_loss: float | None = Field(None, description="Chỉ với mã đạt: mức cắt lỗ tham khảo (giá đóng cửa − ATR14), chưa dùng.")
    hold_rule: str | None = Field(None, description="Chỉ với mã đạt: luật mua bán ghi bằng lời, với giá của chính mã này.")


class Signals(Model):
    signal_date: dt.date = Field(description="Ngày tính tín hiệu.")
    model: str = Field(description="Tên mô hình đã tạo tín hiệu ngày này.")
    training_set: str = Field(description="Mô hình học trên `HOSE` (các mã HOSE thanh khoản tốt) hay `VN30`.")
    config_in_use: str | None = Field(None, description="Cấu hình đang dùng hiện nay theo backtest (`B: HOSE` hoặc `A: VN30`).")
    matches_config_in_use: bool | None = Field(None, description="`false` khi tín hiệu ngày này được tạo bằng cấu hình cũ.")
    threshold: float = Field(description="Ngưỡng xác suất tối thiểu để mua.")
    threshold_method: str | None = Field(None, description="Cách chọn ngưỡng.")
    entry_date: dt.date | None = Field(None, description="Phiên mua (giá mở cửa).")
    exit_date: dt.date | None = Field(None, description="Phiên bán (giá ATC) theo luật giữ 2 phiên.")
    rule: str = Field(description="Luật mua bán chung, không kèm giá của mã nào.")
    n_picks: int = Field(description="Số mã đủ điều kiện mua. 0 nghĩa là không mua.")
    notes: list[str] = Field(description="Ghi chú bằng lời, ví dụ khi không có mã nào đạt.")
    disclaimer: str = Field(description="Lưu ý: kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư.")
    items: list[SignalRow]


class BacktestRow(Model):
    config: str = Field(description="Cấu hình: `A: VN30` học trên rổ VN30, `B: HOSE` học trên các mã HOSE thanh khoản tốt.")
    exit: str = Field(description="Cách bán: `ATC D+2` (giá đóng cửa sau 2 phiên) hoặc `ATR (lồng)` (chốt lời/cắt lỗ).")
    n_trades: int = Field(description="Số lần mua bán.")
    win_rate: float = Field(description="Tỉ lệ lần có lãi (0-1).")
    avg_net_return: float = Field(description="Lãi trung bình mỗi lần sau phí 0,15% mỗi chiều và thuế bán 0,1%.")
    median_net_return: float = Field(description="Lãi trung vị mỗi lần sau phí.")
    max_drawdown: float = Field(description="Lần sụt giảm sâu nhất của số vốn, từ đỉnh xuống đáy (số âm).")
    cagr: float = Field(description="Lãi kép mỗi năm.")
    final_equity: float = Field(description="Số vốn cuối cùng, 1 = vốn ban đầu.")


class Backtest(Model):
    in_use: str = Field(description="Cấu hình đang dùng cho tín hiệu hằng ngày.")
    in_use_exit: str = Field(description="Cách bán đang dùng.")
    disclaimer: str
    items: list[BacktestRow]


class EquityPoint(Model):
    exit_date: dt.date = Field(description="Ngày đóng lệnh.")
    equity: float = Field(description="Số vốn sau ngày đó, 1 = vốn ban đầu.")


class Equity(Model):
    config: str
    disclaimer: str
    items: list[EquityPoint]


class YearRow(Model):
    year: int
    n_trades: int = Field(description="Số lần mua bán trong năm.")
    win_rate: float | None = Field(None, description="Tỉ lệ lần có lãi.")
    avg_net_return: float | None = Field(None, description="Lãi trung bình mỗi lần sau phí.")


class Yearly(Model):
    config: str
    disclaimer: str
    items: list[YearRow]


class QualityIssue(Model):
    issue: str = Field(description="Mã loại bất thường, ví dụ `n_zero_volume`.")
    label: str = Field(description="Giải thích bằng tiếng Việt.")
    n_rows: int = Field(description="Số dòng giá bị ảnh hưởng.")
    share: float = Field(description="Tỉ lệ trên tổng số dòng giá.")


class TestRun(Model):
    kind: str = Field(description="Loại bước dbt: `test` (kiểm tra), `model` (bảng), ...")
    status: str = Field(description="`pass`, `warn`, `error`, `success`...")
    n: int = Field(description="Số bước có kết quả này.")


class Quality(Model):
    n_rows: int = Field(description="Tổng số dòng giá.")
    share_clean: float | None = Field(None, description="Tỉ lệ dòng không có bất thường nào.")
    issues: list[QualityIssue]
    dbt_generated_at: dt.datetime | None = Field(None, description="Lúc chạy dbt gần nhất trên dữ liệu thật.")
    dbt: list[TestRun] = Field(description="Kết quả dbt build gần nhất (trống nếu chưa có trong bản trích).")


class SymbolQuality(Model):
    symbol: str
    first_date: dt.date | None = None
    last_date: dt.date | None = None
    n_rows: int
    n_duplicates_dropped: int
    n_off_calendar: int
    n_ohlc_repaired: int
    n_zero_volume: int
    n_missing_sessions: int
    n_limit_breach: int
    n_extreme_move: int
    sessions_behind: int | None = Field(None, description="Số phiên mã này chậm so với phiên mới nhất của thị trường.")
    share_clean: float | None = Field(None, description="Tỉ lệ dòng không có bất thường nào.")
