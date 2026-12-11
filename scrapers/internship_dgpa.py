"""
scrapers/internship_dgpa.py — 公部門約聘僱／臨時／工讀缺額(行政院人事行政總處「事求人」)。

資料來源：data.gov.tw 資料集 7229「事求人機關徵才資料」(開放授權、每日更新)，
官方XML下載 https://web3.dgpa.gov.tw/WANT03FRONT/AP/WANTF00003.aspx?GETJOB=Y
(web3.dgpa.gov.tw 的 robots.txt 回404＝無限制；2026-12-11實測約1900筆、5.9MB)。
這份同時涵蓋「事求人」網站與各縣市政府人事處的公告，所以不另外爬縣市網頁。

使用者範圍(2026-12-11)：只要實習／工讀／約聘僱／臨時人員；公務人員考試與
正式(一般人員)缺額不要。所以只留 PERSON_KIND 為約僱／聘用，或職稱含
實習／工讀／臨時／契約／約用／約聘／約僱／暫僱的列，並丟掉已截止的。

官方用語是「約僱／約用」不是「實習」，比照 internship_rich 走
passes_profile_filters()(skip_keyword_gate=True)，只套排除規則。
_filter_text 只放 機關＋職稱＋人員類別：工作內容與資格文字很長，會讓
「業務」「設計」等排除詞誤殺。
"""
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime

import requests
import truststore

truststore.inject_into_ssl()

SOURCE_ID = "internship.dgpa.shihchiuren"
SOURCE_NAME = "事求人(人事行政總處)公部門約聘僱/臨時"

FEED_URL = "https://web3.dgpa.gov.tw/WANT03FRONT/AP/WANTF00003.aspx?GETJOB=Y"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
}

MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 3
TIMEOUT_SECONDS = 60  # 整份XML約6MB

KEEP_KINDS = ("約僱人員", "聘用人員")
KEEP_TITLE_RE = re.compile(r"實習|工讀|臨時|約用|約聘|約僱|暫僱|契約|兼任助理")
SUMMARY_WORK_ITEM_CHARS = 200


def _get_with_retry() -> bytes:
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(FEED_URL, headers=HEADERS, timeout=TIMEOUT_SECONDS)
            resp.raise_for_status()
            return resp.content
        except requests.RequestException:
            if attempt == MAX_RETRIES - 1:
                raise
            time.sleep(BASE_BACKOFF_SECONDS * (2 ** attempt))
    return b""  # pragma: no cover


def roc_to_date(raw: str | None) -> date | None:
    """民國7碼(1151231)→date；格式不符回None。"""
    raw = (raw or "").strip()
    if not re.fullmatch(r"\d{7}", raw):
        return None
    try:
        return date(int(raw[:3]) + 1911, int(raw[3:5]), int(raw[5:7]))
    except ValueError:
        return None


def _text(row: ET.Element, tag: str) -> str:
    return (row.findtext(tag) or "").strip()


def parse_feed(xml_bytes: bytes, today: date | None = None) -> list[dict]:
    """純函式：XML→正規化職缺(已套用範圍與截止日過濾)，方便用存檔樣本測試。"""
    today = today or datetime.now().date()
    root = ET.fromstring(xml_bytes)
    items = []
    seen = set()
    for row in root.iter("ROW"):
        kind = _text(row, "PERSON_KIND")
        title = _text(row, "TITLE")
        if kind == "一般人員":
            continue
        if kind not in KEEP_KINDS and not KEEP_TITLE_RE.search(f"{title} {kind}"):
            continue
        end = roc_to_date(_text(row, "DATE_TO"))
        if end is not None and end < today:
            continue
        url = _text(row, "VIEW_URL")
        if not url.startswith("http") or url in seen:
            continue
        seen.add(url)
        org = _text(row, "ORG_NAME")
        start = roc_to_date(_text(row, "DATE_FROM"))
        place = _text(row, "WORK_PLACE_TYPE").lstrip(",")
        parts = [f"機關：{org}", f"類別：{kind}", f"地點：{place}"]
        count = _text(row, "NUMBER_OF")
        if count:
            parts.append(f"名額：{count}")
        if end:
            parts.append(f"截止：{end.isoformat()}")
        work = re.sub(r"\s+", " ", _text(row, "WORK_ITEM"))[:SUMMARY_WORK_ITEM_CHARS]
        if work:
            parts.append(f"工作內容：{work}")
        items.append({
            "title": f"{org} - {title}".strip(" -") or "（無標題職缺）",
            "summary": "\n".join(parts),
            "url": url,
            "published_at": start.isoformat() if start else None,
            "_filter_text": " ".join([org, title, kind]),
            "_salary_high": None,
        })
    return items


def fetch() -> list[dict]:
    return parse_feed(_get_with_retry())


if __name__ == "__main__":
    import sys
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    all_items = fetch()
    print(f"共 {len(all_items)} 筆(範圍過濾後)")
    for item in all_items[:5]:
        print(f"  • {item['title']}")
        print(f"    {item['url']}")
