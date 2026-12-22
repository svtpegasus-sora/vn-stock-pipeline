"""Which configuration should signals.tonight use? Compares, on point-in-time VN30 from 2019, all with the nested
threshold (HGB, top 3 per day):

  A  train on point-in-time VN30 rows (current signals.tonight)
  B  train on liquid HOSE rows (hose_model liquidity filter), market features over liquid HOSE
and for each, selling at the ATC of D+2 vs ATR exits chosen per year (nested, backtest/exits.py).

Decision rule, fixed before running: B replaces A only if both mean net return per trade and CAGR are higher;
ATR exits replace ATC D+2 only if the nested ATR variant's CAGR is higher for the chosen model.

    python -m backtest.tonight_config

Writes backtest/reports/tonight_config.md, .csv, tonight_config_equity.csv
and tonight_config_yearly.csv. Results come from past data and are not investment advice.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from backtest import engine as E
from backtest.exits import EXTRA_GRID, Paths, hold_sessions, nested_variant, run_variants, sleeve_params
from backtest.features import add_features
from backtest.hose_model import make_hose_dataset
from backtest.model import make_dataset, make_models, walk_forward
from backtest.nested import nested_signals
from backtest.run_rules import by_year

REPORTS = Path(__file__).resolve().parent / "reports"
MIN_VALUE, MIN_PRICE = 10e9, 5000


def predictions(con, first_test_year=2018):
    """Out-of-sample HGB predictions on point-in-time VN30 rows for configs A and B, plus the price frame."""
    from backtest.data import load_prices
    hgb = {"hgb": make_models()["hgb"]}
    vn30 = load_prices(con, "VN30_PIT")
    pred_a = walk_forward(make_dataset(vn30), first_test_year, hgb)
    hose = load_prices(con, "HOSE")
    d = make_hose_dataset(hose, set(), MIN_VALUE, MIN_PRICE)
    pred_b = walk_forward(d, first_test_year, hgb, train_mask=d["is_liquid"], test_mask=d["is_vn30"])
    return {"A: VN30": pred_a, "B: HOSE": pred_b}, hose


def evaluate(preds: dict, prices: pd.DataFrame, cal, params: E.Params = E.Params()) -> tuple[pd.DataFrame, pd.DataFrame]:
    f = add_features(prices)
    levels = f[["symbol", "trade_date", "close", "atr14"]].rename(columns={"trade_date": "signal_date", "close": "ref"})
    levels["signal_date"] = levels["signal_date"].astype(E.NS)
    paths = Paths(prices)
    rows, choices, yearly, curves = [], [], [], {}
    for name, pred in preds.items():
        sig, ch = nested_signals(pred, prices, cal, "p_hgb", params=params)
        base, _ = E.run(prices, sig, cal, params)
        base["signal_date"] = base["signal_date"].astype(E.NS)
        s = E.summarize(base, params)
        s.pop("params")
        rows.append({"config": name, "exit": "ATC D+2", "avg_hold_sessions": 2.0, **s})
        yearly.append(by_year(base).add_prefix(f"{name} "))
        curves[name] = E.equity_curve(base, params)
        nested_t, vch = nested_variant(run_variants(base, levels, paths, params))
        s = E.summarize(nested_t, sleeve_params(params, max(EXTRA_GRID)))
        s.pop("params")
        rows.append({"config": name, "exit": "ATR (lồng)", "avg_hold_sessions": hold_sessions(nested_t, cal), **s})
        choices.append(ch.assign(config=name).merge(vch, on="year", how="left"))
    eq = pd.DataFrame(curves).sort_index().ffill()
    eq.index.name = "exit_date"
    return pd.DataFrame(rows), pd.concat(choices, ignore_index=True), pd.concat(yearly, axis=1), eq


def yearly_md(y: pd.DataFrame) -> str:
    y = y.sort_index().copy()
    for c in y.columns:
        if c.endswith(("win_rate", "avg_net")):
            y[c] = y[c].map(lambda v: "" if pd.isna(v) else f"{v:.2%}")
        else:
            y[c] = y[c].map(lambda v: "" if pd.isna(v) else f"{int(v)}")
    return y.to_markdown()


def decide(res: pd.DataFrame) -> dict:
    atc = res[res["exit"] == "ATC D+2"].set_index("config")
    a, b = atc.loc["A: VN30"], atc.loc["B: HOSE"]
    use_hose = bool(b["avg_net_return"] > a["avg_net_return"] and b["cagr"] > a["cagr"])
    model = "B: HOSE" if use_hose else "A: VN30"
    m = res[res["config"] == model].set_index("exit")
    use_atr = bool(m.loc["ATR (lồng)", "cagr"] > m.loc["ATC D+2", "cagr"])
    return {"use_hose": use_hose, "use_atr": use_atr, "model": model}


def main():
    from backtest.data import connect, load_calendar
    from backtest.run_rules import DISCLAIMER, fmt
    with connect() as con:
        cal = load_calendar(con)
        preds, prices = predictions(con)
    res, choices, yearly, eq = evaluate(preds, prices, cal)
    dec = decide(res)
    REPORTS.mkdir(exist_ok=True)
    res.to_csv(REPORTS / "tonight_config.csv", index=False)
    eq.to_csv(REPORTS / "tonight_config_equity.csv")  # ATC D+2 equity per config (used by the dashboard)
    yearly.sort_index().to_csv(REPORTS / "tonight_config_yearly.csv")
    show = res.drop(columns=["total_pnl"]).set_index(["config", "exit"])
    text = "\n".join([
        "# Cấu hình cho signals.tonight (VN30 theo thời gian, tín hiệu từ 2019)", "", f"> {DISCLAIMER}", "",
        "Cả hai dùng HGB, ngưỡng chọn lồng, tối đa 3 mã mỗi ngày, chỉ mã thuộc rổ VN30 vào ngày tín hiệu. A học trên dòng VN30 "
        "theo thời gian (bản hiện tại). B học trên dòng HOSE đủ thanh khoản (giá trị GD TB 20 phiên >= 10 tỉ, giá >= 5 000, "
        "không phiên KL 0), đặc trưng thị trường tính trên HOSE đủ thanh khoản. 'ATR (lồng)': biến thể chốt lời/cắt lỗ chọn "
        "mỗi năm từ lệnh đã đóng của các năm trước; đường vốn chia theo số phiên giữ tối đa.", "",
        "Luật quyết định (đặt trước khi chạy): B thay A chỉ khi cả lợi nhuận TB/lệnh sau phí và CAGR cao hơn; ATR thay bán "
        "ATC D+2 chỉ khi CAGR của ATR (lồng) cao hơn với mô hình được chọn.", "",
        fmt(show), "",
        f"**Quyết định:** mô hình {dec['model']}; thoát lệnh {'ATR (lồng)' if dec['use_atr'] else 'bán ATC D+2'}.", "",
        "## Bán ATC D+2: theo năm", "", yearly_md(yearly), "",
        "Đọc kết quả: ở cả A và B, phần lớn lệnh rơi vào 2019-2022; từ 2023 ngưỡng lồng cao nên rất ít tín hiệu. "
        "Lợi thế vì thế dựa trên ít lệnh và không đều theo năm.", "",
        "## Ngưỡng và biến thể thoát chọn mỗi năm", "", choices.to_markdown(index=False, floatfmt=".4f"), "",
        "Lưu ý: tập huấn luyện của B là cổ phiếu HOSE còn niêm yết hôm nay cộng các mã từng thuộc VN30, nên phần HOSE vẫn có "
        "thiên lệch sống sót; phần chấm điểm và giao dịch chỉ dùng VN30 theo thời gian.", ""])
    (REPORTS / "tonight_config.md").write_text(text, encoding="utf-8")
    print(show.to_string())
    print(dec)


if __name__ == "__main__":
    main()
