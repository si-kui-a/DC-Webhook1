"""record_fetch_ok and text_or_none: the shared post-fetch helpers."""
from unittest import mock

from jobs import fetch_ok
from scrapers.http_common import text_or_none


def test_record_fetch_ok_writes_health_and_resets_counter():
    with mock.patch.object(fetch_ok, "record_validated") as rv, \
         mock.patch.object(fetch_ok.db, "record_fetch_success") as ok:
        fetch_ok.record_fetch_ok("src", "report", ["a"])
    assert rv.call_args.args[1:] == ("src", "report", ["a"])
    ok.assert_called_once_with("src")


def test_text_or_none():
    class El:
        def get_text(self, strip=False):
            return "x" if strip else " x "
    assert text_or_none(El()) == "x"
    assert text_or_none(None) is None
