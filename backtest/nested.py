"""Nested walk-forward threshold selection (no threshold-selection bias).

    python -m backtest.nested [--universe VN30]

The probability threshold for test year Y is chosen only from the out-of-sample trades of the years before Y,
counting only trades already sold before Y's first session. Candidate with the best mean net return per trade
wins, provided it has at least `min_trades` trades (else the lowest candidate that has). The chosen threshold is
then applied to Y. Evaluation starts one year after the first walk-forward year (that year only feeds selection).
Writes backtest/reports/nested_threshold.md and .csv. Results come from past data and are not investment advice.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from backtest import engine as E
from backtest.model import pick_signals

REPORTS = Path(__file__).resolve().parent / "reports"
CANDIDATES = (0.45, 0.5, 0.525, 0.55, 0.575, 0.6, 0.625, 0.65, 0.675, 0.7, 0.75)


def choose_threshold(history_trades: dict[float, pd.DataFrame], min_trades: int,
                     criterion: str = "mean") -> tuple[float, float, int]:
    """history_trades: threshold -> trades already closed. criterion 'mean' (net return per trade) or 'sum'
    (total net return, favours more trades). Returns (threshold, score, n trades)."""
    agg = (lambda t: t["net_return"].mean()) if criterion == "mean" else (lambda t: t["net_return"].sum())
    scored = [(th, agg(t), len(t)) for th, t in sorted(history_trades.items()) if len(t) >= min_trades]
    if not scored:
        th = min(history_trades)
        return th, float("nan"), len(history_trades[th])
    return max(scored, key=lambda x: (x[1], -x[0]))


def nested_signals(pred: pd.DataFrame, prices: pd.DataFrame, cal, col: str, candidates=CANDIDATES, top_k: int = 3,
                   min_trades: int = 100, params: E.Params = E.Params(),
                   criterion: str = "mean") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Signals for every walk-forward year after the first, with thresholds chosen on earlier years only.
    Returns (signals, choices) where choices has one row per test year."""
    years = sorted(pred["trade_date"].dt.year.unique())
    # trades of every candidate over all predictions once; selection then only looks at closed ones
    all_trades = {th: E.run(prices, pick_signals(pred, col, th, top_k), cal, params)[0] for th in candidates}
    sigs, rows = [], []
    for y in years[1:]:
        start = pd.Timestamp(y, 1, 1)
        hist = {th: t[t["exit_date"] < start] for th, t in all_trades.items()}
        th, avg, n = choose_threshold(hist, min_trades, criterion)
        year_pred = pred[pred["trade_date"].dt.year == y]
        sigs.append(pick_signals(year_pred, col, th, top_k))
        rows.append({"year": y, "threshold": th, "selection_score": avg, "selection_trades": n})
    return pd.concat(sigs, ignore_index=True), pd.DataFrame(rows)


def main(argv=None):
    from backtest.data import connect, load_calendar, load_prices
    from backtest.features import add_features
    from backtest.model import make_dataset, walk_forward
    from backtest.rules import RULES, signals_from_rule
    from backtest.run_rules import DISCLAIMER, by_year, fmt

    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="VN30_PIT", choices=["VN30_PIT", "VN30", "HOSE"])
    ap.add_argument("--first-test-year", type=int, default=2018)
    a = ap.parse_args(argv)
    with connect() as con:
        prices = load_prices(con, a.universe)
        cal = load_calendar(con)
    params = E.Params()
    pred = walk_forward(make_dataset(prices, params.costs, params.exit_after), a.first_test_year)
    eval_start = pd.Timestamp(a.first_test_year + 1, 1, 1)
    ev = pred[pred["trade_date"] >= eval_start]

    rows, choices, trades = [], [], {}

    def add(name, sig):
        t, _ = E.run(prices, sig, cal, params)
        s = E.summarize(t, params)
        s.pop("params")
        rows.append({"strategy": name, **s})
        trades[name] = t

    for m in ("hgb", "logreg"):
        sig, ch = nested_signals(pred, prices, cal, f"p_{m}", params=params)
        add(f"{m} nested threshold top3", sig)
        choices.append(ch.assign(model=m))
        sig2, ch2 = nested_signals(pred, prices, cal, f"p_{m}", params=params, criterion="sum")
        add(f"{m} nested threshold top3 (criterion: total)", sig2)
        choices.append(ch2.assign(model=f"{m} (total)"))
        for th in (0.5, 0.55, 0.6):
            add(f"{m} fixed p>={th:.2f} top3 (in hindsight)", pick_signals(ev, f"p_{m}", th, 3))
    f = add_features(prices)
    for r in RULES:
        s = signals_from_rule(f, r)
        add(f"rule {r}", s[s["signal_date"] >= eval_start])
    add("benchmark_every_session", ev[["symbol", "trade_date"]].rename(columns={"trade_date": "signal_date"}))
    summary = pd.DataFrame(rows)
    ch = pd.concat(choices, ignore_index=True)

    REPORTS.mkdir(exist_ok=True)
    summary.to_csv(REPORTS / "nested_threshold.csv", index=False)
    ch.to_csv(REPORTS / "nested_threshold_choices.csv", index=False)
    piv = ch.pivot(index="year", columns="model", values="threshold")
    text = "\n".join([
        f"# Chọn ngưỡng bằng walk-forward lồng ({a.universe}, đánh giá từ {eval_start.year})", "",
        f"> {DISCLAIMER}", "",
        f"Mỗi năm Y: ngưỡng được chọn trong {list(CANDIDATES)} theo lợi nhuận trung bình mỗi lệnh sau phí của các lệnh "
        "ngoài mẫu ở các năm trước Y (chỉ lệnh đã bán trước ngày đầu năm Y, tối thiểu 100 lệnh), rồi áp cho Y. "
        "Các dòng 'fixed ... (in hindsight)' dùng một ngưỡng cố định chọn khi đã biết kết quả, để so. "
        "Dòng '(criterion: total)' chọn theo tổng lợi nhuận thay vì trung bình, chỉ để xem độ bền của cách chọn.", "",
        "Lưu ý: với HGB, ngưỡng chọn được thường nằm ở biên trên của lưới và số lệnh ít, nên khoảng tin cậy rộng; "
        "kết quả từng năm ở bảng dưới.", "",
        "## So sánh (cùng giai đoạn)", "", fmt(summary.set_index("strategy")), "",
        "## Ngưỡng được chọn mỗi năm", "", piv.to_markdown(floatfmt=".3f"), "",
        "## HGB ngưỡng lồng: theo năm", "", fmt(by_year(trades["hgb nested threshold top3"])), "",
        "Đọc kết quả: phần lớn lệnh rơi vào vài năm; khi ngưỡng lên cao, những năm sau gần như không có tín hiệu. "
        "Lợi nhuận trung bình cao vì thế dựa trên ít lệnh và không đều theo thời gian.", ""])
    (REPORTS / "nested_threshold.md").write_text(text, encoding="utf-8")
    print(summary.to_string(index=False))
    print(piv.to_string())
    print(f"\n{DISCLAIMER}")


if __name__ == "__main__":
    main()
