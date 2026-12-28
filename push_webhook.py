"""
push_webhook.py — 通用 Discord Webhook 發送器。
各推播頻道共用同一份邏輯：只是 URL 不同，格式一致(頻道數量會隨新增
來源增減，見scripts/show_source_status.py，不在此寫死數字)。
含 429 退避重試，避免短時間大量推播觸發 rate limit。
"""
import time
import logging
import requests

logger = logging.getLogger("push_webhook")

MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 2
MAX_RETRY_AFTER_SECONDS = 30  # 單次等待上限，避免異常的 retry_after 讓排程卡死
EMBED_TOTAL_MAX = 6000        # Discord 單一 embed 全部文字加總硬上限
MAX_FIELDS = 25               # Discord 單一 embed 欄位數上限


def _clip(text: str, limit: int) -> str:
    """超過上限時以…結尾，讓讀者看得出被截斷；未超過則原樣回傳。"""
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _retry_after_seconds(resp, attempt: int) -> float:
    """429 的等待秒數：優先 JSON body，其次 Retry-After header，最後退避預設值。
    Cloudflare 等層的 429 回的不是 JSON，不能直接 resp.json()。"""
    fallback = BASE_BACKOFF_SECONDS * attempt
    try:
        value = resp.json().get("retry_after")
    except ValueError:
        value = None
    if value is None:
        value = resp.headers.get("Retry-After")
    try:
        return min(max(float(value), 0.0), MAX_RETRY_AFTER_SECONDS)
    except (TypeError, ValueError):
        return fallback


def _fit_total(embed: dict) -> None:
    """Discord 對單一 embed 文字加總另有 6000 上限，超過整則會被 400 拒收。
    只縮 description（最長且最不關鍵的一塊），標題與欄位維持原樣。"""
    n = len(embed.get("title", "")) + len(embed.get("footer", {}).get("text", ""))
    n += sum(len(f["name"]) + len(f["value"]) for f in embed.get("fields", []))
    desc = embed.get("description", "")
    room = max(EMBED_TOTAL_MAX - n, 0)
    if len(desc) > room:
        embed["description"] = _clip(desc, room)


def build_embed(title: str, description: str, url: str, color: int = 5793266,
                 fields: list[dict] | None = None, footer: str | None = None,
                 published_at: str | None = None) -> dict:
    """
    建構標準 Discord Embed payload。
    color 預設為藍紫色（一般事實類），呼叫端可依頻道類型覆寫：
      - 統整/分析類建議用橙色（15105570）標示「推論性內容」
      - #china-military-actions 紅標建議用紅色（15158332）

    published_at 是這篇公告本身的發布/會議日期（來自 scraper 的
    item["published_at"]），不是推播時間。各來源格式不統一
    （fed 是 "6/17/2026"、cbc 是 RFC822、tsmc 是 "2026/06/10"），刻意不解析
    成統一格式直接塞進去顯示——同一標題出現多次時（例如 fed 同一份
    "Federal Reserve issues FOMC statement" 標題對應不同月份的會議），
    沒有日期會完全無法分辨是哪一次，這裡只求「看得到、對得上原文」，
    不追求跨來源日期格式一致。
    """
    embed = {
        "title": _clip(title, 256),          # Discord embed title 上限
        "description": _clip(description, 4096),
        "url": url,
        "color": color,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
    }
    if fields:
        embed["fields"] = [{"name": _clip(f["name"], 256), "value": _clip(f["value"], 1024),
                            "inline": f.get("inline", False)} for f in fields[:MAX_FIELDS]]
    footer_text = footer
    if published_at:
        footer_text = f"{footer} · {published_at}" if footer else published_at
    if footer_text:
        embed["footer"] = {"text": _clip(footer_text, 2048)}
    _fit_total(embed)
    return embed


def send_webhook(webhook_url: str, embed: dict, username: str = "Intel Pusher") -> tuple[bool, int, str | None]:
    """
    發送單則 Embed。回傳 (是否成功, HTTP狀態碼, 錯誤訊息)。
    429／5xx／連線失敗會重試（最多 MAX_RETRIES 次），最後回傳的狀態碼與
    錯誤是最後一次失敗的真實原因（連線失敗狀態碼為 0），不再一律當成 429。
    """
    # parse=[] 讓 @everyone/@here/角色/使用者提及一律不會真的通知（來源標題不可信）
    payload = {"username": username, "embeds": [embed],
               "allowed_mentions": {"parse": []}}
    last_status, last_error = 0, "未發送"

    for attempt in range(1, MAX_RETRIES + 1):
        is_last = attempt == MAX_RETRIES
        try:
            resp = requests.post(webhook_url, json=payload, timeout=10)
        except requests.RequestException as e:
            logger.error(f"連線失敗（第 {attempt} 次）：{e}")
            last_status, last_error = 0, f"連線失敗：{e}"[:500]
            if not is_last:
                time.sleep(BASE_BACKOFF_SECONDS * attempt)
            continue

        if resp.status_code in (200, 204):
            return True, resp.status_code, None

        if resp.status_code == 429:
            wait = _retry_after_seconds(resp, attempt)
            last_status, last_error = 429, "重試次數用盡，仍受 rate limit 阻擋"
            logger.warning(f"觸發 rate limit，{wait} 秒後重試（第 {attempt} 次）")
            if not is_last:
                time.sleep(wait + 0.5)
            continue

        if resp.status_code >= 500:
            # Discord 端暫時性錯誤值得重試；4xx 是我們的問題，重試無用
            last_status, last_error = resp.status_code, resp.text[:500]
            logger.warning(f"Discord {resp.status_code}（第 {attempt} 次）")
            if not is_last:
                time.sleep(BASE_BACKOFF_SECONDS * attempt)
            continue

        # 其他 4xx（400/403/404）：不重試，直接回報，讓上層記錄到 delivery_log
        return False, resp.status_code, resp.text[:500]

    return False, last_status, last_error
