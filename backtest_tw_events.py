# -*- coding: utf-8 -*-
"""backtest_tw_events.py — event study: do the live macro alerts (scrapers/macro_fred) precede
different 0050 returns than a random day? Reuses macro_fred._check_alert for the exact live
rules and macro_fred._fetch_series (FRED public CSV, full history), so no new data source.

A US alert dated D is known only after the US close, so the entry is the close of the first
TW trading day AFTER D (conservative: no same-day fill). Alerts within CLUSTER_DAYS of the
previous counted alert of the same series are dropped, otherwise one crash counts ten times.
Fewer than MIN_N events -> "insufficient sample", never a verdict.
Fed/CBC text releases have no machine-readable history here: not covered (see docs).
"""
import argparse
import bisect
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import backtest_tw as bt
from scrapers import macro_fred

HORIZONS = (1, 5, 20)  # trading days after entry
CLUSTER_DAYS = 10
MIN_N = 30
ALERT_KEYS = ("vix", "yield10y", "credit_spread", "nasdaq", "sox")


def replay_alerts(key: str, rows: list[tuple[str, float]]) -> list[date]:
    """Dates on which the live rule would have fired, clustered. rows: [(iso, value)] oldest first."""
    out: list[date] = []
    for i in range(1, len(rows)):
        change = rows[i][1] - rows[i - 1][1]
        if macro_fred._check_alert(key, rows[i][1], change, rows[max(0, i - 2):i + 1]):
            d = date.fromisoformat(rows[i][0])
            if not out or (d - out[-1]).days > CLUSTER_DAYS:
                out.append(d)
    return out


def forward_returns(series: list[tuple[date, float]], event: date, horizon: int) -> float | None:
    """Return from the close of the first bar strictly after `event` to `horizon` bars later."""
    dates = [d for d, _ in series]
    i = bisect.bisect_right(dates, event)
    if i + horizon >= len(series):
        return None
    return series[i + horizon][1] / series[i][1] - 1


def stats(values: list[float]) -> dict:
    n = len(values)
    if n == 0:
        return {"n": 0}
    return {"n": n, "mean_pct": sum(values) / n * 100,
            "hit_pct": sum(v > 0 for v in values) / n * 100}


def study(series: list[tuple[date, float]], events: list[date]) -> dict:
    res = {}
    for h in HORIZONS:
        ev = [r for r in (forward_returns(series, e, h) for e in events) if r is not None]
        base = [series[i + h][1] / series[i][1] - 1 for i in range(len(series) - h)]
        s, b = stats(ev), stats(base)
        s["sufficient"] = s["n"] >= MIN_N
        s["edge_pct"] = s["mean_pct"] - b["mean_pct"] if s["n"] else None
        res[h] = {"event": s, "baseline": b}
    return res


def fmt(key: str, res: dict) -> str:
    lines = [f"[{key}]"]
    for h, r in res.items():
        e, b = r["event"], r["baseline"]
        if e["n"] == 0:
            lines.append(f"  +{h:>2}d  no events")
        elif not e["sufficient"]:
            lines.append(f"  +{h:>2}d  n={e['n']} 樣本不足 (<{MIN_N}), no verdict")
        else:
            lines.append(f"  +{h:>2}d  n={e['n']:3} mean {e['mean_pct']:+.2f}% hit {e['hit_pct']:.0f}% | "
                         f"baseline mean {b['mean_pct']:+.2f}% hit {b['hit_pct']:.0f}% | edge {e['edge_pct']:+.2f}%")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--symbol", default="0050")
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--json")
    args = ap.parse_args()
    start = date.fromisoformat(args.start)
    series = bt.fetch_history(args.symbol, start, date.today())
    if len(series) < 200:
        print(f"{args.symbol}: only {len(series)} bars", file=sys.stderr)
        return 2
    out = {}
    for key in ALERT_KEYS:
        rows = [(d, v) for d, v in macro_fred._fetch_series(macro_fred.SERIES[key][0])
                if date.fromisoformat(d) >= start - timedelta(days=5)]
        res = study(series, replay_alerts(key, rows))
        print(fmt(key, res))
        out[key] = res
    if args.json:
        Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
