import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from flow_features import upstream,same_cycle_tendency,spatial_plan
from physical_features import key
class FlowTest(unittest.TestCase):
    def test_eastward_flow(self):
        f=np.tile(np.arange(6,dtype=np.float32),(5,1))
        a=upstream(f,np.ones_like(f)*10,np.zeros_like(f),15)
        self.assertTrue(np.isnan(a[:,0]).all())
        np.testing.assert_allclose(a[:,1:],f[:,:-1])
        self.assertTrue(np.isnan(upstream(f,np.zeros_like(f),np.zeros_like(f),15)).all())
    def test_tendency(self):
        a=np.ones((3,4))
        np.testing.assert_allclose(same_cycle_tendency(a,a+6,"a","a",3,6),2)
        with self.assertRaises(ValueError): same_cycle_tendency(a,a,"a","b",3,6)
    def test_exact_schema(self):
        self.assertEqual(len(spatial_plan([key("UGRD","700 mb"),key("VGRD","700 mb"),key("CAPE","90-0 mb above ground")])),3)
