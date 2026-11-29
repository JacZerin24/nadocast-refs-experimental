import unittest
import numpy as np
from scripts.feature_engine import disk,neighborhood_mean

class FeatureTest(unittest.TestCase):
    def test_constant_edges(self):
        x=np.ones((9,9),dtype=np.float32)*7
        np.testing.assert_allclose(neighborhood_mean(x,40),x)
    def test_missing(self):
        x=np.ones((9,9),dtype=np.float32)
        x[4,4]=np.nan
        np.testing.assert_allclose(neighborhood_mean(x,40),1)
    def test_disk(self):
        self.assertEqual(disk(15).sum(),5)
