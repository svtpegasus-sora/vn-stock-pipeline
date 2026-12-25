"""API tests on a small hand-made extract (and one smoke test on the real one when it exists)."""
from __future__ import annotations

import datetime as dt
import os
import warnings
from pathlib import Path

import pandas as pd
import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from api.ratelimit import RateLimit
from api.store import DASHBOARD, Store

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    from fastapi.testclient import TestClient

    from api.main import create_app

D = pd.Timestamp


def _write(folder, name, df):
    df.to_parquet(folder / f"{name}.parquet", index=False)


@pytest.fixture
def data(tmp_path):
    dash, rep = tmp_path / "dashboard", tmp_path / "reports"
    dash.mkdir(), rep.mkdir()
    days = pd.bdate_range("2026-12-01", "2026-12-22")
    _write(dash, "meta", pd.DataFrame({"exported_at": [pd.Timestamp("2026-12-22 10:00", tz="UTC")],
                                        "last_session": [dt.date(2026, 12, 22)],
                                        "last_ingested_at": [pd.Timestamp("2026-12-22 16:00", tz="Asia/Ho_Chi_Minh")],
                                        "warehouse_modified": [pd.Timestamp("2026-12-22 09:59", tz="UTC")]}))
    syms = ["AAA", "BBB", "CCC", "VNM"]
    _write(dash, "symbols", pd.DataFrame({
        "symbol": syms, "first_date": D("2026-12-01"), "last_date": [D("2026-12-22")] * 3 + [D("2026-12-10")],
        "n_sessions": 16, "n_missing_sessions": 0.0, "last_close": [10000.0, 20000.0, None, 30000.0], "last_source": "x",
        "in_vn30": [True, True, False, False], "in_hose": [True, True, True, False], "universe_as_of": D("2026-12-22"),
        "ever_in_vn30": [True, True, False, True]}))
    rows = [{"symbol": s, "trade_date": d, "open": 1.0 + i, "high": 2.0 + i, "low": 0.5 + i, "close": 1.5 + i, "volume": 100 * i,
             "ma20": None, "ma50": None, "rsi14": 50.0, "pct_change": 0.01, "is_zero_volume": i == 0, "is_extreme_move": False}
            for s in reversed(syms) for i, d in enumerate(days)]  # unsorted on purpose: the store sorts
    _write(dash, "prices", pd.DataFrame(rows))
    _write(dash, "vn30_membership", pd.DataFrame({
        "symbol": ["AAA", "BBB", "VNM"], "valid_from": [D("2014-07-28"), D("2020-01-01"), D("2014-07-28")],
        "valid_to": [pd.NaT, pd.NaT, D("2020-01-01")], "is_current": [True, True, False]}))
    _write(dash, "market", pd.DataFrame({
        "trade_date": days, "vn30_change": 0.001, "hose_change": [None] + [0.002] * (len(days) - 1), "n_up": 1, "n_down": 2,
        "n_flat": 0, "vn30_up": 1, "vn30_down": 1, "value_traded": 1e9, "hose_complete": True, "vn30_index": 100.0,
        "hose_index": 100.0}))
    sig = pd.DataFrame({"signal_date": [D("2026-12-21")] * 2 + [D("2026-12-22")] * 2, "symbol": ["AAA", "BBB", "BBB", "AAA"],
                        "rank": [1, 2, 1, 2], "probability": [0.6, 0.4, 0.8, 0.3], "is_signal": [True, False, True, False],
                        "ref_price": 10000.0, "max_entry_price": 10600.0, "take_profit": 10400.0, "stop_loss": 9600.0,
                        "entry_date": D("2026-12-23"), "earliest_exit_date": D("2026-12-25"), "hold_rule": "Mua ... 10,600",
                        "model": ["hgb_vn30_t2"] * 2 + ["hgb_hose_liquid_t2"] * 2, "threshold": 0.75,
                        "threshold_method": "nested", "disclaimer": "quá khứ"})
    _write(dash, "signals", sig)
    q = {c: 0 for c in ["n_duplicates_dropped", "n_off_calendar", "n_ohlc_repaired", "n_missing_sessions", "n_limit_breach",
                        "n_extreme_move", "n_null_ohlv", "sessions_behind"]}
    _write(dash, "quality", pd.DataFrame([
        {"symbol": "_ALL_", "n_rows": 64, "n_zero_volume": 4, "share_clean": 0.9375, **q},
        *[{"symbol": s, "n_rows": 16, "n_zero_volume": 1, "share_clean": 0.9375, "first_date": D("2026-12-01"),
           "last_date": D("2026-12-22"), **q} for s in syms]]))
    _write(dash, "dbt_results", pd.DataFrame({"kind": ["test", "test"], "status": ["pass", "warn"], "n": [49, 2],
                                              "generated_at": pd.Timestamp("2026-12-22 09:58", tz="UTC")}))
    pd.DataFrame([{"config": c, "exit": e, "n_trades": 10, "win_rate": 0.5, "avg_net_return": r, "median_net_return": r,
                   "max_drawdown": -0.1, "cagr": g, "final_equity": 1.1}
                  for c, e, r, g in [("A: VN30", "ATC D+2", 0.003, 0.01), ("A: VN30", "ATR (lồng)", 0.001, 0.004),
                                     ("B: HOSE", "ATC D+2", 0.011, 0.045), ("B: HOSE", "ATR (lồng)", 0.014, 0.028)]]
                 ).to_csv(rep / "tonight_config.csv", index=False)
    pd.DataFrame({"exit_date": ["2019-01-08", "2019-02-11"], "A: VN30": [0.99, 1.02], "B: HOSE": [0.995, None]}).to_csv(
        rep / "tonight_config_equity.csv", index=False)
    pd.DataFrame({"year": [2019, 2020], "A: VN30 n": [19.0, None], "A: VN30 win_rate": [0.47, None], "A: VN30 avg_net": [-0.008, None],
                  "B: HOSE n": [18.0, 72.0], "B: HOSE win_rate": [0.33, 0.57], "B: HOSE avg_net": [0.0006, 0.0065]}).to_csv(
        rep / "tonight_config_yearly.csv", index=False)
    return dash, rep


