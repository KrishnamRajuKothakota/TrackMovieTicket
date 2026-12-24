"""Notification dispatchers for Cinema (ntfy.sh & Telegram Bot).

Both services are 100% free for personal use and require no dedicated server.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request


def send_ntfy(message: str, topic: str | None = None, server: str | None = None) -> tuple[bool, str]:
    clean_topic = (topic or os.getenv("NTFY_TOPIC", "")).strip().lstrip("/")
    if not clean_topic:
        return False, "NTFY_TOPIC not configured"

    base_url = (server or os.getenv("NTFY_SERVER", "https://ntfy.sh")).rstrip("/")
    url = f"{base_url}/{urllib.parse.quote(clean_topic, safe='')}"

    req = urllib.request.Request(
        url,
        data=message.encode("utf-8"),
        method="POST",
        headers={
            "Title": "Cinema — Tickets Open",
            "Priority": "high",
            "Tags": "ticket,clapper",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if 200 <= resp.status < 300:
                return True, f"Sent to ntfy topic {clean_topic}"
            return False, f"ntfy HTTP {resp.status}"
    except urllib.error.URLError as exc:
        return False, f"ntfy error: {exc}"


def send_telegram(
    message: str,
    bot_token: str | None = None,
    chat_id: str | None = None,
) -> tuple[bool, str]:
    token = (bot_token or os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
    cid = (chat_id or os.getenv("TELEGRAM_CHAT_ID", "")).strip()
    if not token or not cid:
        return False, "Telegram credentials not configured"

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": cid, "text": message}).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if 200 <= resp.status < 300:
                return True, "Sent via Telegram"
            return False, f"Telegram HTTP {resp.status}"
    except urllib.error.URLError as exc:
        return False, f"Telegram error: {exc}"


def dispatch_notification(message: str) -> list[tuple[str, bool, str]]:
    """Send a single alert message across all configured notification channels."""
    results: list[tuple[str, bool, str]] = []
    if os.getenv("NTFY_TOPIC", "").strip():
        ok, detail = send_ntfy(message)
        results.append(("ntfy", ok, detail))
    if os.getenv("TELEGRAM_BOT_TOKEN", "").strip() and os.getenv("TELEGRAM_CHAT_ID", "").strip():
        ok, detail = send_telegram(message)
        results.append(("telegram", ok, detail))
    return results
