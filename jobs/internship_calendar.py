"""Zero-AI rating of the regular-opening internship calendar.

Two independent grades per program (A best .. E worst):
  safety: from the destination's travel alert level (fixed table, no judgement).
  match : from pay evidence + Taiwanese eligibility + known opening window.
A program is push-eligible only when pay is officially confirmed, match is A/B,
safety is A/B and there are no risk flags.
"""
import json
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


def safety_grade(program, alerts):
    """Return (grade, label). Unknown destination -> ('?', '未評')."""
    entry = alerts.get(program["country"])
    if entry is None:
        return "?", "未評"
    level = entry["level"]
    return SAFETY_GRADE[level], ALERT_LABEL[level]


def match_grade(program):
    """Return (grade, score). Score is 0..7; restricted-only eligibility caps at C."""
    score = PAY_POINTS[program["pay_tier"]] + ELIG_POINTS[program["taiwan_eligibility"]]
    score += 1 if program["open_months"] else 0
    score += 1 if program["employer_type"] in GOOD_EMPLOYER_TYPES else 0
    grade = "A" if score >= 6 else "B" if score >= 5 else "C" if score >= 3 else "D"
    if program["taiwan_eligibility"] in ("restricted", "unknown") and grade in ("A", "B"):
        grade = "C"
    return grade, score


def rate(program, alerts):
    s_grade, s_label = safety_grade(program, alerts)
    m_grade, m_score = match_grade(program)
    push = (program["pay_tier"] == "confirmed" and m_grade in ("A", "B")
            and s_grade in ("A", "B") and not program.get("risk_flags"))
    return {"id": program["id"], "name": program["name"], "safety": s_grade,
            "safety_label": s_label, "match": m_grade, "match_score": m_score,
            "pay": PAY_TIER_LABEL[program["pay_tier"]], "push": push}


def rate_all(calendar=None):
    cal = calendar or load_calendar()
    return [rate(p, cal["alert_levels"]) for p in cal["programs"]]
