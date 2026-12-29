import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scripts import delivery_failures as df  # noqa: E402


def _make_db(rows, create=True):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    if create:
        conn.execute(
            "CREATE TABLE delivery_log(log_id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "item_id TEXT, channel TEXT NOT NULL, sent_at TEXT NOT NULL, "
            "http_status INTEGER, error_message TEXT)")
        conn.executemany(
            "INSERT INTO delivery_log(item_id, channel, sent_at, http_status, error_message) "
            "VALUES (?,?,?,?,?)", rows)
    conn.commit()
    conn.close()
    return path


class DeliveryFailuresTest(unittest.TestCase):
    def _run(self, path, capsys_args=()):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = df.main(["--db", path, *capsys_args])
        return code, buf.getvalue()

    def test_counts_by_channel_status_day_without_error_text(self):
        from datetime import datetime, timezone
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        path = _make_db([
            ("a", "twse_tsmc", today + "T01:00:00", 429, "https://secret.example/x"),
            ("b", "twse_tsmc", today + "T01:01:00", 429, "https://secret.example/y"),
            ("c", "etf0050", today + "T01:02:00", 200, None),
            ("d", "etf0050", "2000-01-01T00:00:00", 401, "old"),
        ])
        try:
            code, out = self._run(path)
        finally:
            os.remove(path)
        self.assertEqual(code, 0)
        self.assertIn("status=429  n=2", out)
        self.assertIn("429:2", out)
        self.assertNotIn("401", out)  # outside the window
        self.assertNotIn("secret.example", out)  # error_message is never printed

    def test_missing_table_exits_zero_with_hint(self):
        path = _make_db([], create=False)
        try:
            code, out = self._run(path)
        finally:
            os.remove(path)
        self.assertEqual(code, 0)
        self.assertIn("不存在", out)

    def test_empty_window_exits_zero(self):
        path = _make_db([])
        try:
            code, out = self._run(path)
        finally:
            os.remove(path)
        self.assertEqual(code, 0)
        self.assertIn("無資料", out)


if __name__ == "__main__":
    unittest.main()
