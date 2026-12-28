import sqlite3
import unittest

from scripts import calibration_report as cr


class WilsonTests(unittest.TestCase):
    def test_known_value(self):
        lo, hi = cr.wilson(8, 10)
        self.assertAlmostEqual(lo, 0.490, places=2)
        self.assertAlmostEqual(hi, 0.943, places=2)

    def test_empty_is_full_range(self):
        self.assertEqual(cr.wilson(0, 0), (0.0, 1.0))

    def test_bounds_at_extremes(self):
        self.assertEqual(cr.wilson(10, 10)[1], 1.0)
        self.assertEqual(cr.wilson(0, 10)[0], 0.0)


class LabelMetricTests(unittest.TestCase):
    def test_confusion_counts(self):
        rows = [
            {"domain": "x", "title": "a", "label": "keep"},     # kept -> tp
            {"domain": "x", "title": "b", "label": "keep"},     # dropped -> fn
            {"domain": "x", "title": "c", "label": "exclude"},  # kept -> fp
            {"domain": "x", "title": "d", "label": "exclude"},  # dropped -> tn
        ]
        m = cr.label_metrics(rows, predict=lambda d: (lambda t: t in ("a", "c")))
        self.assertEqual(m["x"], {"tp": 1, "fp": 1, "fn": 1, "tn": 1})


class BlindSampleTests(unittest.TestCase):
    def _db(self, n):
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE item (item_id TEXT, source_id TEXT, title TEXT,"
                  " status TEXT, fetched_at TEXT)")
        for i in range(n):
            c.execute("INSERT INTO item VALUES (?,?,?,?,?)",
                      (f"id{i:03d}", "s", f"t{i}", "published", "2026-12-05"))
        c.execute("INSERT INTO item VALUES ('old','s','t','published','2026-11-30')")
        c.execute("INSERT INTO item VALUES ('seed','s','t','seeded_historical','2026-12-05')")
        return c

    def test_deterministic_and_month_scoped(self):
        c = self._db(50)
        a = cr.blind_sample(c, "2026-12")
        self.assertEqual(a, cr.blind_sample(c, "2026-12"))
        self.assertEqual(len(a), 20)
        self.assertTrue(all(r[0].startswith("id") for r in a))

    def test_small_month_returns_all(self):
        self.assertEqual(len(cr.blind_sample(self._db(5), "2026-12")), 5)


if __name__ == "__main__":
    unittest.main()
