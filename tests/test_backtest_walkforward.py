"""Walk-forward backtest: look-ahead guards on synthetic series (no network)."""
import random
import unittest

import backtest as bt


def make_bars(closes: list[float]) -> dict[str, list[dict]]:
    """Both symbols share one series; open = previous close, so a gap never hides information."""
    bars = []
    for i, c in enumerate(closes):
        o = closes[i - 1] if i else c
        bars.append({"open_ms": i * 86_400_000, "open": o, "high": max(o, c) * 1.01,
                     "low": min(o, c) * 0.99, "close": c})
    return {s: list(bars) for s in bt.SYMBOLS}


def random_walk(n: int, seed: int, drift: float = 0.0) -> list[float]:
    rng, p, out = random.Random(seed), 100.0, []
    for _ in range(n):
        p *= 1 + rng.gauss(drift, 0.03)
        out.append(p)
    return out


class LookAheadTest(unittest.TestCase):
    def test_snapshots_ignore_the_future(self):
        # A snapshot at day t must be identical whether or not later bars exist.
        closes = random_walk(300, 1)
        full = bt.snapshots(make_bars(closes)["BTC"])
        for cut in (120, 200, 260):
            part = bt.snapshots(make_bars(closes[:cut])["BTC"])
            self.assertEqual(part[cut - 1], full[cut - 1])

    def test_tomorrow_always_rises_gives_no_free_lunch(self):
        # Every day closes +1%. A strategy deciding at day t's close and filling at t+1's open
        # cannot beat holding the same series; leaking tomorrow's close would show far more.
        closes = [100 * 1.01 ** i for i in range(400)]
        bars = make_bars(closes)
        snaps = {s: bt.snapshots(v) for s, v in bars.items()}
        hold = bt.buy_and_hold(bars)["final"]
        params = {"strategy": "sma_cross", "leverage": 1.0, "stop_pct": 0.10, "take_profit_pct": None}
        res = bt.simulate("crypto_discretionary", params, bars, snaps)
        self.assertLessEqual(res["final"], hold * 1.001)

    def test_random_walk_has_no_edge_out_of_sample(self):
        # Pure noise: walk-forward must not report a large consistent profit.
        finals = []
        for seed in range(5):
            bars = make_bars(random_walk(900, 100 + seed))
            wf = bt.walk_forward("crypto_discretionary", bars, folds=3)
            finals += [f["oos"]["final"] for f in wf["folds"] if "oos" in f]
        if finals:
            self.assertLess(sum(finals) / len(finals), 130.0)


class WalkForwardTest(unittest.TestCase):
    def setUp(self):
        self.bars = make_bars(random_walk(900, 7, drift=0.001))

    def test_folds_are_ordered_and_disjoint(self):
        wf = bt.walk_forward("crypto_futures", self.bars, folds=3)
        tests = [f["test"] for f in wf["folds"]]
        for (a, b), (c, d) in zip(tests, tests[1:]):
            self.assertLessEqual(b, c)
            self.assertLess(a, b)

    def test_combinations_tried_accumulates(self):
        wf = bt.walk_forward("crypto_futures", self.bars, folds=3)
        per_fold = len(list(bt.candidates("crypto_futures")))
        self.assertEqual(wf["combinations_tried"], 3 * per_fold)

    def test_double_cost_never_improves_result(self):
        wf = bt.walk_forward("crypto_futures", self.bars, folds=3)
        for f in wf["folds"]:
            if "oos" in f:
                self.assertLessEqual(f["oos_2x_cost"]["final"], f["oos"]["final"] + 1e-9)

    def test_regime_labels(self):
        up = make_bars([100 * 1.01 ** i for i in range(300)])
        down = make_bars([100 * 0.99 ** i for i in range(300)])
        flat = make_bars([100.0] * 300)
        self.assertEqual(bt.regime(up, 100, 250), "bull")
        self.assertEqual(bt.regime(down, 100, 250), "bear")
        self.assertEqual(bt.regime(flat, 100, 250), "range")


if __name__ == "__main__":
    unittest.main()
