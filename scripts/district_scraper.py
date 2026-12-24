"""100% free, polite, real-time Hyderabad movie & showtime fetcher using District by Zomato.

Compliance & politeness:
- Verified robots.txt (https://www.district.in/robots.txt) explicitly has `Allow: /`
  for `User-Agent: *` (disallowing only account/checkout/order/query-string paths).
- Uses only clean public URLs (no query strings), honest User-Agent, >= 2s delay.
- Zero third-party paid APIs, zero API keys, zero credit card, zero billing risk.
- Zero anti-bot / CAPTCHA bypassing: stops cleanly on HTTP 403/429.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

from alert_engine import ShowtimeSnapshot

IST = timezone(timedelta(hours=5, minutes=30))
USER_AGENT = "CinemaPersonalApp/1.0 (+personal-use Hyderabad movie alert)"
REQUEST_DELAY_SECONDS = 2.0
_last_req_ts = 0.0

DISTRICT_HYD_NOW_SHOWING_URL = "https://www.district.in/movies/hyderabad-movie-tickets"
DISTRICT_HYD_UPCOMING_URL = "https://www.district.in/movies/upcoming-movies-in-hyderabad"
DISTRICT_HYD_CINEMAS_URL = "https://www.district.in/movies/cinemas-in-hyderabad"

PREMIUM_FORMAT_PATTERNS: list[tuple[str, str, int]] = [
    (r"\bhdr\s+by\s+barco\b", "HDR by BARCO", re.IGNORECASE),
    (r"DOLBY\s+CINEMA", "DOLBY CINEMA", 0),  # strict case-sensitive uppercase
    (r"\bpcx\b", "PCX", re.IGNORECASE),
    (r"\bpxl\b", "PXL", re.IGNORECASE),
    (r"\bimax\b", "IMAX", re.IGNORECASE),
    (r"\b4dx\b", "4DX", re.IGNORECASE),
    (r"\bmx4d\b", "MX4D", re.IGNORECASE),
    (r"\bscreenx\b", "ScreenX", re.IGNORECASE),
    (r"\bepiq\b", "EPIQ", re.IGNORECASE),
    (r"\bice\b", "ICE", re.IGNORECASE),
    (r"\bluxe\b", "LUXE", re.IGNORECASE),
    (r"\bvip\b", "VIP", re.IGNORECASE),
    (r"\binsignia\b", "Insignia", re.IGNORECASE),
    (r"\bgold\s+class\b", "Gold Class", re.IGNORECASE),
    (r"\bms\s+infinity\s+vision\b", "MS Infinity Vision", re.IGNORECASE),
]


def _extract_screen_tags(text: str) -> list[str]:
    """Detect real special screen format labels embedded in session audi or cinema names.

    Matches "HDR by BARCO" case-insensitively and "DOLBY CINEMA" case-sensitively.
    Ignores generic "Barco Flagship", "Laser Dolby", "Dolby Digital", etc.
    """
    normalized = " ".join((text or "").replace("-", " ").split())
    found: list[str] = []
    for pattern, label, flags in PREMIUM_FORMAT_PATTERNS:
        if re.search(pattern, normalized, flags) and label not in found:
            found.append(label)
    return found


def parse_district_cinemas(next_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract all Hyderabad cinemas from District's cinemas-in-hyderabad page."""
    rails = (
        next_data.get("props", {})
        .get("pageProps", {})
        .get("data", {})
        .get("serverState", {})
        .get("EDSResponse", {})
        .get("rails", [])
    )
    cinemas: dict[str, dict[str, Any]] = {}
    for rail in rails:
        for item in rail.get("items") or []:
            cd = (item.get("ItemDetails") or {}).get("CinemaData")
            if not isinstance(cd, dict):
                continue
            name = str(cd.get("cinema_name") or cd.get("name") or "").strip()
            if not name:
                continue
            tid = _slugify(name)
            attrs = [str(a).strip() for a in (cd.get("attributes") or []) if str(a).strip()]
            screen_tags = _extract_screen_tags(name + " " + " ".join(attrs))
            # Extract clean area snippet from cinema_name or address
            area = "Hyderabad"
            parts = [p.strip() for p in name.split(",")]
            if len(parts) >= 2:
                area = parts[-2] if parts[-1].lower() == "hyderabad" and len(parts) >= 3 else parts[-1]
            cur = cinemas.get(tid)
            if cur:
                cur["formats"] = sorted(set(cur["formats"]) | set(screen_tags))
            else:
                cinemas[tid] = {
                    "id": tid,
                    "name": name,
                    "area": area,
                    "formats": sorted(screen_tags),
                }
    return sorted(cinemas.values(), key=lambda x: x["name"])

