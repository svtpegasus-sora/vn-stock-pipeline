"""Data-quality checks on the raw layer (what ingest wrote), written for a dashboard and for people who do not
read code: each check has a plain-language question (Vietnamese) and a pass / warn / fail status.

    python -m ingest.quality            # writes <data>/quality/raw_checks.parquet and raw_issues.parquet

Checks: file schema vs the contract, duplicate keys, freshness, missing sessions, price sanity, foreign-flow
snapshot, VN30 history, last scheduled run. Per-symbol counts on the modelled data are in dbt's
marts.mart_data_quality (Phiên 2); these checks look at the files before any modelling.
Exit code 1 when a check fails (warnings do not change it).
"""
from __future__ import annotations

import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from ingest import universe
from ingest.http import DATA_ROOT
from ingest.sources import CLOSE_HOUR, VN_TZ
from ingest.store import SCHEMA, prices_dir

log = logging.getLogger("ingest")

HOSE_BAND = 0.07          # daily price limit on HOSE
BAND_TOLERANCE = 0.005    # rounding to the tick size
RECENT_SESSIONS = 250     # about one year: gaps and moves are checked on recent data, where they matter
MAX_ISSUES = 200          # rows kept per check in raw_issues

CHECKS_SCHEMA = pa.schema([
    ("check_id", pa.string()), ("area", pa.string()), ("question", pa.string()), ("status", pa.string()),
    ("value", pa.float64()), ("threshold", pa.string()), ("detail", pa.string()),
    ("checked_at", pa.timestamp("us", tz="UTC")),
])
ISSUES_SCHEMA = pa.schema([
    ("check_id", pa.string()), ("symbol", pa.string()), ("trade_date", pa.date32()), ("detail", pa.string()),
])


@dataclass
class Check:
    check_id: str
    area: str
    question: str
    status: str            # pass | warn | fail
    value: float | None
    threshold: str
    detail: str
    issues: list[tuple[str | None, date | None, str]] = field(default_factory=list)


def expected_session(now: datetime) -> date:
    """Latest weekday whose session should be in the data (public holidays are not known, so this can be early)."""
    d = now.date() if now.hour >= CLOSE_HOUR else now.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _glob(root: Path) -> str:
    return (prices_dir(root) / "*.parquet").as_posix()


def check_schema(root: Path) -> Check:
    bad = []
    files = sorted(prices_dir(root).glob("*.parquet"))
    for f in files:
        s = pq.read_schema(f)
        if [(x.name, x.type) for x in s] != [(x.name, x.type) for x in SCHEMA]:
            bad.append((f.stem, None, "columns or types differ from contracts/raw_schema.md"))
    return Check("schema", "Cấu trúc", "Mọi file giá có đúng các cột và kiểu dữ liệu như đã cam kết không?",
                 "fail" if bad else "pass", float(len(bad)), "0 file sai",
                 f"{len(files)} file, {len(bad)} sai", bad)


def check_duplicates(con, root: Path) -> Check:
    rows = con.execute(f"""select symbol, trade_date, count(*) from read_parquet('{_glob(root)}')
                           group by 1, 2 having count(*) > 1 order by 1, 2""").fetchall()
    return Check("duplicates", "Trùng lặp", "Có ngày giao dịch nào của một mã bị ghi hai lần không?",
                 "fail" if rows else "pass", float(len(rows)), "0 dòng trùng", f"{len(rows)} cặp (mã, ngày) trùng",
                 [(s, d, f"{n} rows") for s, d, n in rows])


def check_freshness(con, root: Path, vn30: list[str], now: datetime) -> Check:
    want = expected_session(now)
    latest = con.execute(f"select max(trade_date) from read_parquet('{_glob(root)}')").fetchall()[0][0]
    behind = []
    if vn30:
        rows = con.execute(f"""select symbol, max(trade_date) from read_parquet('{_glob(root)}')
                               where symbol in (select unnest(?)) group by 1""", [vn30]).fetchall()
        have = dict(rows)
        behind = [(s, have.get(s), "no file" if s not in have else f"last {have[s]}, data has {latest}")
                  for s in vn30 if have.get(s) != latest]
    if latest is None:
        return Check("freshness", "Độ mới", "Giá đã cập nhật tới phiên gần nhất chưa?", "fail", None,
                     f"phiên {want}", "no price data")
    lag = (want - latest).days
    # a weekday gap of 1 to 4 days can be a public holiday (Tết is longer): warn, never fail on the calendar alone
    status = "pass" if lag <= 0 and not behind else ("fail" if lag > 7 else "warn")
    return Check("freshness", "Độ mới", "Giá đã cập nhật tới phiên gần nhất chưa? (mọi mã VN30 cùng tới phiên đó)",
                 status, float(max(lag, 0)), f"phiên {want}",
                 f"dữ liệu tới {latest}; {len(behind)} mã VN30 chậm hơn", behind)


