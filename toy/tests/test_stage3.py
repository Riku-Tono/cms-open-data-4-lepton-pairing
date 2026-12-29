import unittest
import numpy as np
from config import PhysicsConfig
from generate import diagnostics,permute_particles
from kinematics import rambo_massless
from stage3_metrics import distribution_distances,event_matching_audit
from stage3_physics import generate_sequential_amplitude,sample_amplitude_masses


class TestStage3(unittest.TestCase):
    def test_amplitude_generator_is_physical(self):
        s=generate_sequential_amplitude(1000,PhysicsConfig(gamma_y_over_m_y=.5),np.random.default_rng(11)); d=diagnostics(s)
        self.assertLess(d["max_conservation_abs_gev"],1e-8); self.assertLess(d["max_mass_shell_abs_gev2"],1e-8)
        self.assertGreater(s["amplitude_sampling"]["phase_acceptance"],0)
    def test_true_matching_rank_at_zero_width(self):
        rng=np.random.default_rng(12); s=permute_particles(generate_sequential_amplitude(500,PhysicsConfig(),rng),rng)
        a=event_matching_audit(s["p4"],np.ones((500,4),bool),150.,s["truth_group"])
        self.assertTrue(np.all(a["truth_rank_chi2"]==1)); self.assertLess(np.mean(a["chi2_entropy"]),.05)
    def test_distances_identity(self):
        x=np.linspace(0,1,100); d=distribution_distances(x,x)
        self.assertAlmostEqual(d["wasserstein1"],0); self.assertAlmostEqual(d["js_divergence"],0); self.assertAlmostEqual(d["overlap_coefficient"],1)
    def test_matching_shapes(self):
        p=rambo_massless(10,4,500.,np.random.default_rng(13)); a=event_matching_audit(p,np.ones((10,4),bool),150.,None)
        self.assertEqual(a["matching_masses"].shape,(10,3,2)); self.assertTrue(np.allclose(a["chi2_probability"].sum(1),1))
    def test_width_aware_entropy_increases(self):
        p=rambo_massless(500,4,500.,np.random.default_rng(14)); mask=np.ones((500,4),bool)
        narrow=event_matching_audit(p,mask,150.,None,width_ratio=0.)
        broad=event_matching_audit(p,mask,150.,None,width_ratio=.6)
        self.assertGreater(np.mean(broad["chi2_entropy"]),np.mean(narrow["chi2_entropy"]))


if __name__=="__main__": unittest.main()
