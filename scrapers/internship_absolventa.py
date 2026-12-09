"""
scrapers/internship_absolventa.py — Absolventa(德國實習職缺列表)，2026-12-09 新增(B3 德語區)。

來源：www.absolventa.de/praktikum?page=N(舊的 /jobs/praktikum 已 404)，伺服器渲染 HTML、
免登入、無驗證碼，robots.txt 只禁一個檢舉表單頁。每頁 20 筆，每筆是 a[id^=teaser_job_offer_]：
h2(職稱，窄版/寬版各一份，取第一個)、span.t-small(公司)、ul li 帶 <title>Standort</title>(地點)。

篩選文字只放職稱，不放詳細頁內文(2026-12-09 實測)：詳細頁有「Ähnliche Jobs」側欄，
列出其他 Praktikum 標題，非實習職缺(例：Postbearbeiter*in)用內文判斷會被
Praktikum 子字串誤判成實習；只看職稱則 9 個非實習職缺全部正確濾掉。
來源本身有少數職稱是雙重編碼(QualitÃ¤t)，在這裡修回 UTF-8。
"""
from __future__ import annotations

import time

import requests
import truststore
from bs4 import BeautifulSoup

truststore.inject_into_ssl()

SOURCE_ID = "internship.absolventa.de"
SOURCE_NAME = "Absolventa 德國實習"

BASE_URL = "https://www.absolventa.de"
LIST_URL = BASE_URL + "/praktikum?page={page}"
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


def fix_mojibake(text: str) -> str:
    """Repair UTF-8 text that the source stored as Latin-1 (e.g. 'QualitÃ¤t')."""
    if "Ã" not in text:
        return text
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def _text(node) -> str:
    return fix_mojibake(node.get_text(" ", strip=True)) if node else ""


def _location(card) -> str:
    for li in card.select("ul li"):
        label = li.find("title")
        if label and label.get_text(strip=True) == "Standort":
            return _text(li).removeprefix("Standort").strip()
    return ""


def parse_listing(html: str) -> list[dict]:
    items = []
    for card in BeautifulSoup(html, "html.parser").select("a[id^=teaser_job_offer_]"):
        href = str(card.get("href") or "").strip()
        title = _text(card.select_one("h2"))
        if not href or not title:
            continue
        url = href if href.startswith("http") else BASE_URL + href
        company = _text(card.select_one("span.t-small"))
        place = _location(card)
        items.append({
            "title": f"{company} - {title}" if company else title,
            "summary": " | ".join(b for b in ("Absolventa", place) if b),
            "url": url,
            "published_at": None,
            "_filter_text": title,
            "_salary_high": None,  # few cards show salary, in EUR; not comparable to the TWD threshold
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
