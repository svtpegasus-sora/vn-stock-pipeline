"""ATR take-profit / stop-loss exits vs selling at the ATC of D+2.

    python -m backtest.exits

Levels from the signal date S (as in signals.tonight): take_profit = close_S + tp x ATR14, stop_loss = close_S - sl x ATR14.
Shares arrive on the afternoon of D+2 and daily data cannot tell morning from afternoon, so on D+2 only the ATC
(close) is used: sell if close >= take_profit or close <= stop_loss, else hold. From D+3 on, each session:
open beyond a level -> sell at the open; else low <= stop_loss -> sell at stop_loss; else high >= take_profit ->
sell at take_profit (both in one session: stop first, pessimistic). After `extra` sessions beyond D+2, sell at the
ATC. Same fees, tax and lots as the engine. The variant is also chosen per year from earlier years' closed trades
(nested), like the probability threshold. Results come from past data and are not investment advice.
"""
from __future__ import annotations

import dataclasses
import itertools
import math
from pathlib import Path

import numpy as np
import pandas as pd

from backtest import engine as E

REPORTS = Path(__file__).resolve().parent / "reports"
TP_GRID = (1.0, 1.5, 2.0, 3.0, math.inf)
SL_GRID = (0.5, 1.0, 1.5, 2.0, math.inf)
EXTRA_GRID = (3, 5)


class Paths:
    """Per-symbol arrays of dates and OHLC for fast path walks."""

    def __init__(self, prices: pd.DataFrame):
        self.by = {}
        for sym, g in prices.sort_values(["symbol", "trade_date"]).groupby("symbol", sort=False):
            dates = pd.to_datetime(g["trade_date"]).astype(E.NS).to_numpy()
            self.by[sym] = (dates, g["open"].to_numpy(float), g["high"].to_numpy(float), g["low"].to_numpy(float),
                            g["close"].to_numpy(float))


def simulate(trade, ref: float, atr: float, tp: float, sl: float, extra: int, paths: Paths) -> tuple[pd.Timestamp, float, str]:
    """Exit (date, price, reason) for one trade, starting from its D+2 exit row in the engine's trades."""
    dates, o, h, lo, c = paths.by[trade.symbol]
    i = int(np.searchsorted(dates, np.datetime64(trade.exit_date, "ns")))
    tp_px = ref + tp * atr if math.isfinite(tp) else math.inf
    sl_px = ref - sl * atr if math.isfinite(sl) else -math.inf
    if c[i] >= tp_px:
        return dates[i], c[i], "tp at D+2 ATC"
    if c[i] <= sl_px:
        return dates[i], c[i], "sl at D+2 ATC"
    last = min(i + extra, len(dates) - 1)
    for k in range(i + 1, last + 1):
        if o[k] <= sl_px:
            return dates[k], o[k], "sl gap open"
        if o[k] >= tp_px:
            return dates[k], o[k], "tp gap open"
        if lo[k] <= sl_px:
            return dates[k], sl_px, "sl"
        if h[k] >= tp_px:
            return dates[k], tp_px, "tp"
    return dates[last], c[last], "time"


def apply_exits(trades: pd.DataFrame, levels: pd.DataFrame, paths: Paths, tp: float, sl: float, extra: int,
                params: E.Params = E.Params()) -> pd.DataFrame:
    """trades: engine trades (exit at D+2); levels: symbol, signal_date, ref, atr14. Returns re-priced trades."""
    t = trades.merge(levels, on=["symbol", "signal_date"], how="left")
    out = [simulate(r, r.ref, r.atr14, tp, sl, extra, paths) for r in t.itertuples()]
    t["exit_date"] = pd.to_datetime([x[0] for x in out])
    t["exit_price"] = [x[1] for x in out]
    t["exit_reason"] = [x[2] for x in out]
    c = params.costs
    t["proceeds"] = t["shares"] * t["exit_price"] * (1 - c.sell_fee - c.sell_tax)
    t["pnl"] = t["proceeds"] - t["cost_basis"]
    t["net_return"] = t["pnl"] / t["cost_basis"]
    t["gross_return"] = t["exit_price"] / t["entry_price"] - 1
    return t


