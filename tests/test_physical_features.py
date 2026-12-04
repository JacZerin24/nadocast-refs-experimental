import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from physical_features import key,build_plan,apply
class PhysicalFeaturesTest(unittest.TestCase):
    def test_exact_metadata_and_lapse(self):
        schema=[key("TMP","850 mb"),key("TMP","700 mb"),key("HGT","850 mb"),key("HGT","700 mb")]
        x=np.stack([np.full((3,4),v,dtype=np.float32) for v in (285,275,1500,3000)])
        plan=build_plan(schema)
        self.assertEqual([p["name"] for p in plan],["lapse_850_700_K_km"])
        np.testing.assert_allclose(apply(x,schema,plan)[0],10000/1500,rtol=1e-6)
        self.assertEqual(build_plan([k.replace("instant fcst","0-3 hour ave fcst") for k in schema]),[])
    def test_neighborhood_edges(self):
        schema=[key("CAPE","surface")]
        x=np.full((1,4,5),100,dtype=np.float32)
        plan=build_plan(schema)
        for p,v in zip(plan,apply(x,schema,plan)):
            np.testing.assert_allclose(v,100 if p["op"] in ("mean","max") else 0,atol=.05)
