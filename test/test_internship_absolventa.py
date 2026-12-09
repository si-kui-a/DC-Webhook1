"""
test_internship_absolventa.py — Absolventa listing parse, Praktikum false positives, registration (2026-12-09). No network.
Run: python -m unittest discover -s test -v
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scrapers import internship_absolventa as ab  # noqa: E402
from scrapers import internship_util as iu  # noqa: E402

# Trimmed from a real listing page (2026-12-09); the title h2 appears twice (narrow/wide layout).
CARD = (
    '<li><a id="teaser_job_offer_{jid}" href="/stellenangebote/{jid}-p-{slug}">'
    '<div><h2 class="@lg:hidden">{title}</h2>'
    '<div><span class="t-small">{company}</span><span><span>Premium</span></span></div>'
    '<h2 class="hidden @lg:block">{title}</h2></div>'
    '<ul><li><svg><title id="x">Standort</title></svg> {place}</li></ul>'
    '</a></li>'
)

# Real detail-page text of a non-internship job (2026-12-09): the "Ähnliche Jobs" sidebar
# lists other Praktikum titles, so the body contains the keyword even though the job is not one.
NON_INTERN_TITLE = ("Postbearbeiter*in, zgl. Postverteiler*in (m/w/d) im Internen Service "
                    "Chemnitz - Arbeitsort Annaberg-Buchholz")
NON_INTERN_BODY = (NON_INTERN_TITLE + " Bundesagentur für Arbeit Vollzeit/Teilzeit Job merken Job melden "
                   "Ähnliche Jobs Praktikum für Studierende im Masterstudium Deutsche gesetzliche "
                   "Unfallversicherung e.V. (DGUV) Premium Praktikum für Studierende im Masterstudium "
                   "Vollzeit/Teilzeit Job merken Job melden Praktikant (m/w/d) – Bau- und Projektmanagement")


def page(*cards):
    return "<html><body><ul>" + "".join(CARD.format(**c) for c in cards) + "</ul></body></html>"


class ParseTests(unittest.TestCase):
    def test_fields(self):
        items = ab.parse_listing(page({"jid": "13833189", "slug": "praktikum-preismanagement",
                                       "title": "Praktikum Preismanagement &amp; Datenanalyse Non Food",
                                       "company": "Lidl Stiftung &amp; Co. KG", "place": "74167 Neckarsulm"}))
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it["title"], "Lidl Stiftung & Co. KG - Praktikum Preismanagement & Datenanalyse Non Food")
        self.assertEqual(it["url"], "https://www.absolventa.de/stellenangebote/13833189-p-praktikum-preismanagement")
        self.assertEqual(it["summary"], "Absolventa | 74167 Neckarsulm")
        self.assertEqual(it["_filter_text"], "Praktikum Preismanagement & Datenanalyse Non Food")

    def test_mojibake_title_repaired(self):
        items = ab.parse_listing(page({"jid": "1", "slug": "q", "title": "Praktikum QualitÃ¤tssicherung Non Food",
                                       "company": "Lidl", "place": "Neckarsulm"}))
        self.assertEqual(items[0]["_filter_text"], "Praktikum Qualitätssicherung Non Food")
        self.assertEqual(ab.fix_mojibake("Erlebnispädagogik"), "Erlebnispädagogik")


class PraktikumFalsePositiveTests(unittest.TestCase):
    def setUp(self):
        iu.invalidate_cache()

    def test_body_text_would_misjudge_non_internship(self):
        # Guards the title-only choice: the body alone is wrongly judged an internship.
        self.assertTrue(iu.is_relevant(NON_INTERN_BODY))
        self.assertFalse(iu.is_relevant(NON_INTERN_TITLE))

    def test_filter_text_is_title_only(self):
        items = ab.parse_listing(page(
            {"jid": "1", "slug": "a", "title": "Praktikum Data Science &amp; AI", "company": "Lidl", "place": "X"},
            {"jid": "2", "slug": "b", "title": NON_INTERN_TITLE, "company": "Bundesagentur für Arbeit",
             "place": "Annaberg-Buchholz"}))
        relevant = [it["_filter_text"] for it in items if iu.is_relevant(it["_filter_text"])]
        self.assertEqual(relevant, ["Praktikum Data Science & AI"])

    def test_registered(self):
        from jobs.internship import INTERNSHIP_REGISTRY
        self.assertIs(INTERNSHIP_REGISTRY["internship_absolventa"][0], ab.fetch)


if __name__ == "__main__":
    unittest.main()
