"""Read-only calibration report: how accurate are the filters?

Two parts, both with Wilson 95% intervals so small samples are not over-read:
  1. Label check - current production filters vs hand-verified labels
     (scripts/build_labels.py). precision/recall treat "keep" as the positive class.
  2. Per-source hit rate (published / (published + seeded_historical)) plus a
     monthly blind sample of published titles for a human to label.

Rejected items are never stored in the DB, so recall can only be measured on the
label set; the DB side measures precision exposure only.

Usage:
    python scripts/calibration_report.py                 # labels + DB (data.db)
    python scripts/calibration_report.py --month 2026-12 # blind sample month
    python scripts/calibration_report.py --no-db         # labels only
"""
import argparse
import math
import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import build_labels, source_hitrate  # noqa: E402

SAMPLE_SIZE = 20
Z95 = 1.96


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes of n; (0, 1) when n == 0."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def _predictor(domain: str):
    """Production keep/exclude decision for one label domain (True = kept)."""
    if domain == "internship":
        from scrapers import internship_util as iu
        iu.invalidate_cache()
        return iu.is_relevant_job_search
    if domain == "thu_calendar":
        from scrapers import thu_calendar
        thu_calendar.invalidate_cache()
        return thu_calendar.is_relevant_to_students
    if domain == "scholarship":
        from scrapers import scholarship_util as su
        su.invalidate_cache()
        # same call the guard regression test uses
        return lambda title: bool(su.filter_items([{"title": title}]))
    raise ValueError(f"unknown domain {domain}")


def label_metrics(rows: list[dict], predict=_predictor) -> dict:
    """{domain: {tp, fp, fn, tn}} with keep = positive."""
    out: dict[str, dict] = {}
    fns: dict = {}
    for r in rows:
        d = r["domain"]
        if d not in fns:
            fns[d] = predict(d)
            out[d] = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        kept = bool(fns[d](r["title"]))
        truth = r["label"] == "keep"
        key = ("tp" if kept else "fn") if truth else ("fp" if kept else "tn")
        out[d][key] += 1
    return out


def _fmt(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{(k / n if n else 0):5.1%} [{lo:.0%}-{hi:.0%}] n={n}"


def blind_sample(conn, month: str, size: int = SAMPLE_SIZE) -> list[tuple]:
    """Deterministic sample of published titles for one month (seed = month)."""
    rows = conn.execute(
        "SELECT item_id, source_id, title FROM item "
        "WHERE status = 'published' AND substr(fetched_at, 1, 7) = ? "
        "ORDER BY item_id", (month,)).fetchall()
    rng = random.Random(month)
    return rng.sample(rows, min(size, len(rows)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--db", default=str(ROOT / "data.db"))
    ap.add_argument("--month", help="YYYY-MM for the blind sample (default: latest in DB)")
    ap.add_argument("--no-db", action="store_true")
    args = ap.parse_args(argv)

    print("== 標註集：現行過濾 vs 人工標註（keep＝正類）")
    for d, m in sorted(label_metrics(build_labels.build_labels()).items()):
        print(f"  {d:13s} precision {_fmt(m['tp'], m['tp'] + m['fp'])}"
              f" | recall {_fmt(m['tp'], m['tp'] + m['fn'])}")
    if args.no_db:
        return 0

    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    try:
        print("== 來源命中率（含 Wilson 95% 區間）")
        for cat in source_hitrate.CATEGORIES:
            for sid, (p, s) in sorted(source_hitrate.source_rates(conn, cat).items()):
                print(f"  {cat:11s} {sid:30s} {_fmt(p, p + s)}")
        month = args.month or conn.execute(
            "SELECT substr(max(fetched_at), 1, 7) FROM item").fetchone()[0]
        print(f"== 盲抽 {month}（已推播標題，請人工標 對／錯；種子＝月份，可重現）")
        for item_id, sid, title in blind_sample(conn, month) if month else []:
            print(f"  {item_id[:8]} {sid:24s} {title}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
