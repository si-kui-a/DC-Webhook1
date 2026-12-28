"""build_labels: flattening and conflict detection on the real guard-case files."""
import unittest
from unittest import mock

from scripts import build_labels as bl


class BuildLabelsTests(unittest.TestCase):
    def test_counts_match_source_files(self):
        rows = bl.build_labels()
        by = {}
        for r in rows:
            by[(r["domain"], r["label"])] = by.get((r["domain"], r["label"]), 0) + 1
        self.assertGreaterEqual(by[("internship", "exclude")], 100)
        self.assertGreater(by[("scholarship", "keep")], 0)
        self.assertEqual({r["label"] for r in rows}, {"exclude", "keep"})

    def test_conflicting_label_raises(self):
        fake = {"must_exclude": ["T"], "must_keep": ["T"]}
        with mock.patch.object(bl, "_rows", wraps=bl._rows):
            rows = bl._rows("d", fake, "x")
        self.assertEqual(len(rows), 2)
        with mock.patch("json.loads", return_value={"internship": fake}):
            with self.assertRaises(ValueError):
                bl.build_labels()


if __name__ == "__main__":
    unittest.main()
