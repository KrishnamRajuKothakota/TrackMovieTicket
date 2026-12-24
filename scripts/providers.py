"""Real-time Hyderabad showtimes & catalog providers.

Supported live providers (in priority order, configured via environment / GitHub Secrets):
  1. Apify BookMyShow Actor (APIFY_TOKEN, optional APIFY_ACTOR_ID)
     -> Returns exact BMS Hyderabad language -> format matrix, dates, theatres,
        and live booking status.
  2. SerpAPI Google Showtimes (SERPAPI_API_KEY)
     -> Queries localized Google Showtimes for Hyderabad, Telangana, India.
  3. Custom JSON feed (SHOWTIMES_FEED_URL) or local snapshot file (SHOWTIMES_FILE).

Design principles:
- Strictly zero anti-bot / CAPTCHA bypassing in this codebase.
- Polite timeouts and clean graceful errors.
- Never invents hardcoded formats.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

from alert_engine import ShowtimeSnapshot

IST = timezone(timedelta(hours=5, minutes=30))
USER_AGENT = "CinemaPersonalTicketAlert/1.0 (Hyderabad; personal non-commercial use)"
ACCENTS = ["#3C8D5B", "#C98B2B", "#B84747", "#D49B35", "#3B7EA1", "#6E60A8", "#4F8A6B", "#B55D3C", "#2E8A87"]


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return slug or "item"


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: int = 90,
) -> tuple[Any | None, str]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status in (403, 429):
                return None, f"blocked_http_{resp.status}"
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw), "ok"
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:240]
        return None, f"http_{exc.code}:{body}"
    except (urllib.error.URLError, json.JSONDecodeError, ValueError) as exc:
        return None, f"error:{exc}"


def _clean_format_label(raw: str) -> str:
    fmt = " ".join((raw or "").strip().split())
    if not fmt:
        return ""
    if fmt.lower() in ("2d", "3d", "4dx", "ice", "pxl", "epiq", "pcx"):
        return fmt.upper()
    return fmt.replace("-", " ").upper() if fmt.isupper() else fmt


def normalize_apify_bms_records(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[ShowtimeSnapshot], list[dict[str, Any]]]:
    """Transform Apify BookMyShow dataset items into movies, snapshots, and theatres.

    Produces exact BMS-style per-language formats (formatsByLanguage) and
    exact theatres per Language|Format (theatresByLanguageFormat).
    """
    today_str = str(datetime.now(IST).date())
    grouped: dict[str, dict[str, Any]] = {}
    theatres_map: dict[str, dict[str, Any]] = {}
    snapshots: list[ShowtimeSnapshot] = []

    for row in records:
        if not isinstance(row, dict):
            continue

        title = str(row.get("event_title") or row.get("title") or row.get("movie") or "").strip()
        if not title:
            continue

        event_code = str(row.get("event_code") or "").strip()
        movie_id = event_code.lower() if event_code else _slugify(title)

        language = str(row.get("event_language") or row.get("language") or "").strip().title()
        fmt = _clean_format_label(str(row.get("event_format") or row.get("format") or ""))
        venue_name = str(row.get("venue_chain") or row.get("venue_name") or row.get("theatre") or "").strip()
        date_text = str(row.get("date_text") or row.get("date") or today_str).strip()[:10]
        show_time = str(row.get("time_text") or row.get("time") or "").strip()
        bms_url = str(row.get("event_url") or row.get("url") or "").strip() or None
        poster = str(row.get("poster_url") or row.get("image") or "").strip() or None
        cert = str(row.get("censor_rating") or row.get("certificate") or "").strip() or None

        entry = grouped.setdefault(
            movie_id,
            {
                "id": movie_id,
                "title": title,
                "status": "now_showing",
                "releaseDate": date_text if re.match(r"^\d{4}-\d{2}-\d{2}$", date_text) else today_str,
                "languages": set(),
                "formats": set(),
                "formatsByLanguage": {},
                "theatresByLanguageFormat": {},
                "availableDates": set(),
                "theatres": set(),
                "posterUrl": poster,
                "certificate": cert,
                "bmsUrl": bms_url,
                "formatSource": "live",
            },
        )

        if not entry["posterUrl"] and poster:
            entry["posterUrl"] = poster
        if not entry["bmsUrl"] and bms_url:
            entry["bmsUrl"] = bms_url
        if not entry["certificate"] and cert:
            entry["certificate"] = cert

        if re.match(r"^\d{4}-\d{2}-\d{2}$", date_text):
            entry["availableDates"].add(date_text)

        if language:
            entry["languages"].add(language)
            entry["formatsByLanguage"].setdefault(language, set())
            if fmt:
                entry["formatsByLanguage"][language].add(fmt)

        if fmt:
            entry["formats"].add(fmt)

        theatre_id = ""
        if venue_name:
            theatre_id = _slugify(venue_name)
            entry["theatres"].add(theatre_id)
            t_rec = theatres_map.setdefault(
                theatre_id,
                {"id": theatre_id, "name": venue_name, "area": "Hyderabad", "formats": set()},
            )
            if fmt:
                t_rec["formats"].add(fmt)

            if language and fmt:
                lf_key = f"{language}|{fmt}"
                entry["theatresByLanguageFormat"].setdefault(lf_key, set()).add(theatre_id)

        # If a real venue + showtime exists in BMS output, booking is open
        if venue_name and language and fmt:
            status = "open" if show_time or row.get("session_id") else str(row.get("status", "coming_soon")).lower()
            snapshots.append(
                ShowtimeSnapshot(
                    movie_id=movie_id,
                    movie_title=title,
                    language=language,
                    format=fmt,
                    date=date_text,
                    theatre_id=theatre_id,
                    theatre_name=venue_name,
                    status=status,
                )
            )

    movies: list[dict[str, Any]] = []
    for idx, entry in enumerate(grouped.values()):
        movies.append(
            {
                "id": entry["id"],
                "title": entry["title"],
                "status": entry["status"],
                "releaseDate": entry["releaseDate"],
                "languages": sorted(entry["languages"]),
                "formats": sorted(entry["formats"]),
                "formatsByLanguage": {
                    lang: sorted(fmts)
                    for lang, fmts in sorted(entry["formatsByLanguage"].items())
                    if fmts
                },
                "theatresByLanguageFormat": {
                    key: sorted(tids)
                    for key, tids in sorted(entry["theatresByLanguageFormat"].items())
                },
                "availableDates": sorted(entry["availableDates"]),
                "theatres": sorted(entry["theatres"]),
                "posterUrl": entry["posterUrl"],
                "certificate": entry["certificate"],
                "bmsUrl": entry["bmsUrl"],
                "bmsQuery": f"{entry['title']} Hyderabad",
                "districtQuery": f"{entry['title']} Hyderabad",
                "formatSource": "live",
                "accent": ACCENTS[idx % len(ACCENTS)],
            }
        )

    theatres = [
        {
            "id": t["id"],
            "name": t["name"],
            "area": t["area"],
            "formats": sorted(t["formats"]),
        }
        for t in sorted(theatres_map.values(), key=lambda x: x["name"])
    ]
    return movies, snapshots, theatres


def fetch_apify_bms_hyderabad() -> tuple[list[dict[str, Any]], list[ShowtimeSnapshot], list[dict[str, Any]], str]:
    """Fetch live Hyderabad BMS movies, per-language formats, and showtimes via Apify."""
    token = os.getenv("APIFY_TOKEN", "").strip()
    if not token:
        return [], [], [], "unconfigured"

    actor_id = os.getenv("APIFY_ACTOR_ID", "abot-api~bookmyshow-scraper").strip()
    url = (
        f"https://api.apify.com/v2/acts/{urllib.parse.quote(actor_id, safe='~-')}"
        f"/run-sync-get-dataset-items?token={urllib.parse.quote(token, safe='')}&timeout=90"
    )
    actor_input = {
        "mode": "search",
        "city": "hyderabad",
        "category": "movies",
        "languages": "telugu, hindi, english, tamil, malayalam, kannada",
    }

    data, status = _http_json(url, method="POST", payload=actor_input, timeout=110)
    if status != "ok" or not isinstance(data, list):
        return [], [], [], status

    movies, snapshots, theatres = normalize_apify_bms_records(data)
    if not movies:
        return [], [], [], "empty_dataset"
    return movies, snapshots, theatres, "ok"


def fetch_serpapi_hyderabad(movie_titles: list[str]) -> tuple[list[ShowtimeSnapshot], dict[str, dict[str, Any]], str]:
    """Query Google Showtimes for Hyderabad via SerpAPI for live theatres & formats."""
    api_key = os.getenv("SERPAPI_API_KEY", "").strip()
    if not api_key:
        return [], {}, "unconfigured"

    today_str = str(datetime.now(IST).date())
    snapshots: list[ShowtimeSnapshot] = []
    enrichments: dict[str, dict[str, Any]] = {}

    for title in movie_titles[:5]:
        params = urllib.parse.urlencode(
            {
                "engine": "google",
                "q": f"{title} movie showtimes Hyderabad",
                "location": "Hyderabad, Telangana, India",
                "google_domain": "google.co.in",
                "hl": "en",
                "gl": "in",
                "api_key": api_key,
            }
        )
        data, status = _http_json(f"https://serpapi.com/search.json?{params}", timeout=25)
        if status != "ok" or not isinstance(data, dict):
            return snapshots, enrichments, status

        showtimes_block = data.get("showtimes") or data.get("showtimes_results") or []
        theatres_found: set[str] = set()
        formats_found: set[str] = set()

        blocks = showtimes_block if isinstance(showtimes_block, list) else showtimes_block.get("movies", [])
        for day_block in blocks:
            if not isinstance(day_block, dict):
                continue
            for theater in day_block.get("theaters", []):
                t_name = str(theater.get("name") or "").strip()
                if not t_name:
                    continue
                tid = _slugify(t_name)
                theatres_found.add(tid)
                for showing in theater.get("showing", theater.get("showtimes", [])):
                    raw_type = str(showing.get("type") or "Standard").strip()
                    formats_found.add(raw_type)
                    times = showing.get("time") or showing.get("times") or []
                    if times:
                        snapshots.append(
                            ShowtimeSnapshot(
                                movie_id=_slugify(title),
                                movie_title=title,
                                language="Telugu",
                                format=raw_type,
                                date=today_str,
                                theatre_id=tid,
                                theatre_name=t_name,
                                status="open",
                            )
                        )

        if theatres_found or formats_found:
            enrichments[_slugify(title)] = {
                "theatres": sorted(theatres_found),
                "formats": sorted(formats_found),
            }

    return snapshots, enrichments, "ok"


def fetch_from_custom_feed(feed_url: str | None = None) -> tuple[list[ShowtimeSnapshot], str]:
    """Read structured showtime availability from a user-configured JSON endpoint."""
    url = (feed_url or os.getenv("SHOWTIMES_FEED_URL", "")).strip()
    if not url:
        return [], "unconfigured"

    data, status = _http_json(url, timeout=15)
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


def collect_snapshots(active_movie_titles: list[str] | None = None) -> tuple[list[ShowtimeSnapshot], str]:
    """Collect live showtime availability snapshots across configured providers."""
    local_snaps, local_status = fetch_from_local_snapshot_file()
    if local_status == "ok":
        return local_snaps, "local_file"

    feed_snaps, feed_status = fetch_from_custom_feed()
    if feed_status == "ok":
        return feed_snaps, "custom_feed"

    if os.getenv("APIFY_TOKEN", "").strip():
        _, apify_snaps, _, apify_status = fetch_apify_bms_hyderabad()
        if apify_status == "ok":
            return apify_snaps, "live_apify"
        return [], f"apify_{apify_status}"

    if os.getenv("SERPAPI_API_KEY", "").strip() and active_movie_titles:
        serp_snaps, _, serp_status = fetch_serpapi_hyderabad(active_movie_titles)
        if serp_status == "ok":
            return serp_snaps, "live_serpapi"
        return [], f"serpapi_{serp_status}"

    if feed_status != "unconfigured":
        return [], f"custom_feed_{feed_status}"

    return [], "no_live_feed_configured"
