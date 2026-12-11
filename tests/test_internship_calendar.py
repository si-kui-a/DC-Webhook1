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
    refreshed = []
    monkeypatch.setattr(it.internship_calendar, "refresh_alerts",
                        lambda c, t=None: refreshed.append(t) or c)  # no network
    it._push_calendar_reminders("http://hook", date(2027, 2, 10))
    it._push_calendar_reminders("http://hook", date(2027, 2, 11))
    assert len(refreshed) == 2  # alerts re-read before every due-check
    assert len(sent) == 1  # second run same month is deduplicated
    monkeypatch.setattr(it.internship_calendar, "due_reminders", lambda *a: 1 / 0)
    it._push_calendar_reminders("http://hook", date(2027, 2, 12))  # must not raise


BOCA_HTML = """<td>加拿大 Canada</td><td>加拿大 Canada</td><td>第一級：灰色提醒</td>
<td>加拿大 Canada</td><td>加拿大緬尼托巴省</td><td>第二級：黃色注意</td>
<td>美國 United States of America</td><td>美國 - 關島 USA - Guam</td><td>未發布旅遊警示分級</td>
<td>美國 United States of America</td><td>美國 USA</td><td>第三級：橙色避免前往</td>"""


def test_parse_boca_levels_takes_country_wide_row_only():
    got = ic.parse_boca_levels(BOCA_HTML, ["加拿大", "美國", "日本"])
    assert got == {"加拿大": "gray", "美國": "orange"}  # region rows ignored; missing country omitted


def test_refresh_alerts_updates_stale_and_fails_safe():
    old = {"alert_levels": {"加拿大": {"level": "yellow", "checked": "2026-01-01"},
                            "中國大陸": {"level": "orange", "checked": "2026-01-01"}}}
    today = date(2027, 7, 10)
    new = ic.refresh_alerts(old, today, fetch=lambda: BOCA_HTML)
    assert new["alert_levels"]["加拿大"] == {"level": "gray", "checked": "2027-07-10"}
    assert new["alert_levels"]["中國大陸"]["checked"] == "2026-01-01"  # MAC-owned, untouched
    assert old["alert_levels"]["加拿大"]["level"] == "yellow"  # input not mutated
    broken = ic.refresh_alerts(old, today, fetch=lambda: 1 / 0)
    assert broken == old and ic.alert_is_stale(broken["alert_levels"]["加拿大"], today)


def test_gri_is_pushed_in_july_with_fresh_alert():
    cal = ic.load_calendar()
    cal = ic.refresh_alerts(cal, date(2027, 7, 10), fetch=lambda: BOCA_HTML)
    assert [r["id"] for r, _ in ic.due_reminders(date(2027, 7, 10), cal)] == ["nstc-mitacs-gri"]
