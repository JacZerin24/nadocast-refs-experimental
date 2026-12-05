import unittest,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_flow_live import metrics,TEMPORAL_FIELDS
class AuditTest(unittest.TestCase):
    def test_missing_and_ranges(self):
        m=metrics(np.array([0.,1.,2.,np.nan]))
        self.assertEqual((m["finite"],m["missing"],m["mean"]),(3,1,1.))
        for a in ([np.nan],[1,np.inf]):
            with self.assertRaises(ValueError): metrics(np.array(a))
    def test_instantaneous_fields(self):
        self.assertEqual(len(TEMPORAL_FIELDS),8)
        self.assertTrue(all(":instant fcst:wt ens mean" in k for k in TEMPORAL_FIELDS))
