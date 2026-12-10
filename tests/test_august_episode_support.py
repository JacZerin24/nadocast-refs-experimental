import unittest
from datetime import datetime, timedelta, timezone

from scripts.audit_august_episode_support import classify, match_hour, split_conflicts


class EpisodeSupportTest(unittest.TestCase):
    def test_point_on_boundary_goes_in_following_hour(self):
        t = datetime(2026, 8, 20, tzinfo=timezone.utc)
        self.assertFalse(match_hour(t, t, t))
        self.assertTrue(match_hour(t, t, t + timedelta(hours=1)))
        self.assertTrue(match_hour(t - timedelta(minutes=12), t, t))

    def test_unknown_distinct_from_below_threshold(self):
        self.assertEqual(classify({"EVENT_TYPE": "Tornado", "TOR_F_SCALE": "EFU"}), {"tornado": True, "ef2_plus": None})
        wind = {"EVENT_TYPE": "Thunderstorm Wind", "MAGNITUDE": "65", "MAGNITUDE_TYPE": "MS"}
        self.assertIsNone(classify(wind)["wind_65kt"])
        self.assertTrue(classify({**wind, "MAGNITUDE_TYPE": "EG"})["wind_65kt"])
        self.assertFalse(classify({**wind, "MAGNITUDE_TYPE": "MG", "MAGNITUDE": "64"})["wind_65kt"])

    def test_cross_split_conflicts_detected(self):
        first = {"init": "2026-08-15T00:00:00+00:00", "end": "2026-08-16T00:00:00+00:00", "split": "train"}
        other = {**first, "split": "verification"}
        bad = split_conflicts([first, other], 48)
        self.assertEqual(bad["same_valid_cross_split_pairs"], 1)
        self.assertEqual(bad["same_init_cross_split_pairs"], 1)
        self.assertEqual(bad["init_to_end_span_gap_below_buffer_pairs"], 1)
