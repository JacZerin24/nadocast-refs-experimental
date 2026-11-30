import unittest
import numpy as np
from scripts.feature_schema import keys,align
class SchemaTest(unittest.TestCase):
    def test_alignment(self):
        a={"source":"refs.t12z.mean.f01.conus.15km.grib2","inventory":"1:0:d=2026091512:CAPE:surface:1 hour fcst"}
        b={"source":"refs.t12z.mean.f12.conus.15km.grib2","inventory":"2:100:d=2026091512:CAPE:surface:12 hour fcst"}
        self.assertEqual(keys([a]),keys([b]))
        x=align(np.ones((1,2,2)),[b],keys([a])+["missing"])
        self.assertTrue(np.isnan(x[1]).all())
    def test_windows_preserved(self):
        a={"source":"refs.t12z.prob.f12.conus.15km.grib2","inventory":"1:0:d=2026091512:APCP:surface:0-12 hour acc fcst"}
        b=dict(a,inventory=a["inventory"].replace("0-12","6-12"))
        self.assertNotEqual(keys([a]),keys([b]))
