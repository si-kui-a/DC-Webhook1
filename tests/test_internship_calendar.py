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
