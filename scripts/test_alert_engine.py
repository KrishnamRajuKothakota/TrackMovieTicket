"""Unit tests for the critical Cinema alert matching and transition logic."""

from __future__ import annotations

import unittest

from alert_engine import (
    ShowtimeSnapshot,
    evaluate_alerts,
    format_alert_message,
    is_special_screen,
)
from bms_local import extract_json_ld_movies, extract_json_ld_showtimes
from district_scraper import _extract_screen_tags
from providers import normalize_apify_bms_records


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

    def test_apify_bms_normalizer_builds_per_language_formats(self):
        records = [
            {
                "event_title": "Avengers: Doomsday",
                "event_code": "ET00999999",
                "event_language": "English",
                "event_format": "4DX-3D",
                "venue_chain": "PVR: Inorbit, Cyberabad",
                "date_text": "2026-12-24",
                "time_text": "07:15 PM",
                "session_id": "s1",
            },
            {
                "event_title": "Avengers: Doomsday",
                "event_code": "ET00999999",
                "event_language": "English",
                "event_format": "IMAX 2D",
                "venue_chain": "Prasads Multiplex: Hyderabad",
                "date_text": "2026-12-24",
                "time_text": "09:00 PM",
                "session_id": "s2",
            },
            {
                "event_title": "Avengers: Doomsday",
                "event_code": "ET00999999",
                "event_language": "Telugu",
                "event_format": "2D",
                "venue_chain": "AMB Cinemas: Gachibowli",
                "date_text": "2026-12-24",
                "time_text": "06:30 PM",
                "session_id": "s3",
            },
        ]

        movies, snapshots, theatres = normalize_apify_bms_records(records)
        self.assertEqual(len(movies), 1)
        m = movies[0]
        self.assertEqual(m["formatsByLanguage"]["English"], ["4DX 3D", "IMAX 2D"])
        self.assertEqual(m["formatsByLanguage"]["Telugu"], ["2D"])
        self.assertEqual(
            m["theatresByLanguageFormat"]["English|IMAX 2D"],
            ["prasads-multiplex-hyderabad"],
        )
        self.assertEqual(len(snapshots), 3)
        self.assertTrue(all(s.status == "open" for s in snapshots))
        self.assertEqual(len(theatres), 3)

    def test_bms_local_json_ld_parsers(self):
        html = '''
        <html><head>
        <script type="application/ld+json">
        {"@context":"https://schema.org","@type":"ItemList","itemListElement":[
          {"@type":"ListItem","position":1,"item":{"@type":"Movie","name":"Dune: Part Three","inLanguage":["English","Hindi"],"datePublished":"2026-12-18","url":"https://in.bookmyshow.com/hyderabad/movies/dune"}}
        ]}
        </script>
        <script type="application/ld+json">
        {"@context":"https://schema.org","@type":"ScreeningEvent","inLanguage":"English","videoFormat":"IMAX 2D","startDate":"2026-12-26T19:00:00+05:30","location":{"@type":"MovieTheater","name":"Prasads Multiplex: Hyderabad"}}
        </script>
        </head></html>
        '''
        movies = extract_json_ld_movies(html)
        self.assertEqual(len(movies), 1)
        self.assertEqual(movies[0]["title"], "Dune: Part Three")
        self.assertEqual(movies[0]["languages"], ["English", "Hindi"])

        snaps = extract_json_ld_showtimes(html, "dune-part-three", "Dune: Part Three")
        self.assertEqual(len(snaps), 1)
        self.assertEqual(snaps[0].format, "IMAX 2D")
        self.assertEqual(snaps[0].theatre_name, "Prasads Multiplex: Hyderabad")
        self.assertEqual(snaps[0].status, "open")

    def test_any_format_matches_unannounced_upcoming_movie(self):
        alert = _make_alert()
        alert["format"] = "Any Format"
        snaps = [
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "4DX-2D",
                "2026-12-26",
                "amb-gachibowli",
                "AMB Cinemas: Gachibowli",
                "open",
            ),
            # Mismatched language MUST still be ignored
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Hindi",
                "2D",
                "2026-12-26",
                "prasads-multiplex",
                "Prasads Multiplex: Hyderabad",
                "open",
            ),
        ]
        _, triggered = evaluate_alerts([alert], snaps)
        self.assertEqual(len(triggered), 1)
        self.assertEqual(triggered[0].theatre_id, "amb-gachibowli")

    def test_district_screen_tag_extraction(self):
        self.assertIn("PXL", _extract_screen_tags("PXL AUDI 6"))
        self.assertIn("4DX", _extract_screen_tags("AUDI 05 4DX"))
        self.assertIn("HDR by BARCO", _extract_screen_tags("SCREEN 1 hdr by barco"))
        self.assertIn("DOLBY CINEMA", _extract_screen_tags("DOLBY CINEMA 3D"))
        self.assertNotIn("DOLBY CINEMA", _extract_screen_tags("Dolby Cinema"))
        self.assertNotIn("HDR by BARCO", _extract_screen_tags("Barco Flagship 4K"))
        self.assertEqual(_extract_screen_tags("Laser Dolby Digital"), [])
        self.assertIn("PCX", _extract_screen_tags("PCX Giant Screen"))
        self.assertIn("IMAX", _extract_screen_tags("IMAX Laser"))
        self.assertIn("LUXE", _extract_screen_tags("LUXE Screen 2"))
        self.assertIn("VIP", _extract_screen_tags("VIP AUDI 1"))

    def test_strict_hdr_by_barco_and_dolby_cinema_rules(self):
        # Must match HDR by BARCO case-insensitively
        self.assertTrue(is_special_screen("2D", "SCREEN 1 HDR by BARCO"))
        self.assertTrue(is_special_screen("2D", "hdr by barco"))
        self.assertTrue(is_special_screen("Hdr By Barco", "SCREEN 3"))

        # Must match DOLBY CINEMA strictly case-sensitively (including 3D / plural)
        self.assertTrue(is_special_screen("DOLBY CINEMA", "AUDI 1"))
        self.assertTrue(is_special_screen("DOLBY CINEMA 3D", "AUDI 1"))
        self.assertTrue(is_special_screen("2D", "DOLBY CINEMAS"))
        self.assertFalse(is_special_screen("Dolby Cinema", "AUDI 1"))
        self.assertFalse(is_special_screen("dolby cinema", "AUDI 1"))

        # Must IGNORE generic Barco / Dolby / Laser labels
        self.assertFalse(is_special_screen("2D", "Barco Flagship"))
        self.assertFalse(is_special_screen("2D", "2K Barco Digital Projection"))
        self.assertFalse(is_special_screen("2D", "Laser Dolby"))
        self.assertFalse(is_special_screen("2D", "Dolby Digital"))
        self.assertFalse(is_special_screen("2D", "Dolby Atmos"))
        self.assertFalse(is_special_screen("2D", "4K Laser"))
        self.assertFalse(is_special_screen("2D", "Service Choice Audi 2"))  # must not match 'ice'

    def test_special_screens_only_ignores_normal_screens(self):
        alert = _make_alert()
        alert["format"] = "Any Format"
        alert["specialScreensOnly"] = True

        # Only normal screens open -> MUST NOT alert
        normal_snaps = [
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "2D",
                "2026-12-26",
                "amb-gachibowli",
                "AMB Cinemas: Gachibowli",
                "open",
                audi="SCREEN 2",
            ),
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "2D",
                "2026-12-26",
                "prasads-multiplex",
                "Prasads Multiplex: Hyderabad",
                "open",
                audi="SCREEN 4",
            ),
        ]
        _, triggered_normal = evaluate_alerts([alert], normal_snaps)
        self.assertEqual(len(triggered_normal), 0)

        # Special screen opens (e.g. HDR by Barco / PCX) -> MUST alert immediately
        special_snaps = [
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "2D",
                "2026-12-26",
                "amb-gachibowli",
                "AMB Cinemas: Gachibowli",
                "open",
                audi="SCREEN 1 HDR by Barco",
            ),
            ShowtimeSnapshot(
                "golkonda-echoes-sample",
                "Golkonda Echoes",
                "Telugu",
                "PCX",
                "2026-12-26",
                "prasads-multiplex",
                "Prasads Multiplex: Hyderabad",
                "open",
                audi="PCX Giant Screen",
            ),
        ]
        _, triggered_special = evaluate_alerts([alert], special_snaps)
        self.assertEqual(len(triggered_special), 2)
        self.assertEqual(
            {t.theatre_id for t in triggered_special},
            {"amb-gachibowli", "prasads-multiplex"},
        )


if __name__ == "__main__":
    unittest.main()
