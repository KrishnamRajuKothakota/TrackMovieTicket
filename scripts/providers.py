"""Polite, pluggable showtime availability providers for Hyderabad.

Design principles:
- Zero anti-bot/CAPTCHA bypassing: if a provider returns HTTP 403/429 or a bot
  challenge page, this module logs the block and aborts cleanly.
- Polite rate limiting (at least 2 seconds between HTTP requests).
- Supports a user-provided JSON feed (SHOWTIMES_FEED_URL) so you can plug in
  your own compliant local runner or data feed effortlessly.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

from alert_engine import ShowtimeSnapshot

USER_AGENT = "CinemaPersonalTicketAlert/1.0 (Hyderabad; personal non-commercial use)"
REQUEST_DELAY_SECONDS = 2.0
_last_request_at = 0.0


def _polite_get_json(url: str, timeout: int = 15) -> tuple[Any | None, str]:
    global _last_request_at
    elapsed = time.monotonic() - _last_request_at
    if elapsed < REQUEST_DELAY_SECONDS:
        time.sleep(REQUEST_DELAY_SECONDS - elapsed)

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
    )
    try:
        _last_request_at = time.monotonic()
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status in (403, 429):
                return None, f"blocked_http_{resp.status}"
            body = resp.read().decode("utf-8", errors="replace")
            if "captcha" in body.lower() and "recaptcha" in body.lower():
                return None, "blocked_captcha"
            return json.loads(body), "ok"
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429):
            return None, f"blocked_http_{exc.code}"
        return None, f"http_{exc.code}"
    except (urllib.error.URLError, json.JSONDecodeError, ValueError) as exc:
        return None, f"error:{exc}"


def fetch_from_custom_feed(feed_url: str | None = None) -> tuple[list[ShowtimeSnapshot], str]:
    """Read structured showtime availability from a user-configured JSON endpoint.

    Expected JSON shape:
    {
      "showtimes": [
        {
          "movieId": "golkonda-echoes-sample",
          "movieTitle": "Golkonda Echoes",
          "language": "Telugu",
          "format": "IMAX 2D",
          "date": "2026-12-26",
          "theatreId": "prasads-multiplex",
          "theatreName": "Prasads Multiplex: Hyderabad",
          "status": "open"
        }
      ]
    }
    """
    url = (feed_url or os.getenv("SHOWTIMES_FEED_URL", "")).strip()
    if not url:
        return [], "unconfigured"

    data, status = _polite_get_json(url)
    if status != "ok" or not isinstance(data, dict):
        return [], status

    items = data.get("showtimes") or []
    snapshots: list[ShowtimeSnapshot] = []
    for row in items:
        if not isinstance(row, dict):
            continue
        snapshots.append(
            ShowtimeSnapshot(
                movie_id=str(row.get("movieId", "")),
                movie_title=str(row.get("movieTitle", "")),
                language=str(row.get("language", "")),
                format=str(row.get("format", "")),
                date=str(row.get("date", "")),
                theatre_id=str(row.get("theatreId", "")),
                theatre_name=str(row.get("theatreName", "")),
                status=str(row.get("status", "coming_soon")),
            )
        )
    return snapshots, "ok"


def fetch_from_local_snapshot_file(path: str | None = None) -> tuple[list[ShowtimeSnapshot], str]:
    """Optional local JSON snapshot file for testing or local runner workflows."""
    file_path = (path or os.getenv("SHOWTIMES_FILE", "")).strip()
    if not file_path or not os.path.exists(file_path):
        return [], "unconfigured"

    try:
        with open(file_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        return [], f"error:{exc}"

    items = data.get("showtimes") or []
    snapshots = [
        ShowtimeSnapshot(
            movie_id=str(row.get("movieId", "")),
            movie_title=str(row.get("movieTitle", "")),
            language=str(row.get("language", "")),
            format=str(row.get("format", "")),
            date=str(row.get("date", "")),
            theatre_id=str(row.get("theatreId", "")),
            theatre_name=str(row.get("theatreName", "")),
            status=str(row.get("status", "coming_soon")),
        )
        for row in items
        if isinstance(row, dict)
    ]
    return snapshots, "ok"


def collect_snapshots() -> tuple[list[ShowtimeSnapshot], str]:
    """Collect showtime availability snapshots from configured legal sources."""
    local_snaps, local_status = fetch_from_local_snapshot_file()
    if local_status == "ok":
        return local_snaps, "local_file"

    feed_snaps, feed_status = fetch_from_custom_feed()
    if feed_status == "ok":
        return feed_snaps, "custom_feed"

    if feed_status != "unconfigured":
        return [], f"custom_feed_{feed_status}"

    return [], "no_live_feed_configured"
