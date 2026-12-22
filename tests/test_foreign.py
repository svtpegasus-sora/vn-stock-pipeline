import json
from datetime import date, datetime

import pyarrow.parquet as pq

from ingest import foreign
from ingest.sources import VN_TZ


def item(sym, day="2026-12-22", buy=100, kind="STOCK"):
    return {"listingInfo": {"symbol": sym, "tradingDate": day, "listedShare": 1000, "stockType": kind},
            "matchPrice": {"foreignBuyVolume": buy, "foreignSellVolume": 50, "foreignBuyValue": 1.5e6,
                           "foreignSellValue": 7.5e5, "currentRoom": 300, "totalRoom": 490}}


def test_parse_and_skip_non_stock():
    rows = foreign.parse([item("fpt"), item("E1VFVN30", kind="ETF"), {"listingInfo": {}}])
    assert len(rows) == 1 and rows[0]["symbol"] == "FPT" and rows[0]["trade_date"] == date(2026, 12, 22)
    assert rows[0]["foreign_buy_volume"] == 100 and rows[0]["total_room"] == 490


def test_open_session_not_written(tmp_path):
    rows = foreign.parse([item("FPT")])
    assert foreign.write(rows, datetime(2026, 12, 22, 14, 30, tzinfo=VN_TZ), root=tmp_path) == []
    paths = foreign.write(rows, datetime(2026, 12, 22, 15, 5, tzinfo=VN_TZ), root=tmp_path)
    assert [p.name for p in paths] == ["2026-12-22.parquet"]
    # next morning before the open, the board still shows yesterday: that session is closed
    assert foreign.write(rows, datetime(2026, 12, 23, 8, 0, tzinfo=VN_TZ), root=tmp_path)


def test_file_per_day_no_duplicates(tmp_path):
    rows = foreign.parse([item("FPT", buy=1), item("FPT", buy=2), item("HPG"), item("VNM", day="2026-12-21")])
    (tmp_path / "raw" / "foreign_flows").mkdir(parents=True)
    old = tmp_path / "raw" / "foreign_flows" / "2026-12-21.parquet"
    old.write_bytes(b"complete older file")
    paths = foreign.write(rows, datetime(2026, 12, 22, 16, 0, tzinfo=VN_TZ), root=tmp_path)
    t = pq.read_table(paths[-1]).to_pylist()
    # VNM still shows an older day (suspended): it must not replace that day's complete file
    assert [p.name for p in paths] == ["2026-12-22.parquet"] and old.read_bytes() == b"complete older file"
    assert [(r["symbol"], r["foreign_buy_volume"]) for r in t] == [("FPT", 2), ("HPG", 100)]
    assert pq.read_schema(paths[0]) == foreign.SCHEMA


class Resp:
    def __init__(self, payload):
        self.content = json.dumps(payload).encode()


def test_run_batches_and_isolates_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(foreign, "BATCH", 2)

    class S:
        calls = []

        def post(self, url, json):
            self.calls.append(json["symbols"])
            if "BAD" in json["symbols"]:
                raise OSError("down")
            return Resp([item(s) for s in json["symbols"]])

    failed, paths = foreign.run(["AAA", "BBB", "BAD", "CCC"], S(), datetime(2026, 12, 22, 16, 0, tzinfo=VN_TZ), root=tmp_path)
    assert S.calls == [["AAA", "BBB"], ["BAD", "CCC"]] and failed == ["BAD", "CCC"]
    assert pq.read_table(paths[0]).column("symbol").to_pylist() == ["AAA", "BBB"]
