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
