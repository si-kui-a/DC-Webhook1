"""
test_internship_german_keywords.py — German internship terms in the real config (2026-12-08 decision).
Run: python -m unittest discover -s test -v
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scrapers import internship_util as iu  # noqa: E402

# Titles taken from Absolventa's internship listing (2026-12-09)
ABSOLVENTA_TITLES = [
    "Praktikum Partner Management IPAI (m/w/d)",
    "Praktikantin / Praktikant Softwareentwicklung (m/w/d)",
    "Werkstudentin / Werkstudent Data Analytics (m/w/d)",
]


class GermanKeywordTests(unittest.TestCase):
    def setUp(self):
        iu.invalidate_cache()

    def test_three_terms_present_in_config(self):
        weights = iu._load_keywords()["weights"]
        for term in ("Praktikum", "Praktikant", "Werkstudent"):
            self.assertGreaterEqual(weights.get(term, 0), 2, term)

    def test_absolventa_titles_reach_internship_channel(self):
        for title in ABSOLVENTA_TITLES:
            self.assertTrue(iu.is_relevant(title), title)

    def test_compound_and_case_insensitive(self):
        self.assertIn("Praktikum", iu.get_matched_keywords("Pflichtpraktikum im Marketing"))
        self.assertIn("Werkstudent", iu.get_matched_keywords("WERKSTUDENTIN Controlling"))

    def test_pupil_internships_excluded(self):
        # Real Absolventa titles (2026-12-09): internships for secondary-school pupils, not university students
        for title in ("FOS-Halbjahrespraktikum (w/m/d) in der Agentur für Arbeit in Vollzeit oder Teilzeit "
                      "(Arbeitsort: Passau)",
                      "Schülerpraktikum im Verkauf",
                      "Schülerpraktikant (m/w/d) Einzelhandel"):
            self.assertFalse(iu.is_relevant(title), title)
        self.assertTrue(iu.is_relevant("Praktikum für Studierende im Masterstudium"))

    def test_non_internship_german_title_not_matched(self):
        self.assertEqual(iu.score_title("Konstrukteur Verkehrsinfrastruktur (m/w/d)"), 0)


if __name__ == "__main__":
    unittest.main()
