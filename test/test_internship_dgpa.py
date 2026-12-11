"""公部門事求人來源：用存檔XML樣本測試(不連網)。"""
import os
import sys
import unittest
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scrapers import internship_dgpa as dg
from scrapers import internship_util as iu

FIXTURE = os.path.join(ROOT, "test", "fixtures_dgpa_sample.xml")


def _load() -> bytes:
    with open(FIXTURE, "rb") as f:
        return f.read()


class DgpaParseTests(unittest.TestCase):
    def setUp(self):
        iu.invalidate_cache()

    def test_roc_date(self):
        self.assertEqual(dg.roc_to_date("1151231"), date(2026, 12, 31))
        self.assertIsNone(dg.roc_to_date("abc"))
        self.assertIsNone(dg.roc_to_date("1151399"))
        self.assertIsNone(dg.roc_to_date(None))

    def test_scope_keeps_contract_drops_permanent(self):
        items = dg.parse_feed(_load(), today=date(2026, 12, 11))
        titles = [i["title"] for i in items]
        self.assertTrue(any("約聘辯護人" in t for t in titles))
        self.assertTrue(any("臨時契約僱用教師助理員" in t for t in titles))
        self.assertFalse(any("專科護理師" in t for t in titles))  # 一般人員

    def test_expired_dropped(self):
        items = dg.parse_feed(_load(), today=date(2030, 1, 1))
        self.assertEqual(items, [])

    def test_item_shape_and_dedupe(self):
        items = dg.parse_feed(_load(), today=date(2026, 12, 11))
        self.assertTrue(items)
        urls = [i["url"] for i in items]
        self.assertEqual(len(urls), len(set(urls)))
        for i in items:
            self.assertTrue(i["url"].startswith("https://"))
            self.assertIn("機關：", i["summary"])
            self.assertRegex(i["published_at"], r"^\d{4}-\d{2}-\d{2}$")

    def test_clinical_titles_excluded_by_profile_filters(self):
        items = dg.parse_feed(_load(), today=date(2026, 12, 11))
        doc = [i for i in items if "主治醫師" in i["title"]][0]
        self.assertFalse(iu.passes_profile_filters(doc["_filter_text"]))
        ok = [i for i in items if "約聘辯護人" in i["title"]][0]
        self.assertTrue(iu.passes_profile_filters(ok["_filter_text"]))

    def test_registered_without_keyword_gate(self):
        from jobs.internship import INTERNSHIP_REGISTRY
        entry = INTERNSHIP_REGISTRY["internship_dgpa"]
        self.assertIs(entry[0], dg.fetch)
        self.assertTrue(entry[3])


if __name__ == "__main__":
    unittest.main()
