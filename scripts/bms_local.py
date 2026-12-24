"""Polite, zero-cost BookMyShow Hyderabad public-page checker (for personal local use).

Strict safety & politeness rules:
- Zero third-party paid services, zero API keys, zero billing risk.
- Honest User-Agent, single-threaded, >= 3s delay between requests.
- Checks robots.txt first before requesting a page.
- Zero anti-bot / WAF / CAPTCHA bypassing: if BookMyShow returns HTTP 403, 429,
  or a bot-challenge page, this script stops cleanly and reports the block.

Run locally on your PC or Android (Termux):
    python scripts/bms_local.py
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from alert_engine import ShowtimeSnapshot, evaluate_alerts
from notify import dispatch_notification

ROOT = Path(__file__).resolve().parent.parent
MOVIES_PATH = ROOT / "public" / "data" / "movies.json"
ALERTS_PATH = ROOT / "public" / "data" / "alerts.json"

IST = timezone(timedelta(hours=5, minutes=30))
BMS_BASE = "https://in.bookmyshow.com"
BMS_HYD_MOVIES_URL = "https://in.bookmyshow.com/explore/movies-hyderabad"
USER_AGENT = "CinemaPersonalApp/1.0 (+personal-use Hyderabad movie alert)"
REQUEST_DELAY_SECONDS = 3.0
_last_req_ts = 0.0


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-") or "item"


def _is_challenge_page(html: str) -> bool:
    sample = html[:20_000].lower()
    markers = (
        "just a moment",
        "cf-challenge",
        "attention required! | cloudflare",
        "enable javascript and cookies to continue",
        "recaptcha",
        "hcaptcha",
        "access denied",
    )
    return any(m in sample for m in markers)


def _check_robots_allowed(url: str) -> bool:
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(f"{BMS_BASE}/robots.txt")
    try:
        rp.read()
        return rp.can_fetch(USER_AGENT, url)
    except Exception:
        # If robots.txt itself is unreachable/blocked, fail closed and explain why
        return False


def _polite_get_html(url: str) -> tuple[str | None, str]:
    global _last_req_ts
    elapsed = time.monotonic() - _last_req_ts
    if elapsed < REQUEST_DELAY_SECONDS:
        time.sleep(REQUEST_DELAY_SECONDS - elapsed)

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-IN,en;q=0.9",
        },
    )
    try:
        _last_req_ts = time.monotonic()
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status in (403, 429):
                return None, f"blocked_http_{resp.status}"
            html = resp.read().decode("utf-8", errors="replace")
            if _is_challenge_page(html):
                return None, "blocked_challenge_page"
            return html, "ok"
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429):
            return None, f"blocked_http_{exc.code}"
        return None, f"http_{exc.code}"
    except urllib.error.URLError as exc:
        return None, f"network_error:{exc}"


def extract_json_ld_movies(html: str) -> list[dict[str, Any]]:
    """Parse standard Schema.org JSON-LD blocks (ItemList / Movie / ScreeningEvent)."""
    pattern = re.compile(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.IGNORECASE | re.DOTALL,
    )
    results: list[dict[str, Any]] = []
    seen: set[str] = set()

    def handle_node(node: Any) -> None:
        if isinstance(node, list):
            for child in node:
                handle_node(child)
            return
        if not isinstance(node, dict):
            return

        ntype = str(node.get("@type", "")).lower()
        if ntype == "itemlist":
            for el in node.get("itemListElement", []):
                handle_node(el.get("item") if isinstance(el, dict) else el)
            return

        if ntype == "movie":
            title = str(node.get("name") or "").strip()
            if not title:
                return
            mid = _slugify(title)
            if mid in seen:
                return
            seen.add(mid)
            raw_langs = node.get("inLanguage") or []
            if isinstance(raw_langs, str):
                raw_langs = [raw_langs]
            langs = [str(l).strip() for l in raw_langs if str(l).strip()]
            image = node.get("image")
            poster = str(image).strip() if isinstance(image, str) else None
            url = str(node.get("url") or "").strip() or None
            date_pub = str(node.get("datePublished") or str(datetime.now(IST).date()))[:10]
            results.append(
                {
                    "id": mid,
                    "title": title,
                    "status": "now_showing",
                    "releaseDate": date_pub,
                    "languages": langs or ["Telugu"],
                    "formats": [],
                    "formatsByLanguage": {},
                    "formatSource": "live" if url else "verified",
                    "posterUrl": poster,
                    "bmsUrl": url,
                    "bmsQuery": f"{title} Hyderabad",
                    "districtQuery": f"{title} Hyderabad",
                    "theatres": [],
                }
            )

    for match in pattern.finditer(html):
        raw_json = match.group(1).strip()
        try:
            parsed = json.loads(raw_json)
            handle_node(parsed)
        except json.JSONDecodeError:
            continue

    return results


def extract_json_ld_showtimes(html: str, movie_id: str, movie_title: str) -> list[ShowtimeSnapshot]:
    """Parse Schema.org ScreeningEvent entries if publicly embedded on a movie page."""
    pattern = re.compile(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.IGNORECASE | re.DOTALL,
    )
    snapshots: list[ShowtimeSnapshot] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if str(node.get("@type", "")).lower() == "screeningevent":
            loc = node.get("location") or {}
            t_name = str(loc.get("name") if isinstance(loc, dict) else "").strip()
            start = str(node.get("startDate") or "").strip()[:10]
            lang = str(node.get("inLanguage") or "").strip()
            fmt = str(node.get("videoFormat") or "").strip()
            if t_name and start:
                snapshots.append(
                    ShowtimeSnapshot(
                        movie_id=movie_id,
                        movie_title=movie_title,
                        language=lang,
                        format=fmt,
                        date=start,
                        theatre_id=_slugify(t_name),
                        theatre_name=t_name,
                        status="open",
                    )
                )
        for val in node.values():
            if isinstance(val, (dict, list)):
                walk(val)

    for match in pattern.finditer(html):
        try:
            walk(json.loads(match.group(1).strip()))
        except json.JSONDecodeError:
            continue
    return snapshots


def main() -> int:
    print("Checking BookMyShow Hyderabad politely (zero billing, zero bypass)...")
    if not _check_robots_allowed(BMS_HYD_MOVIES_URL):
        print(
            "STOPPED: BookMyShow robots.txt disallows automated access to this path "
            "or robots.txt could not be read.\n"
            "Respecting site policy — no request was sent and no bypass was attempted."
        )
        return 0

    html, status = _polite_get_html(BMS_HYD_MOVIES_URL)
    if status != "ok" or not html:
        print(f"STOPPED: BookMyShow returned '{status}'. Respecting access control — exiting cleanly.")
        return 0

    movies = extract_json_ld_movies(html)
    if not movies:
        print(
            "BookMyShow returned HTML without public JSON-LD movie items "
            "(likely client-side JS rendered). Nothing overwritten."
        )
        return 0

    print(f"Found {len(movies)} public movie entries via JSON-LD.")

    # Check active monitoring alerts if any movie matches
    if ALERTS_PATH.exists():
        payload = json.loads(ALERTS_PATH.read_text(encoding="utf-8"))
        alerts = payload.get("alerts") or []
        monitoring = [a for a in alerts if a.get("status") == "monitoring"]
        if monitoring:
            movie_urls = {m["title"].lower(): m["bmsUrl"] for m in movies if m.get("bmsUrl")}
            all_snaps: list[ShowtimeSnapshot] = []
            for alert in monitoring:
                url = alert.get("bmsUrl") or movie_urls.get(str(alert.get("movieTitle", "")).lower())
                if not url or not _check_robots_allowed(url):
                    continue
                m_html, m_status = _polite_get_html(url)
                if m_status != "ok" or not m_html:
                    print(f"  Stopped on {url}: {m_status}")
                    break
                all_snaps.extend(extract_json_ld_showtimes(m_html, alert["movieId"], alert["movieTitle"]))

            if all_snaps:
                updated_alerts, triggered = evaluate_alerts(alerts, all_snaps)
                for notif in triggered:
                    print(notif.message)
                    dispatch_notification(notif.message)
                payload["alerts"] = updated_alerts
                payload["lastCheckedAt"] = datetime.now(timezone.utc).isoformat()
                payload["lastCheckSummary"] = f"Checked via bms_local; triggered {len(triggered)} alert(s)"
                ALERTS_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
