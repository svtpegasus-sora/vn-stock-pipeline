"""Probe candidate public sources of VN daily prices (M0). Not part of the pipeline.

    python -m ingest.probe_sources [SYMBOL ...]        default: FPT VNM HPG

For each source and symbol: fetch the full daily history since 2015, save the raw response under
<data>/raw/_probe/<source>/, and print rows, first/last date and a few closes used to judge adjustment.
At least 3 s between any two network calls; retries with backoff; honest User-Agent; no login.
Responses are data only.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone

from ingest.http import DATA_ROOT, PoliteSession

VN_TZ = timezone(timedelta(hours=7))
START = datetime(2015, 1, 1, tzinfo=VN_TZ)
PROBE_DIR = DATA_ROOT / "raw" / "_probe"
CHECK_DATES = ["2015-06-01", "2018-06-01", "2022-06-01", "2026-06-01"]


def _ts_rows(t, o, h, l, c, v):
    out = {}
    for i, ts in enumerate(t):
        d = datetime.fromtimestamp(int(ts), VN_TZ).date()
        out[d] = (o[i], h[i], l[i], c[i], v[i])
    return out


def entrade(s: PoliteSession, sym: str, now: datetime):
    url = "https://services.entrade.com.vn/chart-api/v2/ohlcs/stock"
    p = {"from": int(START.timestamp()), "to": int(now.timestamp()), "symbol": sym, "resolution": "1D"}
    r = s.get(url, params=p)
    j = r.json()
    return r.content, "json", _ts_rows(j["t"], j["o"], j["h"], j["l"], j["c"], j["v"])


def vndirect_dchart(s: PoliteSession, sym: str, now: datetime):
    url = "https://dchart-api.vndirect.com.vn/dchart/history"
    p = {"resolution": "D", "symbol": sym, "from": int(START.timestamp()), "to": int(now.timestamp())}
    r = s.get(url, params=p)
    j = r.json()
    return r.content, "json", _ts_rows(j["t"], j["o"], j["h"], j["l"], j["c"], j["v"])


def vndirect_finfo(s: PoliteSession, sym: str, now: datetime):
    url = "https://finfo-api.vndirect.com.vn/v4/stock_prices"
    p = {"sort": "date", "q": f"code:{sym}~date:gte:{START.date()}", "size": 5000, "page": 1}
    r = s.get(url, params=p)
    j = r.json()
    rows = {}
    for x in j.get("data", []):
        rows[date.fromisoformat(x["date"])] = (x.get("open"), x.get("high"), x.get("low"), x.get("close"), x.get("nmVolume"))
        rows[date.fromisoformat(x["date"])] += (x.get("adClose"),)
    return r.content, "json", rows


def vietcap(s: PoliteSession, sym: str, now: datetime):
    url = "https://trading.vietcap.com.vn/api/chart/OHLCChart/gap-chart"
    days = (now.date() - START.date()).days + 5
    body = {"timeFrame": "ONE_DAY", "symbols": [sym], "to": int(now.timestamp()), "countBack": days}
    r = s.post(url, json=body)
    j = r.json()
    j0 = j[0] if isinstance(j, list) else j
    return r.content, "json", _ts_rows(j0["t"], j0["o"], j0["h"], j0["l"], j0["c"], j0["v"])


def yahoo(s: PoliteSession, sym: str, now: datetime):
    # Same endpoint yfinance uses, called directly so the User-Agent stays honest (yfinance impersonates a browser).
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}.VN"
    p = {"period1": int(START.timestamp()), "period2": int(now.timestamp()), "interval": "1d", "events": "div,split"}
    r = s.get(url, params=p)
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose") or [None] * len(res["timestamp"])
    rows = {}
    for i, ts in enumerate(res["timestamp"]):
        d = datetime.fromtimestamp(ts, VN_TZ).date()
        rows[d] = (q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i], adj[i])
    return r.content, "json", rows


# yahoo() kept for the record only: Yahoo terms forbid automated collection (docs/data-sources.md).
SOURCES = {"vietcap": vietcap, "vndirect_dchart": vndirect_dchart,
           "vndirect_finfo": vndirect_finfo, "entrade": entrade}


def near(rows: dict, iso: str):
    d = date.fromisoformat(iso)
    for k in range(7):
        if d + timedelta(days=k) in rows:
            return rows[d + timedelta(days=k)]
    return None


def main(argv: list[str]) -> int:
    syms = [x.upper() for x in argv] or ["FPT", "VNM", "HPG"]
    now = datetime.now(VN_TZ)
    s = PoliteSession(min_interval=3.0)
    report = {}
    for name, fn in SOURCES.items():
        for sym in syms:
            key = f"{name}:{sym}"
            try:
                raw, ext, rows = fn(s, sym, now)
            except Exception as e:  # probe: record any failure and go on
                report[key] = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}"}
                print(key, "FAIL", report[key]["error"], flush=True)
                continue
            out = PROBE_DIR / name / f"{sym}_{now:%Y%m%d}.{ext}"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(raw)
            ds = sorted(rows)
            rep = {"ok": bool(ds), "rows": len(ds), "first": str(ds[0]) if ds else None,
                   "last": str(ds[-1]) if ds else None, "raw": str(out),
                   "check": {c: near(rows, c) for c in CHECK_DATES}}
            report[key] = rep
            print(key, rep["rows"], rep["first"], rep["last"], {c: (v[3] if v else None) for c, v in rep["check"].items()}, flush=True)
    path = PROBE_DIR / f"report_{now:%Y%m%d_%H%M}.json"
    path.write_text(json.dumps(report, default=str, indent=1), encoding="utf-8")
    print("report:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
