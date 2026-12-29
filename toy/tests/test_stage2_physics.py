import unittest
import numpy as np
from config import PhysicsConfig
from generate import diagnostics
from kinematics import mass2
from config import DetectorConfig
from stage2_physics import (apply_detector_with_merging,generate_sequential_relativistic,
                            generate_structured_direct,merge_particles,sample_relativistic_spectral_masses)


class TestStage2Physics(unittest.TestCase):
    def test_relativistic_width_is_physical(self):
        cfg=PhysicsConfig(gamma_y_over_m_y=.6); m1,m2,d=sample_relativistic_spectral_masses(3000,cfg,np.random.default_rng(1))
        self.assertTrue(np.all(m1>0)); self.assertTrue(np.all(m2>0)); self.assertTrue(np.all(m1+m2<cfg.m_x)); self.assertGreater(d["acceptance"],0); self.assertGreaterEqual(d["acceptance"],d["retained_efficiency"])
    def test_broad_sequential_conserves(self):
        s=generate_sequential_relativistic(1000,PhysicsConfig(gamma_y_over_m_y=.4),np.random.default_rng(2)); d=diagnostics(s)
        self.assertLess(d["max_conservation_abs_gev"],1e-8); self.assertLess(d["max_mass_shell_abs_gev2"],1e-8)
    def test_structured_direct_conserves_without_order_tag(self):
        s=generate_structured_direct(1000,PhysicsConfig(),np.random.default_rng(3)); d=diagnostics(s)
        self.assertLess(d["max_conservation_abs_gev"],1e-8); self.assertGreater(s["structured_sampling"]["acceptance"],0); self.assertGreaterEqual(s["structured_sampling"]["acceptance"],s["structured_sampling"]["retained_efficiency"])
    def test_merge_preserves_total_four_momentum(self):
        p=np.array([[[10.,10.,0.,0.],[10.,9.99,.1,0.],[20.,-20.,0.,0.],[0.,0.,0.,0.]]]); m=np.array([[1,1,1,0]],dtype=bool)
        q,mask,c=merge_particles(p,m,.05); self.assertLess(np.max(np.abs(q.sum(1)-p.sum(1))),1e-12); self.assertEqual(mask.sum(),2); self.assertEqual(c.max(),2)
    def test_detector_merges_before_object_selection(self):
        p=np.array([[[4.,4.,0.,0.],[4.,3.999,.05,0.],[20.,-20.,0.,0.],[20.,0.,20.,0.]]])
        cfg=DetectorConfig(energy_resolution=False,angular_resolution=False,efficiency_effect=False,missing_effect=False,acceptance_cut=False,pt_cut=True,pt_min=5.)
        q,mask,c=apply_detector_with_merging(p,cfg,np.random.default_rng(4),.05)
        self.assertEqual(mask.sum(),3); self.assertEqual(c.max(),2); self.assertGreater(q[0,:,0].max(),7.9)


if __name__=="__main__": unittest.main()
