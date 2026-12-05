import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from benchmark_native import PROXIES,UH,SRH,WIND
from feature_schema import keys

class NativeBenchmarkTest(unittest.TestCase):
    def test_exact_metadata(self):
        fields=[dict(source="refs.t00z.prob.f06.conus.15km.grib2",inventory="1:0:d=2026120300:MXUPHL:5000-2000 m above ground:6 hour fcst:prob >25:prob fcst 0/14:Neighborhood Probability")]
        self.assertEqual(keys(fields),[UH])
        self.assertNotEqual(UH,UH.replace(":Neighborhood Probability",""))
        self.assertEqual(PROXIES["tor"]["srh200"],SRH)
        self.assertEqual(PROXIES["wind"]["wind20p6_neighborhood"],WIND)
        self.assertNotIn("sig_tor",PROXIES)
