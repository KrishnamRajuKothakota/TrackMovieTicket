"""Monitor saved Cinema alerts and dispatch notifications on booking open.

Protects free monthly API credits: skips external live showtime calls when
there are zero alerts in 'monitoring' state.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from alert_engine import evaluate_alerts
from notify import dispatch_notification
from providers import collect_snapshots

ROOT = Path(__file__).resolve().parent.parent
ALERTS_PATH = ROOT / "public" / "data" / "alerts.json"


def main() -> int:
    if not ALERTS_PATH.exists():
        print(f"Alerts file not found: {ALERTS_PATH}")
        return 0

    payload = json.loads(ALERTS_PATH.read_text(encoding="utf-8"))
    alerts = payload.get("alerts") or []
    monitoring = [a for a in alerts if a.get("status") == "monitoring"]
    now_iso = datetime.now(timezone.utc).isoformat()

    if not monitoring:
        payload["lastCheckedAt"] = now_iso
        payload["lastCheckSummary"] = "No active monitoring alerts (0 API credits used)"
        ALERTS_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("No active monitoring alerts — skipped live API call.")
        return 0

    active_titles = sorted({str(a.get("movieTitle", "")).strip() for a in monitoring if a.get("movieTitle")})
    snapshots, source_status = collect_snapshots(active_movie_titles=active_titles)
    if not snapshots:
        payload["lastCheckedAt"] = now_iso
        payload["lastCheckSummary"] = f"Skipped: {source_status}"
        ALERTS_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"No showtime snapshots available ({source_status}).")
        return 0

    updated_alerts, triggered = evaluate_alerts(alerts, snapshots, now_iso=now_iso)

    for notif in triggered:
        print(f"--- TRIGGERED ALERT ---\n{notif.message}\n-----------------------")
        results = dispatch_notification(notif.message)
        for channel, ok, detail in results:
            print(f"  [{channel}] ok={ok} ({detail})")

    payload["alerts"] = updated_alerts
    payload["lastCheckedAt"] = now_iso
    payload["lastCheckSummary"] = f"Checked via {source_status}; triggered {len(triggered)} alert(s)"
    ALERTS_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(payload["lastCheckSummary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