def check_gaps(con, root: Path, vn30: list[str]) -> Check:
    """Sessions (days with rows for at least half of all symbols) missing for a VN30 member inside its own range."""
    rows = con.execute(f"""
        with p as (select symbol, trade_date from read_parquet('{_glob(root)}')),
        n as (select count(distinct symbol) as n from p),
        cal as (select trade_date from p group by 1 having count(*) >= (select n from n) / 2),
        recent as (select trade_date from cal order by trade_date desc limit {RECENT_SESSIONS}),
        rng as (select symbol, min(trade_date) a, max(trade_date) b from p where symbol in (select unnest(?)) group by 1)
        select r.symbol, c.trade_date from rng r join recent c on c.trade_date between r.a and r.b
        anti join p on p.symbol = r.symbol and p.trade_date = c.trade_date
        order by 1, 2""", [vn30 or [""]]).fetchall()
    return Check("session_gaps", "Đầy đủ", f"Trong {RECENT_SESSIONS} phiên gần nhất, mã VN30 nào bị thiếu phiên giao dịch?",
                 "warn" if rows else "pass", float(len(rows)), "0 phiên thiếu",
                 f"{len(rows)} phiên thiếu ở {len({s for s, _ in rows})} mã (thường là ngày tạm ngừng giao dịch)",
                 [(s, d, "missing session") for s, d in rows])


def check_prices(con, root: Path) -> Check:
    rows = con.execute(f"""select symbol, trade_date,
            case when close is null or open is null or high is null or low is null then 'null price'
                 when close <= 0 or open <= 0 or low <= 0 then 'price <= 0'
                 when volume is null or volume < 0 then 'bad volume'
                 when high < low then 'high < low'
                 when close > high * 1.0001 or close < low * 0.9999 or open > high * 1.0001 or open < low * 0.9999
                     then 'open/close outside high-low' end as problem
        from read_parquet('{_glob(root)}') where problem is not null order by 1, 2""").fetchall()
    hard = [r for r in rows if r[2] in ("null price", "price <= 0", "high < low")]
    status = "fail" if hard else ("warn" if rows else "pass")
    detail = (f"{len(rows)} dòng bất thường ({len(rows) - len(hard)} chỉ lệch nhẹ ngoài biên cao-thấp, "
              f"thường do làm tròn giá điều chỉnh), {len(hard)} lỗi nặng")
    return Check("price_sanity", "Hợp lý",
                 "Giá có hợp lý không? (giá dương, cao nhất ≥ thấp nhất, mở/đóng cửa nằm trong biên độ ngày)",
                 status, float(len(rows)), "0 dòng lỗi", detail, rows)


def check_moves(con, root: Path, vn30: list[str]) -> Check:
    rows = con.execute(f"""
        with p as (select symbol, trade_date, close,
                          lag(close) over (partition by symbol order by trade_date) prev
                   from read_parquet('{_glob(root)}') where symbol in (select unnest(?))),
        recent as (select distinct trade_date from p order by trade_date desc limit {RECENT_SESSIONS})
        select symbol, trade_date, close / prev - 1 from p
        where trade_date in (select trade_date from recent) and abs(close / prev - 1) > {HOSE_BAND + BAND_TOLERANCE}
        order by 1, 2""", [vn30 or [""]]).fetchall()
    return Check("limit_moves", "Hợp lý",
                 f"Mã VN30 nào tăng/giảm quá biên độ ±7% trong {RECENT_SESSIONS} phiên gần nhất? (thường do chia cổ tức, "
                 "giá đã điều chỉnh)", "warn" if rows else "pass", float(len(rows)), "0 phiên",
                 f"{len(rows)} phiên vượt biên độ", [(s, d, f"{r:+.1%}") for s, d, r in rows])


def check_foreign(root: Path, hose: list[str], now: datetime) -> Check:
    want = expected_session(now)
    f = root / "raw" / "foreign_flows" / f"{want}.parquet"
    q = "Đã có số liệu mua/bán của nhà đầu tư nước ngoài cho phiên gần nhất chưa?"
    if not f.exists():
        files = sorted((root / "raw" / "foreign_flows").glob("*.parquet"))
        last = files[-1].stem if files else "none"
        return Check("foreign_flows", "Độ mới", q, "warn", 0.0, f"file {want}.parquet", f"chưa có; file mới nhất: {last}")
    n = pq.read_metadata(f).num_rows
    need = int(0.9 * len(hose)) if hose else 1
    return Check("foreign_flows", "Độ mới", q, "pass" if n >= need else "warn", float(n), f">= {need} mã",
                 f"{n} mã trong {f.name}")


