from datetime import date, datetime, timedelta, timezone

import pyarrow as pa
import pyarrow.parquet as pq

from ingest import quality, universe
from ingest.sources import VN_TZ
from ingest.store import to_table, write_symbol

NOW = datetime(2026, 12, 22, 17, 0, tzinfo=VN_TZ)   # Tuesday after the close
ING = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)


def sessions(n, end=date(2026, 12, 22)):
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


def rows(sym, days, close=100.0):
    return [(sym, d, close, close * 1.01, close * 0.99, close, 1000, True, "vndirect_dchart") for d in days]


def setup(tmp_path, data):
    for sym, r in data.items():
        write_symbol(sym, to_table(r, ING), root=tmp_path)
    universe.write("VN30", sorted(data), date(2026, 12, 22), root=tmp_path)
    universe.write("HOSE", sorted(data), date(2026, 12, 22), root=tmp_path)


def by_id(checks):
    return {c.check_id: c for c in checks}


def test_expected_session_skips_weekend_and_open_session():
    assert quality.expected_session(datetime(2026, 12, 22, 10, 0, tzinfo=VN_TZ)) == date(2026, 12, 21)
    assert quality.expected_session(datetime(2026, 12, 27, 10, 0, tzinfo=VN_TZ)) == date(2026, 12, 25)  # Sunday


def test_clean_data_passes_and_files_are_written(tmp_path):
    days = sessions(30)
    setup(tmp_path, {"AAA": rows("AAA", days), "BBB": rows("BBB", days)})
    c = by_id(quality.run_checks(tmp_path, NOW))
    for k in ("schema", "duplicates", "freshness", "session_gaps", "price_sanity", "limit_moves"):
        assert c[k].status == "pass", (k, c[k].detail)
    assert c["foreign_flows"].status == "warn" and c["last_run"].status == "warn"   # nothing written yet
    checks_path, issues_path = quality.write(list(c.values()), NOW, tmp_path)
    t = pq.read_table(checks_path)
    assert t.schema == quality.CHECKS_SCHEMA and t.num_rows == 9
    assert pq.read_table(issues_path).schema == quality.ISSUES_SCHEMA


def test_stale_symbol_gap_and_bad_prices_are_flagged(tmp_path):
    days = sessions(30)
    bad = rows("BBB", [d for d in days if d != days[10]][:-1])             # one gap, one session behind
    bad[3] = ("BBB", bad[3][1], 100.0, 90.0, 95.0, 100.0, 1000, True, "x")   # high < low
    setup(tmp_path, {"AAA": rows("AAA", days), "BBB": bad})
    c = by_id(quality.run_checks(tmp_path, NOW))
    assert c["freshness"].status == "warn" and c["freshness"].issues[0][0] == "BBB"
    assert c["session_gaps"].status == "warn" and c["session_gaps"].issues == [("BBB", days[10], "missing session")]
    assert c["price_sanity"].status == "fail"


def test_limit_move_and_last_run(tmp_path):
    days = sessions(30)
    jump = rows("AAA", days)
    jump[-1] = ("AAA", days[-1], 120.0, 121.0, 119.0, 120.0, 1000, True, "x")   # +20% in one session
    setup(tmp_path, {"AAA": jump})
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "ingest.log").write_text(
        "2026-12-22 16:21:40,726 INFO run_all done: prices rc=0, foreign rc=1, dbt+signals rc=0\n", encoding="utf-8")
    c = by_id(quality.run_checks(tmp_path, NOW))
    assert c["limit_moves"].status == "warn" and c["limit_moves"].issues[0][2] == "+20.0%"
    assert c["last_run"].status == "warn" and "foreign rc=1" in c["last_run"].detail


def test_vn30_history_must_match_today(tmp_path):
    setup(tmp_path, {"AAA": rows("AAA", sessions(5))})
    hist = pa.table({"symbol": ["AAA"], "valid_from": [date(2020, 1, 1)], "valid_to": [None]},
                    schema=pa.schema([("symbol", pa.string()), ("valid_from", pa.date32()), ("valid_to", pa.date32())]))
    pq.write_table(hist, tmp_path / "raw" / "universe" / "vn30_history.parquet")
    assert by_id(quality.run_checks(tmp_path, NOW))["vn30_history"].status == "fail"   # 1 member, not 30
