"""VN30 membership history from public HOSE announcements (hsx.vn).

Stage 1 (scan): list HOSE news (public JSON API behind www.hsx.vn) and keep index-related items.
  - 2022 onwards: the "Các bộ chỉ số / Tin tức" category (aliasCate cac-bo-chi-so/tin-tuc).
  - before 2022: the general news feed, scanned quarter by quarter, filtered by title.
Stage 2 (attachments): download the PDF/Excel attachments of the candidate news.
Stage 3 (build): turn reviewed membership lists into data/raw/universe/vn30_history.parquet.

Every response is saved under data/raw/_responses/hose_news/ (gzip). One call every 3 s.
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import re
from datetime import date, datetime, timezone
from pathlib import Path

from ingest.http import DATA_ROOT, PoliteSession

API_NEWS = "https://api.hsx.vn/n/api/v1/1/news"
API_MEDIA = "https://api.hsx.vn/m/api/v1/1/mediafiles/1"
STATIC = "https://staticfile.hsx.vn"
RAW = DATA_ROOT / "raw" / "_responses" / "hose_news"
PAGE = 500

log = logging.getLogger("vn30_history")

# titles that can carry VN30 membership or changes to it
KEEP = re.compile(
    r"VN30|HOSE-Index|VN-Index|bộ chỉ số|Bộ chỉ số|thành phần|cổ phiếu thành phần|rổ chỉ số|kết quả xem xét|định kỳ chỉ số",
    re.IGNORECASE,
)
DROP = re.compile(r"^E1VFVN30|^FUE|^FUES|^FUEV|^FUESSV|^FUEK|^FUEM|^FUEDC|^FUEIP|^FUEFC|^FUEB|chứng chỉ quỹ|hoán đổi|giá trị tài sản ròng",
                  re.IGNORECASE)


def session() -> PoliteSession:
    s = PoliteSession()
    s.s.headers["Referer"] = "https://www.hsx.vn/"
    s.s.headers["Accept"] = "application/json"
    return s


def _save(name: str, content: bytes) -> Path:
    p = RAW / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wb") as f:
        f.write(content)
    return p


def _load(name: str) -> bytes | None:
    p = RAW / name
    if not p.exists():
        return None
    with gzip.open(p, "rb") as f:
        return f.read()


def _get_json(s: PoliteSession, url: str, params: dict, name: str, refresh: bool = False) -> dict:
    cached = None if refresh else _load(name)
    if cached is None:
        r = s.get(url, params=params)
        _save(name, r.content)
        cached = r.content
    body = json.loads(cached)
    if body.get("success") is not True:
        raise RuntimeError(f"{url} {params}: {body.get('message')}")
    return body["data"]


def quarters(start: date, end: date) -> list[tuple[date, date]]:
    out, y, q = [], start.year, (start.month - 1) // 3
    while True:
        a = date(y, 3 * q + 1, 1)
        if a > end:
            return out
        b = date(y + (q == 3), (3 * q + 3) % 12 + 1, 1)
        out.append((max(a, start), min(date.fromordinal(b.toordinal() - 1), end)))
        y, q = (y + 1, 0) if q == 3 else (y, q + 1)


def interesting(title: str) -> bool:
    t = (title or "").strip()
    return bool(KEEP.search(t)) and not DROP.search(t)


def scan_general(s: PoliteSession, start: date, end: date) -> list[dict]:
    """General news feed between start and end (inclusive), filtered by title."""
    keep = []
    for a, b in quarters(start, end):
        page, pages = 1, 1
        while page <= pages:
            name = f"general/{a:%Y%m%d}_{b:%Y%m%d}_p{page}.json.gz"
            data = _get_json(s, API_NEWS, {"aliasCate": "tin-tuc", "pageIndex": page, "pageSize": PAGE,
                                           "startDate": a.isoformat(), "endDate": b.isoformat()}, name)
            pages = data["paging"]["totalPages"] or 0
            hits = [x for x in data["list"] if interesting(x["title"])]
            keep += hits
            log.info("general %s..%s page %d/%d: %d items, %d kept", a, b, page, pages, len(data["list"]), len(hits))
            page += 1
    return keep


def scan_index_category(s: PoliteSession) -> list[dict]:
    """The index news category (starts in 2022)."""
    keep, page, pages = [], 1, 1
    while page <= pages:
        data = _get_json(s, f"{API_NEWS}/cate", {"aliasCate": "cac-bo-chi-so/tin-tuc", "pageIndex": page, "pageSize": PAGE},
                         f"index_cate/p{page}.json.gz", refresh=True)
        pages = data["paging"]["totalPages"] or 0
        keep += data["list"]
        page += 1
    return keep


def candidates_path() -> Path:
    return RAW / "candidates.json"


def scan(start: date, end: date) -> list[dict]:
    s = session()
    items = scan_general(s, start, end) + scan_index_category(s)
    if candidates_path().exists():  # keep what earlier scans found (other date ranges)
        for c in json.loads(candidates_path().read_text(encoding="utf-8")):
            items.append({"id": c["id"], "catId": c["catId"], "title": c["title"],
                          "postedDate": int(datetime.fromisoformat(c["posted"]).replace(tzinfo=timezone.utc).timestamp())})
    seen, out = set(), []
    for x in sorted(items, key=lambda x: x["postedDate"]):
        if x["id"] in seen:
            continue
        seen.add(x["id"])
        out.append({"id": x["id"], "catId": x.get("catId"), "title": x["title"].strip(),
                    "posted": datetime.fromtimestamp(x["postedDate"], timezone.utc).date().isoformat()})
    candidates_path().write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("candidates: %d -> %s", len(out), candidates_path())
    return out


def attachments(s: PoliteSession, news_id: int) -> list[dict]:
    data = _get_json(s, f"{API_MEDIA}/{news_id}", {"pageIndex": 1, "pageSize": 50}, f"media/{news_id}.json.gz")
    return data["list"]


def download_attachments(news_ids: list[int]) -> list[Path]:
    s = session()
    out = []
    for nid in news_ids:
        for a in attachments(s, nid):
            rel = a["filePath"].lstrip("~/")
            dest = RAW / "files" / str(nid) / Path(rel).name
            if not dest.exists():
                url = STATIC + "/" + "/".join(rel.split("/"))
                r = s.get(url, headers={"Accept": "*/*"})
                if r.content[:5] != b"%PDF-" and not dest.suffix.lower().startswith(".xls"):
                    raise RuntimeError(f"not a document: {url} ({len(r.content)} bytes)")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(r.content)
                log.info("file %s (%d bytes)", dest, len(r.content))
            out.append(dest)
    return out


# ---------------------------------------------------------------- stage 3: build (offline, from saved files)

ROW = re.compile(r"^\s*(\d{1,3})\s+([A-Z0-9]{3})\s")
DATE = r"(\d{1,2})/(\d{1,2})/(\d{4})"
EFFECTIVE = [
    re.compile(r"(?:có\s+)?hiệu\s+lực\s+(?:vào\s+|từ\s+)?(?:ngày\s+)?" + DATE, re.IGNORECASE),
    re.compile(r"áp\s+dụng\s+(?:từ\s+)?(?:ngày\s+)?" + DATE, re.IGNORECASE),
    re.compile(r"\(?\s*từ\s+(?:ngày\s+)?" + DATE, re.IGNORECASE),
]
OUT = DATA_ROOT / "raw" / "universe" / "vn30_history.parquet"


def plain(html_text: str | None) -> str:
    import html

    t = html.unescape(re.sub(r"<[^>]+>", " ", html_text or ""))
    return re.sub(r"\s+", " ", t).strip()


def _date(m: re.Match) -> date | None:
    d, mth, y = (int(g) for g in m.groups()[-3:])
    try:
        return date(y, mth, d)
    except ValueError:
        return None


def effective_date(title: str, summary: str) -> date | None:
    for text in (title, summary):
        for pat in EFFECTIVE:
            m = pat.search(text)
            if m and _date(m):
                return _date(m)
    return None


def numbered_runs(text: str) -> list[list[str]]:
    """Contiguous numbered rows 1, 2, 3 ... of (no, SYMBOL) in reading order."""
    out, cur = [], []
    for line in text.splitlines():
        m = ROW.match(line)
        if not m:
            continue
        n, sym = int(m.group(1)), m.group(2)
        if n == 1:
            if cur:
                out.append(cur)
            cur = [sym]
        elif cur and n == len(cur) + 1:
            cur.append(sym)
    if cur:
        out.append(cur)
    return out


def vn30_list_from_pages(pages: list[str]) -> list[str] | None:
    """First run of exactly 30+ numbered symbols on a page that names VN30 (the reserve list comes after)."""
    for i, t in enumerate(pages):
        if "VN30" not in t:
            continue
        text = t + "\n" + (pages[i + 1] if i + 1 < len(pages) else "")
        for run in numbered_runs(text):
            if len(run) >= 30:
                members = run[:30]
                return members if len(set(members)) == 30 else None
    return None


def pdf_pages(path: Path) -> list[str]:
    from pypdf import PdfReader

    return [p.extract_text() or "" for p in PdfReader(path).pages]


INDEX_NAMES = r"(?:VN30|VNMidcap|VNMid|VN100|VNSmallcap|VNSmall|VNAllshare|VNAllShare|VNSI|VNX|VNDiamond|VNFIN)"
# "VN30 OGC (name) SJS (name) reason ... 14/07/2015" up to the next index name: the last date is the effective date
CHANGE = re.compile(
    r"\bVN30\s+([A-Z][A-Z0-9]{2})\s*\(([^)]*)\)\s*([A-Z][A-Z0-9]{2})\s*\(([^)]*)\)"
    r"(.*?)(?=\s" + INDEX_NAMES + r"\s+[A-Z][A-Z0-9]{2}\b|\Z)",
    re.S,
)
CHANGE_TITLE = re.compile(r"loại|thay thế|thay đổi thành phần", re.IGNORECASE)
COMPANION = [  # "Ngày 25/01/2016, HOSE sẽ chính thức thay đổi định kỳ ... đã công bố vào ngày 18/01/2016"
    re.compile(r"Ngày\s+" + DATE + r",?\s+HOSE\s+(?:sẽ\s+)?chính\s+thức\s+thay\s+đổi\s+định\s+kỳ.*?công\s+bố\s+(?:vào\s+)?ngày\s+" + DATE,
               re.IGNORECASE | re.S),
]
APPLIED_FROM = re.compile(r"chính\s+thức\s+áp\s+dụng\s+từ\s+(?:ngày\s+)?" + DATE, re.IGNORECASE)


def vn30_changes_in_text(text: str) -> list[dict]:
    """Replacements in VN30 announced outside the periodic review (removed, added, effective date)."""
    out = []
    for m in CHANGE.finditer(re.sub(r"\s+", " ", text)):
        dates = [d for d in (_date(x) for x in re.finditer(DATE, m.group(5))) if d]
        out.append({"removed": m.group(1), "added": m.group(3), "effective": dates[-1] if dates else None,
                    "reason": m.group(5).strip()[:300]})
    return out


def news_items() -> dict[int, dict]:
    """Every news item seen in saved list responses, by id (title, posted date, summary html)."""
    items = {}
    for p in sorted(RAW.glob("**/*.json.gz")):
        if p.parent.name == "media":
            continue
        with gzip.open(p, "rb") as f:
            for x in json.loads(f.read())["data"]["list"]:
                items[x["id"]] = x
    return items


def _posted(x: dict) -> date:
    return datetime.fromtimestamp(x["postedDate"], timezone.utc).date()


def companion_date(items: dict[int, dict], posted: date) -> tuple[date, int] | None:
    """Effective date given by a follow-up notice: 'Ngày D, HOSE chính thức thay đổi định kỳ ... công bố ngày <posted>'
    or 'cập nhật ... chính thức áp dụng từ D' published within 30 days after the list."""
    best = None
    for nid, x in items.items():
        p = _posted(x)
        if not (posted <= p <= date.fromordinal(posted.toordinal() + 30)):
            continue
        text = (x.get("title") or "") + " " + plain(x.get("summary"))
        for pat in COMPANION:
            m = pat.search(text)
            if m:
                eff, ann = _date(re.match(DATE, "/".join(m.groups()[:3]))), _date(re.match(DATE, "/".join(m.groups()[3:])))
                if ann and eff and 0 <= (posted - ann).days <= 3:
                    return eff, nid
        m = APPLIED_FROM.search(text)
        if m and re.search(r"cập nhật", text, re.IGNORECASE) and _date(m) and _date(m) > posted:
            cand = (_date(m), nid)
            best = cand if best is None or cand[0] < best[0] else best
    return best


def build_events() -> tuple[list[dict], list[dict]]:
    """Snapshots (full VN30 lists from attached PDFs) and changes (replacements between reviews)."""
    items = news_items()
    snaps, changes = [], []
    for d in sorted((RAW / "files").iterdir()) if (RAW / "files").exists() else []:
        nid = int(d.name)
        x = items.get(nid)
        if x is None:
            log.warning("no list entry for news %s", nid)
            continue
        title, summary, posted = (x.get("title") or "").strip(), plain(x.get("summary")), _posted(x)
        texts = []
        for f in sorted(d.glob("*.pdf")):
            try:
                pages = pdf_pages(f)
            except Exception as e:  # damaged or scanned file: logged, not fatal
                log.warning("cannot read %s: %s", f, e)
                continue
            texts.append(" ".join(pages))
            members = vn30_list_from_pages(pages)
            if members and not any(s["news_id"] == nid for s in snaps):
                eff, basis = effective_date(title, summary), "text"
                if eff is None:
                    comp = companion_date(items, posted)
                    eff, basis = (comp[0], f"companion {comp[1]}") if comp else (None, "none")
                snaps.append({"news_id": nid, "file": f.name, "title": title, "posted": posted,
                              "effective": eff, "basis": basis, "members": sorted(members)})
        for text in texts:
            _add_changes(changes, nid, title, posted, text)
    for nid, x in items.items():  # replacements are often only in the news text, without an attachment
        _add_changes(changes, nid, (x.get("title") or "").strip(), _posted(x), plain(x.get("summary")))
    return snaps, changes


def _add_changes(changes: list[dict], nid: int, title: str, posted: date, text: str) -> None:
    if not CHANGE_TITLE.search(title):
        return
    for c in vn30_changes_in_text(text):
        if not any(o["news_id"] == nid and o["removed"] == c["removed"] for o in changes):
            changes.append({"news_id": nid, "title": title, "posted": posted, **c})


def is_review(snap: dict) -> bool:
    """Periodic reviews are announced in January and July; April/October lists only restate the members."""
    return snap["posted"].month in (1, 7)


def build_history(snaps: list[dict], changes: list[dict]) -> tuple[list[dict], list[str]]:
    """Membership periods [valid_from, valid_to) per symbol, plus a list of problems found while checking."""
    problems = []
    events = [(s["effective"], 1, "snapshot", s) for s in snaps if s["effective"]] + \
             [(c["effective"], 0, "change", c) for c in changes if c["effective"]]
    problems += [f"no effective date: news {s['news_id']} {s['title']}" for s in snaps if not s["effective"] and is_review(s)]
    problems += [f"no effective date: change news {c['news_id']} {c['removed']}->{c['added']}" for c in changes if not c["effective"]]
    events.sort(key=lambda e: (e[0], e[1], e[3]["news_id"]))
    current: dict[str, dict] = {}
    periods: list[dict] = []

    def close(sym: str, when: date, nid: int) -> None:
        p = current.pop(sym)
        p["valid_to"], p["removed_by_news"] = when, nid
        periods.append(p)

    def open_(sym: str, when: date, nid: int, kind: str) -> None:
        current[sym] = {"symbol": sym, "valid_from": when, "valid_to": None, "added_by_news": nid,
                        "removed_by_news": None, "added_kind": kind}

    for when, _, kind, e in events:
        nid = e["news_id"]
        if kind == "change":
            if e["removed"] not in current:
                problems.append(f"{when}: change {nid} removes {e['removed']} which is not a member")
            else:
                close(e["removed"], when, nid)
            if e["added"] in current:
                problems.append(f"{when}: change {nid} adds {e['added']} which is already a member")
            else:
                open_(e["added"], when, nid, "replacement")
            continue
        new = set(e["members"])
        if current and not is_review(e) and new != set(current):
            problems.append(f"{when}: update {nid} differs from running list: -{sorted(set(current) - new)} +{sorted(new - set(current))}")
        for sym in sorted(set(current) - new):
            close(sym, when, nid)
        for sym in sorted(new - set(current)):
            open_(sym, when, nid, "review" if periods or current else "first list")
        if len(current) != 30:
            problems.append(f"{when}: {len(current)} members after news {nid}")
    periods += list(current.values())
    periods.sort(key=lambda p: (p["valid_from"], p["symbol"]))
    for s in snaps:  # restated lists without a date: they must match the members on the day they were published
        if not s["effective"] and not is_review(s) and members_on(periods, s["posted"]) != set(s["members"]):
            problems.append(f"{s['posted']}: list {s['news_id']} differs from the history on that day")
    return periods, problems


def write_history(periods: list[dict], built_at: datetime, root: Path = DATA_ROOT) -> Path:
    import pyarrow as pa
    import pyarrow.parquet as pq

    schema = pa.schema([("symbol", pa.string()), ("valid_from", pa.date32()), ("valid_to", pa.date32()),
                        ("added_kind", pa.string()), ("added_by_news", pa.int64()), ("removed_by_news", pa.int64()),
                        ("built_at", pa.timestamp("us", tz="UTC"))])
    cols = {f.name: [p.get(f.name) for p in periods] for f in schema if f.name != "built_at"}
    cols["built_at"] = [built_at] * len(periods)
    out = root / "raw" / "universe" / "vn30_history.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    pq.write_table(pa.table(cols, schema=schema), tmp)
    tmp.replace(out)
    return out


def members_on(periods: list[dict], day: date) -> set[str]:
    return {p["symbol"] for p in periods if p["valid_from"] <= day and (p["valid_to"] is None or day < p["valid_to"])}


def build(root: Path = DATA_ROOT) -> int:
    snaps, changes = build_events()
    periods, problems = build_history(snaps, changes)
    today = datetime.now(timezone.utc).date()
    from ingest import universe

    live = universe.read("VN30", root)
    if live:
        now = members_on(periods, today)
        if now != set(live):
            problems.append(f"today's history differs from Vietcap VN30: -{sorted(now - set(live))} +{sorted(set(live) - now)}")
    for s in sorted(snaps, key=lambda s: (s["effective"] or s["posted"])):
        log.info("list %s eff %s (%s) news %s %s", s["posted"], s["effective"], s["basis"], s["news_id"], s["title"][:70])
    for c in sorted(changes, key=lambda c: c["posted"]):
        log.info("change %s eff %s: %s -> %s (news %s)", c["posted"], c["effective"], c["removed"], c["added"], c["news_id"])
    for p in problems:
        log.warning("problem: %s", p)
    out = write_history(periods, datetime.now(timezone.utc), root)
    log.info("%d periods, %d symbols, %d problems -> %s", len(periods), len({p['symbol'] for p in periods}), len(problems), out)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("scan")
    sc.add_argument("--start", default="2015-01-01")
    sc.add_argument("--end", default="2022-01-31")
    dl = sub.add_parser("files")
    dl.add_argument("ids", nargs="+", type=int)
    sub.add_parser("build")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.cmd == "scan":
        scan(date.fromisoformat(args.start), date.fromisoformat(args.end))
    elif args.cmd == "files":
        download_attachments(args.ids)
    else:
        return build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
