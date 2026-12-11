"""online-only: live scraper fetches, nothing to cache offline.
Shared HTTP bits for scrapers: one browser User-Agent and one retrying text fetch."""
from __future__ import annotations

import time

import requests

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
