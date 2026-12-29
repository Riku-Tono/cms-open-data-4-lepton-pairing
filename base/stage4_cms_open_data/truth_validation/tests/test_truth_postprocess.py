import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import uproot

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from truth_postprocess import LEPTON_FIELDS, analyze_event, run, valid_ossf_matchings


def row(index, particle_type, charge, pt, eta, phi, z_index):
    return {
        "run": 1,
        "luminosityBlock": 2,
        "event": 3,
        "reco_type": particle_type,
        "reco_index": index,
        "reco_charge": charge,
        "reco_pt": pt,
        "reco_eta": eta,
        "reco_phi": phi,
        "reco_mass": 0.000511 if particle_type == 11 else 0.105658,
        "gen_index": 100 + index,
        "gen_pdg_id": particle_type if charge < 0 else -particle_type,
        "z_index": z_index,
        "higgs_index": 9,
        "match_delta_r": 0.01,
    }


class TruthPostprocessTests(unittest.TestCase):
    def test_four_e_has_two_ossf_matchings_and_one_truth(self):
        rows = [
            row(0, 11, -1, 45.0, 0.0, 0.0, 10),
            row(1, 11, +1, 45.0, 0.0, math.pi, 10),
            row(2, 11, -1, 30.0, 1.0, 1.0, 20),
            row(3, 11, +1, 30.0, -1.0, 1.0 + math.pi, 20),
        ]
        self.assertEqual(len(valid_ossf_matchings(rows)), 2)
        event, matchings, exclusion = analyze_event(rows)
        self.assertIsNone(exclusion)
        self.assertEqual(event["channel"], "4e")
        self.assertEqual(event["truth_matching_count"], 1)
        self.assertEqual(sum(m["is_truth"] for m in matchings), 1)
        self.assertGreaterEqual(event["matching_entropy"], 0.0)
        self.assertLessEqual(event["matching_entropy"], math.log(2.0) + 1e-12)

    def test_two_e_two_mu_has_one_ossf_matching(self):
        rows = [
            row(0, 11, -1, 40.0, 0.0, 0.0, 10),
            row(1, 11, +1, 40.0, 0.0, math.pi, 10),
            row(2, 13, -1, 30.0, 0.5, 1.0, 20),
            row(3, 13, +1, 30.0, -0.5, 1.0 + math.pi, 20),
        ]
        self.assertEqual(len(valid_ossf_matchings(rows)), 1)
        event, matchings, exclusion = analyze_event(rows)
        self.assertIsNone(exclusion)
        self.assertEqual(event["channel"], "2e2mu")
        self.assertEqual(event["valid_matching_count"], 1)
        self.assertEqual(event["best_is_truth"], 1)
        self.assertEqual(event["matching_entropy"], 0.0)
        self.assertEqual(len(matchings), 1)

    def test_rejects_wrong_z_multiplicity(self):
        rows = [
            row(0, 11, -1, 40.0, 0.0, 0.0, 10),
            row(1, 11, +1, 40.0, 0.0, math.pi, 10),
            row(2, 11, -1, 30.0, 0.5, 1.0, 10),
            row(3, 11, +1, 30.0, -0.5, 1.0 + math.pi, 20),
        ]
        event, matchings, exclusion = analyze_event(rows)
        self.assertIsNone(event)
        self.assertEqual(matchings, [])
        self.assertEqual(exclusion, "not_two_z_ancestors_with_two_leptons_each")

    def test_root_to_csv_integration(self):
        rows = [
            row(0, 11, -1, 45.0, 0.0, 0.0, 10),
            row(1, 11, +1, 45.0, 0.0, math.pi, 10),
            row(2, 11, -1, 30.0, 1.0, 1.0, 20),
            row(3, 11, +1, 30.0, -1.0, 1.0 + math.pi, 20),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root_path = Path(temporary) / "synthetic.root"
            output_dir = Path(temporary) / "out"
            branches = {
                field: np.asarray([item[field] for item in rows])
                for field in LEPTON_FIELDS
            }
            with uproot.recreate(root_path) as output:
                output["truth/truthLeptons"] = branches
                output["truth/eventSummary"] = {
                    "run": np.asarray([1], dtype=np.uint32),
                    "luminosityBlock": np.asarray([2], dtype=np.uint32),
                    "event": np.asarray([3], dtype=np.uint64),
                    "n_gen_target_leptons": np.asarray([4], dtype=np.int32),
                    "n_reco_baseline_leptons": np.asarray([4], dtype=np.int32),
                    "n_matched_leptons": np.asarray([4], dtype=np.int32),
                    "n_unique_z": np.asarray([2], dtype=np.int32),
                }
            summary = run(
                root_path,
                output_dir,
                "truth/truthLeptons",
                "truth/eventSummary",
            )
            self.assertEqual(summary["status"], "success")
            self.assertEqual(summary["input_events_processed"], 1)
            self.assertEqual(summary["eligible_four_lepton_events"], 1)
            self.assertEqual(summary["channel_counts"], {"4e": 1})
            self.assertTrue((output_dir / "truth_summary.json").is_file())
            self.assertTrue(all(summary["output_sha256"].values()))


if __name__ == "__main__":
    unittest.main()
