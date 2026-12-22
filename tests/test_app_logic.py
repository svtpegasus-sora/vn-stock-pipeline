"""app.logic (Phiên 2): plain-language numbers and sentences for the dashboard."""
import pandas as pd

from app import logic as L


def test_vietnamese_formats():
    assert L.num(1234567.891, 1) == "1.234.567,9"
    assert L.pct(-0.01234) == "-1,2%"
    assert L.pct(0.5, 0, sign=False) == "50%"
    assert L.money(4.68e12) == "4.680 tỉ đồng"
    assert L.money(2.5e6) == "2,5 triệu đồng"
    assert L.updown(0.012) == "tăng 1,2%" and L.updown(-0.003) == "giảm 0,3%" and L.updown(0) == "đứng giá"


def test_market_takeaway_uses_last_complete_session_for_breadth():
    m = pd.DataFrame({
        "trade_date": pd.to_datetime(["2025-12-31", "2026-01-02", "2026-01-05"]),
        "vn30_index": [100.0, 110.0, 99.0], "vn30_change": [0.0, 0.1, -0.1],
        "n_up": [1, 200, 5], "n_down": [1, 100, 3], "n_flat": [0, 50, 0], "hose_complete": [True, True, False]})
    s = L.market_takeaway(m)
    assert s.startswith("Phiên 05/01/2026") and "giảm 10,0%" in s and "giảm 1,0%" in s
    assert "phiên 02/01/2026, 200/350 mã tăng" in s


def test_movers_counts_sessions_per_symbol():
    d = pd.bdate_range("2026-01-05", periods=3)
    p = pd.DataFrame({"symbol": ["A"] * 3 + ["B"] * 3, "trade_date": list(d) * 2, "close": [10, 11, 12, 10, 9, 9]})
    mv = L.movers(p, ["A", "B"], 1).set_index("symbol")
    assert abs(mv.loc["A", "change"] - (12 / 11 - 1)) < 1e-12 and mv.loc["B", "change"] == 0
    assert abs(L.movers(p, ["A"], 2).iloc[0]["change"] - 0.2) < 1e-12


def test_stock_takeaway_and_words():
    d = pd.bdate_range("2026-01-05", periods=3)
    p = pd.DataFrame({"trade_date": d, "close": [100.0, 100.0, 110.0], "ma50": [None, None, 100.0]})
    s = L.stock_takeaway("AAA", p, "1 năm", d[-1])
    assert "tăng 10,0% so với phiên trước" in s and "cao hơn mức trung bình 50 phiên 10,0%" in s
    assert L.stock_takeaway("AAA", p, "1 năm", d[-1] + pd.Timedelta(days=60)).startswith("AAA không còn giao dịch")
    assert L.rsi_words(75).startswith("tăng nóng") and L.rsi_words(50).startswith("bình thường")
    row = pd.Series({"trade_date": d[0], "foreign_buy_value": 3e9, "foreign_sell_value": 1e9, "listed_share": 100,
                     "total_room": 49, "current_room": 19})
    assert L.foreign_words(row).startswith("Phiên 05/01/2026, nhà đầu tư nước ngoài mua ròng 2,0 tỉ đồng")
    assert "nắm khoảng 30%" in L.foreign_words(row) and "tối đa là 49%" in L.foreign_words(row)


def test_growth_vs_hold_starts_at_100_and_keeps_cash_after_last_exit():
    d = pd.bdate_range("2026-01-05", periods=5)
    index = pd.Series([100.0, 101, 102, 103, 104], index=d)
    equity = pd.Series([1.10, 1.21], index=d[1:3])
    g = L.growth_vs_hold(equity, index, d[-1])
    assert g["trade_date"].iloc[0] == d[0] and g[["model", "hold"]].iloc[0].tolist() == [100.0, 100.0]
    assert abs(g["model"].iloc[-1] - 121) < 1e-9 and abs(g["hold"].iloc[-1] - 104) < 1e-9
    y = L.yearly_change(g)
    assert abs(y["model"].iloc[0] - 0.21) < 1e-9
    assert abs(L.per_year(1.21, "2024-01-01", "2026-01-01") - 0.1) < 1e-3
