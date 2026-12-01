"""
test_internship_internsg.py — InternSG 列表解析與註冊(2026-11-29)。不連網。
執行:python -m unittest discover -s test -v
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scrapers import internship_internsg as isg  # noqa: E402

# Trimmed from a real listing page (2026-11-29)
ROW = (
    '<a class="ast-row job-listing-row list-even" href="https://www.internsg.com/job/{slug}/">'
    '<div class="ast-col-lg-5 job-listing-main"><span class="job-listing-title">{title}</span>'
    '<div class="job-listing-company">{company}<span class="badge">Verified</span></div></div>'
    '<div class="ast-col-lg-2"><span class="job-listing-dt">Bishan, SG</span></div>'
    '<div class="ast-col-lg-4"><div class="job-listing-dt">Flexible Start, For At Least 6 Months</div></div>'
    '</a>'
)


def page(*rows):
    return "<html><body>" + "".join(ROW.format(**r) for r in rows) + "</body></html>"


class ParseTests(unittest.TestCase):
    def test_fields(self):
        items = isg.parse_listing(page({"slug": "a-digital-marketing-intern", "title": "Digital Marketing Intern",
                                        "company": "Two Sleepy Heads"}))
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it["title"], "Two Sleepy Heads - Digital Marketing Intern")  # badge text excluded
        self.assertEqual(it["url"], "https://www.internsg.com/job/a-digital-marketing-intern/")
        self.assertIn("Bishan, SG", it["summary"])
        self.assertIn("Digital Marketing Intern", it["_filter_text"])

    def test_intern_titles_reach_internship_channel(self):
        from scrapers import internship_util as iu
        items = isg.parse_listing(page(
            {"slug": "x-intern", "title": "Research Intern", "company": "X"},
            {"slug": "y-exec", "title": "Graduate Executive", "company": "Y"}))
        relevant = [it for it in items if iu.is_relevant(it["_filter_text"])]
        self.assertEqual([it["title"] for it in relevant], ["X - Research Intern"])

    def test_registered(self):
        from jobs.internship import INTERNSHIP_REGISTRY
        self.assertIs(INTERNSHIP_REGISTRY["internship_internsg"][0], isg.fetch)


if __name__ == "__main__":
    unittest.main()
