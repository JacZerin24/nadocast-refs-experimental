import sys,unittest
from datetime import datetime,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_representative import prefix_plan,summarize,HAZARDS
from representative_sampling import select
class RepresentativeAuditTest(unittest.TestCase):
    def test_nested_prefix_and_weights(self):
        groups={}
        for part,day in (("train","2026-09-01"),("calibration","2026-10-15"),("verification","2026-11-15")):
            for b in (1,2,3):
                groups[part,b]=[]
                for i in range(100):
                    end=datetime.fromisoformat(day+"T00:00:00+00:00")+timedelta(hours=i)
                    lead=12*(b-1)+1
                    groups[part,b].append(dict(init=(end-timedelta(hours=lead)).isoformat(),end=end.isoformat(),lead=lead,split=part,lead_bin=b))
        full,pilot,_=select(groups)
        first=prefix_plan(full,3);second=prefix_plan(full,6)
        self.assertEqual({r["id"] for r in first},{r["id"] for r in pilot})
        self.assertEqual(len(second),54)
        self.assertTrue({r["id"] for r in first}<{r["id"] for r in second})
        self.assertTrue(all(abs(r["inclusion"]-.06)<1e-12 for r in second))
    def test_weighted_support(self):
        rows=[]
        for part in ("train","calibration","verification"):
            for b in (1,2,3):
                for i in range(2):
                    rows.append(dict(split=part,lead_bin=b,end=f"{part}-{b}-{i}",fields=["mean:CAPE:surface:instant"],positive=[i]*6,valid=[10]*6,inclusion=.1 if i==0 else .2))
        r=summarize(rows,{})
        self.assertAlmostEqual(r["partitions"]["train"]["weighted_report_prevalence"]["tor"],1/30)
        self.assertEqual(r["partitions"]["train"]["positive_hours"]["tor"],3)
        self.assertEqual(r["training_schema_counts"],{"1":1,"2":1,"3":1})
