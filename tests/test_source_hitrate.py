"""source_hitrate: rate/median arithmetic on a synthetic sqlite, plus trial verdict."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts import source_hitrate as sh


def _db(rows):
    """rows: [(source_id, category, status, count)]"""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE source (source_id TEXT, category TEXT)")
    conn.execute("CREATE TABLE item (source_id TEXT, status TEXT)")
    for sid, cat, status, n in rows:
        if not conn.execute("SELECT 1 FROM source WHERE source_id=?", (sid,)).fetchone():
            conn.execute("INSERT INTO source VALUES (?,?)", (sid, cat))
        conn.executemany("INSERT INTO item VALUES (?,?)", [(sid, status)] * n)
    conn.commit()  # backup() blocks on an open write transaction
    return conn


class RateTests(unittest.TestCase):
    def test_new_status_and_other_category_ignored(self):
        conn = _db([("a", "scholarship", "published", 3), ("a", "scholarship", "seeded_historical", 7),
                    ("a", "scholarship", "new", 50), ("b", "internship", "published", 9)])
        self.assertEqual(sh.source_rates(conn, "scholarship"), {"a": (3, 7)})

    def test_median_skips_tiny_samples(self):
        rates = {"a": (5, 5), "b": (3, 3), "c": (9, 1), "tiny": (1, 0)}  # 50%, 50%, 90%; tiny skipped
        self.assertAlmostEqual(sh.category_median(rates), 0.5)
        self.assertEqual(sh.category_median({"tiny": (1, 0)}), 0.0)

    def test_trial_cli_verdict(self):
        conn_rows = [("a", "scholarship", "published", 5), ("a", "scholarship", "seeded_historical", 5)]
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "t.db"
            disk = sqlite3.connect(db)
            _db(conn_rows).backup(disk)
            disk.close()
            items = Path(d) / "items.json"
            items.write_text(json.dumps([{"title": "x"}]), encoding="utf-8")
            orig = sh.trial_rate
            try:
                argv = ["--db", str(db), "--category", "scholarship", "--trial", str(items)]
                sh.trial_rate = lambda i, c, g=False: (16, 20, 0)  # 80% >= 50%
                self.assertEqual(sh.main(argv), 0)
                sh.trial_rate = lambda i, c, g=False: (4, 20, 0)  # 20% < 50%
                self.assertEqual(sh.main(argv), 1)
                sh.trial_rate = lambda i, c, g=False: (5, 5, 0)  # 100% but sample < MIN_TRIAL
                self.assertEqual(sh.main(argv), 1)
            finally:
                sh.trial_rate = orig

    def test_verdict_rejects_job_search_only_hits(self):
        # Wantedly-like: high rate, but most hits are non-internship jobs passing the job-search rule
        passed, label = sh.trial_verdict(60, 63, 40, 0.5)
        self.assertFalse(passed)
        self.assertIn("無鑑別力", label)
        self.assertTrue(sh.trial_verdict(60, 63, 10, 0.5)[0])

    def test_trial_rate_counts_job_search_only(self):
        items = [{"title": "Summer Intern - Data Analyst"},   # internship channel
                 {"title": "Senior Backend Engineer"}]        # job-search channel only
        hits, n, js_only = sh.trial_rate(items, "internship")
        self.assertEqual((n, js_only), (2, 1))
        self.assertEqual(sh.trial_rate(items, "internship", gate=True)[2], 0)


if __name__ == "__main__":
    unittest.main()
