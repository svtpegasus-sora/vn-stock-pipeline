import pytest

from ingest import backfill, universe
from ingest.symbols import VN30


def test_parse_keeps_only_stock_codes():
    payload = [{"symbol": "fpt"}, {"symbol": "C32"}, {"symbol": "E1VFVN30"}, {"symbol": "FUEVFVND"}, {"symbol": "AAA"}, {"x": 1}]
    assert universe.parse(payload, "HOSE") == ["AAA", "C32", "FPT"]
    with pytest.raises(ValueError):
        universe.parse({"symbol": "FPT"}, "HOSE")
    with pytest.raises(ValueError):
        universe.parse([{"symbol": "E1VFVN30"}], "HOSE")


def test_write_read_and_resolve(tmp_path):
    from datetime import date
    universe.write("HOSE", ["AAA", "FPT", "HPG"], date(2026, 12, 22), root=tmp_path)
    assert universe.read("hose", root=tmp_path) == ["AAA", "FPT", "HPG"]
    assert backfill.resolve(["vnm", "@HOSE", "FPT", "--missing"], root=tmp_path) == ["VNM", "AAA", "FPT", "HPG"]
    assert backfill.resolve([], root=tmp_path) == list(VN30)
    with pytest.raises(SystemExit):
        backfill.resolve(["@HNX"], root=tmp_path)
