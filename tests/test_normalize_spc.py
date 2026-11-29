import unittest
from scripts.normalize_spc import normalize

class NormalizeTest(unittest.TestCase):
    def test_cst_rollover_and_duplicates(self):
        r=dict(date="2024-05-01",time="23:30:00",slat="30",slon="-90",mag="2")
        rows,counts=normalize([r,r,dict(r,mag="-9")],"tor")
        self.assertEqual(rows[0]["valid_time"],"2024-05-02T05:30:00+00:00")
        self.assertEqual(counts,{"accepted":2,"rejected":0,"duplicates":1})

        self.assertEqual(rows[1]["magnitude"],-9)
