from jobs import internship_calendar as ic

ALERTS = {"台灣": {"level": "none"}, "中國大陸": {"level": "orange"}}


def _p(**kw):
    base = {"id": "x", "name": "x", "employer_type": "employer", "country": "台灣",
            "open_months": [3], "pay_tier": "confirmed", "taiwan_eligibility": "yes"}
    base.update(kw)
    return base


def test_best_case_is_pushed():
    r = ic.rate(_p(), ALERTS)
    assert (r["safety"], r["match"], r["push"]) == ("A", "A", True)


def test_orange_destination_never_pushed():
    r = ic.rate(_p(country="中國大陸"), ALERTS)
    assert r["safety"] == "D" and r["push"] is False


def test_risk_flag_blocks_push():
    assert ic.rate(_p(risk_flags=["統戰"]), ALERTS)["push"] is False


def test_reference_pay_not_pushed():
    assert ic.rate(_p(pay_tier="reference"), ALERTS)["push"] is False


def test_restricted_eligibility_capped_at_c():
    assert ic.match_grade(_p(taiwan_eligibility="restricted"))[0] == "C"


def test_unknown_country_is_unrated_not_safe():
    r = ic.rate(_p(country="比利時"), ALERTS)
    assert r["safety"] == "?" and r["push"] is False


def test_shipped_calendar_has_no_push_without_official_pay():
    for r in ic.rate_all():
        if r["push"]:
            assert r["pay"] == "確認"


# ---- 2026-12-11: stale alerts, silver-eagle hosts, one-month-ahead reminders ----
from datetime import date

from jobs import internship_calendar as ic


def _best_program(**kw):
    p = {"id": "x", "name": "X", "employer_type": "employer", "url": "https://e.example/x",
         "country": "台灣", "open_months": [3], "open_note": "3 月", "pay_tier": "confirmed",
         "pay_quote": "q", "taiwan_eligibility": "yes", "eligibility_note": "", "checked": "2026-12-11"}
    p.update(kw)
    return p


def test_stale_or_unchecked_alert_shows_pending_and_blocks_push():
    prog = _best_program(country="香港")
    alerts = {"香港": {"level": "gray", "since": None, "checked": None, "source": None}}
    r = ic.rate(prog, alerts, today=date(2026, 12, 11))
    assert r["safety_label"].endswith("（待核對）") and r["push"] is False
    alerts["香港"]["checked"] = "2026-12-01"
    assert ic.rate(prog, alerts, today=date(2026, 12, 11))["push"] is True
    assert ic.rate(prog, alerts, today=date(2027, 6, 1))["push"] is False  # >90 days


def test_silver_eagle_hosts_rated_without_position_data():
    r = next(x for x in ic.rate_all(today=date(2026, 12, 11)) if x["id"] == "silver-eagle")
    assert r["push"] is False and len(r["hosts"]) == 6
    for h in r["hosts"]:
        assert h["safety"] == "D" and h["worth"] == "D" and h["reliability"] in ("C", "D")
        assert "無公開職位資料" in h["position"]


def test_reminder_only_month_before_and_only_when_push_eligible():
    cal = {"alert_levels": {"台灣": {"level": "none", "since": None, "checked": None, "source": None}},
           "programs": [_best_program(), _best_program(id="y", pay_tier="reference")]}
    assert [r["id"] for r, _ in ic.due_reminders(date(2027, 2, 10), cal)] == ["x"]
    assert ic.due_reminders(date(2027, 3, 10), cal) == []
    assert [r["id"] for r, _ in ic.due_reminders(date(2026, 12, 10), {**cal, "programs": [_best_program(open_months=[1])]})] == ["x"]
    line = ic.format_reminder(*ic.due_reminders(date(2027, 2, 10), cal)[0])
    assert "安全 A（無警示）" in line and "匹配" in line and "薪資 確認" in line


def test_push_calendar_reminders_dedups_and_never_raises(monkeypatch):
    from jobs import internship as it
    seen, sent = set(), []
    monkeypatch.setattr(it.db, "upsert_source", lambda *a, **k: None)
    monkeypatch.setattr(it.db, "mark_published", lambda _id: None)

    def insert(source_id, title, summary, url, published_at):
        if url in seen:
            return None
        seen.add(url)
        return {"item_id": len(seen)}
    monkeypatch.setattr(it.db, "insert_item_if_new", insert)
    monkeypatch.setattr(it, "send_webhook",
                        lambda url, embed: (sent.append(embed) or (True, 204, None)))
    cal = {"alert_levels": {"台灣": {"level": "none", "since": None, "checked": None, "source": None}},
           "programs": [_best_program()]}
    monkeypatch.setattr(it.internship_calendar, "load_calendar", lambda: cal)
    it._push_calendar_reminders("http://hook", date(2027, 2, 10))
    it._push_calendar_reminders("http://hook", date(2027, 2, 11))
    assert len(sent) == 1  # second run same month is deduplicated
    monkeypatch.setattr(it.internship_calendar, "due_reminders", lambda *a: 1 / 0)
    it._push_calendar_reminders("http://hook", date(2027, 2, 12))  # must not raise
