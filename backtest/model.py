"""B3: models for P(net return > 0) of a T+2 trade, walk-forward by year, compared with the rule baselines.

    python -m backtest.model [--universe VN30] [--first-test-year 2018]

Label: buy the next session's open, sell the close 2 sessions later, after fees and tax (features.add_labels).
Walk-forward: for each test year Y, train on rows whose label was already known before Y's first session
(label_date < start of Y), then predict Y. CPU only, at most 4 threads.
Results come from past data and are not investment advice.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "4")

import argparse  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from backtest import engine as E  # noqa: E402
from backtest.features import FEATURES, add_features, add_labels  # noqa: E402

MAX_THREADS = 4
MARKET_FEATURES = ["mkt_ret_1", "mkt_ret_5", "mkt_breadth_ma20"]
MODEL_FEATURES = FEATURES + MARKET_FEATURES
REPORTS = Path(__file__).resolve().parent / "reports"


def add_market_features(f: pd.DataFrame) -> pd.DataFrame:
    """Same-day cross-section of the universe: mean 1- and 5-session returns, share of symbols above MA20.
    Only rows with in_universe (when present) form the cross-section, so it is point-in-time."""
    base = f[f["in_universe"].astype(bool)] if "in_universe" in f else f
    g = base.groupby("trade_date")
    m = pd.DataFrame({
        "mkt_ret_1": g["ret_1"].mean(),
        "mkt_ret_5": g["ret_5"].mean(),
        "mkt_breadth_ma20": g["dist_ma20"].apply(lambda d: (d > 0).mean() if d.notna().any() else np.nan),
    })
    return f.join(m, on="trade_date")


def make_dataset(prices: pd.DataFrame, costs: E.Costs = E.Costs(), exit_after: int = 2) -> pd.DataFrame:
    f = add_market_features(add_features(prices))
    d = add_labels(f, costs, exit_after)  # on every row: a trade may exit after the symbol left the index
    if "in_universe" in d:
        d = d[d["in_universe"].astype(bool)]
    if "is_extreme_move" in d:
        d = d[~d["is_extreme_move"].fillna(False).astype(bool)]
    return d[d["ma20"].notna()].reset_index(drop=True)


def make_models(seed: int = 0) -> dict:
    return {
        "logreg": make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                LogisticRegression(alpha=10.0, max_iter=2000)),
        "hgb": HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15,
                                              min_samples_leaf=200, l2_regularization=1.0, random_state=seed),
    }


def walk_forward(d: pd.DataFrame, first_test_year: int, models: dict | None = None,
                 train_mask: pd.Series | None = None, test_mask: pd.Series | None = None) -> pd.DataFrame:
    """Out-of-sample probabilities: one column p_<model> per model, rows of the test years only.
    train_mask / test_mask (aligned with d) restrict which rows may be trained on / scored, e.g. train on all
    liquid HOSE rows and score VN30 rows only."""
    models = models or make_models()
    out = []
    tr_ok = pd.Series(True, index=d.index) if train_mask is None else train_mask
    te_ok = pd.Series(True, index=d.index) if test_mask is None else test_mask
    years = sorted(y for y in d.loc[te_ok, "trade_date"].dt.year.unique() if y >= first_test_year)
    with threadpool_limits(MAX_THREADS):
        for y in years:
            start = pd.Timestamp(y, 1, 1)
            train = d[tr_ok & d["label_date"].notna() & (d["label_date"] < start)]
            test = d[te_ok & (d["trade_date"] >= start) & (d["trade_date"] < pd.Timestamp(y + 1, 1, 1))].copy()
            if train["label_win"].nunique() < 2 or test.empty:
                continue
            for name, m in models.items():
                m.fit(train[MODEL_FEATURES], train["label_win"].astype(int))
                test[f"p_{name}"] = m.predict_proba(test[MODEL_FEATURES])[:, 1]
            test["train_rows"] = len(train)
            test["train_max_label_date"] = train["label_date"].max()
            out.append(test)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def pick_signals(pred: pd.DataFrame, col: str, threshold: float = 0.5, top_k: int | None = 3) -> pd.DataFrame:
    """Signals where p >= threshold; with top_k, at most k symbols per day (highest p)."""
    s = pred[pred[col] >= threshold]
    if top_k:
        s = s.sort_values(col, ascending=False).groupby("trade_date", sort=False).head(top_k)
    return s[["symbol", "trade_date", col]].rename(columns={"trade_date": "signal_date", col: "probability"})


def yearly_auc(pred: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows = []
    for y, g in pred[pred["label_win"].notna()].groupby(pred["trade_date"].dt.year):
        r = {"year": y, "n": len(g), "base_rate": g["label_win"].mean()}
        for c in cols:
            r[f"auc_{c[2:]}"] = roc_auc_score(g["label_win"], g[c]) if g["label_win"].nunique() == 2 else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def main(argv=None):
    from backtest.data import connect, load_calendar, load_prices
    from backtest.rules import RULES, signals_from_rule
    from backtest.run_rules import DISCLAIMER, UNIVERSE_NOTE, fmt

    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="VN30_PIT", choices=["VN30_PIT", "VN30", "HOSE"])
    ap.add_argument("--first-test-year", type=int, default=2018)
    ap.add_argument("--thresholds", default="0.5,0.55,0.6")
    ap.add_argument("--top-k", type=int, default=3)
    a = ap.parse_args(argv)

    with connect() as con:
        prices = load_prices(con, a.universe)
        cal = load_calendar(con)
    params = E.Params()
    d = make_dataset(prices, params.costs, params.exit_after)
    pred = walk_forward(d, a.first_test_year)
    pcols = [c for c in pred.columns if c.startswith("p_")]
    test_start = pd.Timestamp(a.first_test_year, 1, 1)

    rows = []

    def add(name, sig):
        trades, skipped = E.run(prices, sig, cal, params)
        s = E.summarize(trades, params)
        s.pop("params")
        rows.append({"strategy": name, "n_signals": len(sig), **s})

    for th in [float(x) for x in a.thresholds.split(",")]:
        for c in pcols:
            add(f"{c[2:]} p>={th:.2f} top{a.top_k}", pick_signals(pred, c, th, a.top_k))
    f = add_features(prices)
    for r in RULES:
        sig = signals_from_rule(f, r)
        add(f"rule {r}", sig[sig["signal_date"] >= test_start])
    bench = pred[["symbol", "trade_date"]].rename(columns={"trade_date": "signal_date"})
    add("benchmark_every_session", bench)
    summary = pd.DataFrame(rows)
    auc = yearly_auc(pred, pcols)

    REPORTS.mkdir(exist_ok=True)
    summary.to_csv(REPORTS / "model_summary.csv", index=False)
    lines = [
        f"# Mô hình xác suất lãi sau phí ở D+2 ({a.universe}, walk-forward từ {a.first_test_year})", "",
        UNIVERSE_NOTE.get(a.universe, ""), "",
        f"> {DISCLAIMER}", "",
        "Nhãn: mua mở cửa phiên sau ngày tín hiệu, bán ATC 2 phiên sau đó, lãi sau phí và thuế > 0.",
        "Mỗi năm kiểm tra Y: huấn luyện trên các dòng có nhãn đã biết trước ngày đầu năm Y, rồi dự đoán năm Y.",
        f"Đặc trưng ({len(MODEL_FEATURES)}): {', '.join(MODEL_FEATURES)}.",
        f"Tín hiệu mô hình: p >= ngưỡng, tối đa {a.top_k} mã mỗi ngày (p cao nhất). Luật mốc tính cùng giai đoạn.",
        "Lưu ý: nhiều ngưỡng được so trên cùng giai đoạn kiểm tra, nên chọn ngưỡng tốt nhất ở đây là lạc quan "
        "(thiên lệch chọn lựa); AUC quanh 0,5 đến 0,56 nghĩa là khả năng phân biệt yếu.", "",
        "## So sánh chiến lược (cùng giai đoạn kiểm tra)", "", fmt(summary.set_index("strategy")), "",
        "## AUC ngoài mẫu theo năm", "", auc.to_markdown(index=False, floatfmt=".3f"), "",
    ]
    (REPORTS / "model_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(summary.to_string(index=False))
    print(auc.to_string(index=False))
    print(f"\n{DISCLAIMER}\nWrote {REPORTS / 'model_summary.md'}")


if __name__ == "__main__":
    main()
