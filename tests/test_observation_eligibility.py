import unittest

from scripts.audit_observation_eligibility import IN_SCOPE, OUTSIDE, temporal_status


class ObservationEligibilityTests(unittest.TestCase):
    def test_half_open_boundaries(self):
        for time, expected in (
            ("2026-08-13T00:00:00Z", OUTSIDE),
            ("2026-08-13T01:00:00Z", IN_SCOPE),
            ("2026-09-01T00:00:00Z", IN_SCOPE),
            ("2026-09-01T01:00:00Z", OUTSIDE),
        ):
            with self.subTest(time=time):
                self.assertEqual(temporal_status([time]), expected)

    def test_all_hours_required_and_offsets_normalized(self):
        self.assertEqual(
            temporal_status(["2026-08-12T19:00:00-05:00", "2026-08-13T01:00:00Z"]),
            OUTSIDE,
        )
        self.assertEqual(
            temporal_status(["2026-08-31T18:00:00-05:00", "2026-09-01T00:00:00Z"]),
            IN_SCOPE,
        )

    def test_invalid_inputs_fail_closed(self):
        for times in ([], ["2026-08-13T01:00:00"], ["2026-08-13T01:15:00Z"],
                      ["2026-08-13T01:00:00Z", "2026-08-13T03:00:00Z"],
                      ["2026-08-13T01:00:00Z", "2026-08-12T20:00:00-05:00"]):
            with self.subTest(times=times), self.assertRaises(ValueError):
                temporal_status(times)
