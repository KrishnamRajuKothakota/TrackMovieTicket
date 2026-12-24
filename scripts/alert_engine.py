"""Strict alert matching and transition detection engine for Cinema (Hyderabad).

Alert rule:
Trigger ONLY when ALL 5 conditions match:
  1. movie matches user selection
  2. language matches
  3. format matches
  4. date matches
  5. at least one selected theatre transitions from
     unavailable / hidden / coming_soon -> open

If multiple theatres transition to open in the same evaluation, emit one
separate notification message per theatre.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

NON_OPEN_STATES = {"unavailable", "hidden", "coming_soon", "unknown", ""}

# Exact case-sensitive screen label required (ignores "Dolby Cinema", "dolby cinema",
# "Laser Dolby", "Dolby Digital", "Dolby Atmos", etc.)
CASE_SENSITIVE_SPECIAL_TOKENS = (
    "DOLBY CINEMA",
)

# Case-insensitive special screen patterns using word boundaries where helpful.
# Intentionally excludes generic "barco" / "dolby" / "laser" / "hdr" so labels
# like "Barco Flagship", "Laser Dolby", "Dolby Digital", and "2K Barco" are ignored.
CASE_INSENSITIVE_SPECIAL_PATTERNS = (
    re.compile(r"\bhdr\s+by\s+barco\b", re.IGNORECASE),
    re.compile(r"\bpcx\b", re.IGNORECASE),
    re.compile(r"\bpxl\b", re.IGNORECASE),
    re.compile(r"\bimax\b", re.IGNORECASE),
    re.compile(r"\b4dx\b", re.IGNORECASE),
    re.compile(r"\bepiq\b", re.IGNORECASE),
    re.compile(r"\bice\b", re.IGNORECASE),
    re.compile(r"\bluxe\b", re.IGNORECASE),
    re.compile(r"\bvip\b", re.IGNORECASE),
    re.compile(r"\binsignia\b", re.IGNORECASE),
    re.compile(r"\bmx4d\b", re.IGNORECASE),
    re.compile(r"\bscreenx\b", re.IGNORECASE),
    re.compile(r"\bms\s+infinity\s+vision\b", re.IGNORECASE),
    re.compile(r"\bgold\s+class\b", re.IGNORECASE),
)


def is_special_screen(format_label: str, audi: str = "") -> bool:
    """Return True if format or auditorium matches strict special-screen rules.

    - "HDR by BARCO": case-insensitive literal match (ignores Barco Flagship, etc.)
    - "DOLBY CINEMA": case-sensitive uppercase literal match (also matches
      "DOLBY CINEMA 3D", "DOLBY CINEMAS", etc.; ignores "Dolby Cinema" / "Laser Dolby")
    - Other distinct premium screens: PCX, PXL, IMAX, 4DX, EPIQ, ICE, LUXE, VIP,
      Insignia, MX4D, ScreenX, MS Infinity Vision, Gold Class.
    """
    raw = " ".join(f"{format_label or ''} {audi or ''}".replace("-", " ").split())
    if not raw:
        return False
    if any(token in raw for token in CASE_SENSITIVE_SPECIAL_TOKENS):
        return True
    return any(pattern.search(raw) for pattern in CASE_INSENSITIVE_SPECIAL_PATTERNS)


@dataclass(frozen=True)
class ShowtimeSnapshot:
    movie_id: str
    movie_title: str
    language: str
    format: str
    date: str  # YYYY-MM-DD
    theatre_id: str
    theatre_name: str
    status: str  # "open" | "coming_soon" | "unavailable" | "hidden"
    audi: str = ""


@dataclass(frozen=True)
class TriggeredNotification:
    alert_id: str
    movie_title: str
    theatre_id: str
    theatre_name: str
    date: str
    message: str


def _norm(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def format_alert_message(movie_name: str, theatre_name: str, date: str) -> str:
    """Exact notification message format specified by Cinema requirements."""
    return (
        f"Movie: {movie_name}\n"
        f"Theatre: {theatre_name}\n"
        f"Date: {date}\n"
        "Status: Tickets Open"
    )


def _matches_movie(alert: dict[str, Any], snap: ShowtimeSnapshot) -> bool:
    alert_id = _norm(alert.get("movieId", ""))
    snap_id = _norm(snap.movie_id)
    if alert_id and snap_id and alert_id == snap_id:
        return True
    return _norm(alert.get("movieTitle", "")) == _norm(snap.movie_title)


def _matches_theatre(target: dict[str, str], snap: ShowtimeSnapshot) -> bool:
    tid = _norm(target.get("id", ""))
    sid = _norm(snap.theatre_id)
    if tid and sid and tid == sid:
        return True
    return _norm(target.get("name", "")) == _norm(snap.theatre_name)


def evaluate_alerts(
    alerts: list[dict[str, Any]],
    snapshots: list[ShowtimeSnapshot],
    now_iso: str | None = None,
) -> tuple[list[dict[str, Any]], list[TriggeredNotification]]:
    """Evaluate all alert rules against current showtime snapshots.

    Returns (updated_alerts, triggered_notifications).
    """
    timestamp = now_iso or datetime.now(timezone.utc).isoformat()
    notifications: list[TriggeredNotification] = []
    updated_alerts: list[dict[str, Any]] = []

    for raw_alert in alerts:
        alert = {
            **raw_alert,
            "theatreStates": dict(raw_alert.get("theatreStates") or {}),
            "notifiedTheatres": list(raw_alert.get("notifiedTheatres") or []),
        }
        notified_set = set(alert["notifiedTheatres"])

        target_lang = _norm(alert.get("language", ""))
        target_fmt = _norm(alert.get("format", ""))
        target_date = (alert.get("date") or "").strip()

        selected_theatres: list[dict[str, str]] = list(alert.get("theatres") or [])
        special_only = bool(alert.get("specialScreensOnly", False))
        if not (1 <= len(selected_theatres) <= 5):
            # Ignore invalid alert configurations defensively
            updated_alerts.append(alert)
            continue

        for target in selected_theatres:
            theatre_id = target.get("id", "")
            theatre_name = target.get("name", "")
            previous_state = _norm(alert["theatreStates"].get(theatre_id, "coming_soon"))

            matching = [
                snap
                for snap in snapshots
                if _matches_movie(alert, snap)
                and _norm(snap.language) == target_lang
                and (target_fmt == "any format" or _norm(snap.format) == target_fmt)
                and (snap.date or "").strip() == target_date
                and _matches_theatre(target, snap)
                and (not special_only or is_special_screen(snap.format, snap.audi))
            ]

            if not matching:
                continue

            # If any matching snapshot reports "open", treat the theatre as open
            new_state = "open" if any(_norm(s.status) == "open" for s in matching) else _norm(matching[0].status)
            alert["theatreStates"][theatre_id] = new_state

            # Trigger ONLY on transition from non-open -> open, and only once per theatre
            if (
                previous_state in NON_OPEN_STATES
                and new_state == "open"
                and theatre_id not in notified_set
            ):
                movie_title = alert["movieTitle"]
                message = format_alert_message(movie_title, theatre_name, target_date)
                notifications.append(
                    TriggeredNotification(
                        alert_id=alert["id"],
                        movie_title=movie_title,
                        theatre_id=theatre_id,
                        theatre_name=theatre_name,
                        date=target_date,
                        message=message,
                    )
                )
                notified_set.add(theatre_id)
                alert["notifiedTheatres"].append(theatre_id)
                alert["status"] = "triggered"
                alert["triggeredAt"] = alert.get("triggeredAt") or timestamp

        updated_alerts.append(alert)

    return updated_alerts, notifications
