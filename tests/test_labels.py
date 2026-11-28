import unittest
import numpy as np
from scripts.label_events import labels, utc

class LabelsTest(unittest.TestCase):
    def test_radius_time_and_severity(self):
        lat = np.array([[30.,30.,30.]])
        lon = np.array([[-90.,-89.7,-89.]])
        reports = [dict(valid_time="2026-05-01T12:30:00Z",lat=30,lon=-90,hazard="tor",magnitude=2),
                   dict(valid_time="2026-05-01T13:00:00Z",lat=30,lon=-90,hazard="hail",magnitude=2)]
        y = labels(lat,lon,reports,utc("2026-05-01T13:00:00Z"))
        np.testing.assert_array_equal(y[0,0],[1,1,0])
        np.testing.assert_array_equal(y[1,0],[1,1,0])
        self.assertEqual(y[2:].sum(),0)
