import unittest
import numpy as np
from features import build_features
from models import split_indices


class TestNoLeakage(unittest.TestCase):
    def test_split_disjoint_and_ratio(self):
        y=np.r_[np.zeros(1000,dtype=int),np.ones(1000,dtype=int)]; s=split_indices(y,3)
        self.assertEqual((len(s["train"]),len(s["validation"]),len(s["test"])),(1200,400,400))
        self.assertFalse(set(s["train"]) & set(s["test"])); self.assertFalse(set(s["train"]) & set(s["validation"]))
    def test_truth_not_feature_input(self):
        p=np.zeros((2,4,4)); mask=np.zeros((2,4),dtype=bool); _,names=build_features(p,mask,150.)
        self.assertFalse(any(any(x in n.lower() for x in ("truth","history","hypothesis","label")) for n in names))


if __name__=="__main__": unittest.main()
