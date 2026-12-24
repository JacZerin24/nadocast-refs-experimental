import unittest
from scripts.spc_product_contract import (TARGETS, PALETTES, HATCH, CATEGORY,
    probability_bin, nested_probabilities, category, require_probability_metadata)


class SPCContractTests(unittest.TestCase):
    def test_targets(self):
        self.assertEqual(tuple(map(len,(TARGETS["tornado"],TARGETS["hail"],TARGETS["wind"]))),(5,4,5))
        self.assertEqual(TARGETS["wind"],("50kt+","56kt+","65kt+","74kt+","83kt+"))

    def test_palette(self):
        self.assertEqual(list(PALETTES["tornado"]),[2,5,10,15,30,45,60])
        self.assertEqual(list(PALETTES["hail"]),[5,15,30,45,60])
        self.assertEqual(list(PALETTES["wind"]),[5,15,30,45,60,75,90])
        self.assertEqual(PALETTES["tornado"][60][0],(16,78,139))
        self.assertEqual(PALETTES["wind"][90][0],(26,255,255))
        self.assertEqual(PALETTES["hail"][15][0],(255,235,127))
        self.assertEqual(HATCH[3][0],"esriSFSDiagonalCross")

    def test_bins(self):
        for hazard, palette in PALETTES.items():
            for threshold in palette:
                self.assertEqual(probability_bin(hazard,threshold/100),threshold)
            self.assertEqual(probability_bin(hazard,0),0)
            self.assertEqual(probability_bin(hazard,1),max(palette))
        for x in (float("nan"),float("inf"),-0.01,1.01,True,15):
            with self.assertRaises(ValueError):
                probability_bin("wind",x)

    def test_nesting(self):
        values=dict(zip(TARGETS["tornado"],[.2,.1,.05,.01,.001]))
        self.assertEqual(nested_probabilities("tornado",values),values)
        values["EF4+"]=.2
        with self.assertRaises(ValueError):
            nested_probabilities("tornado",values)
        del values["EF4+"]
        with self.assertRaises(ValueError):
            nested_probabilities("tornado",values)

    def test_category(self):
        self.assertEqual(category("tornado",.05,2),3)
        self.assertEqual(category("wind",.9,0),3)
        self.assertEqual(category("wind",.45,3),5)
        self.assertEqual(category("hail",.6,2),4)
        self.assertEqual(category("total",.3,0),2)
        for h,p,c in (("hail",.6,3),("wind",.3,3),("tornado",.05,3),("wind",.01,1)):
            with self.assertRaises(ValueError):
                category(h,p,c)

    def test_metadata(self):
        meta=dict(field_kind="calibrated_probability",units="fraction",radius_statute_miles=25,
                  calibration_id="fixture",validation_id="fixture",model_id="fixture",observation_revision="fixture",grid_id="fixture",hazard="tornado",target="EF0+",issue_utc="2026-12-31T18:00Z",valid_start_utc="2027-01-01T00:00Z",
                  valid_end_utc="2027-01-01T01:00Z",window_kind="hourly")
        require_probability_metadata(meta)
        with self.assertRaises(ValueError):
            require_probability_metadata(dict(meta,field_kind="engineering_score"))
        with self.assertRaises(ValueError):
            require_probability_metadata(dict(meta,units="percent"))

        for changes in ({"valid_end_utc":"2027-01-01T02:00Z"},{"issue_utc":"2027-01-01T02:00Z"},
                        {"valid_start_utc":"2027-01-01T00:00"},{"target":"invalid"},
                        {"observation_revision":""},{"window_kind":"spc_matched_outlook"}):
            with self.assertRaises(ValueError):
                require_probability_metadata(dict(meta,**changes))