ACCENTS = ["#3C8D5B", "#C98B2B", "#B84747", "#D49B35", "#3B7EA1", "#6E60A8", "#4F8A6B", "#B55D3C", "#2E8A87"]


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-") or "item"


def _format_duration(minutes: Any) -> str | None:
    try:
        mins = int(minutes)
        if mins <= 0:
            return None
        h, m = divmod(mins, 60)
        return f"{h}h {m}m" if h else f"{m}m"
    except (TypeError, ValueError):
        return None


def _parse_release_date(raw: Any, fallback: str) -> str:
    text = str(raw or "").strip()
    if text.isdigit():
        try:
            return str(datetime.fromtimestamp(int(text), tz=IST).date())
        except (ValueError, OSError):
            return fallback
    if re.match(r"^\d{4}-\d{2}-\d{2}", text):
        return text[:10]
    return fallback


def _city_url_from_web_url(web_url: str | None, movie_id: str, title: str) -> str:
    """Convert District generic movie URL to Hyderabad city-specific URL (no query strings)."""
    if web_url and "-movie-tickets-MV" in web_url and "-in-hyderabad-" not in web_url:
        return web_url.replace("-movie-tickets-MV", "-movie-tickets-in-hyderabad-MV")
    if web_url:
        return web_url
    return f"https://www.district.in/movies/{_slugify(title)}-movie-tickets-in-hyderabad-MV{movie_id}"


def _polite_get_next_data(url: str, timeout: int = 20) -> tuple[dict[str, Any] | None, str]:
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
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status in (403, 429):
                return None, f"blocked_http_{resp.status}"
            html = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429):
            return None, f"blocked_http_{exc.code}"
        return None, f"http_{exc.code}"
    except urllib.error.URLError as exc:
        return None, f"network_error:{exc}"

    match = re.search(
        r'<script[^>]*id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
        html,
        re.DOTALL,
    )
    if not match:
        return None, "missing_next_data"

    try:
        return json.loads(match.group(1)), "ok"
    except json.JSONDecodeError:
        return None, "invalid_next_json"


def _extract_variants(md: dict[str, Any]) -> tuple[list[str], list[str], dict[str, list[str]]]:
    """Build exact per-language format mapping from District movie_variants."""
    formats_by_lang: dict[str, list[str]] = {}
    all_formats: list[str] = []
    all_langs: list[str] = []

    for var in md.get("movie_variants") or []:
        if not isinstance(var, dict):
            continue
        lang = str(var.get("language") or "").strip()
        fmt = str(var.get("format") or "").strip()
        if lang:
            if lang not in all_langs:
                all_langs.append(lang)
            formats_by_lang.setdefault(lang, [])
            if fmt and fmt not in formats_by_lang[lang]:
                formats_by_lang[lang].append(fmt)
        if fmt and fmt not in all_formats:
            all_formats.append(fmt)

    for lang in md.get("languages") or []:
        l_str = str(lang).strip()
        if l_str and l_str not in all_langs:
            all_langs.append(l_str)

    # Remove empty language lists from formatsByLanguage
    formats_by_lang = {k: v for k, v in formats_by_lang.items() if v}
    return all_langs, all_formats, formats_by_lang


