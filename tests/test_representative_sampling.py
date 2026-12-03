import sys,unittest
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from representative_sampling import split,select
class SamplingTest(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(split(datetime.fromisoformat("2026-09-28T23:00:00+00:00")),"train")
        self.assertIsNone(split(datetime.fromisoformat("2026-09-29T00:00:00+00:00")))
        self.assertEqual(split(datetime.fromisoformat("2026-10-03T00:00:00+00:00")),"calibration")
        self.assertEqual(split(datetime.fromisoformat("2026-11-03T00:00:00+00:00")),"verification")
    def test_nested_reproducible_sample(self):
        g={(p,b):[dict(key=f"{p}-{b}-{i}") for i in range(100)] for p in ("train","calibration","verification") for b in (1,2,3)}
        full,pilot,strata=select(g)
        self.assertEqual((len(full),len(pilot)),(250,27))
        self.assertEqual((full,pilot,strata),select(g))
        self.assertEqual(len({r["key"] for r in full}),250)
        self.assertTrue(all(r in full for r in pilot))
        self.assertTrue(all(r["pilot_inclusion"]==.03 for r in pilot))
