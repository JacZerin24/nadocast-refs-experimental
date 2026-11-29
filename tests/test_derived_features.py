import unittest
import numpy as np
from scripts.derived_features import lapse_rate,bulk_shear,mixing_ratio,gradient,tendency
class DerivedTest(unittest.TestCase):
    def test_physics(self):
        self.assertAlmostEqual(float(lapse_rate(290,270,1000,4000)),20/3)
        self.assertEqual(float(bulk_shear(0,0,3,4)),5)
        self.assertAlmostEqual(float(mixing_ratio(273.15,1000)),3.825,places=2)
        self.assertEqual(float(tendency(2,8,3)),2)
        dx,dy=gradient(np.tile(np.arange(4)*15000,(4,1)))
        np.testing.assert_allclose(dx,1)
        np.testing.assert_allclose(dy,0)
