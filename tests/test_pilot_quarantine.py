import copy
import unittest

from scripts.audit_pilot_quarantine import manifest


def case(identifier, split, day, *, group=(), ends=None, init=None):
    return {
        "case_id": identifier, "split": split, "lead_bin": 1,
        "init": init or f"2026-08-{day:02d}T00:00:00Z",
        "valid_ends": ends or [f"2026-08-{day:02d}T06:00:00Z"],
        "group_keys": group, "august_matching_window": True,
        "candidate_hazards": {"wind_50kt"},
    }


class PilotQuarantineTest(unittest.TestCase):
    def test_distant_group_conflict_quarantines_both_and_keeps_plan(self):
        group = [("sha", "scenario", "1")]
        cases = [case("cal", "cal", 20, group=group), case("train", "train", 10, group=group),
                 case("kept", "train", 9)]
        original = copy.deepcopy(cases)
        report = manifest(cases)
        self.assertEqual(cases, original)
        self.assertEqual(manifest(list(reversed(cases))), report)
        self.assertEqual([e["case_id"] for e in report["exclusions"]], ["cal", "train"])
        self.assertEqual(report["exclusions"][0]["reasons"][0]["key"], ("sha", "scenario", "1"))
        self.assertEqual(report["support_after"][0]["case_count"], 0)
        self.assertEqual(report["support_after"][1]["cases_with_candidate_report_by_hazard"]["wind_50kt"], 1)

    def test_multi_hour_overlap_at_internal_hour(self):
        train = case("a", "train", 10, ends=["2026-08-10T06:00:00Z", "2026-08-10T07:00:00Z"])
        cal = case("b", "cal", 10)
        out = manifest([train, cal])
        self.assertEqual(out["excluded_case_count"], 2)
        self.assertEqual({r["reason"] for r in out["exclusions"][0]["reasons"]},
                         {"shared_valid_hours", "forecast_span_buffer"})

    def test_single_partition_group_and_namespaces_do_not_conflict(self):
        a = case("a", "train", 1, group=[("sha", "p", "1")])
        b = case("b", "train", 20, group=[("sha", "p", "1")])
        c = case("c", "cal", 25, group=[("sha", "q", "1"), ("other", "p", "1")])
        self.assertEqual(manifest([a, b, c])["excluded_case_count"], 0)

    def test_forecast_span_boundary(self):
        a = case("a", "train", 10)
        b = case("b", "cal", 12, init="2026-08-12T06:00:00Z", ends=["2026-08-12T07:00:00Z"])
        self.assertEqual(manifest([a, b])["minimum_cross_split_forecast_span_gap_hours"], 48)
        self.assertEqual(manifest([a, b])["excluded_case_count"], 0)
        b["init"] = "2026-08-12T05:00:00Z"
        self.assertEqual(manifest([a, b])["buffer_cross_split_pairs"], 1)

    def test_unassessed_truth_is_null(self):
        a = case("a", "train", 10)
        a["august_matching_window"] = False
        a["candidate_hazards"] = set()
        self.assertIsNone(manifest([a])["support_after"][0]["cases_with_candidate_report_by_hazard"])
