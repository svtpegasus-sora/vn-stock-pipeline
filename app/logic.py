"""Plain-language numbers and sentences for the dashboard. No Streamlit import, so it is testable."""
from __future__ import annotations

import pandas as pd

DISCLAIMER = "Kết quả từ dữ liệu quá khứ, không phải lời khuyên đầu tư."
DEMO_NOTICE = "Đây là dữ liệu mẫu do máy tự tạo, không phải giá thật, không phải lời khuyên đầu tư."


def num(x: float, decimals: int = 0) -> str:
    """Vietnamese number format: 1.234.567,8"""
    s = f"{x:,.{decimals}f}"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def pct(x: float, decimals: int = 1, sign: bool = True) -> str:
    if x is None or pd.isna(x):
        return "-"
    return (f"{x * 100:+.{decimals}f}" if sign else f"{x * 100:.{decimals}f}").replace(".", ",") + "%"


def money(vnd: float) -> str:
    """Large VND amounts in words people use: tỉ, triệu."""
    a = abs(vnd)
    if a >= 1e9:
        return f"{num(vnd / 1e9, 1 if a < 1e11 else 0)} tỉ đồng"
    if a >= 1e6:
        return f"{num(vnd / 1e6, 1 if a < 1e8 else 0)} triệu đồng"
    return f"{num(vnd)} đồng"


def day(d) -> str:
    return pd.Timestamp(d).strftime("%d/%m/%Y")


def updown(x: float, up: str = "tăng", down: str = "giảm", flat: str = "đứng giá") -> str:
    if x is None or pd.isna(x) or abs(x) < 5e-5:
        return flat
    return f"{up} {pct(abs(x), sign=False)}" if x > 0 else f"{down} {pct(abs(x), sign=False)}"


def change_since(series: pd.Series, dates: pd.Series, start) -> float | None:
    """Relative change of an index from the last value before `start` to the last value."""
    before = series[dates < pd.Timestamp(start)]
    if before.empty:
        return None
    return series.iloc[-1] / before.iloc[-1] - 1


def market_takeaway(m: pd.DataFrame) -> str:
    last = m.iloc[-1]
    ytd = change_since(m["vn30_index"], m["trade_date"], pd.Timestamp(last.trade_date.year, 1, 1))
    s = f"Phiên {day(last.trade_date)}, nhóm 30 cổ phiếu lớn của sàn HOSE (VN30) {updown(last.vn30_change)}"
    if ytd is not None:
        s += f"; tính từ đầu năm {updown(ytd)}"
    full = m[m["hose_complete"]].iloc[-1]
    n = full.n_up + full.n_down + full.n_flat
    s += (f". Trên toàn sàn phiên {day(full.trade_date)}, {int(full.n_up)}/{int(n)} mã tăng giá và {int(full.n_down)} mã "
          f"giảm giá.")
    return s


def movers(prices: pd.DataFrame, symbols: list[str], sessions: int) -> pd.DataFrame:
    """Change over the last `sessions` sessions of each symbol (its own last close vs `sessions` rows before)."""
    p = prices[prices["symbol"].isin(symbols)].sort_values(["symbol", "trade_date"])
    g = p.groupby("symbol")
    last = g.tail(1).set_index("symbol")
    ref = g.nth(-1 - sessions).set_index("symbol") if sessions else None
    out = pd.DataFrame({"close": last["close"], "trade_date": last["trade_date"]})
    out["change"] = last["close"] / ref["close"].reindex(last.index) - 1
    return out.dropna(subset=["change"]).sort_values("change").reset_index()


def trend_words(close: float, ma50: float) -> str:
    if ma50 is None or pd.isna(ma50):
        return ""
    gap = close / ma50 - 1
    if abs(gap) < 0.01:
        return "Giá đang quanh mức trung bình 50 phiên, tức chưa rõ xu hướng."
    side = "cao hơn" if gap > 0 else "thấp hơn"
    way = "đi lên" if gap > 0 else "đi xuống"
    return f"Giá đang {side} mức trung bình 50 phiên {pct(abs(gap), sign=False)}, tức xu hướng mấy tháng gần đây đang {way}."


def rsi_words(rsi: float) -> str:
    if rsi is None or pd.isna(rsi):
        return "chưa đủ dữ liệu"
    if rsi >= 70:
        return "tăng nóng: giá đã lên nhanh trong 2-3 tuần qua"
    if rsi <= 30:
        return "giảm mạnh: giá đã xuống nhanh trong 2-3 tuần qua"
    return "bình thường: không tăng nóng, không giảm quá mạnh"


