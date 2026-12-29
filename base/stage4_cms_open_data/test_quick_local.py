"""Communication-free tests for Stage 4 quick reconstruction."""

from __future__ import annotations

import math
import unittest

import awkward as ak

from config import deterministic_strata
from quick_physics import (
    independent_m4l_from_matching,
    lepton_key,
    reconstruct_channel,
)
from run_quick import object_masks


def lepton(flavor: str, source_index: int, pt: float, phi: float, charge: int):
    return {
        "flavor": flavor,
        "source_index": source_index,
        "pt": pt,
        "eta": 0.0,
        "phi": phi,
        "mass": 0.0,
        "charge": charge,
    }


class QuickPhysicsTests(unittest.TestCase):
    def setUp(self):
        self.muons = [
            lepton("mu", 0, 45.0, 0.0, +1),
            lepton("mu", 1, 45.0, math.pi, -1),
            lepton("mu", 2, 30.0, math.pi / 2.0, +1),
            lepton("mu", 3, 30.0, -math.pi / 2.0, -1),
        ]

    def test_fixed_strata(self):
        self.assertEqual(
            deterministic_strata(299_973),
            ((0, 25_000), (74_993, 99_993), (149_986, 174_986), (224_979, 249_979)),
        )

    def test_four_muon_pairings_and_order_invariance(self):
        first = reconstruct_channel(self.muons, [], "4mu")["candidate"]
        second = reconstruct_channel(list(reversed(self.muons)), [], "4mu")["candidate"]
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertEqual(len(first["matchings"]), 2)
        self.assertAlmostEqual(first["m4l"], second["m4l"], places=12)
        self.assertAlmostEqual(
            first["primary_matching"]["mZ1"],
            second["primary_matching"]["mZ1"],
            places=12,
        )
        self.assertAlmostEqual(first["m4l"], independent_m4l_from_matching(first), places=12)
        self.assertLessEqual(first["matching_entropy"], math.log(2.0) + 1e-12)
        for matching in first["matchings"]:
            used = list(matching["z1_pair"]) + list(matching["z2_pair"])
            self.assertEqual(len(used), 4)
            self.assertEqual(len(set(used)), 4)

    def test_two_e_two_mu_has_one_matching_and_zero_entropy(self):
        muons = self.muons[:2]
        electrons = [
            lepton("e", 0, 30.0, math.pi / 2.0, +1),
            lepton("e", 1, 30.0, -math.pi / 2.0, -1),
        ]
        candidate = reconstruct_channel(muons, electrons, "2e2mu")["candidate"]
        self.assertIsNotNone(candidate)
        self.assertEqual(len(candidate["matchings"]), 1)
        self.assertEqual(candidate["matching_entropy"], 0.0)
        self.assertIsNone(candidate["best_second_z1_distance_gap"])

    def test_object_mask_rejects_zero_error(self):
        arrays = ak.Array(
            {
                "Muon_pt": [[25.0, 25.0]], "Muon_eta": [[0.1, 0.1]],
                "Muon_pfRelIso04_all": [[0.1, 0.1]], "Muon_dxy": [[0.01, 0.01]],
                "Muon_dxyErr": [[0.01, 0.0]], "Muon_dz": [[0.01, 0.01]],
                "Muon_dzErr": [[0.01, 0.01]],
                "Electron_pt": [[]], "Electron_eta": [[]],
                "Electron_pfRelIso03_all": [[]], "Electron_dxy": [[]],
                "Electron_dxyErr": [[]], "Electron_dz": [[]], "Electron_dzErr": [[]],
            }
        )
        muon_mask, electron_mask = object_masks(arrays)
        self.assertEqual(ak.to_list(muon_mask), [[True, False]])
        self.assertEqual(ak.to_list(electron_mask), [[]])

    def test_lepton_keys_are_unique(self):
        self.assertEqual(len({lepton_key(item) for item in self.muons}), 4)


if __name__ == "__main__":
    unittest.main()
