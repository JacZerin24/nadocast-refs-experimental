import unittest
from scripts.ncei_tornado_audit import parse

class RatedTornadoTest(unittest.TestCase):
    def test_standard_time_and_rating(self):
        row=dict(CZ_TIMEZONE="CST-6",BEGIN_TIME="2330",BEGIN_YEARMONTH="202608",BEGIN_DAY="20",BEGIN_LAT="30",BEGIN_LON="-90",TOR_F_SCALE="EF2",EVENT_ID="1",EPISODE_ID="2")
        result=parse(row)
        self.assertEqual(result["valid_time"],"2026-08-21T05:30:00+00:00")
        self.assertEqual(result["magnitude"],2)
        row["TOR_F_SCALE"]="EFU"
        self.assertEqual(parse(row)["magnitude"],-9)
    def test_unknown_timezone_rejected(self):
        with self.assertRaises(ValueError): parse({"CZ_TIMEZONE":"CST"})
