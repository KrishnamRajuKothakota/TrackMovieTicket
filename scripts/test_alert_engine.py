"""Unit tests for the critical Cinema alert matching and transition logic."""

from __future__ import annotations

import unittest

from alert_engine import ShowtimeSnapshot, evaluate_alerts, format_alert_message


def _make_alert(theatre_states=None, notified=None):
    return {
        "id": "a1",
        "movieId": "golkonda-echoes-sample",
        "movieTitle": "Golkonda Echoes",
        "language": "Telugu",
        "format": "IMAX 2D",
        "date": "2026-12-26",
        "theatres": [
            {"id": "amb-gachibowli", "name": "AMB Cinemas: Gachibowli"},
            {"id": "prasads-multiplex", "name": "Prasads Multiplex: Hyderabad"},
        ],
        "theatreStates": theatre_states
        or {
            "amb-gachibowli": "coming_soon",
            "prasads-multiplex": "unavailable",
        },
        "notifiedTheatres": notified or [],
        "status": "monitoring",
        "createdAt": "2026-12-24T10:00:00Z",
        "triggeredAt": None,
    }


class TestAlertEngine(unittest.TestCase):
    def test_exact_message_format(self):
        msg = format_alert_message(
            "Golkonda Echoes",
            "AMB Cinemas: Gachibowli",
            "2026-12-26",
        )
        self.assertEqual(
            msg,
            "Movie: Golkonda Echoes\n"
            "Theatre: AMB Cinemas: Gachibowli\n"
            "Date: 2026-12-26\n"
            "Status: Tickets Open",
        )

    def test_transition_single_theatre_triggers_once(self):
        alerts = [_make_alert()]
        snaps = [
            ShowtimeSnapshot(
                movie_id="golkonda-echoes-sample",
                movie_title="Golkonda Echoes",
                language="Telugu",
                format="IMAX 2D",
                date="2026-12-26",
                theatre_id="amb-gachibowli",
                theatre_name="AMB Cinemas: Gachibowli",
                status="open",
            )
        ]

        updated, triggered = evaluate_alerts(alerts, snaps, now_iso="2026-12-24T11:00:00Z")
        self.assertEqual(len(triggered), 1)
        self.assertEqual(triggered[0].theatre_id, "amb-gachibowli")
        self.assertEqual(updated[0]["status"], "triggered")
        self.assertEqual(updated[0]["theatreStates"]["amb-gachibowli"], "open")

        # Re-evaluating the same open state MUST NOT re-trigger
        updated2, triggered2 = evaluate_alerts(updated, snaps, now_iso="2026-12-24T11:15:00Z")
        self.assertEqual(len(triggered2), 0)
        self.assertEqual(updated2[0]["notifiedTheatres"], ["amb-gachibowli"])

    def test_multiple_theatres_send_separate_alerts(self):
        alerts = [_make_alert()]
        snaps = [
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "IMAX 2D",
                "2026-12-26",
                "amb-gachibowli",
                "AMB Cinemas: Gachibowli",
                "open",
            ),
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "IMAX 2D",
                "2026-12-26",
                "prasads-multiplex",
                "Prasads Multiplex: Hyderabad",
                "open",
            ),
        ]

        _, triggered = evaluate_alerts(alerts, snaps)
        self.assertEqual(len(triggered), 2)
        self.assertEqual(
            {t.theatre_name for t in triggered},
            {"AMB Cinemas: Gachibowli", "Prasads Multiplex: Hyderabad"},
        )

    def test_ignores_mismatched_criteria(self):
        alerts = [_make_alert()]
        snaps = [
            # Wrong language
            ShowtimeSnapshot("golkonda-echoes-sample", "Golkonda Echoes", "Hindi", "IMAX 2D", "2026-12-26", "amb-gachibowli", "AMB Cinemas: Gachibowli", "open"),
            # Wrong format
            ShowtimeSnapshot("golkonda-echoes-sample", "Golkonda Echoes", "Telugu", "2D", "2026-12-26", "amb-gachibowli", "AMB Cinemas: Gachibowli", "open"),
            # Wrong date
            ShowtimeSnapshot("golkonda-echoes-sample", "Golkonda Echoes", "Telugu", "IMAX 2D", "2026-12-27", "amb-gachibowli", "AMB Cinemas: Gachibowli", "open"),
            # Wrong theatre
            ShowtimeSnapshot("golkonda-echoes-sample", "Golkonda Echoes", "Telugu", "IMAX 2D", "2026-12-26", "aaa-ameerpet", "AAA Cinemas: Ameerpet", "open"),
            # Wrong movie
            ShowtimeSnapshot("other-movie", "Other Movie", "Telugu", "IMAX 2D", "2026-12-26", "amb-gachibowli", "AMB Cinemas: Gachibowli", "open"),
        ]

        updated, triggered = evaluate_alerts(alerts, snaps)
        self.assertEqual(len(triggered), 0)
        self.assertEqual(updated[0]["status"], "monitoring")

    def test_hidden_to_open_transition_triggers(self):
        alerts = [
            _make_alert(
                theatre_states={
                    "amb-gachibowli": "hidden",
                    "prasads-multiplex": "coming_soon",
                }
            )
        ]
        snaps = [
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "IMAX 2D",
                "2026-12-26",
                "amb-gachibowli",
                "AMB Cinemas: Gachibowli",
                "open",
            )
        ]
        _, triggered = evaluate_alerts(alerts, snaps)
        self.assertEqual(len(triggered), 1)


if __name__ == "__main__":
    unittest.main()
