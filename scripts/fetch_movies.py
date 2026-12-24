"""Fetch live India / Hyderabad movie listings via the official free TMDB API.

Supports both:
  - TMDB v3 API Key (32-char hex string passed as ?api_key=...)
  - TMDB v4 API Read Access Token (JWT starting with "eyJ", passed as Bearer token)

When TMDB_API_KEY is not set, preserves the existing catalog file cleanly.
Strictly filters:
  - Now Showing: currently playing in region IN
  - Upcoming: releasing within the next 10 days (IST) in region IN
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOVIES_PATH = ROOT / "public" / "data" / "movies.json"
THEATRES_PATH = ROOT / "public" / "data" / "theatres_hyd.json"

IST = timezone(timedelta(hours=5, minutes=30))
LANG_NAMES = {
    "te": "Telugu",
    "hi": "Hindi",
    "ta": "Tamil",
    "en": "English",
    "ml": "Malayalam",
    "kn": "Kannada",
}
ACCENTS = ["#D49B35", "#3B7EA1", "#4F8A6B", "#9E4B5A", "#6E60A8", "#B55D3C", "#2E8A87"]


def _tmdb_get(endpoint: str, secret: str, params: dict[str, str]) -> dict:
    is_bearer = secret.startswith("eyJ")
    query_params = {"region": "IN", **params}
    if not is_bearer:
        query_params["api_key"] = secret

    url = f"https://api.themoviedb.org/3/{endpoint}?{urllib.parse.urlencode(query_params)}"
    headers = {"User-Agent": "CinemaPersonalApp/1.0", "Accept": "application/json"}
    if is_bearer:
        headers["Authorization"] = f"Bearer {secret}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _languages_for_movie(original_lang: str) -> list[str]:
    primary = LANG_NAMES.get(original_lang, original_lang.upper() if original_lang else "Telugu")
    langs = [primary]
    if original_lang in ("te", "hi", "ta", "en"):
        for extra in ("Telugu", "Hindi"):
            if extra not in langs and original_lang == "en":
                langs.append(extra)
    return langs


def main() -> int:
    secret = os.getenv("TMDB_API_KEY", "").strip()
    if not secret:
        print("TMDB_API_KEY not set — keeping existing public/data/movies.json unchanged.")
        return 0

    auth_mode = "Bearer token (v4)" if secret.startswith("eyJ") else "API key (v3)"
    print(f"Fetching live India movie listings from TMDB using {auth_mode}...")

    try:
        theatres_data = json.loads(THEATRES_PATH.read_text(encoding="utf-8"))
        default_theatre_ids = [t["id"] for t in theatres_data.get("theatres", [])]
    except Exception:
        default_theatre_ids = []

    today_ist = datetime.now(IST).date()
    max_upcoming = today_ist + timedelta(days=10)
    print(f"Window (IST): today={today_ist}, upcoming_until={max_upcoming}")

    try:
        now_pages: list[dict] = []
        for page in (1, 2):
            res = _tmdb_get("movie/now_playing", secret, {"page": str(page)})
            now_pages.extend(res.get("results", []))

        up_pages: list[dict] = []
        for page in (1, 2, 3):
            res = _tmdb_get(
                "discover/movie",
                secret,
                {
                    "page": str(page),
                    "primary_release_date.gte": str(today_ist),
                    "primary_release_date.lte": str(max_upcoming),
                    "sort_by": "popularity.desc",
                    "with_release_type": "2|3",
                },
            )
            up_pages.extend(res.get("results", []))
            if page >= int(res.get("total_pages", 1)):
                break
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        print(f"ERROR: TMDB HTTP {exc.code}: {body}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"TMDB network error (keeping existing catalog): {exc}", file=sys.stderr)
        return 0

    seen_ids: set[str] = set()
    movies: list[dict] = []
    now_count = 0
    up_count = 0

    # Prioritize Telugu, Hindi, Tamil, English, Malayalam, Kannada
    priority_langs = {"te": 0, "hi": 1, "en": 2, "ta": 3, "ml": 4, "kn": 5}
    now_sorted = sorted(
        now_pages,
        key=lambda m: (priority_langs.get(m.get("original_language", ""), 9), -float(m.get("popularity", 0))),
    )

    for idx, item in enumerate(now_sorted):
        if now_count >= 14:
            break
        mid = f"tmdb-{item['id']}"
        if mid in seen_ids:
            continue
        if item.get("original_language", "") not in priority_langs:
            continue
        release_str = (item.get("release_date") or str(today_ist)).strip()
        seen_ids.add(mid)
        poster = (
            f"https://image.tmdb.org/t/p/w342{item['poster_path']}"
            if item.get("poster_path")
            else None
        )
        movies.append(
            {
                "id": mid,
                "title": item.get("title", "Untitled"),
                "status": "now_showing",
                "releaseDate": release_str,
                "languages": _languages_for_movie(item.get("original_language", "te")),
                "formats": ["2D", "Dolby Atmos"],
                "posterUrl": poster,
                "accent": ACCENTS[idx % len(ACCENTS)],
                "bmsQuery": f"{item.get('title', '')} Hyderabad",
                "districtQuery": f"{item.get('title', '')} Hyderabad",
                "theatres": default_theatre_ids[:12],
            }
        )
        now_count += 1

    up_sorted = sorted(
        up_pages,
        key=lambda m: (m.get("release_date") or "9999-99-99", priority_langs.get(m.get("original_language", ""), 9)),
    )

    for idx, item in enumerate(up_sorted):
        if up_count >= 14:
            break
        mid = f"tmdb-{item['id']}"
        if mid in seen_ids:
            continue
        if item.get("original_language", "") not in priority_langs:
            continue
        release_str = (item.get("release_date") or "").strip()
        try:
            rel_date = datetime.strptime(release_str, "%Y-%m-%d").date()
        except ValueError:
            continue
        if not (today_ist <= rel_date <= max_upcoming):
            continue

        seen_ids.add(mid)
        poster = (
            f"https://image.tmdb.org/t/p/w342{item['poster_path']}"
            if item.get("poster_path")
            else None
        )
        movies.append(
            {
                "id": mid,
                "title": item.get("title", "Untitled"),
                "status": "upcoming",
                "releaseDate": release_str,
                "languages": _languages_for_movie(item.get("original_language", "te")),
                "formats": ["2D", "Dolby Atmos"],
                "posterUrl": poster,
                "accent": ACCENTS[idx % len(ACCENTS)],
                "bmsQuery": f"{item.get('title', '')} Hyderabad",
                "districtQuery": f"{item.get('title', '')} Hyderabad",
                "theatres": default_theatre_ids[:12],
            }
        )
        up_count += 1

    if not movies:
        print("TMDB returned 0 matching movies — keeping existing public/data/movies.json.")
        return 0

    output = {
        "city": "Hyderabad",
        "updatedAt": datetime.now(IST).isoformat(),
        "source": "tmdb",
        "note": "Live India listings via TMDB API.",
        "movies": movies,
    }
    MOVIES_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Updated {MOVIES_PATH}: {now_count} now_showing, {up_count} upcoming.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
