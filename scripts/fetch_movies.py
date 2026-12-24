"""Build Hyderabad's real-time movie catalog — 100% free, zero billing risk.

Priority:
  1. District by Zomato (FREE, robots.txt Allow: /, ZERO API key, ZERO credit card)
     -> Real-time Now Showing + Upcoming (Next 10 Days) movies in Hyderabad,
        exact per-language formats (movie_variants), HD posters, real dates,
        and real Hyderabad cinemas with live session availability.
  2. Optional TMDB_API_KEY -> Used only if District is unreachable or for extra
     upcoming release metadata.
  3. Optional APIFY_TOKEN / SERPAPI_API_KEY -> Never required.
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

from district_scraper import fetch_district_hyderabad_catalog
from providers import fetch_apify_bms_hyderabad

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


def _merge_theatres(existing: list[dict], live: list[dict]) -> list[dict]:
    by_id: dict[str, dict] = {t["id"]: dict(t) for t in existing if t.get("id")}
    for t in live:
        cur = by_id.get(t["id"])
        if cur:
            cur["formats"] = sorted(set(cur.get("formats", [])) | set(t.get("formats", [])))
        else:
            by_id[t["id"]] = dict(t)
    return sorted(by_id.values(), key=lambda x: x["name"])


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


def main() -> int:
    try:
        existing_theatres_doc = json.loads(THEATRES_PATH.read_text(encoding="utf-8"))
        existing_theatres = existing_theatres_doc.get("theatres", [])
    except Exception:
        existing_theatres = []

    # Priority 1: Free, real-time District by Zomato Hyderabad catalog
    print("Fetching real-time Hyderabad movies & formats from District by Zomato (free, zero billing)...")
    movies, live_theatres, status = fetch_district_hyderabad_catalog(enrich_top_n=5)
    if status == "ok" and movies:
        now_count = sum(1 for m in movies if m["status"] == "now_showing")
        up_count = sum(1 for m in movies if m["status"] == "upcoming")

        # Never drop existing upcoming movies if District's upcoming page transiently returned 0
        if up_count == 0 and MOVIES_PATH.exists():
            try:
                prev_doc = json.loads(MOVIES_PATH.read_text(encoding="utf-8"))
                prev_up = [m for m in prev_doc.get("movies", []) if m.get("status") == "upcoming"]
                if prev_up:
                    existing_ids = {m["id"] for m in movies}
                    kept = [m for m in prev_up if m["id"] not in existing_ids]
                    movies.extend(kept)
                    up_count = len(kept)
            except Exception:
                pass

        if live_theatres:
            merged_theatres = _merge_theatres(existing_theatres, live_theatres)
            THEATRES_PATH.write_text(
                json.dumps(
                    {
                        "city": "Hyderabad",
                        "updatedAt": datetime.now(IST).isoformat(),
                        "source": "live_district",
                        "theatres": merged_theatres,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )

        output = {
            "city": "Hyderabad",
            "updatedAt": datetime.now(IST).isoformat(),
            "source": "live_district",
            "note": "Real-time Hyderabad movies, per-language formats, and showtimes from District by Zomato.",
            "movies": movies,
        }
        MOVIES_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"SUCCESS: Saved {now_count} now_showing + {up_count} upcoming movies and {len(live_theatres)} live theatres from District.")
        return 0

    print(f"District fetch status: {status}. Checking optional fallbacks...", file=sys.stderr)

    # Optional fallback: Apify (only if explicitly configured)
    if os.getenv("APIFY_TOKEN", "").strip():
        live_movies, _, apify_theatres, a_status = fetch_apify_bms_hyderabad()
        if a_status == "ok" and live_movies:
            if apify_theatres:
                THEATRES_PATH.write_text(
                    json.dumps(
                        {
                            "city": "Hyderabad",
                            "updatedAt": datetime.now(IST).isoformat(),
                            "source": "live_apify_bms",
                            "theatres": _merge_theatres(existing_theatres, apify_theatres),
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            MOVIES_PATH.write_text(
                json.dumps(
                    {
                        "city": "Hyderabad",
                        "updatedAt": datetime.now(IST).isoformat(),
                        "source": "live_apify",
                        "note": "Real-time BookMyShow Hyderabad data via Apify.",
                        "movies": live_movies,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            return 0

    # Optional fallback: TMDB (NEVER overwrite an existing live_district catalog that already has formats & upcoming!)
    existing_has_live = False
    if MOVIES_PATH.exists():
        try:
            prev_doc = json.loads(MOVIES_PATH.read_text(encoding="utf-8"))
            if prev_doc.get("source") in ("live_district", "live_apify") and prev_doc.get("movies"):
                existing_has_live = True
        except Exception:
            existing_has_live = False

    if existing_has_live:
        print("Keeping existing live_district catalog intact (refusing to overwrite with format-less TMDB fallback).")
        return 0

    tmdb_secret = os.getenv("TMDB_API_KEY", "").strip()
    if tmdb_secret:
        try:
            today_ist = datetime.now(IST).date()
            res = _tmdb_get("movie/now_playing", tmdb_secret, {"page": "1"})
            tmdb_movies = []
            for idx, item in enumerate(res.get("results", [])):
                orig = item.get("original_language", "")
                if orig not in PRIORITY_LANGS:
                    continue
                poster = (
                    f"https://image.tmdb.org/t/p/w342{item['poster_path']}"
                    if item.get("poster_path")
                    else None
                )
                tmdb_movies.append(
                    {
                        "id": f"tmdb-{item['id']}",
                        "title": item.get("title") or "Untitled",
                        "status": "now_showing",
                        "releaseDate": (item.get("release_date") or str(today_ist)).strip(),
                        "languages": [LANG_NAMES.get(orig, "Telugu")],
                        "formats": [],
                        "formatsByLanguage": {},
                        "formatSource": "tmdb_only",
                        "posterUrl": poster,
                        "accent": ACCENTS[idx % len(ACCENTS)],
                        "theatres": [t["id"] for t in existing_theatres[:14]],
                    }
                )
            if tmdb_movies:
                MOVIES_PATH.write_text(
                    json.dumps(
                        {
                            "city": "Hyderabad",
                            "updatedAt": datetime.now(IST).isoformat(),
                            "source": "tmdb",
                            "note": "Fallback India catalog via TMDB (no hardcoded formats).",
                            "movies": tmdb_movies,
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                print(f"Fallback saved {len(tmdb_movies)} TMDB movies.")
                return 0
        except urllib.error.URLError as exc:
            print(f"TMDB fallback error: {exc}", file=sys.stderr)

    print("Keeping existing public/data/movies.json unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
