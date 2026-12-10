import unittest
from datetime import datetime, timedelta, timezone

from scripts.audit_august_dependence import clusters


def report(event, hour, lon, office, episode=""):
    t = datetime(2026, 8, 20, tzinfo=timezone.utc) + timedelta(hours=hour)
    row = dict(EVENT_ID=event, EPISODE_ID=episode, WFO=office, BEGIN_LAT="36", BEGIN_LON=str(lon))
    return row, t, t, "KS", {"tornado": True}


class AugustDependenceTest(unittest.TestCase):
    def test_transitive_across_offices(self):
        rows = [report("1", 0, -98, "AAA"), report("2", 1, -97.7, "BBB"), report("3", 2, -97.4, "BBB")]
        groups, edges, _ = clusters(rows[::-1], 1, 40)
        self.assertEqual(len(groups), 1)
        self.assertEqual(edges, 1)

    def test_distance_and_time_both_required(self):
        rows = [report("1", 0, -98, "AAA"), report("2", 2, -98, "AAA"), report("3", 2, -90, "AAA")]
        self.assertEqual(len(clusters(rows, 1, 40)[0]), 3)

    def test_admin_variant_and_bad_coordinate_count(self):
        rows = [report("1", 0, -98, "AAA","A"), report("2", 40, 0, "BBB","A")]
        self.assertEqual(len(clusters(rows, 1, 40)[0]), 2)
        groups, _, missing = clusters(rows, 1, 40, True)
        self.assertEqual((len(groups), missing), (1, 1))
