"""Zero-AI rating of the regular-opening internship calendar.

Two independent grades per program (A best .. E worst):
  safety: from the destination's travel alert level (fixed table, no judgement).
  match : from pay evidence + Taiwanese eligibility + known opening window.
A program is push-eligible only when pay is officially confirmed, match is A/B,
safety is A/B and there are no risk flags.
"""
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

CALENDAR_PATH = Path(__file__).resolve().parent.parent / "config" / "internship_calendar.json"

# Official wording (BOCA): 灰色提醒 / 黃色注意 / 橙色避免前往 / 紅色儘速離境
ALERT_LABEL = {"none": "無警示", "gray": "灰色提醒", "yellow": "黃色注意",
               "orange": "橙色避免前往", "red": "紅色儘速離境"}
SAFETY_GRADE = {"none": "A", "gray": "B", "yellow": "C", "orange": "D", "red": "E"}
PAY_POINTS = {"confirmed": 3, "reference": 1, "none": 0}
ELIG_POINTS = {"yes": 2, "conditional": 1, "restricted": 0, "unknown": 0}
GOOD_EMPLOYER_TYPES = {"employer", "intl_org", "government"}
PAY_TIER_LABEL = {"confirmed": "確認", "reference": "參考", "none": "無"}


def load_calendar(path=CALENDAR_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))


ALERT_STALE_DAYS = 90


def alert_is_stale(entry, today=None):
    """A non-'none' alert never checked, or checked > 90 days ago, must show 待核對."""
    if entry["level"] == "none":
        return False
    if not entry.get("checked"):
        return True
    today = today or date.today()
    return (today - date.fromisoformat(entry["checked"])).days > ALERT_STALE_DAYS


def safety_grade(program, alerts, today=None):
    """Return (grade, label). Unknown destination -> ('?', '未評'); stale -> label + 待核對."""
    entry = alerts.get(program["country"])
    if entry is None:
        return "?", "未評"
    level = entry["level"]
    label = ALERT_LABEL[level]
    if alert_is_stale(entry, today):
        label += "（待核對）"
    return SAFETY_GRADE[level], label


def match_grade(program):
    """Return (grade, score). Score is 0..7; restricted-only eligibility caps at C."""
    score = PAY_POINTS[program["pay_tier"]] + ELIG_POINTS[program["taiwan_eligibility"]]
    score += 1 if program["open_months"] else 0
    score += 1 if program["employer_type"] in GOOD_EMPLOYER_TYPES else 0
    grade = "A" if score >= 6 else "B" if score >= 5 else "C" if score >= 3 else "D"
    if program["taiwan_eligibility"] in ("restricted", "unknown") and grade in ("A", "B"):
        grade = "C"
    return grade, score


RELIABILITY_BY_EVIDENCE = {"official": "A", "press_named": "C", "unverified": "D"}


def rate_host(host, safety):
    """Per-host grades. reliability: how the host/position is evidenced.
    worth: pay known (+1), documented position (+1), real core work (+2); cap C if no position data.
    Hosts without position data are never graded above C and say so."""
    reliability = RELIABILITY_BY_EVIDENCE[host["evidence"]]
    score = (1 if host.get("pay_known") else 0)
    score += 1 if host.get("position_info") == "documented" else 0
    score += {"yes": 2, "unknown": 0, "no": 0}[host.get("core_work", "unknown")]
    worth = "B" if score >= 3 else "C" if score >= 2 else "D"
    position = "有職位資料" if host.get("position_info") == "documented" else "無公開職位資料，無法逐職位評級"
    return {"name": host["name"], "safety": safety, "reliability": reliability,
            "worth": worth, "position": position}


def rate(program, alerts, today=None):
    s_grade, s_label = safety_grade(program, alerts, today)
    m_grade, m_score = match_grade(program)
    stale = s_label.endswith("（待核對）")
    push = (program["pay_tier"] == "confirmed" and m_grade in ("A", "B")
            and s_grade in ("A", "B") and not program.get("risk_flags") and not stale)
    result = {"id": program["id"], "name": program["name"], "safety": s_grade,
              "safety_label": s_label, "match": m_grade, "match_score": m_score,
              "pay": PAY_TIER_LABEL[program["pay_tier"]], "push": push}
    if program.get("hosts"):
        result["hosts"] = [rate_host(h, s_grade) for h in program["hosts"]]
    return result


def rate_all(calendar=None, today=None):
    cal = calendar or load_calendar()
    return [rate(p, cal["alert_levels"], today) for p in cal["programs"]]


BOCA_LIST_URL = "https://www.boca.gov.tw/sp-trwa-list-1.html"
MAC_COUNTRIES = {"中國大陸", "香港", "澳門", "台灣"}  # levels set by 陸委會, not on the BOCA page
_BOCA_LEVEL = {"第一級": "gray", "第二級": "yellow", "第三級": "orange", "第四級": "red"}


def parse_boca_levels(html, countries):
    """Country-wide level per country from the BOCA list page (first row whose area cell
    is just the country name). 未發布 -> 'none'. Countries not found are omitted."""
    text = re.sub(r"<[^>]+>", "\n", html)
    cells = [c.strip() for c in text.split("\n") if c.strip()]
    found = {}
    for i in range(len(cells) - 2):
        for zh in countries:
            if zh in found or not cells[i].startswith(zh):
                continue
            if not re.fullmatch(re.escape(zh) + r"\s+[A-Za-z .]+", cells[i + 1]):
                continue
            lvl = cells[i + 2]
            if lvl[:3] in _BOCA_LEVEL:
                found[zh] = _BOCA_LEVEL[lvl[:3]]
            elif lvl.startswith("未發布"):
                found[zh] = "none"
    return found


def _fetch_boca():
    req = urllib.request.Request(BOCA_LIST_URL, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8")


def refresh_alerts(calendar, today=None, fetch=_fetch_boca):
    """Return a copy of the calendar with BOCA-sourced alerts re-read from the live page,
    so the 90-day staleness gate does not silently mute reminders. Fetch failure or an
    unparseable country keeps the old entry (stays stale -> no push): fail-safe."""
    today = today or date.today()
    cal = json.loads(json.dumps(calendar))
    names = [c for c in cal["alert_levels"] if not c.startswith("_") and c not in MAC_COUNTRIES]
    try:
        levels = parse_boca_levels(fetch(), names)
    except Exception:
        return cal
    for name, level in levels.items():
        cal["alert_levels"][name].update(level=level, checked=today.isoformat())
    return cal


def due_reminders(today=None, calendar=None):
    """Push-eligible programs whose window opens next month (one-month-ahead reminder)."""
    today = today or date.today()
    next_month = today.month % 12 + 1
    cal = calendar or load_calendar()
    by_id = {p["id"]: p for p in cal["programs"]}
    return [(r, by_id[r["id"]]) for r in rate_all(cal, today)
            if r["push"] and next_month in by_id[r["id"]]["open_months"]]


def format_reminder(rating, program):
    """One Discord line: both grades + alert label + pay tier + official URL."""
    return (f"• [{program['name']}]({program['url']})｜{program['country']}｜"
            f"安全 {rating['safety']}（{rating['safety_label']}）｜匹配 {rating['match']}｜"
            f"薪資 {rating['pay']}｜{program['open_note']}")
