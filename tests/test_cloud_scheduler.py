"""Offline tests for scripts/cloud_scheduler.py: schedule/catch-up/retry-cap logic.

Real tasks are replaced by tiny python -c commands so nothing is scraped or pushed.
"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import cloud_scheduler as cs  # noqa: E402

OK = ["-c", "pass"]
FAIL = ["-c", "import sys; sys.exit(1)"]


@pytest.fixture
def sched(tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "STATE_PATH", tmp_path / "state.json")
    monkeypatch.setattr(cs, "LOG_DIR", tmp_path / "logs")  # task output would land in the real work/logs
    monkeypatch.setattr(cs, "EVERY_TICK", {"check_triggers": OK, "thu_events": OK})
    monkeypatch.setattr(cs, "send_alert", lambda _text: None)  # ticks hours apart would push a real alert
    monkeypatch.setattr(cs, "TASKS", {
        "morning": (OK, 9, None),
        "broken": (FAIL, 9, None),
        "weekday": (OK, 9, cs.WEEKDAYS),
    })

    def tick(now: str) -> int:
        monkeypatch.setattr(sys, "argv", ["cloud_scheduler.py", "--now", now])
        return cs.main()
    return tick


def at(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=cs.TAIWAN_TZ)


def test_tick_gap_alerts_once_a_day():
    state = {}
    assert cs.tick_gap_alert(at("2026-10-07T07:14"), state) is None  # first tick: nothing to compare
    assert cs.tick_gap_alert(at("2026-10-07T08:43"), state) is None  # 1.5 h: fine
    assert cs.tick_gap_alert(at("2026-10-07T10:40"), state) is None  # ~2 h: Apps Script jitter, not a miss
    state["_tick"]["last"] = "2026-10-07T08:43:00+08:00"
    assert "7.0 小時" in cs.tick_gap_alert(at("2026-10-07T15:42"), state)
    assert cs.tick_gap_alert(at("2026-10-07T23:50"), state) is None  # already alerted today
    assert cs.tick_gap_alert(at("2026-10-08T03:00"), state) is not None  # new day


def test_manual_run_skips_tasks_done_today_unless_forced(sched, monkeypatch):
    ran = []
    real_run = cs.run
    monkeypatch.setattr(cs, "run", lambda name, argv, dry_run: ran.append(name) or real_run(name, argv, dry_run))
    sched("2026-09-24T09:05")
    ran.clear()
    monkeypatch.setattr(sys, "argv", ["cloud_scheduler.py", "--now", "2026-09-24T16:39", "--only", "morning"])
    assert cs.main() == 0 and ran == []
    monkeypatch.setattr(sys, "argv", ["cloud_scheduler.py", "--now", "2026-09-24T16:40", "--only", "morning", "--force"])
    assert cs.main() == 0 and ran == ["morning"]


def test_not_due_before_slot(sched):
    assert cs.due_tasks(at("2026-09-24T08:05"), {}) == []


def test_weekday_task_skipped_on_saturday(sched):
    assert "weekday" not in cs.due_tasks(at("2026-09-26T09:05"), {})


def test_success_runs_once_per_day_and_failure_is_capped(sched):
    assert sched("2026-09-24T09:05") == 1  # "broken" fails
    state = cs.load_state()
    assert state["morning"]["last_success"] == "2026-09-24"
    assert "last_success" not in state["broken"]

    assert cs.due_tasks(at("2026-09-24T10:05"), state) == ["broken"]  # catch-up retry only
    sched("2026-09-24T10:05")
    sched("2026-09-24T11:05")
    assert cs.load_state()["broken"]["attempts"] == cs.MAX_ATTEMPTS_PER_DAY
    assert cs.due_tasks(at("2026-09-24T12:05"), cs.load_state()) == []  # gave up for today

    # next day everything is due again and the attempt counter resets
    assert set(cs.due_tasks(at("2026-09-25T09:05"), cs.load_state())) == {"morning", "broken", "weekday"}


def test_missed_slot_catches_up_later_same_day(sched):
    assert set(cs.due_tasks(at("2026-09-24T22:05"), {})) == {"morning", "broken", "weekday"}


def test_stale_task_alert_after_two_missed_days(monkeypatch):
    monkeypatch.setattr(cs, "TASKS", {"digest": (OK, 20, None), "weekday": (OK, 9, cs.WEEKDAYS),
                                      "new": (OK, 9, None)})
    state = {"digest": {"last_success": "2026-12-07"}, "weekday": {"last_success": "2026-12-04"}}
    # Tue 12-08: weekday (last Fri 12-04) missed only Mon 12-07, the weekend is not scheduled
    assert cs.stale_task_alert(at("2026-12-08T00:30"), state) is None
    # Wed 12-09: digest missed only 12-08 -> not listed; weekday missed Mon+Tue -> alert
    text = cs.stale_task_alert(at("2026-12-09T00:30"), state)
    assert "weekday：連續 2 天" in text and "digest" not in text
    assert cs.stale_task_alert(at("2026-12-09T05:30"), state) is None  # once a day
    # Thu 12-10: digest missed 12-08 and 12-09; "new" never succeeded -> not listed
    text = cs.stale_task_alert(at("2026-12-10T00:30"), state)
    assert "digest：連續 2 天" in text and "weekday：連續 3 天" in text and "new" not in text


def test_stale_task_alert_caps_lookback(monkeypatch):
    monkeypatch.setattr(cs, "TASKS", {"digest": (OK, 20, None)})
    state = {"digest": {"last_success": "2026-10-01"}}
    assert "連續 14+ 天" in cs.stale_task_alert(at("2026-12-10T00:30"), state)