def sleeve_params(params: E.Params, extra: int) -> E.Params:
    """Equity-curve sleeves for a variant that may hold `extra` sessions beyond D+2."""
    return dataclasses.replace(params, n_sleeves=params.n_sleeves + extra)


def hold_sessions(trades: pd.DataFrame, cal) -> float:
    """Mean number of market sessions from entry (D) to exit."""
    pos = E.session_offsets(cal)
    return float((trades["exit_date"].astype(E.NS).map(pos) - trades["entry_date"].astype(E.NS).map(pos)).mean())


def variants():
    yield ("ATC D+2 (baseline)", None, None, 0)
    for tp, sl, extra in itertools.product(TP_GRID, SL_GRID, EXTRA_GRID):
        if math.isinf(tp) and math.isinf(sl):
            continue
        yield (f"tp {tp:g} / sl {sl:g} / +{extra}", tp, sl, extra)


def run_variants(trades, levels, paths, params=E.Params()) -> dict[str, pd.DataFrame]:
    out = {}
    for name, tp, sl, extra in variants():
        out[name] = trades.copy() if tp is None else apply_exits(trades, levels, paths, tp, sl, extra, params)
    return out


def nested_variant(by_variant: dict[str, pd.DataFrame], min_trades: int = 100) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per entry year Y, use the variant with the best mean net return on trades closed before Y."""
    years = sorted(next(iter(by_variant.values()))["entry_date"].dt.year.unique())
    picked, rows = [], []
    for y in years[1:]:
        start = pd.Timestamp(y, 1, 1)
        scores = {n: t.loc[t["exit_date"] < start, "net_return"] for n, t in by_variant.items()}
        ok = {n: r.mean() for n, r in scores.items() if len(r) >= min_trades}
        name = max(ok, key=ok.get) if ok else "ATC D+2 (baseline)"
        t = by_variant[name]
        picked.append(t[t["entry_date"].dt.year == y])
        rows.append({"year": y, "variant": name, "selection_avg_net": ok.get(name, float("nan"))})
    return pd.concat(picked, ignore_index=True), pd.DataFrame(rows)


def conclusion(full: pd.DataFrame) -> list[str]:
    """One sentence per signal set: baseline vs the nested (honest) variant, and the best grid variant in hindsight."""
    out = []
    for name, g in full.groupby("signals", sort=False):
        b = g[g["variant"] == "ATC D+2 (baseline)"].iloc[0]
        n = g[g["variant"] == "lồng (chọn mỗi năm)"].iloc[0]
        best = g[~g["variant"].isin(["ATC D+2 (baseline)", "lồng (chọn mỗi năm)"])].sort_values("cagr").iloc[-1]
        verdict = "tốt hơn" if n["cagr"] > b["cagr"] else "kém hơn"
        out.append(f"- {name}: bán ATC D+2 có CAGR {b['cagr']:.2%}, sụt giảm lớn nhất {b['max_drawdown']:.0%}; biến thể chọn lồng "
                   f"mỗi năm (không thiên lệch) CAGR {n['cagr']:.2%} ({verdict}), sụt giảm {n['max_drawdown']:.0%}, giữ trung bình "
                   f"{n['avg_hold_sessions']:.1f} phiên. Biến thể tốt nhất khi đã biết kết quả: {best['variant']} "
                   f"(CAGR {best['cagr']:.2%}, sụt giảm {best['max_drawdown']:.0%}).")
    return out


def main():
    from backtest.data import connect, load_calendar, load_prices
    from backtest.features import add_features
    from backtest.model import make_dataset, pick_signals, walk_forward
    from backtest.nested import nested_signals
    from backtest.run_rules import DISCLAIMER, fmt

    with connect() as con:
        prices = load_prices(con)
        cal = load_calendar(con)
    params = E.Params()
    pred = walk_forward(make_dataset(prices, params.costs, params.exit_after), 2018)
    f = add_features(prices)
    levels = f[["symbol", "trade_date", "close", "atr14"]].rename(columns={"trade_date": "signal_date", "close": "ref"})
    levels["signal_date"] = levels["signal_date"].astype(E.NS)
    paths = Paths(prices)
    sets = {
        "HGB ngưỡng lồng": nested_signals(pred, prices, cal, "p_hgb", params=params)[0],
        "HGB p>=0.55": pick_signals(pred[pred["trade_date"] >= "2019-01-01"], "p_hgb", 0.55, 3),
    }
    REPORTS.mkdir(exist_ok=True)
    lines = ["# Chốt lời / cắt lỗ theo ATR so với bán ATC D+2 (VN30, 2019+)", "", f"> {DISCLAIMER}", "",
             "Mức từ ngày tín hiệu S: chốt lời = đóng cửa S + tp × ATR14, cắt lỗ = đóng cửa S − sl × ATR14 (inf = không đặt). "
             "Ở D+2 chỉ dùng giá ATC (cổ phiếu về buổi chiều, dữ liệu ngày không tách sáng/chiều); từ D+3 xét mở cửa, "
             "cao, thấp; chạm cả hai trong một phiên thì coi như cắt lỗ trước. Hết +N phiên sau D+2 thì bán ATC. "
             "Lưới gồm nhiều biến thể so trên cùng giai đoạn (lạc quan); dòng 'lồng' chọn biến thể mỗi năm chỉ từ lệnh đã "
             "đóng của các năm trước. Đường vốn chia 3 + N phần (N = số phiên giữ thêm tối đa) để giữ lâu hơn không thành "
             "dùng đòn bẩy; so sánh công bằng nhất là lợi nhuận mỗi lệnh cùng với số phiên giữ trung bình. "
             "Thiên lệch sống sót (rổ VN30 hôm nay) làm việc giữ lâu hơn trông đẹp hơn thực tế.", ""]
    allrows = []
    for set_name, sig in sets.items():
        base, _ = E.run(prices, sig, cal, params)
        base["signal_date"] = base["signal_date"].astype(E.NS)
        by_v = run_variants(base, levels, paths, params)
        rows = []
        # longer holds tie up capital longer: one sleeve per possible holding day keeps the curves unlevered
        extra_of = {name: extra for name, _, _, extra in variants()}
        for name, t in by_v.items():
            s = E.summarize(t, sleeve_params(params, extra_of[name]))
            s.pop("params")
            rows.append({"variant": name, "avg_hold_sessions": hold_sessions(t, cal), **s})
        nested_t, choice = nested_variant(by_v)
        s = E.summarize(nested_t, sleeve_params(params, max(EXTRA_GRID)))
        s.pop("params")
        rows.append({"variant": "lồng (chọn mỗi năm)", "avg_hold_sessions": hold_sessions(nested_t, cal), **s})
        res = pd.DataFrame(rows).drop(columns=["total_pnl"])
        res.insert(0, "signals", set_name)
        allrows.append(res)
        base_row = res[res["variant"] == "ATC D+2 (baseline)"]
        top = res[res["variant"] != "ATC D+2 (baseline)"].sort_values("avg_net_return", ascending=False).head(8)
        nest = res[res["variant"] == "lồng (chọn mỗi năm)"]
        show = pd.concat([base_row, nest, top]).drop_duplicates("variant").drop(columns=["signals"]).set_index("variant")
        most = by_v[choice["variant"].mode().iloc[0]]
        reasons = most["exit_reason"].value_counts(normalize=True) if "exit_reason" in most else pd.Series(dtype=float)
        lines += [f"## Lệnh từ {set_name} ({len(base)} lệnh)", "", fmt(show), "",
                  "Biến thể chọn mỗi năm (lồng):", "", choice.to_markdown(index=False, floatfmt=".4f"), ""]
        if len(reasons):
            lines += ["Lý do thoát của biến thể được chọn nhiều nhất: "
                      + ", ".join(f"{k} {v:.0%}" for k, v in reasons.items()) + ".", ""]
    full = pd.concat(allrows, ignore_index=True)
    full.to_csv(REPORTS / "atr_exits.csv", index=False)
    lines += ["## Kết luận (sinh từ số liệu)", ""] + conclusion(full) + [""]
    (REPORTS / "atr_exits.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(conclusion(full)))


if __name__ == "__main__":
    main()
