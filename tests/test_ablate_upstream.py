import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ablate_upstream import partitions
class AblationTest(unittest.TestCase):
    def test_boundary_buffer_and_repeated_valid_time(self):
        rows=[dict(id=i,end=t) for i,t in enumerate(("2026-08-25T23:00:00+00:00","2026-08-26T00:00:00+00:00","2026-08-28T00:00:00+00:00","2026-08-28T00:00:00+00:00","2026-09-12T00:00:00+00:00","2026-09-14T00:00:00+00:00"))]
        tr,dv,buf=partitions(rows,1)
        self.assertEqual([r["id"] for r in tr],[0,5])
        self.assertEqual([r["id"] for r in dv],[2,3])
        self.assertEqual([r["id"] for r in buf],[1,4])
        self.assertFalse({r["end"] for r in tr}&{r["end"] for r in dv})
