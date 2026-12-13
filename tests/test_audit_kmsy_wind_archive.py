import unittest
from datetime import datetime, timedelta, timezone

from scripts.audit_kmsy_wind_archive import audit_hour, parse


def row(dateclock="2026083123590559", peak="7"):
    return ("12916KMSY MSY" + dateclock).ljust(84) + peak.rjust(5) + " " * 23


class KmsyArchiveTests(unittest.TestCase):
    def test_rollover_and_clock_mismatch(self):
        self.assertEqual(parse(row()), (datetime(2026, 9, 1, 5, 59, tzinfo=timezone.utc), "numeric_peak"))
        with self.assertRaisesRegex(ValueError, "UTC clock"):
            parse(row("2026083123590459"))

    def test_missing_and_bad_peak(self):
        for missing in ("", "M", "[M]"):
            self.assertEqual(parse(row(peak=missing))[1], "missing_peak")
        self.assertEqual(parse(row(peak="[35]"))[1], "unusable_peak")

    def test_half_open_alignment_and_conflicts(self):
        end = datetime(2026, 9, 1, 6, tzinfo=timezone.utc)
        rows = {end - timedelta(hours=1): [row(), row()],
                end - timedelta(minutes=1): [row(), row(peak="8")],
                end: [row(peak="M")]}
        self.assertEqual(audit_hour(rows, end, False),
                         {"missing_minute": 58, "identical_duplicate": 1,
                          "numeric_peak": 1, "conflicting_duplicate": 1})
        self.assertEqual(audit_hour(rows, end, True),
                         {"missing_minute": 58, "missing_peak": 1, "conflicting_duplicate": 1})
