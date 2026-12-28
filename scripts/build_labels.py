"""Consolidate every hand-verified title label into one table (labels.csv).

Single source stays config/*_guard_cases.json; this script only flattens them so the
calibration report can compute precision/recall without knowing each file's shape.
Columns: domain, title, label (exclude|keep), origin.

Usage:
    python scripts/build_labels.py            # print per-domain counts
    python scripts/build_labels.py --write    # write work/labels.csv
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
OUT = ROOT / "work" / "labels.csv"
FIELDS = ["domain", "title", "label", "origin"]


def _rows(domain: str, case: dict, origin: str) -> list[dict]:
    out = []
    for key, label in (("must_exclude", "exclude"), ("must_keep", "keep")):
        for title in case.get(key, []):
            out.append({"domain": domain, "title": title, "label": label, "origin": origin})
    return out


def build_labels() -> list[dict]:
    """Flatten all guard cases; a title labelled both ways within a domain is an error."""
    rows: list[dict] = []
    ex = json.loads((CFG / "exclude_guard_cases.json").read_text(encoding="utf-8"))
    for domain, case in ex.items():
        if not domain.startswith("_"):
            rows += _rows(domain, case, "exclude_guard_cases.json")
    sch = json.loads((CFG / "scholarship_guard_cases.json").read_text(encoding="utf-8"))
    rows += _rows("scholarship", sch, "scholarship_guard_cases.json")
    seen: dict[tuple[str, str], str] = {}
    for r in rows:
        k = (r["domain"], r["title"])
        if k in seen and seen[k] != r["label"]:
            raise ValueError(f"conflicting labels for {k}")
        seen[k] = r["label"]
    # drop exact duplicates, keep order
    uniq = {(r["domain"], r["title"]): r for r in rows}
    return list(uniq.values())


def main(argv: list[str]) -> int:
    rows = build_labels()
    counts: dict[tuple[str, str], int] = {}
    for r in rows:
        counts[(r["domain"], r["label"])] = counts.get((r["domain"], r["label"]), 0) + 1
    for (domain, label), n in sorted(counts.items()):
        print(f"{domain:12s} {label:8s} {n}")
    if "--write" in argv:
        OUT.parent.mkdir(exist_ok=True)
        with OUT.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {OUT} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
