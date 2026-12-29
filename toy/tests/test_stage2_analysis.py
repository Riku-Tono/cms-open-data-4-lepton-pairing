import unittest
import numpy as np
from stage2_analysis import bootstrap_summary,retarget_assumed_mass
from features import build_features
from kinematics import rambo_massless


class TestStage2Analysis(unittest.TestCase):
    def test_retarget_changes_only_explicit_assumed_mass_feature(self):
        p=rambo_massless(20,4,500.,np.random.default_rng(7)); mask=np.ones((20,4),dtype=bool)
        X,names=build_features(p,mask,150.); Y=retarget_assumed_mass(X,names,p,100.)
        changed=np.flatnonzero(np.any(X!=Y,axis=0)); self.assertEqual(changed.tolist(),[names.index("target_pair_chi2")])
    def test_bootstrap_summary_is_seeded(self):
        a=bootstrap_summary([.4,.5,.6],9,100); b=bootstrap_summary([.4,.5,.6],9,100)
        self.assertEqual(a,b); self.assertAlmostEqual(a["mean_auc"],.5)


if __name__=="__main__": unittest.main()
