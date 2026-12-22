import json
from datetime import date, datetime

import pyarrow.parquet as pq
import pytest

from ingest import backfill
from ingest.sources import VN_TZ
from ingest.store import SCHEMA, read_symbol, to_table, write_symbol

NOW = datetime(2026, 12, 18, 16, 0, tzinfo=VN_TZ)
T = [int(datetime(2026, 12, d, tzinfo=VN_TZ).timestamp()) for d in (16, 17, 18)]
UDF = {"s": "ok", "t": T, "o": [95.0, 96.1, 97.0], "h": [96.5, 97.2, 98.0], "l": [94.8, 95.9, 96.5],
       "c": [96.0, 97.0, 97.5], "v": [1200300, 980000, 450000]}


def rows(sym="FPT"):
    return [(sym, date(2026, 12, d), 1.0, 2.0, 0.5, 1.5, 100, True, "vndirect_dchart") for d in (17, 16)]


def test_roundtrip_schema_sorted(tmp_path):
    p = write_symbol("FPT", to_table(rows(), NOW), root=tmp_path)
    assert p.name == "FPT.parquet" and not (p.parent / "FPT.parquet.tmp").exists()
    t = read_symbol("FPT", root=tmp_path)
    assert t.schema == SCHEMA and pq.read_schema(p).names == SCHEMA.names
    assert t.column("trade_date").to_pylist() == [date(2026, 12, 16), date(2026, 12, 17)]
    assert str(t.column("ingested_at")[0].as_py().tzinfo) == "UTC"


def test_rejects_duplicates_nulls_and_wrong_symbol(tmp_path):
    with pytest.raises(ValueError):
        to_table(rows() + rows()[:1], NOW)
    bad = [r[:5] + (None,) + r[6:] for r in rows()]
    with pytest.raises(ValueError):
        to_table(bad, NOW)
    with pytest.raises(ValueError):
        write_symbol("HPG", to_table(rows(), NOW), root=tmp_path)


def test_replace_is_atomic_overwrite(tmp_path):
    write_symbol("FPT", to_table(rows(), NOW), root=tmp_path)
    write_symbol("FPT", to_table(rows()[:1], NOW), root=tmp_path)
    assert read_symbol("FPT", root=tmp_path).num_rows == 1


class Resp:
    def __init__(self, payload):
        self.content = json.dumps(payload).encode()


class FakeSession:
    def __init__(self, by_url):
        self.by_url, self.calls = by_url, []

    def request(self, method, url, **kw):
        self.calls.append(url)
        v = self.by_url[url]
        if isinstance(v, Exception):
            raise v
        return Resp(v)


def test_fallback_to_vietcap_when_primary_fails():
    from ingest.sources import SOURCES
    s = FakeSession({SOURCES["vndirect_dchart"].url: OSError("down"),
                     SOURCES["vietcap"].url: [dict(UDF, symbol="FPT", c=[96000, 97000, 97500])]})
    saved = []
    name, got = backfill.fetch_rows(s, "FPT", date(2015, 1, 1), NOW, save=lambda *a: saved.append(a[:2]))
    assert name == "vietcap" and [r[5] for r in got] == [96000.0, 97000.0, 97500.0]
    assert saved == [("vietcap", "FPT")]


def test_run_continues_after_symbol_failure(monkeypatch):
    def fake_fetch(session, sym, start, now):
        if sym == "BAD":
            raise RuntimeError("all sources failed")
        return "vndirect_dchart", rows(sym)
    monkeypatch.setattr(backfill, "fetch_rows", fake_fetch)
    written = []
    failed, counts = backfill.run(["ACB", "BAD", "FPT"], None, NOW, write=lambda s, t: written.append((s, t.num_rows)))
    assert failed == ["BAD"] and written == [("ACB", 2), ("FPT", 2)] and counts["FPT"][0] == 2
