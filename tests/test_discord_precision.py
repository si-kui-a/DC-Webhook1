"""Discord 推送精準度：重試分類、非 JSON 429、embed 長度上限、重點不被靜默截掉。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests

import digest_format
import push_webhook


class FakeResp:
    def __init__(self, status, body=None, headers=None, text=""):
        self.status_code = status
        self._body = body
        self.headers = headers or {}
        self.text = text

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


def _run(monkeypatch, responses):
    calls = {"n": 0, "sleeps": []}

    def fake_post(*a, **k):
        r = responses[calls["n"]]
        calls["n"] += 1
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(push_webhook.requests, "post", fake_post)
    monkeypatch.setattr(push_webhook.time, "sleep", lambda s: calls["sleeps"].append(s))
    return push_webhook.send_webhook("http://x", {"title": "t"}), calls


def test_429_non_json_does_not_crash_and_uses_header(monkeypatch):
    res, calls = _run(monkeypatch, [FakeResp(429, headers={"Retry-After": "3"}), FakeResp(204)])
    assert res == (True, 204, None)
    assert calls["sleeps"] == [3.5]


def test_5xx_is_retried(monkeypatch):
    res, calls = _run(monkeypatch, [FakeResp(502, text="bad"), FakeResp(204)])
    assert res[0] is True and calls["n"] == 2


def test_4xx_not_retried(monkeypatch):
    res, calls = _run(monkeypatch, [FakeResp(404, text="nope")])
    assert res == (False, 404, "nope") and calls["n"] == 1


def test_final_error_reports_real_cause_and_no_trailing_sleep(monkeypatch):
    err = requests.ConnectionError("down")
    res, calls = _run(monkeypatch, [err, err, err])
    assert res[0] is False and res[1] == 0 and "down" in res[2]
    assert len(calls["sleeps"]) == push_webhook.MAX_RETRIES - 1


def test_retry_after_is_capped(monkeypatch):
    res, calls = _run(monkeypatch, [FakeResp(429, body={"retry_after": 9999}), FakeResp(204)])
    assert calls["sleeps"] == [push_webhook.MAX_RETRY_AFTER_SECONDS + 0.5]


def test_build_embed_total_under_6000_and_marks_truncation():
    fields = [{"name": "n", "value": "v" * 1024} for _ in range(5)]
    e = push_webhook.build_embed("T" * 300, "d" * 5000, "http://u", fields=fields, footer="f")
    assert len(e["title"]) == 256 and e["title"].endswith("…")
    total = len(e["title"]) + len(e["description"]) + len(e["footer"]["text"])
    total += sum(len(f["name"]) + len(f["value"]) for f in e["fields"])
    assert total <= 6000


def test_build_embed_caps_25_fields():
    e = push_webhook.build_embed("t", "d", "u", fields=[{"name": "n", "value": "v"}] * 30)
    assert len(e["fields"]) == 25


def _point(i, cat="A", size=300):
    return {"category": cat, "point": f"p{i}" + "x" * size, "quote": "",
            "source_url": f"https://example.com/{i}"}


def test_overflowing_category_spills_instead_of_silent_cut():
    pts = [_point(i) for i in range(10)]
    embeds, omitted = digest_format.build_digest_embeds(
        {"overview": "o", "points": pts}, "ch", "2026-12-11")
    shown = sum(f["value"].count("https://example.com/") for e in embeds for f in e["fields"])
    assert shown + omitted == 10
    for e in embeds:
        for f in e["fields"]:
            assert len(f["value"]) <= 1024
            # 每個網址完整，沒被從中間切斷
            assert all(line.startswith(("•", "  ")) for line in f["value"].split("\n"))


def test_single_oversized_point_is_clipped_with_ellipsis():
    embeds, omitted = digest_format.build_digest_embeds(
        {"overview": "o", "points": [_point(0, size=2000)]}, "ch", "d")
    v = embeds[0]["fields"][0]["value"]
    assert len(v) <= 1024 and v.endswith("…") and omitted == 0
