"""Train on every liquid HOSE stock, signal point-in-time VN30 only; compare with the VN30-only model.

    python -m backtest.hose_model [--min-value 10e9] [--min-price 5000]

Liquidity filter for training rows (all known at the signal date S): mean traded value (close x volume) of the
20 sessions up to S >= min_value VND, close >= min_price, no zero-volume session in the last 20.
Market features are computed over the liquid HOSE cross-section for both models' VN30 rows here, so the only
difference is the training set. Both models are scored on the same VN30 rows (2019+), with fixed and nested
thresholds. Writes backtest/reports/hose_model.md and .csv. Results come from past data and are not
investment advice.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from backtest import engine as E
from backtest.features import add_features, add_labels
from backtest.model import add_market_features, pick_signals, walk_forward, yearly_auc
from backtest.nested import nested_signals

REPORTS = Path(__file__).resolve().parent / "reports"


def liquid_mask(f: pd.DataFrame, min_value: float, min_price: float) -> pd.Series:
    value = (f["close"] * f["volume"]).groupby(f["symbol"], sort=False).transform(lambda v: v.rolling(20).mean())
    return (value >= min_value) & (f["close"] >= min_price) & (f["zero_vol_20"] == 0)


def make_hose_dataset(prices: pd.DataFrame, vn30: set[str], min_value: float, min_price: float,
                      params: E.Params = E.Params()) -> pd.DataFrame:
    """Features + labels for all symbols; market features over liquid rows; columns is_liquid, is_vn30."""
    f = add_features(prices)
    f["is_liquid"] = liquid_mask(f, min_value, min_price)
    # VN30 rows: point-in-time membership when the loader provides it, else today's list
    f["is_vn30"] = f["in_vn30_pit"].astype(bool) if "in_vn30_pit" in f else f["symbol"].isin(vn30)
    mkt = add_market_features(f[f["is_liquid"]])[["symbol", "trade_date", "mkt_ret_1", "mkt_ret_5", "mkt_breadth_ma20"]]
    days = mkt.drop_duplicates("trade_date").set_index("trade_date")[["mkt_ret_1", "mkt_ret_5", "mkt_breadth_ma20"]]
    f = f.join(days, on="trade_date")
    d = add_labels(f, params.costs, params.exit_after)
    if "is_extreme_move" in d:
        d = d[~d["is_extreme_move"].fillna(False).astype(bool)]
    return d[d["ma20"].notna()].reset_index(drop=True)


def main(argv=None):
    from backtest.data import connect, load_calendar, load_prices
    from backtest.run_rules import DISCLAIMER, fmt

    ap = argparse.ArgumentParser()
    ap.add_argument("--min-value", type=float, default=10e9)
    ap.add_argument("--min-price", type=float, default=5000)
    ap.add_argument("--first-test-year", type=int, default=2018)
    a = ap.parse_args(argv)
    with connect() as con:
        prices = load_prices(con, "HOSE")
        cal = load_calendar(con)
        vn30 = {r[0] for r in con.execute("select symbol from marts.dim_symbol where ever_in_vn30").fetchall()}
    params = E.Params()
    d = make_hose_dataset(prices, vn30, a.min_value, a.min_price, params)
    vn30_rows = d["is_vn30"]
    preds = {
        "vn30": walk_forward(d, a.first_test_year, train_mask=vn30_rows, test_mask=vn30_rows),
        "hose": walk_forward(d, a.first_test_year, train_mask=d["is_liquid"], test_mask=vn30_rows),
    }
    vn30_prices = prices[prices["symbol"].isin(vn30)]
    eval_start = pd.Timestamp(a.first_test_year + 1, 1, 1)
    rows, aucs = [], []
    for train_set, pred in preds.items():
        ev = pred[pred["trade_date"] >= eval_start]
        n_train = int(pred.groupby(pred["trade_date"].dt.year)["train_rows"].first().iloc[-1])
        for m in ("hgb", "logreg"):
            sets = {"nested": nested_signals(pred, vn30_prices, cal, f"p_{m}", params=params)[0]}
            for th in (0.5, 0.55, 0.6):
                sets[f"fixed {th:.2f} (in hindsight)"] = pick_signals(ev, f"p_{m}", th, 3)
            for how, sig in sets.items():
                t, _ = E.run(vn30_prices, sig, cal, params)
                s = E.summarize(t, params)
                s.pop("params")
                rows.append({"train_set": train_set, "model": m, "threshold": how, "train_rows_last_year": n_train, **s})
        auc = yearly_auc(ev, ["p_hgb", "p_logreg"])
        aucs.append(auc.assign(train_set=train_set))
    summary = pd.DataFrame(rows)
    auc = pd.concat(aucs, ignore_index=True)
    auc_piv = auc.pivot(index="year", columns="train_set", values=["auc_hgb", "auc_logreg"])
    auc_piv.columns = [f"{a}_{b}" for a, b in auc_piv.columns]

    REPORTS.mkdir(exist_ok=True)
    summary.to_csv(REPORTS / "hose_model.csv", index=False)
    auc.to_csv(REPORTS / "hose_model_auc.csv", index=False)
    show = summary.drop(columns=["total_pnl"]).set_index(["train_set", "model", "threshold"])
    liquid_share = d.loc[d["trade_date"] >= eval_start, "is_liquid"].mean()
    text = "\n".join([
        f"# Huấn luyện trên HOSE, tín hiệu cho VN30 (đánh giá từ {eval_start.year})", "",
        f"> {DISCLAIMER}", "",
        f"Lọc thanh khoản cho dòng huấn luyện HOSE: giá trị giao dịch trung bình 20 phiên >= {a.min_value / 1e9:.0f} tỉ đồng, "
        f"giá >= {a.min_price:,.0f} đồng, không có phiên khối lượng 0 trong 20 phiên ({liquid_share:.0%} số dòng từ "
        f"{eval_start.year} đạt). Cả hai mô hình được chấm trên cùng các dòng VN30; đặc trưng thị trường tính trên các mã "
        "HOSE đạt thanh khoản. 'nested' là ngưỡng chọn lồng (không thiên lệch chọn ngưỡng); 'fixed' là ngưỡng cố định "
        "chọn khi đã biết kết quả. Dòng VN30 là VN30 theo thời gian (thuộc rổ vào ngày tín hiệu). Tập huấn luyện HOSE là "
        "các mã còn niêm yết hôm nay cộng các mã từng thuộc VN30 (phần HOSE vẫn có thiên lệch sống sót).", "",
        "## Kết quả trên VN30", "", fmt(show), "",
        "## AUC ngoài mẫu trên VN30 theo năm", "", auc_piv.to_markdown(floatfmt=".3f"), "",
        "AUC trung bình các năm: " + ", ".join(f"{c} {v:.3f}" for c, v in auc_piv.mean().items()) + ".", ""])
    (REPORTS / "hose_model.md").write_text(text, encoding="utf-8")
    print(summary[["train_set", "model", "threshold", "n_trades", "win_rate", "avg_net_return", "max_drawdown", "cagr"]]
          .to_string(index=False))
    print(auc_piv.to_string())
    print(f"\n{DISCLAIMER}")


if __name__ == "__main__":
    main()
