# -*- coding: utf-8 -*-
"""backtest_tw_fomc.py — event study: 0050 returns after FOMC statement days.

Uses the same per-year Fed press-release page the live scraper (scrapers/fed.py) reads, so no
new data source. Pages exist for 2020 onward only (earlier years return 404), hence ~55 events.
A statement is released after the US close, so entry is the first TW trading day strictly after
the statement date (reuses backtest_tw_events.study). Fewer than MIN_N events -> no verdict.
"""
import argparse
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

import backtest_tw as bt
import backtest_tw_events as ev
from scrapers import fed

FIRST_YEAR = 2020
_DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def parse_statement_dates(html: str) -> list[date]:
    """Dates of 'FOMC statement' releases on one year page (projections rows are ignored)."""
    soup = BeautifulSoup(html, "html.parser")
    out = set()
    for t in soup.select(".eventlist__time"):
        m = _DATE_RE.match(t.get_text(strip=True))
        row = t.find_parent("div", class_="row")
        title = row.select_one(".eventlist__event") if row else None
        if m and title and "FOMC statement" in title.get_text(" ", strip=True):
            out.add(date(int(m.group(3)), int(m.group(1)), int(m.group(2))))
    return sorted(out)


def fetch_dates(first_year: int, last_year: int) -> list[date]:
    dates = []
    for y in range(first_year, last_year + 1):
        r = requests.get(fed.BASE_URL_TEMPLATE.format(year=y), headers=fed.HEADERS, timeout=20)
        if r.status_code == 200:
            dates += parse_statement_dates(r.text)
        time.sleep(1)
    return sorted(set(dates))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--symbol", default="0050")
    ap.add_argument("--json")
    args = ap.parse_args()
    today = date.today()
    events = fetch_dates(FIRST_YEAR, today.year)
    series = bt.fetch_history(args.symbol, date(FIRST_YEAR, 1, 1), today)
    if len(series) < 200 or not events:
        print(f"{args.symbol}: {len(series)} bars, {len(events)} events", file=sys.stderr)
        return 2
    res = ev.study(series, events)
    print(ev.fmt("fomc_statement", res))
    if args.json:
        Path(args.json).write_text(json.dumps({"fomc_statement": res}, ensure_ascii=False, indent=1,
                                              default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
