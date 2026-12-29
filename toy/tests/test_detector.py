import unittest
import numpy as np
from config import DetectorConfig
from detector import apply_detector
from kinematics import mass2,rambo_massless


class TestDetector(unittest.TestCase):
    def test_reconstructed_particles_remain_massless(self):
        p=rambo_massless(500,4,500.,np.random.default_rng(31))
        q,mask=apply_detector(p,DetectorConfig(acceptance_cut=False,pt_cut=False,efficiency_effect=False,missing_effect=False),np.random.default_rng(32))
        self.assertTrue(mask.all()); self.assertLess(np.max(np.abs(mass2(q))),1e-8)


if __name__=="__main__": unittest.main()
