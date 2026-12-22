"""Source adapters: build the request, parse the raw response into contract rows. Parsing is pure (no network)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Callable

VN_TZ = timezone(timedelta(hours=7))
CLOSE_HOUR = 15  # HOSE closes 14:45; after 15:00 VN time today's candle is final

# contract column order, without ingested_at (added on write)
COLUMNS = ["symbol", "trade_date", "open", "high", "low", "close", "volume", "is_adjusted", "source"]


@dataclass(frozen=True)
class Source:
    name: str
    method: str
    url: str
    build: Callable[[str, datetime, datetime], dict]   # -> requests kwargs (params / json)
    parse: Callable[[bytes | dict | list, str], list[tuple]]


def _udf_rows(j: dict, symbol: str, scale: float, source: str) -> list[tuple]:
    """TradingView-UDF style {t,o,h,l,c,v}. Duplicate dates: keep the later one."""
    t = j.get("t") or []
    cols = [j.get(k) or [] for k in "ohlcv"]
    if any(len(c) != len(t) for c in cols):
        raise ValueError(f"{source} {symbol}: array lengths differ: t={len(t)} {[len(c) for c in cols]}")
    rows = {}
    for i, ts in enumerate(t):
        d = datetime.fromtimestamp(int(ts), VN_TZ).date()
        o, h, l, c, v = (col[i] for col in cols)
        if c is None:
            continue
        f = lambda x: None if x is None else round(float(x) * scale, 4)
        rows[d] = (symbol, d, f(o), f(h), f(l), f(c), None if v is None else int(v), True, source)
    return [rows[d] for d in sorted(rows)]


def _dchart_parse(j, symbol):
    if isinstance(j, dict) and j.get("s") == "no_data":
        return []
    if not isinstance(j, dict) or j.get("s") not in ("ok", None):
        raise ValueError(f"vndirect_dchart {symbol}: unexpected status {j.get('s') if isinstance(j, dict) else type(j)}")
    return _udf_rows(j, symbol, 1000.0, "vndirect_dchart")   # thousand VND -> VND


def _vietcap_parse(j, symbol):
    if not isinstance(j, list):
        raise ValueError(f"vietcap {symbol}: expected a list, got {type(j).__name__}")
    if not j:
        return []
    item = next((x for x in j if x.get("symbol") == symbol), None)
    if item is None:
        raise ValueError(f"vietcap {symbol}: symbol missing in response")
    return _udf_rows(item, symbol, 1.0, "vietcap")


def _entrade_parse(j, symbol):
    return _udf_rows(j, symbol, 1000.0, "entrade")


SOURCES = {
    "vndirect_dchart": Source(
        "vndirect_dchart", "GET", "https://dchart-api.vndirect.com.vn/dchart/history",
        lambda sym, start, end: {"params": {"resolution": "D", "symbol": sym,
                                            "from": int(start.timestamp()), "to": int(end.timestamp())}},
        _dchart_parse),
    "vietcap": Source(
        "vietcap", "POST", "https://trading.vietcap.com.vn/api/chart/OHLCChart/gap-chart",
        lambda sym, start, end: {"json": {"timeFrame": "ONE_DAY", "symbols": [sym], "to": int(end.timestamp()),
                                          "countBack": (end.date() - start.date()).days + 5}},
        _vietcap_parse),
    "entrade": Source(
        "entrade", "GET", "https://services.entrade.com.vn/chart-api/v2/ohlcs/stock",
        lambda sym, start, end: {"params": {"from": int(start.timestamp()), "to": int(end.timestamp()),
                                            "symbol": sym, "resolution": "1D"}},
        _entrade_parse),
}
PRIMARY, FALLBACKS = "vndirect_dchart", ("vietcap", "entrade")


def closed_only(rows: list[tuple], now: datetime, start: date | None = None) -> list[tuple]:
    """Drop today's candle before 15:00 VN, anything after today, and anything before start."""
    now = now.astimezone(VN_TZ)
    last = now.date() if now.hour >= CLOSE_HOUR else now.date() - timedelta(days=1)
    return [r for r in rows if r[1] <= last and (start is None or r[1] >= start) and r[1].weekday() < 5]
