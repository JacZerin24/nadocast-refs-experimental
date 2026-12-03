import unittest
from datetime import datetime
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import train_expanded

class SplitTest(unittest.TestCase):
    def test_blocks_and_buffer(self):
        for day,expected in [("2026-08-24","buffer"),("2026-08-25","holdout"),("2026-08-31","holdout"),("2026-09-01","buffer"),("2026-09-03","train"),("2026-10-07","buffer"),("2026-10-08","holdout"),("2026-10-15","buffer")]:
            self.assertEqual(train_expanded.partition(datetime.fromisoformat(day+"T00:00:00+00:00")),expected)
    def test_neighborhood_selection(self):
        schema=["mean:APCP:surface:acc","mean:CAPE:surface:instant","prob:MXUPHL:layer:threshold"]
        self.assertEqual(train_expanded.neighborhood_fields(schema),schema[1:])
