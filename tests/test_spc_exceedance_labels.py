import unittest
from scripts.spc_exceedance_labels import label_hazard,label_cell,union_windows
from scripts.spc_product_contract import TARGETS


class LabelTests(unittest.TestCase):
    def test_exact_thresholds(self):
        self.assertEqual(list(label_hazard("tornado",[3],True).values()),[1,1,1,1,0])
        self.assertEqual(list(label_hazard("hail",[1.5],True).values()),[1,1,0,0])
        self.assertEqual(list(label_hazard("wind",[74],True).values()),[1,1,1,1,0])

    def test_unknown_intensity(self):
        self.assertEqual(list(label_hazard("tornado",[None],True).values()),[1,None,None,None,None])
        self.assertEqual(list(label_hazard("hail",[2,None],True).values()),[1,1,1,None])
        self.assertEqual(list(label_hazard("wind",[None],True).values()),[None]*5)

    def test_coverage(self):
        self.assertEqual(list(label_hazard("wind",[90],False).values()),[None]*5)
        self.assertEqual(list(label_hazard("hail",[],True).values()),[0]*4)

    def test_union(self):
        matched={"tornado":[],"hail":[2],"wind":[]}
        covered={"tornado":False,"hail":True,"wind":True}
        a=label_cell(matched,covered)
        self.assertEqual(a["total"],{"severe":1,"significant_severe":1})
        matched["hail"]=[]
        b=label_cell(matched,covered)
        self.assertEqual(b["total"],{"severe":None,"significant_severe":None})
        self.assertEqual(union_windows([a,b]),a)
        self.assertEqual(sum(map(len,a.values())),16)

    def test_invalid(self):
        for value in (-1,float("nan"),True,6,1.5):
            with self.assertRaises(ValueError):
                label_hazard("tornado",[value],True)
        with self.assertRaises(ValueError):
            union_windows([])
