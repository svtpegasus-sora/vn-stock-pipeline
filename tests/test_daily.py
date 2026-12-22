"""M2: incremental load with sample data, no network."""
from datetime import date, datetime, timedelta

import pytest

from ingest import daily
from ingest.sources import VN_TZ
from ingest.store import read_symbol, to_table, write_symbol

D0 = datetime(2026, 12, 14, 16, 0, tzinfo=VN_TZ)


def sessions(n, start=date(2026, 12, 1)):
    d, out = start, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def mk(days, close=lambda i: 100.0 + i, source="vndirect_dchart", sym="FPT"):
    return [(sym, d, close(i), close(i) + 1, close(i) - 1, close(i), 1000 + i, True, source) for i, d in enumerate(days)]


class Fake:
    """Fake source: `full` is the whole history it knows; answers any window [start, ...]."""

    def __init__(self, full, name="vndirect_dchart", down=()):
        self.full, self.name, self.down, self.calls = full, name, set(down), []

    def __call__(self, session, sym, start, now, order=("vndirect_dchart",)):
        self.calls.append((start, order[0]))
        name = next(o for o in order if o not in self.down)
        rows = [r[:8] + (name,) for r in self.full if r[1] >= start]
        return name, rows


def seed(tmp_path, rows):
    write_symbol("FPT", to_table(rows, D0), root=tmp_path)


def test_appends_only_new_days_and_keeps_old_ingested_at(tmp_path):
    days = sessions(12)
    seed(tmp_path, mk(days[:10]))
    now = D0 + timedelta(days=3)
    act = daily.update_symbol("FPT", now, fetch=Fake(mk(days)), root=tmp_path)
    t = read_symbol("FPT", root=tmp_path).to_pylist()
    assert act == ("append", 2) and len(t) == 12
    assert [r["trade_date"] for r in t] == days
    assert {r["ingested_at"] for r in t[:10]} == {D0} and {r["ingested_at"] for r in t[10:]} == {now}


def test_rerun_changes_nothing(tmp_path):
    days = sessions(12)
    seed(tmp_path, mk(days))
    fake = Fake(mk(days))
    assert daily.update_symbol("FPT", D0, fetch=fake, root=tmp_path) == ("none", 0)
    assert read_symbol("FPT", root=tmp_path).num_rows == 12
    assert fake.calls[0][0] == days[-1] - timedelta(days=daily.OVERLAP_DAYS)   # only a short window was fetched


def test_adjustment_in_overlap_triggers_full_reload(tmp_path):
    days = sessions(12)
    seed(tmp_path, mk(days[:10]))
    adjusted = mk(days, close=lambda i: (100.0 + i) * 0.95)      # dividend: whole history scaled
    fake = Fake(adjusted)
    act = daily.update_symbol("FPT", D0, fetch=fake, root=tmp_path)
    t = read_symbol("FPT", root=tmp_path).to_pylist()
    assert act == ("full", 12) and fake.calls[-1][0] == daily.START
    assert t[0]["close"] == pytest.approx(95.0) and len(t) == 12


def test_tiny_rounding_difference_is_not_an_adjustment(tmp_path):
    days = sessions(12)
    seed(tmp_path, mk(days[:10]))
    act = daily.update_symbol("FPT", D0, fetch=Fake(mk(days, close=lambda i: 100.0 + i + 0.01)), root=tmp_path)
    assert act == ("append", 2)


def test_missing_file_loads_everything(tmp_path):
    days = sessions(5)
    fake = Fake(mk(days))
    assert daily.update_symbol("FPT", D0, fetch=fake, root=tmp_path) == ("full", 5)
    assert fake.calls == [(daily.START, "vndirect_dchart")]


def test_source_switch_reloads_whole_symbol_from_new_source(tmp_path):
    days = sessions(12)
    seed(tmp_path, mk(days[:10]))
    fake = Fake(mk(days), down={"vndirect_dchart"})
    act = daily.update_symbol("FPT", D0, fetch=fake, root=tmp_path)
    t = read_symbol("FPT", root=tmp_path).to_pylist()
    assert act == ("full", 12) and {r["source"] for r in t} == {"vietcap"}


def test_run_isolates_failures(tmp_path):
    def boom(*a, **k):
        raise RuntimeError("all sources failed")
    failed, res = daily.run(["FPT"], D0, fetch=boom, root=tmp_path)
    assert failed == ["FPT"] and res == {}


def test_changed():
    old = {date(2026, 12, 1): 100.0, date(2026, 12, 2): 101.0}
    new = mk([date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)], close=lambda i: [100.05, 102.0, 5.0][i])
    assert daily.changed(old, new) == [date(2026, 12, 2)]
