"""Tests for scrapers/http_common.py: retry fetch and the shared User-Agent."""
import pytest
import requests

from scrapers import http_common


class _Resp:
    text = "ok"
    encoding = None

    def raise_for_status(self):
        pass


def test_get_text_retries_then_succeeds(monkeypatch):
    calls = []

    def fake_get(url, headers, timeout):
        calls.append(url)
        if len(calls) < 3:
            raise requests.ConnectionError("boom")
        return _Resp()

    monkeypatch.setattr(http_common.requests, "get", fake_get)
    monkeypatch.setattr(http_common.time, "sleep", lambda s: None)
    assert http_common.get_text("http://x", {}) == "ok"
    assert len(calls) == 3


def test_get_text_raises_after_last_retry(monkeypatch):
    def fake_get(url, headers, timeout):
        raise requests.ConnectionError("boom")

    monkeypatch.setattr(http_common.requests, "get", fake_get)
    monkeypatch.setattr(http_common.time, "sleep", lambda s: None)
    with pytest.raises(requests.ConnectionError):
        http_common.get_text("http://x", {}, retries=2)


def test_browser_ua_is_single_source():
    from scrapers import internship_mol, tsmc
    assert internship_mol.HEADERS["User-Agent"] == http_common.BROWSER_UA
    assert tsmc.HEADERS["User-Agent"] == http_common.BROWSER_UA


def test_note_fetch_failure_counts_and_marks_failed(monkeypatch):
    from jobs import internship
    calls = []
    monkeypatch.setattr(internship.db, "record_fetch_failure", lambda sid: 7)
    monkeypatch.setattr(internship, "record_source_health",
                        lambda path, sid, status, error="": calls.append((sid, status, error)))
    assert internship.note_fetch_failure("k", "src1", RuntimeError("boom")) == 7
    assert calls == [("src1", "FAILED", "boom")]


def test_post_json_shared_by_gemini_and_gpt():
    import ai_insight
    import gemini_client
    assert ai_insight.gemini_client.post_json is gemini_client.post_json


def test_record_validated_status_and_fetch_listing_pages(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from scrapers import health
    p = tmp_path / "h.json"
    health.record_validated(p, "a", SimpleNamespace(rejected=2), [1])
    health.record_validated(p, "b", SimpleNamespace(rejected=0), [])
    health.record_validated(p, "c", SimpleNamespace(rejected=0), [1])
    s = json.loads(p.read_text(encoding="utf-8"))["sources"]
    assert [s[k]["status"] for k in "abc"] == ["PARTIAL", "EMPTY_VALID", "SUCCESS"]
    monkeypatch.setattr(http_common.time, "sleep", lambda s: None)
    got = http_common.fetch_listing_pages(
        lambda u: u, "p{page}", lambda t: [{"url": "x"}, {"url": t}], 2, 0)
    assert [i["url"] for i in got] == ["x", "p1", "p2"]
