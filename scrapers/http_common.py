"""online-only: live scraper fetches, nothing to cache offline.
Shared HTTP bits for scrapers: one browser User-Agent and one retrying text fetch."""
from __future__ import annotations

import time
from pathlib import Path

import requests

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


def get_text(url: str, headers: dict, timeout: int = 15, retries: int = 3,
             backoff: float = 3) -> str:
    """GET url as UTF-8 text with exponential backoff; re-raises after the last try."""
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            resp.encoding = "utf-8"
            return resp.text
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(backoff * (2 ** attempt))
    return ""  # pragma: no cover


def fetch_listing_pages(get, list_url: str, parse_listing, pages: int, pause: float) -> list[dict]:
    """Fetch list_url.format(page=1..pages), parse each, de-duplicate by item url."""
    seen: dict[str, dict] = {}
    for page in range(1, pages + 1):
        for item in parse_listing(get(list_url.format(page=page))):
            seen.setdefault(item["url"], item)
        time.sleep(pause)
    return list(seen.values())


def text_or_none(el):
    """Stripped text of a BeautifulSoup element, or None when the element is missing."""
    return el.get_text(strip=True) if el else None


def company_title(comp_text, title_text):
    """Listing title as "company - title", or just the title when the company is empty."""
    return f"{comp_text} - {title_text}" if comp_text else title_text