def parse_district_now_showing(next_data: dict[str, Any]) -> list[dict[str, Any]]:
    today_str = str(datetime.now(IST).date())
    rails = (
        next_data.get("props", {})
        .get("pageProps", {})
        .get("data", {})
        .get("serverState", {})
        .get("EDSResponse", {})
        .get("rails", [])
    )

    movies: list[dict[str, Any]] = []
    seen: set[str] = set()

    # Prefer "All movies" rail first, otherwise collect every MovieData across rails
    ordered_rails = sorted(
        rails,
        key=lambda r: 0 if str(r.get("title", "")).lower() == "all movies" else 1,
    )

    for rail in ordered_rails:
        for item in rail.get("items") or []:
            md = (item.get("ItemDetails") or {}).get("MovieData")
            if not isinstance(md, dict):
                continue
            raw_id = str(md.get("movie_id") or "").strip()
            title = str(md.get("name") or "").strip()
            if not title or not raw_id:
                continue
            mid = f"dist-{raw_id}"
            if mid in seen:
                continue
            seen.add(mid)

            langs, formats, formats_by_lang = _extract_variants(md)
            city_url = _city_url_from_web_url(md.get("web_url"), raw_id, title)
            poster = str(md.get("image") or "").strip() or None
            censor = str(md.get("censor") or "").strip() or None
            duration = _format_duration(md.get("Duration"))
            release_date = _parse_release_date(md.get("release_date"), today_str)

            movies.append(
                {
                    "id": mid,
                    "title": title,
                    "status": "now_showing",
                    "releaseDate": release_date,
                    "languages": langs or ["Telugu"],
                    "formats": formats,
                    "formatsByLanguage": formats_by_lang,
                    "formatSource": "live",
                    "duration": duration,
                    "certificate": censor,
                    "posterUrl": poster,
                    "bmsUrl": city_url,
                    "districtUrl": city_url,
                    "bmsQuery": f"{title} Hyderabad",
                    "districtQuery": f"{title} Hyderabad",
                    "theatres": [],
                    "accent": ACCENTS[len(movies) % len(ACCENTS)],
                }
            )
    return movies


def parse_district_upcoming(
    next_data: dict[str, Any],
    existing_ids: set[str] | None = None,
    days_ahead: int = 10,
) -> list[dict[str, Any]]:
    today = datetime.now(IST).date()
    max_date = today + timedelta(days=days_ahead)
    rails = (
        next_data.get("props", {})
        .get("pageProps", {})
        .get("data", {})
        .get("serverState", {})
        .get("EDSResponse", {})
        .get("rails", [])
    )

    seen = set(existing_ids or set())
    upcoming: list[dict[str, Any]] = []

    for rail in rails:
        for item in rail.get("items") or []:
            md = (item.get("ItemDetails") or {}).get("MovieData")
            if not isinstance(md, dict):
                continue
            raw_id = str(md.get("movie_id") or "").strip()
            title = str(md.get("name") or "").strip()
            if not title or not raw_id:
                continue
            mid = f"dist-{raw_id}"
            if mid in seen:
                continue

            rel_str = _parse_release_date(md.get("release_date"), "")
            if not rel_str:
                continue
            try:
                rel_date = datetime.strptime(rel_str, "%Y-%m-%d").date()
            except ValueError:
                continue
            if not (today <= rel_date <= max_date):
                continue

            seen.add(mid)
            langs, formats, formats_by_lang = _extract_variants(md)
            city_url = _city_url_from_web_url(md.get("web_url"), raw_id, title)
            poster = str(md.get("image") or "").strip() or None
            censor = str(md.get("censor") or "").strip() or None
            duration = _format_duration(md.get("Duration"))

            upcoming.append(
                {
                    "id": mid,
                    "title": title,
                    "status": "upcoming",
                    "releaseDate": rel_str,
                    "languages": langs or ["Telugu"],
                    "formats": formats,
                    "formatsByLanguage": formats_by_lang,
                    "formatSource": "live" if formats else "verified",
                    "duration": duration,
                    "certificate": censor,
                    "posterUrl": poster,
                    "bmsUrl": city_url,
                    "districtUrl": city_url,
                    "bmsQuery": f"{title} Hyderabad",
                    "districtQuery": f"{title} Hyderabad",
                    "theatres": [],
                    "accent": ACCENTS[len(upcoming) % len(ACCENTS)],
                }
            )

    upcoming.sort(key=lambda m: m["releaseDate"])
    return upcoming


