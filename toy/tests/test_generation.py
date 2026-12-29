import unittest
import numpy as np
from config import PhysicsConfig
from generate import diagnostics, generate_direct, generate_sequential
from kinematics import invariant_mass


class TestGeneration(unittest.TestCase):
    def test_both_generators_physical(self):
        for fn in (generate_direct, generate_sequential):
            s = fn(2000, PhysicsConfig(), np.random.default_rng(21))
            d = diagnostics(s)
            self.assertLess(d["max_conservation_abs_gev"], 2e-10)
            self.assertLess(d["max_mass_shell_abs_gev2"], 1e-8)

    def test_truth_pairs_peak_for_sequential(self):
        s = generate_sequential(2000, PhysicsConfig(), np.random.default_rng(22))
        m12 = invariant_mass(s["p4"][:, 0]+s["p4"][:, 1])
        m34 = invariant_mass(s["p4"][:, 2]+s["p4"][:, 3])
        self.assertLess(np.max(np.abs(m12-150.0)), 2e-10)
        self.assertLess(np.max(np.abs(m34-150.0)), 2e-10)


if __name__ == "__main__": unittest.main()
