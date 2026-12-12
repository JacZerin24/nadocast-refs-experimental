import unittest
from datetime import datetime, timedelta, timezone

from scripts.audit_august_episode_support import classify
from scripts.audit_report_evidence import summarize


class TestReportEvidence(unittest.TestCase):
    def test_distinct_rows_and_unassessed_geography(self):
        start = datetime(2026, 8, 15, tzinfo=timezone.utc)
        hour = timedelta(hours=1)

        def event(state, event_type, rating="", magnitude="", kind="", begin=start, end=start):
            row = {"EVENT_TYPE": event_type, "TOR_F_SCALE": rating,
                   "MAGNITUDE": magnitude, "MAGNITUDE_TYPE": kind}
            return row, begin, end, state, classify(row)

        data = summarize([
            event("LA", "Tornado", rating="EFU", end=start + hour),
            event("MS", "Hail", magnitude="1.75"),
            event("MS", "Thunderstorm Wind", magnitude="50", kind="MG"),
            event("MS", "Thunderstorm Wind", magnitude="66", kind="EG"),
            event("MS", "Thunderstorm Wind", magnitude="70", kind="MS"),
            event("AL", "Tornado", rating="EF2", begin=start + 2*hour, end=start + 2*hour),
        ], [start + hour, start + 2*hour])
        self.assertEqual(data["conus_report_totals"]["tornado"], {"qualifying_rows": 1})
        self.assertEqual(data["by_report_state"]["LA"]["ef2_plus"], {"unknown_intensity_rows": 1})
        self.assertEqual(data["by_report_state"]["MS"]["hail_2in"], {"below_threshold_rows": 1})
        self.assertEqual(data["by_report_state"]["MS"]["wind_65kt"], {
            "below_threshold_rows": 1, "qualifying_rows": 1, "unknown_intensity_rows": 1,
            "wind_type_MG": 1, "wind_type_EG": 1, "wind_type_MS": 1,
        })
        self.assertNotIn("AL", data["by_report_state"])
        self.assertIn("AL", data["report_state_frame"])
        self.assertEqual(data["spatial_hazard_coverage"], "unassessed")
        self.assertFalse(data["labels_generated"])
