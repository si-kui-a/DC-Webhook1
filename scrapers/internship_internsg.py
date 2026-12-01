"""
scrapers/internship_internsg.py — InternSG(新加坡實習職缺列表)，2026-11-29 新增(B4 東南亞)。

來源：www.internsg.com/jobs/N/，伺服器渲染 HTML、免登入、無驗證碼，robots.txt 未限制。
每筆是 a.job-listing-row：span.job-listing-title(職稱)、div.job-listing-company(公司)、
第一個 .job-listing-dt(地點)、第二個 .job-listing-dt(期間)。

四關評估(2026-11-29，見 docs/來源候選評估.md)：抽 20 筆詳細頁，明寫限新加坡公民/PR 的 2 筆；
試跑 79 筆命中 79 筆(只因求職頻道規則 23 筆，未過半)，高於實習類中位數。
網站也列畢業生全職職缺，交給 internship_util.is_relevant() 的 intern 字界規則分流，不在這裡另外篩。
"""
from __future__ import annotations

import time

import requests
import truststore
from bs4 import BeautifulSoup

truststore.inject_into_ssl()

SOURCE_ID = "internship.internsg.sg"
SOURCE_NAME = "InternSG 新加坡實習"

LIST_URL = "https://www.internsg.com/jobs/{page}/"
PAGES_PER_RUN = 3
PAUSE_SECONDS = 1.0
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
}
MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 3
TIMEOUT_SECONDS = 15


def _get(url: str) -> str:
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
            resp.raise_for_status()
            resp.encoding = "utf-8"
            return resp.text
        except requests.RequestException:
            if attempt == MAX_RETRIES - 1:
                raise
            time.sleep(BASE_BACKOFF_SECONDS * (2 ** attempt))
    return ""  # pragma: no cover


def _text(node) -> str:
    return node.get_text(" ", strip=True) if node else ""


def _own_text(node) -> str:
    """Text directly inside node, skipping child badge spans."""
    if not node:
        return ""
    first = node.find(string=True, recursive=False)
    return first.strip() if first else ""


def parse_listing(html: str) -> list[dict]:
    items = []
    for row in BeautifulSoup(html, "html.parser").select("a.job-listing-row"):
        url = str(row.get("href") or "").strip()
        title = _text(row.select_one(".job-listing-title"))
        if not url or not title:
            continue
        company = _own_text(row.select_one(".job-listing-company"))
        dts = [_text(n) for n in row.select(".job-listing-dt")]
        place = dts[0] if dts else ""
        period = dts[1] if len(dts) > 1 else ""
        items.append({
            "title": f"{company} - {title}" if company else title,
            "summary": " | ".join(b for b in ("InternSG", place, period) if b),
            "url": url,
            "published_at": None,
            "_filter_text": " ".join(b for b in (title, period) if b),
            "_salary_high": None,  # listing has no salary figures
        })
    return items


def fetch() -> list[dict]:
    seen: dict[str, dict] = {}
    for page in range(1, PAGES_PER_RUN + 1):
        for item in parse_listing(_get(LIST_URL.format(page=page))):
            seen.setdefault(item["url"], item)
        time.sleep(PAUSE_SECONDS)
    return list(seen.values())


if __name__ == "__main__":
    import sys
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    got = fetch()
    print(f"共 {len(got)} 筆")
    for it in got[:8]:
        print(f"  • {it['title']} | {it['summary']}")
