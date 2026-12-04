import sys,unittest
from pathlib import Path
from datetime import datetime,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from select_lead_gaps import select

class LeadGapTest(unittest.TestCase):
    def test_matched_hours_and_training_only(self):
        rows=[]
        for date in ("2026-08-20","2026-08-21","2026-08-22","2026-08-23","2026-10-15"):
            end=datetime.fromisoformat(date+"T18:00:00+00:00")
            rows.append(dict(init=(end-timedelta(hours=18)).isoformat(),end=end.isoformat(),lead=18,bin=2,positive=[10,0,8,3,9,4]))
        days={ (datetime.fromisoformat(r["end"])-timedelta(hours=h)).date().isoformat() for r in rows for h in range(1,37)}
        archive=[dict(date=d,cycles={c:{"paired":list(range(1,37))} for c in ("00","06","12","18")}) for d in days]
        chosen=select({"training_samples":rows},archive)
        self.assertEqual(len(chosen),8)
        self.assertEqual(len({(r["init"],r["lead"]) for r in chosen}),8)
        self.assertTrue(all(r["end"].startswith("2026-08") for r in chosen))
        for r in chosen:
            self.assertEqual(datetime.fromisoformat(r["init"])+timedelta(hours=r["lead"]),datetime.fromisoformat(r["end"]))
            self.assertIn(r["bin"],(1,3))
        self.assertEqual(len({r["end"][:10] for r in chosen if r["bin"]==3}),4)
        self.assertEqual(chosen,select({"training_samples":rows},archive))

    def test_no_archive_pairs(self):
        with self.assertRaises(ValueError):
            select({"training_samples":[]},[])