@pytest.fixture
def client(data):
    return TestClient(create_app(Store(*data), rate_limit=0))


def test_health_and_freshness(client):
    assert client.get("/health").json() == {"status": "ok", "last_session": "2026-12-22", "exported_at": "2026-12-22T10:00:00Z"}
    f = client.get("/v1/freshness").json()
    assert f["n_symbols"] == 4 and f["n_price_rows"] == 64 and f["last_ingested_at"] == "2026-12-22T16:00:00+07:00"


def test_missing_extract_is_503_but_health_answers(tmp_path):
    c = TestClient(create_app(Store(tmp_path, tmp_path), rate_limit=0))
    assert c.get("/health").json()["status"] == "no_data"
    r = c.get("/v1/symbols")
    assert r.status_code == 503 and r.json()["error"]["code"] == "data_missing"
    assert c.get("/v1/backtest").json()["error"]["details"] == {"file": "tonight_config.csv"}


def test_symbols_filters_and_pages(client):
    r = client.get("/v1/symbols", params={"page_size": 3}).json()
    assert [s["symbol"] for s in r["items"]] == ["AAA", "BBB", "CCC"] and r["total"] == 4 and r["total_pages"] == 2
    assert [s["symbol"] for s in client.get("/v1/symbols", params={"page": 2, "page_size": 3}).json()["items"]] == ["VNM"]
    assert [s["symbol"] for s in client.get("/v1/symbols?in_vn30=true").json()["items"]] == ["AAA", "BBB"]
    assert [s["symbol"] for s in client.get("/v1/symbols?prefix=vn").json()["items"]] == ["VNM"]
    assert client.get("/v1/symbols/ccc").json()["last_close"] is None
    r = client.get("/v1/symbols", params={"page": 3, "page_size": 3})
    assert r.status_code == 404 and r.json()["error"]["details"] == {"total_pages": 2}
    assert client.get("/v1/symbols?prefix=ZZ").json() == {"items": [], "page": 1, "page_size": 100, "total": 0, "total_pages": 1}


def test_symbol_errors(client):
    r = client.get("/v1/symbols/XYZ")
    assert r.status_code == 404 and r.json()["error"]["code"] == "symbol_not_found"
    r = client.get("/v1/prices/A-B")
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_parameter"
    assert r.json()["error"]["details"][0]["where"] == "path.symbol"
    assert client.get("/v1/prices/AAA?page_size=1001").status_code == 422
    assert client.get("/v1/prices/AAA?page=0").status_code == 422
    assert client.get("/v1/prices/AAA?order=up").status_code == 422


