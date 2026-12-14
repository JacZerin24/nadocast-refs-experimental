from collections import Counter
from pathlib import Path
import json
import subprocess
import sys
import unittest

from scripts.audit_prospective_reserve import audit, make_frame, pair_keys, utc

REG_PATH = Path(__file__).resolve().parents[1] / "docs/prospective-verification-reserve-v1.json"
REG = json.loads(REG_PATH.read_bytes())
AS_OF = utc("2027-05-01T00:00:00Z")


class ReserveTests(unittest.TestCase):
    def test_frame(self):
        frame = list(make_frame(REG))
        counts = Counter((r, b) for r, _, _, _, b in frame)
        bins = ("F01-F12", "F13-F24", "F25-F36")
        self.assertEqual([counts["calibration_reserve", b] for b in bins], [2344, 2320, 2296])
        self.assertEqual([counts["blind_verification_reserve", b] for b in bins], [2920, 2896, 2872])
        self.assertEqual(len({(i, f) for _, i, f, _, _ in frame}), 15648)
        by_end = {}
        for role, init, lead, end, _ in frame:
            self.assertEqual(by_end.setdefault(end, role), role)
            self.assertNotEqual(init.date().isoformat(), "2027-02-28")
        self.assertEqual(frame[-1][1], utc("2027-04-30T18:00:00Z"))
        self.assertEqual(frame[-1][2], 5)
        self.assertLess(frame[-1][3], AS_OF)

    def test_pagination(self):
        init = utc("2027-01-04T00:00:00Z")
        k1, k2 = pair_keys(init, 1)
        k3, k4 = pair_keys(init, 3)
        prefix = "refs.20270104/"
        pages = [
            dict(prefix=prefix, token=None, next_token="x", truncated=True,
                 objects=[dict(key=k1, size=8)]),
            dict(prefix=prefix, token="x", next_token=None, truncated=False,
                 objects=[dict(key=k2, size=10), dict(key=k3, size=1), dict(key=k4, size=0)]),
        ]
        capture = dict(observed_at_utc="2027-01-04T03:00:00Z", pages=pages)
        def first_four(entry, as_of=AS_OF):
            return [r[-1] for r in audit(REG, {"2027-01-04": entry}, as_of)["rows"][:4]]
        self.assertEqual(first_four(capture), ["listed_not_read", "missing_from_listing",
                                               "zero_size_metadata", "listing_before_target_end"])
        self.assertEqual(first_four(dict(capture, pages=pages[:1])), ["listing_error"] * 4)
        wrong = dict(pages[-1], prefix="refs.20270103/")
        self.assertEqual(first_four(dict(capture, pages=[pages[0], wrong])), ["listing_error"] * 4)
        duplicate = dict(pages[-1], objects=[dict(key=k1, size=8)])
        self.assertEqual(first_four(dict(capture, pages=[pages[0], duplicate])), ["listing_error"] * 4)
        before = utc("2027-01-04T01:00:00Z")
        self.assertEqual(first_four(capture, before), ["listing_error"] + ["target_not_ended"] * 3)

    def test_cli_is_reproducible(self):
        script = REG_PATH.parent.parent / "scripts/audit_prospective_reserve.py"
        cmd = [sys.executable, str(script), str(REG_PATH), "--as-of", "2026-12-14T13:00:00Z"]
        first = subprocess.check_output(cmd)
        self.assertEqual(first, subprocess.check_output(cmd))
        value = json.loads(first)
        self.assertFalse(value["payloads_read"])
        self.assertFalse(value["version_checked"])
        self.assertEqual(value["nominal_pairs"], 15648)
        self.assertTrue(all(r[-1] == "target_not_ended" for r in value["rows"]))
