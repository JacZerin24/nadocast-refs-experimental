import unittest

from scripts.split_guard import split_conflicts

T0 = "2026-08-13T12:00:00+00:00"
T1 = "2026-08-13T13:00:00Z"
G = ("snapshot", "medium", "1")


def case(case_id, split, *ends, groups=()):
    return dict(case_id=case_id, split=split, valid_ends=ends, group_keys=groups)


class SplitGuardTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(split_conflicts([]), dict(shared_valid_hours=[], shared_candidate_groups=[]))

    def test_same_split_ok(self):
        a = case("a", "train", T0, groups=[G])
        self.assertEqual(split_conflicts([a, {**a, "case_id": "b"}]), split_conflicts([]))

    def test_overlap_in_multi_hour_window_and_offset(self):
        out = split_conflicts([case("a", "train", T0, T1), case("b", "test", "2026-08-13T08:00:00-05:00")])
        self.assertEqual(out["shared_valid_hours"][0]["case_ids"], ["a", "b"])
        self.assertFalse(out["shared_candidate_groups"])

    def test_group_only(self):
        out = split_conflicts([case("a", "train", T0, groups=[G]), case("b", "test", T1, groups=[G])])
        self.assertFalse(out["shared_valid_hours"])
        self.assertEqual(out["shared_candidate_groups"][0]["key"], G)

    def test_both_reasons(self):
        out = split_conflicts([case("a", "train", T0, groups=[G]), case("b", "test", T0, groups=[G])])
        self.assertTrue(all(out.values()))

    def test_namespaced_groups(self):
        self.assertEqual(split_conflicts([case("a", "train", T0, groups=[G]), case("b", "test", T1, groups=[("snapshot", "wide", "1")])]), split_conflicts([]))

    def test_invalid_inputs(self):
        for bad in [case("b", "test", "2026-08-13T12:00"), case("b", "test", "2026-08-13T12:30Z"), case("b", "test"), case("b", "test", T1, groups=["bad"])]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                split_conflicts([bad])
        with self.assertRaises(ValueError):
            split_conflicts([case("a", "train", T0), case("a", "test", T1)])
