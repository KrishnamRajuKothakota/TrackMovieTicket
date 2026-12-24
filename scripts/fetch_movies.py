"""Fetch live India / Hyderabad movie listings via the official free TMDB API.

When TMDB_API_KEY is not set, preserves the existing catalog file cleanly.
Strictly filters:
  - Now Showing: currently playing in region IN
  - Upcoming: releasing within the next 10 days (IST) in region IN
"""

from __future__ import annotations

import json
import os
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


def _tmdb_get(endpoint: str, api_key: str, params: dict[str, str]) -> dict:
    query = urllib.parse.urlencode({"api_key": api_key, "region": "IN", **params})
    url = f"https://api.themoviedb.org/3/{endpoint}?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "CinemaPersonalApp/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _languages_for_movie(original_lang: str) -> list[str]:
    primary = LANG_NAMES.get(original_lang, "Telugu")
    langs = [primary]
    for fallback in ("Telugu", "Hindi", "Tamil"):
        if fallback not in langs and original_lang in ("te", "hi", "ta"):
            langs.append(fallback)
    return langs


def main() -> int:
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not api_key:
        print("TMDB_API_KEY not set — keeping existing public/data/movies.json unchanged.")
        return 0

    try:
        theatres_data = json.loads(THEATRES_PATH.read_text(encoding="utf-8"))
        default_theatre_ids = [t["id"] for t in theatres_data.get("theatres", [])]
    except Exception:
        default_theatre_ids = []

    today_ist = datetime.now(IST).date()
    max_upcoming = today_ist + timedelta(days=10)

    try:
        now_res = _tmdb_get("movie/now_playing", api_key, {"page": "1"})
        up_res = _tmdb_get("movie/upcoming", api_key, {"page": "1"})
    except urllib.error.URLError as exc:
        print(f"TMDB fetch failed gracefully: {exc}")
        return 0

    seen_ids: set[str] = set()
    movies: list[dict] = []

    for idx, item in enumerate(now_res.get("results", [])[:12]):
        mid = f"tmdb-{item['id']}"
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

    for idx, item in enumerate(up_res.get("results", [])):
        mid = f"tmdb-{item['id']}"
        if mid in seen_ids:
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

    if not movies:
        print("TMDB returned 0 matching Hyderabad/IN movies — keeping previous file.")
        return 0

    output = {
        "city": "Hyderabad",
        "updatedAt": datetime.now(IST).isoformat(),
        "source": "tmdb",
        "note": "Live India listings via TMDB API.",
        "movies": movies,
    }
    MOVIES_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Updated {MOVIES_PATH} with {len(movies)} movies from TMDB.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
