"""
scripts/delivery_failures.py — 推播結果統計（唯讀；用來確認 429/401 等失敗的真實分布）。

從 delivery_log 依「頻道 × http_status × 日期」列出計數，只輸出數字，
不輸出 error_message（公開 CI log 不可洩漏網址）。

用法:
    python scripts/delivery_failures.py             # 近 14 天
    python scripts/delivery_failures.py --days 30
表不存在或沒有資料時印提示並以 0 結束（不讓檢視流程失敗）。
"""
import argparse
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DAYS = 14


def failure_counts(conn, since_iso):
    """[(channel, http_status, day, n)] for rows sent at/after since_iso.

    Returns None when the delivery_log table does not exist."""
    has = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='delivery_log'"
    ).fetchone()
    if not has:
        return None
    return conn.execute(
        "SELECT channel, http_status, substr(sent_at, 1, 10) AS day, COUNT(*) "
        "FROM delivery_log WHERE sent_at >= ? "
        "GROUP BY channel, http_status, day ORDER BY day, channel, http_status",
        (since_iso,)).fetchall()


def format_report(rows):
    """Plain-text lines plus a per-status total; no error text."""
    lines = [f"  {day}  {str(ch):28s} status={st if st is not None else 'NULL'}  n={n}"
             for ch, st, day, n in rows]
    totals = {}
    for _ch, st, _day, n in rows:
        totals[st] = totals.get(st, 0) + n
    summary = "  ".join(f"{k if k is not None else 'NULL'}:{v}"
                        for k, v in sorted(totals.items(), key=lambda kv: str(kv[0])))
    return lines, summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[1])
    ap.add_argument("--db", default=str(ROOT / "data.db"))
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS)
    args = ap.parse_args(argv)

    since = (datetime.now(timezone.utc) - timedelta(days=args.days)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    try:
        rows = failure_counts(conn, since)
    finally:
        conn.close()  # Windows cannot delete a db file that is still open
    if rows is None:
        print("delivery_log 表不存在（舊版資料庫？）")
        return 0
    if not rows:
        print(f"== delivery_log 近 {args.days} 天無資料")
        return 0
    lines, summary = format_report(rows)
    print(f"== delivery_log 近 {args.days} 天（頻道×狀態碼×日期）")
    print("\n".join(lines))
    print(f"== 狀態碼合計  {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
