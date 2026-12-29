# -*- coding: utf-8 -*-
"""backtest_tw.py — historical backtest of the tw_stock DCA rule (index_dca_engine).

Compares, on the same price history and the same total money:
  plain DCA      fixed monthly buy
  smile DCA      index_dca_engine's SMA20-deviation multiplier (reused, not copied)
  lump sum       every contribution invested on day 1 (upper bound if you had the money)
Price return only (TWSE STOCK_DAY has no dividends). Splits are detected and adjusted.
Data: price_feed.STOCK_DAY_URL, the endpoint the live bot already uses, paged by month.
"""
import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import index_dca_engine as dca
import portfolio_metrics as pm
import price_feed

CACHE_DIR = Path(__file__).parent / "work" / "tw_history_cache"
PAGE_DELAY_SECONDS = 3.0  # TWSE throttles bursts; be polite
SPLIT_DROP = 0.5  # a one-day close ratio below this is a split, not a crash (TW limit-down is 10%)


def parse_rows(rows: list) -> list[tuple[date, float]]:
    """STOCK_DAY rows -> [(date, close)]. ROC dates like 113/01/02; closes like '1,234.50'; '--' skipped."""
    out = []
    for r in rows:
        try:
            y, m, d = (int(x) for x in r[0].split("/"))
            out.append((date(y + 1911, m, d), float(str(r[6]).replace(",", ""))))
        except (ValueError, IndexError, AttributeError):
            continue
    return out


def adjust_splits(series: list[tuple[date, float]]) -> list[tuple[date, float]]:
    """Back-adjust closes before an overnight drop under SPLIT_DROP by the rounded ratio."""
    closes = [c for _, c in series]
    for i in range(len(closes) - 1, 0, -1):
        ratio = closes[i] / closes[i - 1]
        if ratio < SPLIT_DROP:
            factor = round(1 / ratio)
            closes[:i] = [c / factor for c in closes[:i]]
    return [(d, c) for (d, _), c in zip(series, closes)]


def fetch_history(symbol: str, start: date, end: date) -> list[tuple[date, float]]:
    """Monthly pages from TWSE, cached per month on disk; the current month is never cached."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out: list[tuple[date, float]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        cache = CACHE_DIR / f"{symbol}_{y}{m:02d}.json"
        is_current = (y, m) == (end.year, end.month)
        if cache.exists() and not is_current:
            rows = json.loads(cache.read_text(encoding="utf-8"))
        else:
            data = price_feed._get_with_retry(price_feed.STOCK_DAY_URL, params={
                "response": "json", "date": f"{y}{m:02d}01", "stockNo": symbol})
            time.sleep(PAGE_DELAY_SECONDS)
            if not isinstance(data, dict) or "data" not in data:
                rows = []  # no trading rows (not listed yet / error): do not cache an error as truth
            else:
                rows = data["data"]
                if not is_current:
                    cache.write_text(json.dumps(rows), encoding="utf-8")
        out += parse_rows(rows)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return adjust_splits(sorted(set(out)))


def _month_starts(series: list[tuple[date, float]]) -> set[int]:
    seen, idx = set(), set()
    for i, (d, _) in enumerate(series):
        if (d.year, d.month) not in seen:
            seen.add((d.year, d.month))
            idx.add(i)
    return idx


def run(series: list[tuple[date, float]], strategy: str, monthly: float = dca.MONTHLY_CONTRIBUTION,
        cost_rate: float = 0.001425) -> dict:
    """One strategy over the series. Buys fill at the close of the decision day using only
    closes up to the prior day for the SMA20 (no look-ahead). cost_rate is the buy commission."""
    closes = [c for _, c in series]
    month_idx = _month_starts(series)
    n_months = len(month_idx)
    cash, shares, invested = 0.0, 0.0, 0.0
    equity, flows = [], []
    for i, (d, px) in enumerate(series):
        if strategy == "lump" and i == 0:
            cash += monthly * n_months
            invested += monthly * n_months
            flows.append((d, -monthly * n_months))
            spend = cash
        elif i in month_idx and strategy != "lump":
            cash += monthly
            invested += monthly
            flows.append((d, -monthly))
            spend = monthly
            if strategy == "smile":
                if i >= 20:
                    sma = sum(closes[i - 20:i]) / 20
                    spend = monthly * dca._multiplier_for_deviation((closes[i - 1] - sma) / sma)
                spend = min(spend, cash)
        else:
            spend = 0.0
        if spend > 0:
            shares += spend * (1 - cost_rate) / px
            cash -= spend
        equity.append(shares * px + cash)
    final = equity[-1]
    flows.append((series[-1][0], final))
    ratio = [e / max(1e-9, inv) for e, inv in zip(equity, _invested_curve(series, month_idx, strategy, monthly, n_months))]
    return {
        "strategy": strategy, "invested": invested, "final": final,
        "return_pct": (final / invested - 1) * 100 if invested else 0.0,
        "xirr_pct": (pm.xirr(flows) or 0.0) * 100,
        "max_drawdown_pct": pm.max_drawdown(ratio) * 100,
        "idle_cash": cash,
    }


def _invested_curve(series, month_idx, strategy, monthly, n_months):
    curve, total = [], 0.0
    for i in range(len(series)):
        if strategy == "lump" and i == 0:
            total = monthly * n_months
        elif strategy != "lump" and i in month_idx:
            total += monthly
        curve.append(total)
    return curve


def compare(series: list[tuple[date, float]]) -> list[dict]:
    return [run(series, s) for s in ("plain", "smile", "lump")]


def fmt(symbol: str, series, results) -> str:
    lines = [f"{symbol} {series[0][0]} ~ {series[-1][0]} ({len(series)} bars, price return only)",
             f"{'strategy':8} {'invested':>9} {'final':>9} {'ret%':>7} {'xirr%':>7} {'maxDD%':>7} {'idle':>7}"]
    for r in results:
        lines.append(f"{r['strategy']:8} {r['invested']:9.0f} {r['final']:9.1f} {r['return_pct']:7.1f} "
                     f"{r['xirr_pct']:7.1f} {r['max_drawdown_pct']:7.1f} {r['idle_cash']:7.1f}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--symbols", nargs="+", default=dca.TARGET_SYMBOLS)
    ap.add_argument("--start", default="2015-01-01")
    ap.add_argument("--json", help="write results to this file")
    args = ap.parse_args()
    out = {}
    for sym in args.symbols:
        series = fetch_history(sym, date.fromisoformat(args.start), date.today())
        if len(series) < 60:
            print(f"{sym}: only {len(series)} bars, skipped", file=sys.stderr)
            continue
        res = compare(series)
        print(fmt(sym, series, res) + "\n")
        out[sym] = res
    if not out:
        return 2
    if args.json:
        Path(args.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
