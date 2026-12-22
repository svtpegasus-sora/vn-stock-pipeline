"""Generate dbt/seeds/sample_daily_prices.csv and sample_universe.csv: synthetic but plausible prices.

    python dbt/scripts/make_sample_seed.py

Deterministic (fixed random seed). 4 symbols x ~300 sessions. Includes the quirks staging must handle:
one duplicate key (older ingested_at), one row whose high/low do not bracket open/close, one zero-volume
session, and a 2-session suspension for one symbol. Also a VN30 membership history (3 members, one change). Moves stay inside the 7% HOSE limit.
"""
from __future__ import annotations

import csv
import datetime as dt
import random
from pathlib import Path

SEEDS = Path(__file__).resolve().parents[1] / "seeds"
SYMBOLS = {"FPT": 95_000, "HPG": 26_000, "VNM": 62_000, "AAA": 8_500}  # VNM left VN30 in 2026, AAA joined
VN30 = ["FPT", "HPG", "AAA"]  # today's list, consistent with sample_vn30_history
START = dt.date(2025, 6, 2)
N_SESSIONS = 300
HOLIDAYS = {dt.date(2025, 9, 1), dt.date(2025, 9, 2), dt.date(2026, 1, 1)} | {
    dt.date(2026, 2, d) for d in range(16, 21)}  # Tet 2026
INGESTED = "2026-12-22 06:35:48+00"


def tick(p: float) -> float:
    return 10 if p < 10_000 else 50 if p < 50_000 else 100


def rnd(p: float) -> float:
    t = tick(p)
    return round(p / t) * t


def sessions() -> list[dt.date]:
    out, d = [], START
    while len(out) < N_SESSIONS:
        if d.weekday() < 5 and d not in HOLIDAYS:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def main():
    rng = random.Random(42)
    days = sessions()
    rows = []
    for sym, p0 in SYMBOLS.items():
        prev = float(p0)
        base_vol = rng.randint(500_000, 5_000_000) if sym != "AAA" else 300_000
        for i, d in enumerate(days):
            if sym == "VNM" and i in (120, 121):  # suspension: no rows
                continue
            ret = max(min(rng.gauss(0.0004, 0.018), 0.065), -0.065)
            close = rnd(prev * (1 + ret))
            open_ = rnd(prev * (1 + max(min(rng.gauss(0, 0.006), 0.03), -0.03)))
            high = rnd(max(open_, close) * (1 + abs(rng.gauss(0, 0.006))))
            low = rnd(min(open_, close) * (1 - abs(rng.gauss(0, 0.006))))
            vol = int(base_vol * rng.lognormvariate(0, 0.4)) // 100 * 100
            if sym == "AAA" and i == 50:
                vol = 0
            if sym == "HPG" and i == 80:  # broken candle: high below close
                high = min(open_, close) - tick(close)
            rows.append([sym, d.isoformat(), open_, high, low, close, vol, "true", "vndirect_dchart", INGESTED])
            prev = close
    dup = list(rows[10])
    dup[5] = dup[5] + tick(dup[5])
    dup[9] = "2026-12-21 06:00:00+00"  # older copy of the same key: staging keeps the newest
    rows.insert(11, dup)
    with open(SEEDS / "sample_daily_prices.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["symbol", "trade_date", "open", "high", "low", "close", "volume", "is_adjusted", "source",
                    "ingested_at"])
        w.writerows(rows)
    with open(SEEDS / "sample_universe.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["symbol", "grp", "as_of"])
        w.writerows([[s, "VN30", "2026-12-22"] for s in VN30])
        w.writerows([[s, "HOSE", "2026-12-22"] for s in SYMBOLS])
    # VN30 membership history (contract v4): 3 members at all times; VNM leaves on the 2026 review, AAA joins
    review = "2026-02-02"
    with open(SEEDS / "sample_vn30_history.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["symbol", "valid_from", "valid_to", "added_kind", "added_by_news", "removed_by_news", "built_at"])
        w.writerow(["FPT", START.isoformat(), "", "first list", "", "", INGESTED])
        w.writerow(["HPG", START.isoformat(), "", "first list", "", "", INGESTED])
        w.writerow(["VNM", START.isoformat(), review, "first list", "", "1", INGESTED])
        w.writerow(["AAA", review, "", "review", "1", "", INGESTED])
    print(f"{len(rows)} price rows, {days[0]} -> {days[-1]}")


if __name__ == "__main__":
    main()
