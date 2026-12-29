import unittest
import numpy as np
from kinematics import boost, invariant_mass, mass2, rambo_massless, two_body_decay


class TestKinematics(unittest.TestCase):
    def test_boost_invariants_total_and_inverse(self):
        rng = np.random.default_rng(11)
        p = rambo_massless(200, 4, 500.0, rng)
        beta = np.array([0.3, -0.2, 0.1])
        boosted = boost(p, beta)
        self.assertLess(np.max(np.abs(mass2(boosted)-mass2(p))), 1e-8)
        self.assertLess(np.max(np.abs(boost(boosted, -beta)-p)), 2e-10)
        self.assertLess(np.max(np.abs(boost(p.sum(1), beta)-boosted.sum(1))), 2e-10)

    def test_rambo_conservation_and_shell(self):
        p = rambo_massless(1000, 4, 500.0, np.random.default_rng(12))
        target = np.tile([500.0, 0, 0, 0], (len(p), 1))
        self.assertLess(np.max(np.abs(p.sum(1)-target)), 2e-10)
        self.assertLess(np.max(np.abs(mass2(p))), 1e-8)

    def test_two_body(self):
        rng = np.random.default_rng(13)
        parent = np.tile([500.0, 0, 0, 0], (1000, 1))
        y1, y2 = two_body_decay(parent, 150.0, 150.0, rng)
        self.assertLess(np.max(np.abs(y1+y2-parent)), 1e-10)
        self.assertLess(np.max(np.abs(invariant_mass(y1)-150.0)), 1e-10)
        self.assertLess(np.max(np.abs(invariant_mass(y2)-150.0)), 1e-10)


if __name__ == "__main__": unittest.main()