def check_vn30_history(root: Path, vn30: list[str], now: datetime) -> Check:
    q = "Danh sách VN30 theo lịch sử có đủ 30 mã và khớp danh sách hôm nay không?"
    f = root / "raw" / "universe" / "vn30_history.parquet"
    if not f.exists():
        return Check("vn30_history", "Đầy đủ", q, "warn", None, "30 mã", "no vn30_history.parquet")
    p = pq.read_table(f).to_pylist()
    today = now.date()
    members = {r["symbol"] for r in p if r["valid_from"] <= today and (r["valid_to"] is None or today < r["valid_to"])}
    ok = len(members) == 30 and (not vn30 or members == set(vn30))
    diff = sorted(members ^ set(vn30)) if vn30 else []
    return Check("vn30_history", "Đầy đủ", q, "pass" if ok else "fail", float(len(members)), "30 mã, khớp Vietcap",
                 f"{len(members)} mã hôm nay" + (f"; khác: {diff}" if diff else ""))


RUN_LINE = re.compile(r"^(\S+ \S+),\d+ INFO run_all done: (.*)$")


def check_last_run(root: Path, now: datetime) -> Check:
    q = "Lần chạy tự động gần nhất có thành công không?"
    logf = root / "logs" / "ingest.log"
    last = None
    if logf.exists():
        for line in logf.read_text(encoding="utf-8", errors="replace").splitlines():
            m = RUN_LINE.match(line)
            if m:
                last = m
    if last is None:
        return Check("last_run", "Vận hành", q, "warn", None, "rc=0", "no run_all line in ingest.log")
    when = datetime.strptime(last.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=VN_TZ)
    rcs = [int(x) for x in re.findall(r"rc=(\d+)", last.group(2))]
    age_days = (now - when).total_seconds() / 86400
    status = "pass" if rcs and not any(rcs) and age_days < 4 else "warn"
    return Check("last_run", "Vận hành", q, status, round(age_days, 2), "rc=0, trong 4 ngày",
                 f"{when:%Y-%m-%d %H:%M}: {last.group(2)}")


def run_checks(root: Path = DATA_ROOT, now: datetime | None = None) -> list[Check]:
    now = now or datetime.now(VN_TZ)
    vn30 = universe.read("VN30", root) or []
    hose = universe.read("HOSE", root) or []
    con = duckdb.connect()
    con.execute("set threads = 4")
    checks = [check_schema(root), check_duplicates(con, root), check_freshness(con, root, vn30, now),
              check_gaps(con, root, vn30), check_prices(con, root), check_moves(con, root, vn30),
              check_foreign(root, hose, now), check_vn30_history(root, vn30, now), check_last_run(root, now)]
    con.close()
    return checks


def write(checks: list[Check], now: datetime, root: Path = DATA_ROOT) -> tuple[Path, Path]:
    out = root / "quality"
    out.mkdir(parents=True, exist_ok=True)
    at = now.astimezone(timezone.utc)
    t = pa.Table.from_pylist([{"check_id": c.check_id, "area": c.area, "question": c.question, "status": c.status,
                               "value": c.value, "threshold": c.threshold, "detail": c.detail, "checked_at": at}
                              for c in checks], schema=CHECKS_SCHEMA)
    issues = pa.Table.from_pylist([{"check_id": c.check_id, "symbol": s, "trade_date": d, "detail": det}
                                   for c in checks for s, d, det in c.issues[:MAX_ISSUES]], schema=ISSUES_SCHEMA)
    paths = []
    for name, table in (("raw_checks", t), ("raw_issues", issues)):
        final, tmp = out / f"{name}.parquet", out / f"{name}.parquet.tmp"
        pq.write_table(table, tmp)
        tmp.replace(final)
        paths.append(final)
    return paths[0], paths[1]


def main(argv) -> int:
    from ingest.backfill import setup_logging

    setup_logging()
    now = datetime.now(VN_TZ)
    checks = run_checks(now=now)
    write(checks, now)
    for c in checks:
        log.info("quality %-14s %-4s %s", c.check_id, c.status, c.detail)
    return 1 if any(c.status == "fail" for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
