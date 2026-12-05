import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from build_trend_viewer import region_mask,stats,encoded
import base64
class TrendTest(unittest.TestCase):
    def test_regional_peak_and_encoding(self):
        lat=np.array([[30,30],[31,31]],dtype=np.float32)
        lon=np.array([[-91,-89],[-91,-89]],dtype=np.float32)
        a=np.array([[.1,.9],[.3,.4]],dtype=np.float32)
        mask=region_mask(lat,lon,[-92,-90,28,32])
        m=stats(a,lat,lon,mask)
        self.assertEqual(m["cells"],2)
        self.assertEqual(m["peak_lon"],-91)
        self.assertEqual(m["peak_lat"],31)
        self.assertAlmostEqual(m["max"],.3,places=6)
        np.testing.assert_array_equal(np.frombuffer(base64.b64decode(encoded(a)),dtype="<f4").reshape(a.shape),a)