def test_prices_order_and_range(client):
    r = client.get("/v1/prices/aaa", params={"page_size": 2}).json()
    assert [p["trade_date"] for p in r["items"]] == ["2026-12-22", "2026-12-21"] and r["total"] == 16
    assert set(r["items"][0]) >= {"open", "close", "volume", "rsi14", "is_zero_volume"} and "symbol" not in r["items"][0]
    r = client.get("/v1/prices/AAA", params={"order": "asc", "start": "2026-12-03", "end": "2026-12-07"}).json()
    assert [p["trade_date"] for p in r["items"]] == ["2026-12-03", "2026-12-04", "2026-12-07"]
    assert r["items"][0]["ma20"] is None
    assert client.get("/v1/prices/VNM").json()["items"][0]["trade_date"] == "2026-12-22"  # other symbols kept apart
    r = client.get("/v1/prices/AAA", params={"start": "2026-12-10", "end": "2026-12-01"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_range"


def test_vn30_point_in_time(client):
    assert [m["symbol"] for m in client.get("/v1/vn30").json()["members"]] == ["AAA", "BBB"]
    old = client.get("/v1/vn30?date=2019-12-31").json()
    assert [m["symbol"] for m in old["members"]] == ["AAA", "VNM"] and old["n_members"] == 2
    assert [m["symbol"] for m in client.get("/v1/vn30?date=2020-01-01").json()["members"]] == ["AAA", "BBB"]  # valid_to excluded
    r = client.get("/v1/vn30?date=2014-01-01")
    assert r.status_code == 404 and r.json()["error"]["code"] == "before_history"


def test_market_newest_first(client):
    r = client.get("/v1/market", params={"page_size": 2}).json()
    assert [d["trade_date"] for d in r["items"]] == ["2026-12-22", "2026-12-21"]
    r = client.get("/v1/market", params={"end": "2026-12-01"}).json()
    assert r["total"] == 1 and r["items"][0]["hose_change"] is None


def test_signals(client):
    s = client.get("/v1/signals/latest").json()
    assert s["signal_date"] == "2026-12-22" and s["n_picks"] == 1 and [i["symbol"] for i in s["items"]] == ["BBB", "AAA"]
    assert (s["entry_date"], s["exit_date"], s["disclaimer"]) == ("2026-12-23", "2026-12-25", "quá khứ")
    assert (s["training_set"], s["config_in_use"], s["matches_config_in_use"], s["notes"]) == ("HOSE", "B: HOSE", True, [])
    pick, other = s["items"]
    assert (pick["max_entry_price"], pick["take_profit"], pick["stop_loss"]) == (10600.0, 10400.0, 9600.0)
    assert pick["hold_rule"].startswith("Mua")
    assert (other["max_entry_price"], other["take_profit"], other["stop_loss"], other["hold_rule"]) == (None,) * 4
    assert "10" not in s["rule"]  # the day-level rule names no symbol's prices
    old = client.get("/v1/signals/2026-12-21").json()
    assert old["items"][0]["symbol"] == "AAA" and old["training_set"] == "VN30" and old["matches_config_in_use"] is False
    assert "khác cấu hình đang dùng (B: HOSE)" in old["notes"][0]


def test_signals_night_without_picks(client, data):
    path = data[0] / "signals.parquet"
    pd.read_parquet(path).assign(is_signal=False).to_parquet(path, index=False)
    s = client.get("/v1/signals/latest").json()
    assert s["n_picks"] == 0 and s["notes"][0].startswith("Không mã nào đạt ngưỡng 75%")
    assert all(i[k] is None for i in s["items"] for k in ("max_entry_price", "take_profit", "stop_loss", "hold_rule"))
    assert all(i["ref_price"] == 10000.0 for i in s["items"])
    r = client.get("/v1/signals/2026-12-01")
    assert r.status_code == 404 and r.json()["error"]["details"]["available_dates"] == ["2026-12-21", "2026-12-22"]
    assert client.get("/v1/signals/hom-nay").status_code == 422


def test_backtest(client):
    b = client.get("/v1/backtest").json()
    assert (b["in_use"], b["in_use_exit"]) == ("B: HOSE", "ATC D+2") and len(b["items"]) == 4
    assert "lời khuyên đầu tư" in b["disclaimer"]
    e = client.get("/v1/backtest/equity").json()
    assert e["config"] == "B: HOSE" and e["items"] == [{"exit_date": "2019-01-08", "equity": 0.995}]  # gaps dropped
    assert len(client.get("/v1/backtest/equity?config=vn30").json()["items"]) == 2
    y = client.get("/v1/backtest/yearly?config=vn30").json()["items"]
    assert y == [{"year": 2019, "n_trades": 19, "win_rate": 0.47, "avg_net_return": -0.008},
                 {"year": 2020, "n_trades": 0, "win_rate": None, "avg_net_return": None}]
    assert client.get("/v1/backtest/yearly?config=all").status_code == 422


def test_quality(client, data):
    q = client.get("/v1/quality").json()
    assert q["n_rows"] == 64 and q["share_clean"] == 0.9375  # the _ALL_ row, not the sum of symbol rows
    assert q["issues"][0] == {"issue": "n_zero_volume", "label": "Ngày không có giao dịch", "n_rows": 4, "share": 0.0625}
    assert q["dbt"] == [{"kind": "test", "status": "pass", "n": 49}, {"kind": "test", "status": "warn", "n": 2}]
    assert client.get("/v1/quality/bbb").json()["n_zero_volume"] == 1
    (data[0] / "dbt_results.parquet").unlink()
    assert client.get("/v1/quality").json()["dbt"] == []


def test_new_export_is_picked_up(client, data):
    path = data[0] / "meta.parquet"
    m = pd.read_parquet(path).assign(last_session=[dt.date(2026, 12, 23)])
    m.to_parquet(path, index=False)
    st = path.stat()
    os.utime(path, (st.st_atime, st.st_mtime + 5))
    assert client.get("/health").json()["last_session"] == "2026-12-23"


def test_read_only_and_errors_have_one_shape(client):
    r = client.post("/v1/symbols")
    assert r.status_code == 405 and r.json()["error"]["code"] == "method_not_allowed"
    r = client.get("/v2/anything")
    assert r.status_code == 404 and set(r.json()["error"]) == {"code", "message", "details"}


def test_openapi_documents_every_route_in_vietnamese(client):
    spec = client.get("/openapi.json").json()
    ops = [(p, m, o) for p, item in spec["paths"].items() for m, o in item.items()]
    assert {m for _, m, _ in ops} == {"get"} and len(ops) == 14
    for path, _, op in ops:
        assert op.get("summary") and op.get("tags"), path
    assert all(t["description"] for t in spec["tags"])
    assert "lời khuyên đầu tư" in spec["info"]["description"]
    assert spec["components"]["schemas"]["Price"]["properties"]["rsi14"]["description"].startswith("RSI 14 phiên")


def test_sample_signals_match_the_sample_backtest():
    sample = Path(__file__).resolve().parents[2] / "app" / "sample"
    c = TestClient(create_app(Store(sample, sample), rate_limit=0))
    s = c.get("/v1/signals/latest").json()
    assert s["matches_config_in_use"] is True and s["config_in_use"] == c.get("/v1/backtest").json()["in_use"]


def test_rate_limit_window():
    now = [0.0]
    app = Starlette(routes=[Route("/v1/x", lambda r: PlainTextResponse("ok")), Route("/health", lambda r: PlainTextResponse("ok"))])
    app.add_middleware(RateLimit, limit=2, window=60, clock=lambda: now[0])
    c = TestClient(app)
    assert [c.get("/v1/x").headers["X-RateLimit-Remaining"] for _ in range(2)] == ["1", "0"]
    r = c.get("/v1/x")
    assert r.status_code == 429 and r.headers["Retry-After"] == "60" and r.json()["error"]["code"] == "rate_limited"
    assert c.get("/health").status_code == 200  # exempt
    now[0] = 30.0
    assert c.get("/v1/x").headers["Retry-After"] == "30"
    now[0] = 60.5
    assert c.get("/v1/x").status_code == 200


def test_rate_limit_on_by_default(data):
    c = TestClient(create_app(Store(*data), rate_limit=3))
    assert [c.get("/v1/symbols").status_code for _ in range(4)] == [200, 200, 200, 429]


@pytest.mark.skipif(not (DASHBOARD / "prices.parquet").exists(), reason="real extract not built (python -m app.export)")
def test_real_extract_smoke():
    c = TestClient(create_app(rate_limit=0))
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/v1/vn30").json()["n_members"] == 30
    assert c.get("/v1/prices/FPT?page_size=1").json()["total"] > 2000
    assert c.get("/v1/backtest").status_code == 200
