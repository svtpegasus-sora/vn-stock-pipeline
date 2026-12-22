from datetime import date, datetime, timezone

import pytest

from ingest.sources import SOURCES, VN_TZ, closed_only

# 3 sessions: Wed 16, Thu 17, Fri 18 Dec 2026, timestamps at 00:00 VN as the APIs return
T = [int(datetime(2026, 12, d, tzinfo=VN_TZ).timestamp()) for d in (16, 17, 18)]
UDF = {"t": T, "o": [95.0, 96.1, 97.0], "h": [96.5, 97.2, 98.0], "l": [94.8, 95.9, 96.5],
       "c": [96.0, 97.0, 97.5], "v": [1200300, 980000, 450000]}


def test_dchart_thousand_vnd_to_vnd():
    rows = SOURCES["vndirect_dchart"].parse(dict(UDF, s="ok"), "FPT")
    assert rows[0] == ("FPT", date(2026, 12, 16), 95000.0, 96500.0, 94800.0, 96000.0, 1200300, True, "vndirect_dchart")
    assert [r[1].day for r in rows] == [16, 17, 18]


def test_dchart_no_data_and_bad_status():
    assert SOURCES["vndirect_dchart"].parse({"s": "no_data"}, "FPT") == []
    with pytest.raises(ValueError):
        SOURCES["vndirect_dchart"].parse({"s": "error"}, "FPT")


def test_vietcap_vnd_kept_and_symbol_picked():
    j = [dict(UDF, symbol="HPG", c=[1.0, 2.0, 3.0]), dict(UDF, symbol="FPT", c=[96000, 97000, 97500])]
    rows = SOURCES["vietcap"].parse(j, "FPT")
    assert [r[5] for r in rows] == [96000.0, 97000.0, 97500.0] and rows[0][8] == "vietcap"
    with pytest.raises(ValueError):
        SOURCES["vietcap"].parse([dict(UDF, symbol="HPG")], "FPT")


def test_utc_midnight_maps_to_same_vn_date():
    j = dict(UDF, s="ok", t=[int(datetime(2026, 12, d, tzinfo=timezone.utc).timestamp()) for d in (16, 17, 18)])
    assert [r[1].day for r in SOURCES["vndirect_dchart"].parse(j, "FPT")] == [16, 17, 18]


def test_length_mismatch_rejected_and_null_close_dropped():
    with pytest.raises(ValueError):
        SOURCES["entrade"].parse(dict(UDF, c=[1.0]), "FPT")
    rows = SOURCES["entrade"].parse(dict(UDF, c=[96.0, None, 97.5]), "FPT")
    assert [r[1].day for r in rows] == [16, 18]


def test_duplicate_date_keeps_last():
    j = {k: v + v[-1:] for k, v in UDF.items()}
    j["c"][-1] = 99.9
    rows = SOURCES["entrade"].parse(j, "FPT")
    assert len(rows) == 3 and rows[-1][5] == 99900.0


def test_closed_only():
    rows = SOURCES["entrade"].parse(UDF, "FPT")
    before = datetime(2026, 12, 18, 14, 50, tzinfo=VN_TZ)
    after = datetime(2026, 12, 18, 15, 1, tzinfo=VN_TZ)
    assert [r[1].day for r in closed_only(rows, before)] == [16, 17]
    assert [r[1].day for r in closed_only(rows, after)] == [16, 17, 18]
    assert [r[1].day for r in closed_only(rows, after, start=date(2026, 12, 17))] == [17, 18]
    # 07:30 UTC = 14:30 VN: still before close
    assert len(closed_only(rows, datetime(2026, 12, 18, 7, 30, tzinfo=timezone.utc))) == 2


def test_request_builders():
    s, e = datetime(2015, 1, 1, tzinfo=VN_TZ), datetime(2026, 12, 18, 16, tzinfo=VN_TZ)
    assert SOURCES["vndirect_dchart"].build("FPT", s, e)["params"]["from"] == int(s.timestamp())
    assert SOURCES["vietcap"].build("FPT", s, e)["json"]["countBack"] > 4000
