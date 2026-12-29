"""backtest_tw: parsing, split adjustment, no look-ahead, strategy sanity (synthetic data only)."""
import unittest
from datetime import date, timedelta

import backtest_tw as bt


def series_from(closes, start=date(2020, 1, 1)):
    return [(start + timedelta(days=i), c) for i, c in enumerate(closes)]


class ParseTests(unittest.TestCase):
    def test_roc_date_and_comma_close(self):
        rows = [["113/01/02", "", "", "", "", "", "1,234.50"], ["113/01/03", "", "", "", "", "", "--"]]
        self.assertEqual(bt.parse_rows(rows), [(date(2024, 1, 2), 1234.5)])

    def test_split_is_back_adjusted(self):
        s = bt.adjust_splits(series_from([200, 200, 50, 50]))
        self.assertEqual([c for _, c in s], [50, 50, 50, 50])

    def test_limit_down_is_not_a_split(self):
        s = bt.adjust_splits(series_from([100, 90, 81]))
        self.assertEqual([c for _, c in s], [100, 90, 81])


class StrategyTests(unittest.TestCase):
    def test_flat_market_all_strategies_break_even_minus_costs(self):
        s = series_from([100.0] * 200)
        for r in bt.compare(s):
            self.assertLessEqual(r["final"], r["invested"])
            self.assertGreater(r["final"], r["invested"] * 0.99)

    def test_smile_never_spends_more_than_it_has(self):
        s = series_from([100 * (0.97 ** (i % 40)) for i in range(400)])
        r = bt.run(s, "smile")
        self.assertGreaterEqual(r["idle_cash"], 0)
        self.assertLessEqual(r["final"] - r["idle_cash"], r["invested"] * 3)

    def test_smile_decision_ignores_today_price(self):
        # same history up to a month start, different price ON that day: smile buys the same amount
        base = [100.0] * 60
        a, b = list(base), list(base)
        a[40], b[40] = 100.0, 100.0
        month_start_i = sorted(bt._month_starts(series_from(base)))[-1]
        a[month_start_i], b[month_start_i] = 50.0, 200.0
        ra = bt.run(series_from(a), "smile")
        rb = bt.run(series_from(b), "smile")
        # shares bought differ only through the fill price, so money spent (invested - idle) matches
        self.assertAlmostEqual(ra["invested"] - ra["idle_cash"], rb["invested"] - rb["idle_cash"], places=6)

    def test_lump_beats_plain_in_steady_uptrend(self):
        s = series_from([100 + i * 0.5 for i in range(300)])
        res = {r["strategy"]: r for r in bt.compare(s)}
        self.assertGreater(res["lump"]["final"], res["plain"]["final"])


if __name__ == "__main__":
    unittest.main()
