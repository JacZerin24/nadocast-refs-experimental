import unittest
from datetime import date
from scripts.preliminary_spc import parse
class PreliminaryTest(unittest.TestCase):
    def test_rollover(self):
        raw=b"Time,Size,Lat,Lon\n0130,200,30,-90\n"
        r=parse(raw,date(2026,11,27),"hail")[0]
        self.assertEqual(r["valid_time"],"2026-11-28T01:30:00+00:00")
        self.assertEqual(r["magnitude"],2)
