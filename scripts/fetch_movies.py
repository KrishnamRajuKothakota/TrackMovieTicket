"""Build Hyderabad's live movie catalog using the best configured sources.

Priority:
  1. APIFY_TOKEN -> Real-time BookMyShow Hyderabad movies, exact per-language
     formats (formatsByLanguage), theatres per Language|Format, and dates.
  2. SERPAPI_API_KEY -> Real-time Google Showtimes enrichment for Hyderabad.
  3. TMDB_API_KEY -> Real India now_playing (pages 1-5, NO 14-movie cap!) +
     upcoming (next 10 days IST) + posters. NEVER invents hardcoded formats!

If no secrets are configured, preserves the existing public/data/movies.json.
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

from providers import fetch_apify_bms_hyderabad, fetch_serpapi_hyderabad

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
PRIORITY_LANGS = {"te": 0, "hi": 1, "en": 2, "ta": 3, "ml": 4, "kn": 5}
ACCENTS = ["#D49B35", "#3B7EA1", "#4F8A6B", "#9E4B5A", "#6E60A8", "#B55D3C", "#2E8A87"]


def _norm_title(title: str) -> str:
    return "".join(ch for ch in (title or "").lower() if ch.isalnum())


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


def _fetch_tmdb_movies(secret: str, default_theatre_ids: list[str]) -> tuple[list[dict], dict[str, str]]:
    today_ist = datetime.now(IST).date()
    max_upcoming = today_ist + timedelta(days=10)

    now_pages: list[dict] = []
    for page in range(1, 6):
        res = _tmdb_get("movie/now_playing", secret, {"page": str(page)})
        now_pages.extend(res.get("results", []))
        if page >= int(res.get("total_pages", 1)):
            break

    up_pages: list[dict] = []
    for page in range(1, 5):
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

    poster_index: dict[str, str] = {}
    movies: list[dict] = []
    seen_ids: set[str] = set()

    def add_tmdb_movie(item: dict, status: str, idx: int) -> None:
        mid = f"tmdb-{item['id']}"
        if mid in seen_ids:
            return
        orig_lang = item.get("original_language", "")
        if orig_lang not in PRIORITY_LANGS:
            return
        release_str = (item.get("release_date") or str(today_ist)).strip()
        if status == "upcoming":
            try:
                rel_date = datetime.strptime(release_str, "%Y-%m-%d").date()
            except ValueError:
                return
            if not (today_ist <= rel_date <= max_upcoming):
                return

        title = item.get("title") or "Untitled"
        poster = (
            f"https://image.tmdb.org/t/p/w342{item['poster_path']}"
            if item.get("poster_path")
            else None
        )
        if poster:
            poster_index[_norm_title(title)] = poster

        seen_ids.add(mid)
        primary_lang = LANG_NAMES.get(orig_lang, "Telugu")
        # Never invent hardcoded formats when TMDB is the only source
        movies.append(
            {
                "id": mid,
                "title": title,
                "status": status,
                "releaseDate": release_str,
                "languages": [primary_lang],
                "formats": [],
                "formatsByLanguage": {},
                "formatSource": "tmdb_only",
                "posterUrl": poster,
                "accent": ACCENTS[idx % len(ACCENTS)],
                "bmsQuery": f"{title} Hyderabad",
                "districtQuery": f"{title} Hyderabad",
                "theatres": default_theatre_ids[:14],
            }
        )

    now_sorted = sorted(
        now_pages,
        key=lambda m: (PRIORITY_LANGS.get(m.get("original_language", ""), 9), -float(m.get("popularity", 0))),
    )
    for idx, item in enumerate(now_sorted):
        add_tmdb_movie(item, "now_showing", idx)

    up_sorted = sorted(
        up_pages,
        key=lambda m: (m.get("release_date") or "9999-99-99", PRIORITY_LANGS.get(m.get("original_language", ""), 9)),
    )
    for idx, item in enumerate(up_sorted):
        add_tmdb_movie(item, "upcoming", idx)

    return movies, poster_index


def main() -> int:
    apify_token = os.getenv("APIFY_TOKEN", "").strip()
    serp_key = os.getenv("SERPAPI_API_KEY", "").strip()
    tmdb_secret = os.getenv("TMDB_API_KEY", "").strip()

    if not apify_token and not serp_key and not tmdb_secret:
        print("No live catalog secrets set (APIFY_TOKEN / SERPAPI_API_KEY / TMDB_API_KEY) — keeping existing movies.json.")
        return 0

    try:
        theatres_data = json.loads(THEATRES_PATH.read_text(encoding="utf-8"))
        default_theatre_ids = [t["id"] for t in theatres_data.get("theatres", [])]
    except Exception:
        theatres_data = {"city": "Hyderabad", "theatres": []}
        default_theatre_ids = []

    poster_index: dict[str, str] = {}
    tmdb_movies: list[dict] = []
    if tmdb_secret:
        try:
            tmdb_movies, poster_index = _fetch_tmdb_movies(tmdb_secret, default_theatre_ids)
            print(f"TMDB fetched {len(tmdb_movies)} movies (no hardcoded formats).")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300]
            print(f"ERROR: TMDB HTTP {exc.code}: {body}", file=sys.stderr)
            if not apify_token and not serp_key:
                return 1
        except urllib.error.URLError as exc:
            print(f"TMDB network error: {exc}", file=sys.stderr)

    # Priority 1: Live Apify BookMyShow Hyderabad feed (exact per-language formats & theatres)
    if apify_token:
        print("Fetching live BookMyShow Hyderabad catalog via Apify...")
        live_movies, _, live_theatres, status = fetch_apify_bms_hyderabad()
        if status == "ok" and live_movies:
            seen_titles: set[str] = set()
            for m in live_movies:
                norm = _norm_title(m["title"])
                seen_titles.add(norm)
                if not m.get("posterUrl") and norm in poster_index:
                    m["posterUrl"] = poster_index[norm]

            # Append upcoming TMDB releases not yet open for booking on BMS
            upcoming_extras = [
                m for m in tmdb_movies
                if m["status"] == "upcoming" and _norm_title(m["title"]) not in seen_titles
            ]
            combined = live_movies + upcoming_extras

            if live_theatres:
                theatres_out = {
                    "city": "Hyderabad",
                    "updatedAt": datetime.now(IST).isoformat(),
                    "source": "live_apify_bms",
                    "theatres": live_theatres,
                }
                THEATRES_PATH.write_text(json.dumps(theatres_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

            output = {
                "city": "Hyderabad",
                "updatedAt": datetime.now(IST).isoformat(),
                "source": "live_apify",
                "note": "Real-time BookMyShow Hyderabad movies, per-language formats, and theatres via Apify.",
                "movies": combined,
            }
            MOVIES_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Saved {len(live_movies)} live BMS movies + {len(upcoming_extras)} upcoming TMDB extras.")
            return 0
        print(f"Apify BMS fetch returned status={status}; falling back.")

    # Priority 2: TMDB catalog optionally enriched with SerpAPI live Google Showtimes
    if tmdb_movies:
        source = "tmdb"
        note = "Live India movies via TMDB (no hardcoded formats). Add APIFY_TOKEN or SERPAPI_API_KEY for real-time Hyderabad formats & tickets."
        if serp_key:
            top_titles = [m["title"] for m in tmdb_movies if m["status"] == "now_showing"][:5]
            _, enrichments, serp_status = fetch_serpapi_hyderabad(top_titles)
            if serp_status == "ok" and enrichments:
                source = "live_serpapi"
                note = "Live Hyderabad Google Showtimes via SerpAPI + TMDB posters."
                for m in tmdb_movies:
                    key = "".join(ch for ch in m["title"].lower() if ch.isalnum())
                    for ek, ev in enrichments.items():
                        if "".join(ch for ch in ek if ch.isalnum()) == key:
                            m["theatres"] = ev.get("theatres") or m["theatres"]
                            if ev.get("formats"):
                                m["formats"] = ev["formats"]
                                m["formatSource"] = "live"

        output = {
            "city": "Hyderabad",
            "updatedAt": datetime.now(IST).isoformat(),
            "source": source,
            "note": note,
            "movies": tmdb_movies,
        }
        MOVIES_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Updated {MOVIES_PATH} via {source}: {len(tmdb_movies)} movies.")
        return 0

    print("No catalog updates applied — keeping existing movies.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
