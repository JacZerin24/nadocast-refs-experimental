import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from infer_engineering import lead_group,feature_matrix
from physical_features import key

class InferenceTest(unittest.TestCase):
    def test_lead_groups(self):
        self.assertEqual([lead_group(x) for x in (1,12,13,24,25,36)],["lead1","lead1","lead2","lead2","lead3","lead3"])
        for x in (0,37):
            with self.assertRaises(ValueError): lead_group(x)
    def test_feature_order_and_missing(self):
        fields=[dict(source="refs.t00z.mean.f06.conus.15km.grib2",inventory="1:0:d=2026120300:CAPE:surface:6 hour fcst:wt ens mean"),dict(source="refs.t00z.mean.f06.conus.15km.grib2",inventory="2:100:d=2026120300:TMP:2 m above ground:6 hour fcst:wt ens mean")]
        schema=[key("TMP","2 m above ground"),key("CAPE","surface")]
        meta=dict(schema=schema,physical_plan=[],features=3)
        x=np.stack([np.full((2,3),100),np.full((2,3),290)]).astype(np.float32)
        result=feature_matrix(x,fields,meta,6)
        np.testing.assert_array_equal(result,np.tile([290,100,6],(6,1)))
        with self.assertRaises(ValueError): feature_matrix(x[:1],fields[:1],meta,6)