def parse_district_movie_sessions(
    next_data: dict[str, Any],
    movie_id: str,
    movie_title: str,
) -> tuple[list[ShowtimeSnapshot], list[dict[str, Any]], list[str], dict[str, list[str]], dict[str, list[str]]]:
    """Parse real Hyderabad cinemas, showDates, formatsByLanguage, and open sessions."""
    ms_map = (
        next_data.get("props", {})
        .get("pageProps", {})
        .get("data", {})
        .get("serverState", {})
        .get("movieSessions", {})
    )
    if not isinstance(ms_map, dict):
        return [], [], [], {}, {}

    snapshots: list[ShowtimeSnapshot] = []
    theatres_map: dict[str, dict[str, Any]] = {}
    dates_set: set[str] = set()
    formats_by_lang: dict[str, set[str]] = {}
    theatres_by_lf: dict[str, set[str]] = {}

    for ms in ms_map.values():
        if not isinstance(ms, dict):
            continue
        meta = ms.get("meta") or {}
        for d in meta.get("showDates") or []:
            if isinstance(d, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", d):
                dates_set.add(d)

        for entry in ms.get("arrangedSessions") or []:
            if not isinstance(entry, dict):
                continue
            tdata = entry.get("data") or {}
            t_name = str(entry.get("entityName") or tdata.get("name") or "").strip()
            if not t_name:
                continue
            tid = _slugify(t_name)
            t_rec = theatres_map.setdefault(
                tid,
                {
                    "id": tid,
                    "name": t_name,
                    "area": "Hyderabad",
                    "formats": set(),
                },
            )
            for s in entry.get("sessions") or []:
                if not isinstance(s, dict):
                    continue
                lang = str(s.get("lang") or meta.get("movieLanguage") or "").strip()
                fmt = str(s.get("scrnFmt") or "").strip()
                audi = str(s.get("audi") or "").strip()
                s_date = str(s.get("showDate") or "").strip()[:10]
                if s_date:
                    dates_set.add(s_date)

                # Combine scrnFmt with real premium formats embedded in audi (e.g. PXL, 4DX, PCX, HDR)
                session_formats = [fmt] if fmt else []
                for extra_tag in _extract_screen_tags(audi):
                    if extra_tag not in session_formats:
                        session_formats.append(extra_tag)

                for sf in session_formats:
                    if lang:
                        formats_by_lang.setdefault(lang, set()).add(sf)
                        theatres_by_lf.setdefault(f"{lang}|{sf}", set()).add(tid)
                    t_rec["formats"].add(sf)

                is_open = (
                    not bool(s.get("disableClick"))
                    and int(s.get("avail", 1) or 0) > 0
                )
                for sf in (session_formats or [fmt]):
                    snapshots.append(
                        ShowtimeSnapshot(
                            movie_id=movie_id,
                            movie_title=movie_title,
                            language=lang,
                            format=sf,
                            date=s_date,
                            theatre_id=tid,
                            theatre_name=t_name,
                            status="open" if is_open else "unavailable",
                            audi=audi,
                        )
                    )

    theatres = [
        {"id": t["id"], "name": t["name"], "area": t["area"], "formats": sorted(t["formats"])}
        for t in sorted(theatres_map.values(), key=lambda x: x["name"])
    ]
    fbl = {k: sorted(v) for k, v in sorted(formats_by_lang.items())}
    tblf = {k: sorted(v) for k, v in sorted(theatres_by_lf.items())}
    return snapshots, theatres, sorted(dates_set), fbl, tblf


def fetch_district_hyderabad_catalog(
    enrich_top_n: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    """Fetch real-time Now Showing + Upcoming (Next 10 Days) movies for Hyderabad."""
    now_data, now_status = _polite_get_next_data(DISTRICT_HYD_NOW_SHOWING_URL)
    if now_status != "ok" or not now_data:
        return [], [], f"now_showing_{now_status}"

    now_movies = parse_district_now_showing(now_data)
    if not now_movies:
        return [], [], "empty_now_showing"

    up_data, up_status = _polite_get_next_data(DISTRICT_HYD_UPCOMING_URL)
    up_movies: list[dict[str, Any]] = []
    if up_status == "ok" and up_data:
        up_movies = parse_district_upcoming(
            up_data,
            existing_ids={m["id"] for m in now_movies},
            days_ahead=10,
        )

    all_theatres_map: dict[str, dict[str, Any]] = {}

    # Fetch FULL Hyderabad cinemas directory (70+ live District venues)
    cinemas_data, c_status = _polite_get_next_data(DISTRICT_HYD_CINEMAS_URL)
    if c_status == "ok" and cinemas_data:
        for t in parse_district_cinemas(cinemas_data):
            all_theatres_map[t["id"]] = t

    # Politely enrich top Now Showing movies with live showDates & Hyderabad cinemas
    for movie in now_movies[: max(0, enrich_top_n)]:
        url = movie.get("districtUrl")
        if not url:
            continue
        detail_data, d_status = _polite_get_next_data(url)
        if d_status != "ok" or not detail_data:
            continue
        _, theatres, dates, fbl, tblf = parse_district_movie_sessions(
            detail_data, movie["id"], movie["title"]
        )
        if dates:
            movie["availableDates"] = dates
        if theatres:
            movie["theatres"] = [t["id"] for t in theatres]
            for t in theatres:
                existing = all_theatres_map.get(t["id"])
                if existing:
                    existing["formats"] = sorted(set(existing["formats"]) | set(t["formats"]))
                else:
                    all_theatres_map[t["id"]] = t
        if tblf:
            movie["theatresByLanguageFormat"] = tblf
        # Merge any extra live session formats into movie_variants
        for lang, fmts in fbl.items():
            cur = movie["formatsByLanguage"].setdefault(lang, [])
            for f in fmts:
                if f not in cur:
                    cur.append(f)
                if f not in movie["formats"]:
                    movie["formats"].append(f)

    combined = now_movies + up_movies
    theatres_list = sorted(all_theatres_map.values(), key=lambda x: x["name"])
    return combined, theatres_list, "ok"


def fetch_district_snapshots_for_alerts(
    alerts: list[dict[str, Any]],
    movies_by_id: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[ShowtimeSnapshot], str]:
    """Fetch live open/closed showtime snapshots for only the movies in active alerts."""
    unique_movies: dict[str, tuple[str, str]] = {}
    for alert in alerts:
        if alert.get("status") != "monitoring":
            continue
        mid = str(alert.get("movieId") or "")
        mtitle = str(alert.get("movieTitle") or "")
        m_url = str(alert.get("districtUrl") or alert.get("bmsUrl") or "")
        if not m_url and movies_by_id and mid in movies_by_id:
            m_url = str(movies_by_id[mid].get("districtUrl") or movies_by_id[mid].get("bmsUrl") or "")
        if m_url and "district.in/movies/" in m_url:
            unique_movies[mid] = (mtitle, m_url)

    if not unique_movies:
        return [], "no_district_urls_for_alerts"

    all_snaps: list[ShowtimeSnapshot] = []
    for mid, (mtitle, url) in unique_movies.items():
        data, status = _polite_get_next_data(url)
        if status != "ok" or not data:
            return all_snaps, status
        snaps, _, _, _, _ = parse_district_movie_sessions(data, mid, mtitle)
        all_snaps.extend(snaps)

    return all_snaps, "ok"
