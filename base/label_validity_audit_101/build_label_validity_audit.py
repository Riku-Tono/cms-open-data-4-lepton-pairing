from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def event_key(row: pd.Series | dict[str, object]) -> tuple[int, int, int]:
    return int(row["run"]), int(row["luminosityBlock"]), int(row["event"])


def pair_indices_for_z(rows: pd.DataFrame) -> str:
    groups: list[str] = []
    for _, group in rows.groupby("z_index", sort=True):
        positions = sorted(int(value) for value in group["row_position"])
        groups.append("-".join(str(value) for value in positions))
    return "|".join(groups)


def exact_pattern(values: pd.Series) -> str:
    return ",".join(str(int(value)) for value in sorted(values.unique()))


def build_tables(
    events: pd.DataFrame,
    leptons: pd.DataFrame,
    atlas_events: pd.DataFrame,
    failures: pd.DataFrame,
    top10: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    same_flavour = events[events.channel.isin(["4e", "4mu"])].copy()
    failure_ids = set(int(value) for value in failures.event)
    same_flavour["failure"] = same_flavour.event.astype(int).isin(failure_ids).astype(int)

    grouped_leptons: dict[tuple[int, int, int], pd.DataFrame] = {}
    for key, group in leptons.groupby(["run", "luminosityBlock", "event"], sort=False):
        ordered = group.sort_values(["reco_type", "reco_index"]).copy().reset_index(drop=True)
        ordered["row_position"] = range(len(ordered))
        grouped_leptons[tuple(int(value) for value in key)] = ordered

    structural_rows: list[dict[str, object]] = []
    for _, row in same_flavour.iterrows():
        key = event_key(row)
        group = grouped_leptons[key]
        charge_consistent = (
            ((group.gen_pdg_id > 0) & (group.reco_charge == -1))
            | ((group.gen_pdg_id < 0) & (group.reco_charge == 1))
        )
        z_counts = group.groupby("z_index").size().sort_index()
        structural_rows.append(
            {
                "run": key[0],
                "luminosityBlock": key[1],
                "event": key[2],
                "channel": row.channel,
                "failure": int(row.failure),
                "stored_z_indices": exact_pattern(group.z_index),
                "stored_higgs_indices": exact_pattern(group.higgs_index),
                "stored_z_group_sizes": ",".join(str(int(value)) for value in z_counts),
                "stored_z_pairing_positions": pair_indices_for_z(group),
                "unique_gen_indices": int(group.gen_index.nunique()),
                "reco_gen_charge_consistent_count": int(charge_consistent.sum()),
                "max_reco_gen_delta_r": float(group.match_delta_r.max()),
                "all_mother_count_saved": False,
                "z_status_saved": False,
                "z_four_momentum_saved": False,
                "gen_lepton_four_momentum_saved": False,
            }
        )
    structural = pd.DataFrame(structural_rows)

    atlas_lookup = atlas_events.set_index(["run", "luminosityBlock", "event"])
    top_rows: list[dict[str, object]] = []
    top_leptons: list[dict[str, object]] = []
    for _, top in top10.iterrows():
        key = event_key(top)
        group = grouped_leptons[key]
        atlas = atlas_lookup.loc[key]
        top_rows.append(
            {
                "run": key[0],
                "luminosityBlock": key[1],
                "event": key[2],
                "channel": top.channel,
                "stored_z_indices": exact_pattern(group.z_index),
                "stored_higgs_indices": exact_pattern(group.higgs_index),
                "legacy_truth_pairing": atlas.truth_pairing,
                "mass_rule_chosen_pairing": atlas.chosen_pairing,
                "legacy_truth_mz1_gev": float(atlas.truth_mz1_gev),
                "legacy_truth_mz2_gev": float(atlas.truth_mz2_gev),
                "chosen_mz1_gev": float(atlas.chosen_mz1_gev),
                "chosen_mz2_gev": float(atlas.chosen_mz2_gev),
                "best_second_z1_distance_gap_gev": float(atlas.z1_distance_gap_gev),
                "why_not_near_91_from_saved_data": (
                    "Legacy truth is defined only by equal stored z_index; both masses of that grouping "
                    "are far from 91.2 GeV while a cross-pair is nearer. The reason those z_index values "
                    "were assigned cannot be recovered from saved branches."
                ),
                "current_primary_class": "D",
            }
        )
        for _, lepton in group.iterrows():
            top_leptons.append(
                {
                    "run": key[0],
                    "luminosityBlock": key[1],
                    "event": key[2],
                    "row_position": int(lepton.row_position),
                    "reco_type": int(lepton.reco_type),
                    "reco_index": int(lepton.reco_index),
                    "reco_charge": int(lepton.reco_charge),
                    "reco_pt": float(lepton.reco_pt),
                    "reco_eta": float(lepton.reco_eta),
                    "reco_phi": float(lepton.reco_phi),
                    "reco_mass": float(lepton.reco_mass),
                    "gen_index": int(lepton.gen_index),
                    "gen_pdg_id": int(lepton.gen_pdg_id),
                    "stored_z_index_from_mother0": int(lepton.z_index),
                    "stored_higgs_index_from_mother0": int(lepton.higgs_index),
                    "match_delta_r": float(lepton.match_delta_r),
                    "direct_mother_indices_saved": False,
                    "all_ancestor_indices_saved": False,
                }
            )
    return structural, pd.DataFrame(top_rows), pd.DataFrame(top_leptons)


def write_report(
    output: Path,
    structural: pd.DataFrame,
    top: pd.DataFrame,
    root_bytes: int,
    code_hashes: dict[str, str],
) -> None:
    failures = structural[structural.failure == 1]
    same = structural
    all_pattern = int(((same.stored_z_indices == "8,9") & (same.stored_higgs_indices == "6")).sum())
    failure_pattern = int(((failures.stored_z_indices == "8,9") & (failures.stored_higgs_indices == "6")).sum())
    charge_bad = int((failures.reco_gen_charge_consistent_count != 4).sum())
    unique_bad = int((failures.unique_gen_indices != 4).sum())
    max_dr = float(failures.max_reco_gen_delta_r.max())

    lines = [
        "# Initial audit of generator-ancestry labels for 101 events",
        "",
        "## Conclusion",
        "",
        "The original saved files alone could not establish whether the ancestry labels were valid for any of the 42 mismatches. The initial exclusive classification was **D=42, A=0, B=0, C=0**. The files lacked the mother graph, Z status and generator/Z four-momenta needed for individual assignment to A, B or C. These explanations remained open.",
        "",
        "As overlapping flags, B remained possible in all 42 mismatches and the conceptual limitation in C applied to all 101 same-flavour events. No event qualified as a confirmed physical error of the pairing rule (A) before auditing the label.",
        "",
        "## 1. How the analysis constructs reference labels",
        "",
        "1. `TruthPairingAnalyzer.cc:202-206` selects only status-1 generator electrons and muons.",
        "2. `traceAncestors` (lines 53–72) follows only `mother(0)` for at most 64 steps per lepton. It saves **the actual GenParticle index** of the first PDG 23 encountered as the Z index, then searches for PDG 25.",
        "3. A lepton is excluded if the path encounters a tau before the Z or fails to find a Z and Higgs. The code does not search other mother paths.",
        "4. Lines 246–266 implement greedy one-to-one reco–gen matching by sorting same-flavour candidates by DeltaR. They impose no charge-sign condition.",
        "5. The output (lines 276–290) includes reconstructed quantities, generator index and PDG ID, Z/H indices from mother(0), and matching DeltaR. It omits mothers, statuses and generator and Z momenta.",
        "6. `truth_postprocess.py:130-143` pairs leptons with the same saved Z index, requiring two distinct Z indices. Proximity to 91.2 GeV plays no part in this definition.",
        "7. Separately, the mass rule (lines 173–198) selects the matching containing the pair closest to 91.2 GeV. A difference between the two selections counts as a mismatch.",
        "",
        "## 2. Risks of using mother(0) alone",
        "",
        "- The code checks `numberOfMothers()>0` without recording the number or reading any mother beyond index 0.",
        "- When a lepton has several mothers, their ordering can determine acceptance of the Z/H path and the selected Z index.",
        "- The code drops a lepton if only an alternative path reaches H/Z. If multiple paths reach different Z bosons, it accepts one without checking the others.",
        "- Without mother counts or indices in the saved ROOT file, we could not check whether these 101 events contained multiple mothers or whether a complete traversal would change the labels.",
        "",
        "## 3. Risks of counting Z status copies separately",
        "",
        "- The code uses the raw collection index of the first PDG 23. It does not canonicalise Z→Z copy chains or inspect Z status or daughters.",
        "- Lepton branches could attach to different copies in the same lineage and appear to come from distinct Z bosons. The original code made no comparison after collapsing copies.",
        f"- All 101 same-flavour events, including {failure_pattern}/42 mismatches, had `Z=8,9` and `H=6`, with each Z index appearing twice. This is consistent with two Z bosons. Without the PDG IDs, status and mother relations for indices 8 and 9, the pattern cannot distinguish independent Higgs daughters from status copies.",
        "- Requiring two Z indices with two leptons each reuses the mother(0) indices and offers no independent check for copy misidentification.",
        "",
        "## 4. Is there a unique physical answer for 4e/4mu?",
        "",
        "Identical final-state leptons are quantum mechanically indistinguishable. In general we cannot separate the amplitudes and interference associated with different OSSF pairings. A generator may retain one history for computation and shower bookkeeping without making that history uniquely observable. This limitation (C) applies to all 101 events. Attributing a specific mismatch to interference or non-unique history would require generator settings, the full event graph and ideally matrix-element information. Those inputs were absent here.",
        "",
        "## 5. What the original files show for the top ten mismatches",
        "",
        "All ten events assigned two leptons each to Z indices 8 and 9 and all four to Higgs index 6. The legacy pairing depends solely on the index match. Both masses lie far from 91.2 GeV, while the alternative pairing has a mass near 91.2 GeV and wins under the mass rule. Missing mother edges and Z records prevent reconstructing why indices 8 and 9 were assigned.",
        "",
        "| event | ch | legacy truth pairs | chosen pairs | truth masses [GeV] | chosen masses [GeV] | gap [GeV] |",
        "|---:|---|---|---|---:|---:|---:|",
    ]
    for _, row in top.iterrows():
        lines.append(
            f"| {int(row.event)} | {row.channel} | {row.legacy_truth_pairing} | {row.mass_rule_chosen_pairing} | {row.legacy_truth_mz1_gev:.2f}, {row.legacy_truth_mz2_gev:.2f} | {row.chosen_mz1_gev:.2f}, {row.chosen_mz2_gev:.2f} | {row.best_second_z1_distance_gap_gev:.2f} |"
        )

    lines += [
        "",
        "### Checks for reco–gen assignment problems",
        "",
        f"- All 42 mismatches had four distinct generator indices. Inconsistent reconstructed charge and generator PDG sign occurred in {charge_bad}/42 events and index uniqueness failed in {unique_bad}/42. Maximum matching DeltaR was {max_dr:.5f} (cut 0.1).",
        "- The stored fields provide no evidence that gross reco–gen misassignment explains the 42 cases. The greedy algorithm and its omission of charge still merit review.",
        "",
        "## Ancestry information available at this stage",
        "",
        "| Field | Available | Notes |",
        "|---|---|---|",
        "| Four reconstructed leptons | Yes | pT, eta, phi, mass and charge |",
        "| Matched generator lepton index/PDG | Yes | Index and PDG ID only |",
        "| All mothers per lepton | No | Missing mother edges |",
        "| All Z/H ancestors | No | Only the first Z and subsequent Higgs indices from mother(0) |",
        "| Particle status and status flags | No | Missing output branch |",
        "| Generator lepton/Z/H four-momenta | No | Missing output branch |",
        "| Momentum balance between a Z and all direct daughters | No | Missing Z, daughter graph and generator four-momenta |",
        "| Comparing mother(0) with all-mother labels | No | Missing alternative mother edges |",
        "",
        f"The {root_bytes:,}-byte ROOT file contained only `truthLeptons` with 15 branches and `eventSummary` with seven. The job streamed the remote AODSIM file via XRootD without a local copy.",
        "",
        "## Initial exclusive classification",
        "",
        "| Class | Count | Basis |",
        "|---|---:|---|",
        "| A. Physical error of the rule | 0 confirmed | Label validity unverified |",
        "| B. Label issue from mother(0) or status copies | 0 confirmed | Possible in code, no event graph to test actual occurrence |",
        "| C. No unique physical answer | 0 assigned | Conceptual limitation for all 101, unconfirmed as the primary cause of each mismatch |",
        "| D. Insufficient information | 42 | Missing ancestry graph, status or four-momenta |",
        "",
        "The table gives mutually exclusive assignments. The overlapping flags were B still possible in 42 and C applicable to 42.",
        "",
        "## Proposed follow-up at the time of this audit",
        "",
        "Keep Stage 4T unchanged and use a separate analyzer.",
        "",
        "1. Start with the ten fixed EventIDs. Traverse all mothers from each matched generator lepton by breadth-first or depth-first search, saving all reachable particles and edges.",
        "2. For each relevant lepton, Z, Higgs and direct daughter, store index, PDG ID, status, available status flags, px/py/pz/E/mass and all mother/daughter indices. Explicitly flag unavailable status information if CMSSW 5.3.32 lacks the API.",
        "3. Compare the legacy mother(0), all-mother and canonical lineage labels after collapsing connected Z→Z copies. Flag ambiguous paths instead of selecting one silently.",
        "4. Compare each Z four-momentum with the sum over **all direct daughters**. Final-state radiation can invalidate a lepton-only sum. The later canary also checked for parallel status copies that would otherwise cause double counting.",
        "5. Review the graphs and label changes for the ten events before a separately authorised extension to 42 fixed EventIDs. Defer reassessment of agreement until that audit is complete.",
        "",
        "### Time and storage estimates",
        "",
        "- Observed durations were 1 min 31.26 s for 100 events and 1 min 10.53 s for 1,000 events, dominated by variation in start-up and file opening. Peak RSS was about 395 MB.",
        "- A ten-event canary in the first 1,000 events of the same remote file was expected to take 1–2 min, use 0.4–0.6 GB RSS and produce less than 10 MB of output and logs.",
        "- The estimate for the 42 fixed EventIDs over the same range was 1–3 min, 0.4–0.6 GB RSS and less than 20 MB of output and logs.",
        "- The logs gave no XRootD received-byte counts. The plan called for measurement in the canary and required no full AODSIM download.",
        "",
        "This was a proposal at this stage. The initial audit required no CMSSW reprocessing, remote connection or download.",
        "",
        "## Integrity checks",
        "",
        f"- Same-flavour events with Z=8,9 and H=6 numbered {all_pattern}/101.",
        f"- analyzer SHA-256: `{code_hashes['TruthPairingAnalyzer.cc']}`.",
        f"- postprocessor SHA-256: `{code_hashes['truth_postprocess.py']}`.",
        "- manifest.json and artifact_sha256.txt recorded hashes for the inputs, source and derived files.",
    ]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--truth-dir", required=True, type=Path)
    parser.add_argument("--atlas-dir", required=True, type=Path)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--root-file", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    inputs = {
        "truth_events.csv": args.truth_dir / "truth_events.csv",
        "truth_leptons.csv": args.truth_dir / "truth_leptons.csv",
        "truth_matchings.csv": args.truth_dir / "truth_matchings.csv",
        "truth_summary.json": args.truth_dir / "truth_summary.json",
        "events_101.csv": args.atlas_dir / "events_101.csv",
        "failures_42.csv": args.atlas_dir / "failures_42.csv",
        "high_confidence_failures_top10.csv": args.atlas_dir / "high_confidence_failures_top10.csv",
        "TruthPairingAnalyzer.cc": args.source_dir / "cmssw" / "Stage4" / "TruthValidation" / "plugins" / "TruthPairingAnalyzer.cc",
        "truth_postprocess.py": args.source_dir / "truth_postprocess.py",
        "truth_fixed_1000.root": args.root_file,
    }
    for path in inputs.values():
        if not path.exists():
            raise FileNotFoundError(path)

    events = pd.read_csv(inputs["truth_events.csv"])
    leptons = pd.read_csv(inputs["truth_leptons.csv"])
    atlas_events = pd.read_csv(inputs["events_101.csv"])
    failures = pd.read_csv(inputs["failures_42.csv"])
    top10 = pd.read_csv(inputs["high_confidence_failures_top10.csv"])
    structural, top, top_leptons = build_tables(events, leptons, atlas_events, failures, top10)

    assert len(structural) == 101
    assert int(structural.failure.sum()) == 42
    assert len(top) == 10
    assert len(top_leptons) == 40
    assert (structural.stored_z_indices == "8,9").all()
    assert (structural.stored_higgs_indices == "6").all()
    assert (structural.stored_z_group_sizes == "2,2").all()

    structural.to_csv(args.output_dir / "structural_checks_101.csv", index=False)
    top.to_csv(args.output_dir / "top10_saved_evidence.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    top_leptons.to_csv(args.output_dir / "top10_saved_leptons.csv", index=False)

    classification = pd.DataFrame(
        [
            {"class": "A", "label": "Pairing rule true error", "confirmed_count": 0, "note": "Not assessed before label validation"},
            {"class": "B", "label": "mother(0) or Z status-copy label problem", "confirmed_count": 0, "note": "Possible for all 42; event graphs absent"},
            {"class": "C", "label": "No unique physical pairing", "confirmed_count": 0, "note": "Conceptual limitation applies non-exclusively to all 42; not assignable as individual primary cause"},
            {"class": "D", "label": "Indeterminate with current information", "confirmed_count": 42, "note": "All-mother graph, Z status and four-momenta absent"},
        ]
    )
    classification.to_csv(args.output_dir / "classification_current.csv", index=False)

    availability = pd.DataFrame(
        [
            ("four_reco_leptons", True, "reco kinematics and charge saved"),
            ("matched_gen_index_pdg", True, "index and PDG only"),
            ("all_mothers", False, "no mother edges"),
            ("all_Z_H_ancestors", False, "only first Z and later H on mother(0) path"),
            ("particle_status", False, "not branched"),
            ("particle_status_flags", False, "not branched; API availability also unverified"),
            ("gen_and_Z_four_momenta", False, "not branched"),
            ("Z_direct_daughter_momentum_balance", False, "daughter graph and momenta absent"),
            ("mother0_vs_allmother_label_change", False, "alternate paths absent"),
        ],
        columns=["requested_item", "available_in_existing_outputs", "evidence"],
    )
    availability.to_csv(args.output_dir / "family_tree_availability.csv", index=False)

    code_hashes = {
        "TruthPairingAnalyzer.cc": sha256(inputs["TruthPairingAnalyzer.cc"]),
        "truth_postprocess.py": sha256(inputs["truth_postprocess.py"]),
    }
    write_report(
        args.output_dir / "LABEL_VALIDITY_AUDIT.md",
        structural,
        top,
        inputs["truth_fixed_1000.root"].stat().st_size,
        code_hashes,
    )
    shutil.copy2(Path(__file__).resolve(), args.output_dir / "build_label_validity_audit.py")

    input_hashes = {name: sha256(path) for name, path in inputs.items()}
    output_files = sorted(
        path for path in args.output_dir.iterdir() if path.is_file() and path.name not in {"manifest.json", "artifact_sha256.txt"}
    )
    manifest = {
        "status": "complete_read_only_audit",
        "no_remote_access": True,
        "no_cms_reprocessing": True,
        "no_input_modification": True,
        "counts": {
            "same_flavour_events": 101,
            "failures": 42,
            "top10_events": 10,
            "top10_lepton_rows": 40,
            "primary_classification": {"A": 0, "B": 0, "C": 0, "D": 42},
            "nonexclusive_B_not_excluded": 42,
            "nonexclusive_C_conceptual_limitation": 42,
        },
        "input_sha256": input_hashes,
        "output_sha256": {path.name: sha256(path) for path in output_files},
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    with (args.output_dir / "artifact_sha256.txt").open("w", encoding="utf-8", newline="\n") as handle:
        for path in sorted(path for path in args.output_dir.iterdir() if path.is_file() and path.name != "artifact_sha256.txt"):
            handle.write(f"{sha256(path)}  {path.name}\n")

    print(json.dumps(manifest["counts"], indent=2))


if __name__ == "__main__":
    main()
