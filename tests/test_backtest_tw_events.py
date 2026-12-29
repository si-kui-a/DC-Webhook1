"""backtest_tw_events: alert replay clustering, no same-day entry, sample-size gate (synthetic)."""
import unittest
from datetime import date, timedelta

import backtest_tw_events as ev


def tw(closes, start=date(2020, 1, 1)):
    return [(start + timedelta(days=i), c) for i, c in enumerate(closes)]


class EventTests(unittest.TestCase):
    def test_entry_is_after_event_day(self):
        s = tw([100, 100, 200, 200, 200])  # jump happens on day index 2
        # event on day 1 -> entry day 2 (already 200): no jump captured; same-day entry would show +100%
        self.assertEqual(ev.forward_returns(s, s[1][0], 1), 0.0)

    def test_no_return_when_horizon_runs_past_end(self):
        s = tw([100] * 5)
        self.assertIsNone(ev.forward_returns(s, s[3][0], 5))

    def test_vix_alerts_are_clustered(self):
        rows = [((date(2020, 1, 1) + timedelta(days=i)).isoformat(), 30.0) for i in range(40)]
        fired = ev.replay_alerts("vix", rows)  # VIX>25 every day, but only one per 10-day cluster
        self.assertTrue(all((b - a).days > ev.CLUSTER_DAYS for a, b in zip(fired, fired[1:])))
        self.assertLess(len(fired), 10)

    def test_small_sample_gives_no_verdict(self):
        s = tw([100 + i for i in range(100)])
        res = ev.study(s, [s[10][0], s[30][0]])
        self.assertFalse(res[5]["event"]["sufficient"])
        self.assertIn("樣本不足", ev.fmt("vix", res))


if __name__ == "__main__":
    unittest.main()