def stock_takeaway(sym: str, p: pd.DataFrame, period_label: str, last_session) -> str:
    last, prev = p.iloc[-1], (p.iloc[-2] if len(p) > 1 else None)
    s = f"{sym} đóng cửa {num(last.close)} đồng ngày {day(last.trade_date)}"
    if prev is not None:
        s += f", {updown(last.close / prev.close - 1, flat='không đổi')} so với phiên trước"
    s += f". Trong {period_label} qua giá {updown(last.close / p.iloc[0].close - 1, flat='không đổi')}. "
    s += trend_words(last.close, last.ma50)
    if pd.Timestamp(last.trade_date) < pd.Timestamp(last_session) - pd.Timedelta(days=14):
        s = f"{sym} không còn giao dịch trên HOSE từ sau {day(last.trade_date)}. " + s
    return s


def foreign_words(row) -> str:
    net = row.foreign_buy_value - row.foreign_sell_value
    verb = "mua ròng" if net > 0 else "bán ròng"
    s = (f"Phiên {day(row.trade_date)}, nhà đầu tư nước ngoài {verb} {money(abs(net))} "
         f"(mua {money(row.foreign_buy_value)}, bán {money(row.foreign_sell_value)}).")
    if row.listed_share and row.total_room:
        held = (row.total_room - row.current_room) / row.listed_share
        limit = row.total_room / row.listed_share
        s += f" Họ đang nắm khoảng {pct(held, 0, sign=False)} số cổ phiếu, giới hạn tối đa là {pct(limit, 0, sign=False)}."
    return s


def growth_vs_hold(equity: pd.Series, index: pd.Series, end) -> pd.DataFrame:
    """Model equity (by exit date, start 1.0) and buy-and-hold of an index over the same span, both starting at 100
    on the session before the first exit and carried to `end` (no open trades after the last exit: cash)."""
    equity = equity.dropna().sort_index()
    idx = index.sort_index()
    start = idx[idx.index < equity.index[0]].index[-1]
    days = idx[(idx.index >= start) & (idx.index <= pd.Timestamp(end))].index
    model = equity.reindex(days.union(equity.index)).ffill().reindex(days).fillna(1.0) * 100
    hold = idx.reindex(days) / idx.loc[start] * 100
    return pd.DataFrame({"trade_date": days, "model": model.values, "hold": hold.values})


def yearly_change(g: pd.DataFrame) -> pd.DataFrame:
    """Calendar-year change of both columns of growth_vs_hold."""
    y = g.assign(year=g["trade_date"].dt.year).groupby("year")[["model", "hold"]].last()
    prev = y.shift(1)
    prev.iloc[0] = g[["model", "hold"]].iloc[0].values
    return (y / prev - 1).reset_index()


def per_year(total: float, start, end) -> float:
    years = (pd.Timestamp(end) - pd.Timestamp(start)).days / 365.25
    return total ** (1 / years) - 1 if years > 0 else float("nan")


def signal_takeaway(sig: pd.DataFrame) -> str:
    """sig: one signal date's rows from signals.signals_daily."""
    sig = sig.sort_values("rank")
    d, th = sig["signal_date"].iloc[0], sig["threshold"].iloc[0]
    buy = sig[sig["is_signal"]]
    entry, exit_ = sig["entry_date"].iloc[0], sig["earliest_exit_date"].iloc[0]
    if buy.empty:
        top = sig.iloc[0]
        return (f"Tối {day(d)}: không có mã nào đủ điều kiện mua. Mã có khả năng tăng cao nhất là {top.symbol} "
                f"({pct(top.probability, 0, sign=False)}), vẫn dưới mức mô hình yêu cầu ({pct(th, 0, sign=False)}). "
                "Không có tín hiệu là chuyện bình thường: mô hình chỉ chọn khi đủ tự tin.")
    names = ", ".join(buy["symbol"])
    return (f"Tối {day(d)}: mô hình chọn {names}. Kế hoạch trên giấy: mua giá mở cửa ngày {day(entry)}, bán cuối phiên "
            f"ngày {day(exit_)} dù lời hay lỗ.")


ISSUES = {
    "n_zero_volume": "Ngày không có giao dịch",
    "n_ohlc_repaired": "Giá cao/thấp không khớp, đã sửa",
    "n_missing_sessions": "Phiên bị thiếu",
    "n_limit_breach": "Biến động vượt biên độ ±7%",
    "n_extreme_move": "Biến động bất thường (nghi lỗi dữ liệu)",
    "n_duplicates_dropped": "Dòng trùng, đã bỏ",
    "n_off_calendar": "Ngày ngoài lịch giao dịch",
}


def quality_summary(q: pd.DataFrame) -> pd.DataFrame:
    """Issue counts over all rows: the mart's `_ALL_` row when present, else the sum of the symbol rows."""
    cols = [c for c in ISSUES if c in q.columns]
    total = q[q["symbol"] == "_ALL_"]
    t = total.iloc[0] if len(total) else q[cols + ["n_rows"]].sum()
    out = pd.DataFrame({"issue": cols, "n_rows": [int(t[c]) for c in cols]})
    out["label"] = out["issue"].map(ISSUES)
    out["share"] = out["n_rows"] / t["n_rows"]
    return out.sort_values("n_rows", ascending=False)
