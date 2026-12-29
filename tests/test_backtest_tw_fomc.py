# -*- coding: utf-8 -*-
import unittest
from datetime import date

import backtest_tw_fomc as f

HTML = """
<div class="row"><div class="eventlist__time"><time>12/18/2024</time></div>
 <div class="eventlist__event"><a href="/a">Federal Reserve issues FOMC statement</a></div></div>
<div class="row"><div class="eventlist__time"><time>12/18/2024</time></div>
 <div class="eventlist__event"><a href="/b">Federal Reserve Board and FOMC release economic projections</a></div></div>
<div class="row"><div class="eventlist__time"><time>1/31/2024</time></div>
 <div class="eventlist__event"><a href="/c">Federal Reserve issues FOMC statement</a></div></div>
<div class="row"><div class="eventlist__time"><time>soon</time></div>
 <div class="eventlist__event"><a href="/d">Federal Reserve issues FOMC statement</a></div></div>
"""


class ParseTests(unittest.TestCase):
    def test_only_statement_rows_with_valid_dates(self):
        self.assertEqual(f.parse_statement_dates(HTML), [date(2024, 1, 31), date(2024, 12, 18)])

    def test_empty_page(self):
        self.assertEqual(f.parse_statement_dates("<html></html>"), [])


if __name__ == "__main__":
    unittest.main()
