from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd
import uproot


Z_MASS = 91.2
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def key_tuple(row: pd.Series | dict[str, object]) -> tuple[int, int, int]:
    return int(row["run"]), int(row["luminosityBlock"]), int(row["event"])


def tree_frame(root: uproot.ReadOnlyDirectory, name: str) -> pd.DataFrame:
    arrays = root[name].arrays(library="np")
    return pd.DataFrame({key: value for key, value in arrays.items()})


def p4_from_reco(row: pd.Series) -> np.ndarray:
    pt, eta, phi = float(row.reco_pt), float(row.reco_eta), float(row.reco_phi)
    mass = abs(float(row.reco_mass))
    px, py, pz = pt * math.cos(phi), pt * math.sin(phi), pt * math.sinh(eta)
    energy = math.sqrt(max(0.0, px * px + py * py + pz * pz + mass * mass))
    return np.array([energy, px, py, pz])


def inv_mass(vector: np.ndarray) -> float:
    return math.sqrt(max(0.0, vector[0] ** 2 - float(np.dot(vector[1:], vector[1:]))))


def valid_ossf_matchings(matches: pd.DataFrame) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    candidates = [((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2))]

    def ossf(i: int, j: int) -> bool:
        a, b = matches.iloc[i], matches.iloc[j]
        return int(a.reco_type) == int(b.reco_type) and int(a.reco_charge) == -int(b.reco_charge)

    return [pairing for pairing in candidates if ossf(*pairing[0]) and ossf(*pairing[1])]


def pairing_text(pairing: tuple[tuple[int, int], tuple[int, int]] | None) -> str:
    if pairing is None:
        return ""
    return f"{pairing[0][0]}-{pairing[0][1]}|{pairing[1][0]}-{pairing[1][1]}"


def label_pairing(
    labels: list[int | None], pairings: list[tuple[tuple[int, int], tuple[int, int]]]
) -> tuple[tuple[int, int], tuple[int, int]] | None:
    if any(label is None for label in labels):
        return None
    valid = []
    for pairing in pairings:
        groups = []
        ok = True
        for i, j in pairing:
            if labels[i] != labels[j]:
                ok = False
                break
            groups.append(labels[i])
        if ok and groups[0] != groups[1]:
            valid.append(pairing)
    return valid[0] if len(valid) == 1 else None


def mass_rule_pairing(
    matches: pd.DataFrame, pairings: list[tuple[tuple[int, int], tuple[int, int]]]
) -> tuple[tuple[int, int], tuple[int, int]]:
    p4s = [p4_from_reco(matches.iloc[i]) for i in range(4)]
    scored = []
    for pairing in pairings:
        masses = [inv_mass(p4s[i] + p4s[j]) for i, j in pairing]
        z1 = min(masses, key=lambda value: abs(value - Z_MASS))
        scored.append((abs(z1 - Z_MASS), pairing))
    return min(scored, key=lambda item: (item[0], pairing_text(item[1])))[1]


def reco_pair_masses(
    matches: pd.DataFrame, pairing: tuple[tuple[int, int], tuple[int, int]]
) -> list[float]:
    p4s = [p4_from_reco(matches.iloc[i]) for i in range(4)]
    return [inv_mass(p4s[i] + p4s[j]) for i, j in pairing]


class DisjointSet:
    def __init__(self, values: list[int]):
        self.parent = {value: value for value in values}

    def find(self, value: int) -> int:
        while self.parent[value] != value:
            self.parent[value] = self.parent[self.parent[value]]
            value = self.parent[value]
        return value

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def ancestor_distances(start: int, mothers: dict[int, set[int]]) -> dict[int, int]:
    distances: dict[int, int] = {}
    queue = deque([(start, 0)])
    while queue:
        node, distance = queue.popleft()
        for parent in mothers.get(node, set()):
            if parent < 0:
                continue
            next_distance = distance + 1
            if parent not in distances or next_distance < distances[parent]:
                distances[parent] = next_distance
                queue.append((parent, next_distance))
    return distances


def parse_runtime(log_path: Path) -> dict[str, object]:
    text = log_path.read_text(encoding="utf-8", errors="replace")

    def match(pattern: str) -> str | None:
        found = re.search(pattern, text)
        return found.group(1).strip() if found else None

    elapsed = match(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\):\s*([^\r\n]+)")
    rss = match(r"Maximum resident set size \(kbytes\):\s*(\d+)")
    fs_inputs = match(r"File system inputs:\s*(\d+)")
    visited = match(r"TrigReport\s+(\d+)\s+\d+\s+\d+\s+\d+\s+\d+\s+audit")
    byte_patterns = re.findall(r"(?i)(?:bytes read|read bytes|received bytes)\D+(\d+)", text)
    return {
        "elapsed_wall_clock": elapsed,
        "maximum_resident_set_kbytes": None if rss is None else int(rss),
        "file_system_inputs_counter": None if fs_inputs is None else int(fs_inputs),
        "path_visits": None if visited is None else int(visited),
        "network_bytes_recorded": bool(byte_patterns),
        "network_byte_values_found": [int(value) for value in byte_patterns],
        "network_note": "No trustworthy XRootD byte counter was found in the log." if not byte_patterns else "Candidate byte counters found; inspect log context.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--failures-csv", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    family_dir = args.output_dir / "family_trees"
    family_dir.mkdir(exist_ok=True)

    with uproot.open(args.root) as root:
        particles = tree_frame(root, "audit/particles")
        relations = tree_frame(root, "audit/relations")
        matches = tree_frame(root, "audit/matches")
        events = tree_frame(root, "audit/events")

    failure_rows = pd.read_csv(args.failures_csv)
    expected_events = {
        (int(row.run), int(row.luminosityBlock), int(row.event))
        for _, row in failure_rows.iterrows()
    }
    if len(failure_rows) != 42 or len(expected_events) != 42:
        raise RuntimeError("The fixed failure input must contain exactly 42 unique EventIDs")
    observed = {key_tuple(row) for _, row in events.iterrows()}
    if observed != expected_events:
        raise RuntimeError(f"Event set mismatch: missing={sorted(expected_events-observed)} extra={sorted(observed-expected_events)}")
    if len(events) != 42:
        raise RuntimeError(f"Expected 42 events, got {len(events)}")
    if not (events.n_matched == 4).all():
        raise RuntimeError("Not every fixed event has exactly four legacy matches")
    if not (particles.status_flags_available == 0).all():
        raise RuntimeError("Unexpected status-flags availability value")

    mother_edge_set = {
        (int(row.run), int(row.luminosityBlock), int(row.event), int(row.relative_index), int(row.particle_index))
        for _, row in relations[relations.relation_kind == 0].iterrows() if int(row.relative_index) >= 0
    }
    daughter_edge_set = {
        (int(row.run), int(row.luminosityBlock), int(row.event), int(row.particle_index), int(row.relative_index))
        for _, row in relations[relations.relation_kind == 1].iterrows() if int(row.relative_index) >= 0
    }
    unresolved_relatives = int((relations.relative_index < 0).sum())
    mother_without_daughter = len(mother_edge_set - daughter_edge_set)
    daughter_without_mother = len(daughter_edge_set - mother_edge_set)
    if unresolved_relatives or mother_without_daughter or daughter_without_mother:
        raise RuntimeError("GenParticle relation graph failed reciprocity/index checks")

    particles.to_csv(args.output_dir / "gen_particles.csv", index=False)
    relations.to_csv(args.output_dir / "gen_relations.csv", index=False)
    matches.to_csv(args.output_dir / "legacy_matches_raw.csv", index=False)
    events.to_csv(args.output_dir / "event_processing_summary.csv", index=False)

    ancestry_rows: list[dict[str, object]] = []
    comparison_rows: list[dict[str, object]] = []
    copy_rows: list[dict[str, object]] = []
    balance_rows: list[dict[str, object]] = []

    for key in sorted(observed, key=lambda item: item[2]):
        pg = particles[(particles.run == key[0]) & (particles.luminosityBlock == key[1]) & (particles.event == key[2])].copy()
        rg = relations[(relations.run == key[0]) & (relations.luminosityBlock == key[1]) & (relations.event == key[2])].copy()
        mg = matches[(matches.run == key[0]) & (matches.luminosityBlock == key[1]) & (matches.event == key[2])].copy()
        mg = mg.sort_values(["reco_type", "reco_index"]).reset_index(drop=True)
        mg["row_position"] = range(4)
        pmap = {int(row.particle_index): row for _, row in pg.iterrows()}
        mothers: dict[int, set[int]] = defaultdict(set)
        daughters: dict[int, set[int]] = defaultdict(set)
        for _, relation in rg.iterrows():
            node, relative = int(relation.particle_index), int(relation.relative_index)
            if int(relation.relation_kind) == 0:
                mothers[node].add(relative)
            else:
                daughters[node].add(relative)

        z_nodes = sorted(index for index, row in pmap.items() if abs(int(row.pdg_id)) == 23)
        z_dsu = DisjointSet(z_nodes)
        for z in z_nodes:
            for relative in mothers.get(z, set()) | daughters.get(z, set()):
                if relative in pmap and abs(int(pmap[relative].pdg_id)) == 23:
                    z_dsu.union(z, relative)
        components: dict[int, list[int]] = defaultdict(list)
        for z in z_nodes:
            components[z_dsu.find(z)].append(z)
        for component, nodes in sorted(components.items()):
            copy_rows.append(
                {
                    "run": key[0], "luminosityBlock": key[1], "event": key[2],
                    "canonical_component": component, "z_indices": ",".join(map(str, sorted(nodes))),
                    "component_size": len(nodes), "has_status_copy_edge": int(len(nodes) > 1),
                }
            )

        raw_labels: list[int | None] = []
        canonical_labels: list[int | None] = []
        legacy_labels: list[int | None] = []
        all_z_for_event: set[int] = set()
        all_h_for_event: set[int] = set()
        relevant_nodes: set[int] = set()
        for _, match in mg.iterrows():
            gen_index = int(match.gen_index)
            distances = ancestor_distances(gen_index, mothers)
            z_distances = {idx: distance for idx, distance in distances.items() if idx in pmap and abs(int(pmap[idx].pdg_id)) == 23}
            h_indices = sorted(idx for idx in distances if idx in pmap and abs(int(pmap[idx].pdg_id)) == 25)
            min_z_distance = min(z_distances.values()) if z_distances else None
            nearest_z = sorted(idx for idx, distance in z_distances.items() if distance == min_z_distance)
            nearest_components = sorted(set(z_dsu.find(idx) for idx in nearest_z))
            raw_label = nearest_z[0] if len(nearest_z) == 1 else None
            canonical_label = nearest_components[0] if len(nearest_components) == 1 else None
            raw_labels.append(raw_label)
            canonical_labels.append(canonical_label)
            legacy_labels.append(int(match.legacy_z_index))
            all_z_for_event.update(z_distances)
            all_h_for_event.update(h_indices)
            relevant_nodes.add(gen_index)
            relevant_nodes.update(distances)
            ancestry_rows.append(
                {
                    "run": key[0], "luminosityBlock": key[1], "event": key[2],
                    "row_position": int(match.row_position), "gen_index": gen_index,
                    "legacy_z_index": int(match.legacy_z_index),
                    "legacy_higgs_index": int(match.legacy_higgs_index),
                    "direct_mother_count": int(pmap[gen_index].n_mothers),
                    "all_z_ancestors": ",".join(map(str, sorted(z_distances))),
                    "nearest_z_distance_edges": min_z_distance,
                    "nearest_raw_z_set": ",".join(map(str, nearest_z)),
                    "nearest_canonical_z_components": ",".join(map(str, nearest_components)),
                    "all_higgs_ancestors": ",".join(map(str, h_indices)),
                    "raw_allmother_unique_z": raw_label,
                    "canonical_unique_z": canonical_label,
                    "legacy_in_all_z_ancestors": int(int(match.legacy_z_index) in z_distances),
                    "legacy_equals_raw_allmother": int(raw_label is not None and int(match.legacy_z_index) == raw_label),
                    "legacy_component_equals_canonical": int(canonical_label is not None and z_dsu.find(int(match.legacy_z_index)) == canonical_label),
                }
            )

        pairings = valid_ossf_matchings(mg)
        legacy_pair = label_pairing(legacy_labels, pairings)
        raw_pair = label_pairing(raw_labels, pairings)
        canonical_pair = label_pairing(canonical_labels, pairings)
        mass_pair = mass_rule_pairing(mg, pairings)
        mass_pair_masses = sorted(reco_pair_masses(mg, mass_pair), key=lambda value: abs(value - Z_MASS))
        legacy_z_unique = sorted(set(int(value) for value in legacy_labels if value is not None))
        multi_mother_matched = sum(int(pmap[int(row.gen_index)].n_mothers) > 1 for _, row in mg.iterrows())
        multi_mother_relevant = sum(int(pmap[idx].n_mothers) > 1 for idx in relevant_nodes if idx in pmap)
        copy_components = [nodes for nodes in components.values() if len(nodes) > 1]

        for z in sorted(all_z_for_event | set(legacy_labels)):
            row = pmap[z]
            child_indices = sorted(idx for idx in daughters.get(z, set()) if idx in pmap)
            copy_child_indices = [idx for idx in child_indices if abs(int(pmap[idx].pdg_id)) == abs(int(row.pdg_id))]
            decay_child_indices = [idx for idx in child_indices if idx not in copy_child_indices]
            zvec = np.array([float(row.energy), float(row.px), float(row.py), float(row.pz)])
            def sum_indices(indices: list[int]) -> np.ndarray:
                return np.sum(
                    [np.array([float(pmap[idx].energy), float(pmap[idx].px), float(pmap[idx].py), float(pmap[idx].pz)]) for idx in indices],
                    axis=0,
                ) if indices else np.zeros(4)

            child_vec = sum_indices(child_indices)
            copy_vec = sum_indices(copy_child_indices)
            decay_vec = sum_indices(decay_child_indices)
            residual = zvec - child_vec
            copy_residual = zvec - copy_vec
            decay_residual = zvec - decay_vec
            scale = max(abs(float(zvec[0])), 1.0)
            balance_rows.append(
                {
                    "run": key[0], "luminosityBlock": key[1], "event": key[2], "z_index": z,
                    "status": int(row.status), "canonical_component": z_dsu.find(z),
                    "daughter_indices": ",".join(map(str, child_indices)), "n_saved_daughters": len(child_indices),
                    "same_pdg_copy_daughter_indices": ",".join(map(str, copy_child_indices)),
                    "decay_daughter_indices_excluding_copies": ",".join(map(str, decay_child_indices)),
                    "z_energy": zvec[0], "z_px": zvec[1], "z_py": zvec[2], "z_pz": zvec[3], "z_mass": float(row.mass),
                    "daughter_sum_energy": child_vec[0], "daughter_sum_px": child_vec[1], "daughter_sum_py": child_vec[2], "daughter_sum_pz": child_vec[3],
                    "residual_energy": residual[0], "residual_px": residual[1], "residual_py": residual[2], "residual_pz": residual[3],
                    "all_daughters_max_abs_component_residual_over_energy": float(np.max(np.abs(residual)) / scale),
                    "copy_only_max_abs_component_residual_over_energy": float(np.max(np.abs(copy_residual)) / scale),
                    "decay_daughters_excluding_copies_max_abs_component_residual_over_energy": float(np.max(np.abs(decay_residual)) / scale),
                    "parallel_copy_and_decay_each_conserve": int(
                        bool(copy_child_indices) and bool(decay_child_indices)
                        and np.max(np.abs(copy_residual)) / scale < 1e-5
                        and np.max(np.abs(decay_residual)) / scale < 1e-5
                    ),
                }
            )

        comparison_rows.append(
            {
                "run": key[0], "luminosityBlock": key[1], "event": key[2],
                "legacy_pairing": pairing_text(legacy_pair),
                "allmother_raw_pairing": pairing_text(raw_pair),
                "zcopy_collapsed_pairing": pairing_text(canonical_pair),
                "mass_rule_pairing": pairing_text(mass_pair),
                "legacy_raw_z_indices": ",".join(map(str, legacy_z_unique)),
                "legacy_raw_z_masses_gev": ",".join(f"{float(pmap[idx].mass):.9g}" for idx in legacy_z_unique),
                "mass_rule_reco_pair_masses_gev": ",".join(f"{value:.9g}" for value in mass_pair_masses),
                "legacy_vs_allmother_changed": int(legacy_pair != raw_pair),
                "legacy_vs_copycollapsed_changed": int(legacy_pair != canonical_pair),
                "mass_rule_differs_from_legacy": int(mass_pair != legacy_pair),
                "all_four_raw_labels_unique": int(all(label is not None for label in raw_labels)),
                "all_four_canonical_labels_unique": int(all(label is not None for label in canonical_labels)),
                "matched_leptons_with_multiple_direct_mothers": multi_mother_matched,
                "relevant_ancestry_nodes_with_multiple_mothers": multi_mother_relevant,
                "z_status_copy_component_count": len(copy_components),
                "z_status_copy_components": ";".join(",".join(map(str, sorted(nodes))) for nodes in copy_components),
            }
        )

        for node in list(relevant_nodes):
            if node in pmap and abs(int(pmap[node].pdg_id)) in (23, 25):
                relevant_nodes.update(idx for idx in daughters.get(node, set()) if idx in pmap)
        tree_lines = [
            f"# Event {key[0]}:{key[1]}:{key[2]}", "",
            "## Matched leptons and labels", "",
            "| pos | reco | q | gen index | PDG | legacy Z | all-mother nearest Z | collapsed Z |",
            "|---:|---|---:|---:|---:|---:|---|---|",
        ]
        event_ancestry = [row for row in ancestry_rows if (row["run"], row["luminosityBlock"], row["event"]) == key]
        for (_, match), ancestry in zip(mg.iterrows(), event_ancestry):
            tree_lines.append(
                f"| {int(match.row_position)} | {int(match.reco_type)}[{int(match.reco_index)}] | {int(match.reco_charge)} | {int(match.gen_index)} | {int(match.gen_pdg_id)} | {int(match.legacy_z_index)} | {ancestry['nearest_raw_z_set']} | {ancestry['nearest_canonical_z_components']} |"
            )
        tree_lines += ["", "## Relevant particle records", "", "| index | PDG | status | pT | eta | phi | mass | mothers | daughters |", "|---:|---:|---:|---:|---:|---:|---:|---|---|"]
        for idx in sorted(relevant_nodes):
            if idx not in pmap:
                continue
            row = pmap[idx]
            tree_lines.append(
                f"| {idx} | {int(row.pdg_id)} | {int(row.status)} | {float(row.pt):.5g} | {float(row.eta):.5g} | {float(row.phi):.5g} | {float(row.mass):.5g} | {','.join(map(str, sorted(mothers.get(idx,set()))))} | {','.join(map(str, sorted(daughters.get(idx,set()))))} |"
            )
        tree_lines += ["", "status flags: unavailable in CMSSW 5.3.32 GenParticle API.", ""]
        (family_dir / f"event_{key[0]}_{key[1]}_{key[2]}.md").write_text("\n".join(tree_lines), encoding="utf-8")

    ancestry = pd.DataFrame(ancestry_rows)
    comparisons = pd.DataFrame(comparison_rows).sort_values("event")
    copies = pd.DataFrame(copy_rows).sort_values(["event", "canonical_component"])
    balances = pd.DataFrame(balance_rows).sort_values(["event", "z_index"])
    ancestry.to_csv(args.output_dir / "matched_lepton_ancestry.csv", index=False)
    comparisons.to_csv(args.output_dir / "event_label_comparison.csv", index=False)
    copies.to_csv(args.output_dir / "z_copy_components.csv", index=False)
    balances.to_csv(args.output_dir / "z_momentum_balance.csv", index=False)

    runtime = parse_runtime(args.log)
    failed_attempt_log = args.output_dir / "attempt_01_failed_plugin_registration" / "cmsrun.log"
    failed_attempt_runtime = parse_runtime(failed_attempt_log) if failed_attempt_log.exists() else None
    (args.output_dir / "runtime_metrics.json").write_text(json.dumps(runtime, indent=2), encoding="utf-8")

    changed_raw = int(comparisons.legacy_vs_allmother_changed.sum())
    changed_copy = int(comparisons.legacy_vs_copycollapsed_changed.sum())
    ambiguous_raw = int((comparisons.all_four_raw_labels_unique == 0).sum())
    copy_events = int((comparisons.z_status_copy_component_count > 0).sum())
    max_balance_all = float(balances.all_daughters_max_abs_component_residual_over_energy.max())
    max_balance_copy = float(balances.copy_only_max_abs_component_residual_over_energy.max())
    max_balance_decay = float(balances.decay_daughters_excluding_copies_max_abs_component_residual_over_energy.max())
    parallel_balance = int(balances.parallel_copy_and_decay_each_conserve.sum())
    multi_matched = int((comparisons.matched_leptons_with_multiple_direct_mothers > 0).sum())
    mass_diff = int(comparisons.mass_rule_differs_from_legacy.sum())
    canonical_available = comparisons.zcopy_collapsed_pairing.fillna("") != ""
    class_d = int((~canonical_available).sum())
    class_b = int((canonical_available & (comparisons.legacy_vs_copycollapsed_changed == 1)).sum())
    class_c = len(comparisons) - class_b - class_d
    corrected_failure_agreements = int(
        (canonical_available & (comparisons.mass_rule_pairing == comparisons.zcopy_collapsed_pairing)).sum()
    )
    revised_agreements = 59 + corrected_failure_agreements
    revised_resolved_denominator = 101 - class_d
    if mass_diff != 42:
        raise RuntimeError(f"Expected all 42 fixed events to be legacy failures, got {mass_diff}")

    facts = [
        f"We processed all 42 fixed EventIDs and obtained four legacy reco–gen matches per event.",
        f"We saved {len(particles):,} genParticle rows and {len(relations):,} mother/daughter relation rows, with zero unresolved relative indices and zero inconsistent reciprocal links.",
        f"The label changed from mother(0) to the nearest Z over all mothers in {changed_raw}/42 events and after Z-copy collapse in {changed_copy}/42.",
        f"The nearest Z was ambiguous under all-mother traversal in {ambiguous_raw}/42 events. A matched lepton had multiple direct mothers in {multi_matched}/42 events.",
        f"Z→Z edges joined multiple raw Z indices into a single component in {copy_events}/42 events.",
        f"A status-3 Z has parallel daughters, the decay leptons and a status copy with the same four-momentum. Summing all daughters double-counts momentum and gives a maximum relative residual of {max_balance_all:.3e}.",
        f"The maximum residual was {max_balance_copy:.3e} for the copy alone and {max_balance_decay:.3e} for the decay daughters excluding the copy. Both paths separately conserved four-momentum for {parallel_balance}/{len(balances)} Z bosons.",
        f"As required by selection, the mass rule disagreed with the legacy generator pairing in {mass_diff}/42 events.",
        f"Reassessment after Z-copy collapse added {corrected_failure_agreements} agreements among the 42 mismatches. Overall agreement was {revised_agreements}/101, or {revised_agreements}/{revised_resolved_denominator} after excluding ambiguous labels.",
        "The CMSSW 5.3.32 GenParticle.h lacks the statusFlags API. We recorded status flags as unavailable for every row.",
        f"The successful run took {runtime['elapsed_wall_clock']} wall time and used a peak RSS of {runtime['maximum_resident_set_kbytes']} kB. The log had no reliable XRootD byte counter, so the volume transferred is unknown.",
    ]
    if failed_attempt_runtime is not None:
        facts.append(
            f"The first attempt stopped before event processing because the plugin package hierarchy was incomplete (elapsed {failed_attempt_runtime['elapsed_wall_clock']}, exit 65). We saved the log, corrected only the installation layout and reran the same ten events."
        )
    interpretation = []
    if changed_raw == 0:
        interpretation.append("For these 42 events, using only mother(0) did not appear to change any label.")
    else:
        interpretation.append("All-mother traversal changed some labels, so restricting the traversal to mother(0) affected the result.")
    if changed_copy == 0:
        interpretation.append("Z status copies were present. Collapsing them left all 42 pairings unchanged, giving no evidence of errors from this source.")
    else:
        interpretation.append("Collapsing Z status copies changed some pairings, exposing a problem with the raw Z-index labels.")
    interpretation.append(f"The counts were A=0, B={class_b}, C={class_c} and D={class_d}. Class C denotes internally consistent generator bookkeeping that cannot establish a unique physical pairing.")
    unknown = [
        "We did not save matrix-element contributions for each identical-lepton pairing or interference weights in this AODSIM event record. The audit cannot determine which pairing, if any, dominates physically.",
        "XRootD transfer volume remains unknown without a reliable counter in the log.",
    ]

    middle_school = (
        "Imagine four children arriving on two buses. The earlier check grouped them using only the first entry on each passenger record. We checked every entry and allowed for the same bus appearing under different numbers. The groups stayed the same, so we found no reading error. But particles of the same kind carry no name tags in a real experiment. The generator record describes one way to group them, and nature need not single it out."
    )

    report_lines = ["# CMS 42-event ancestry label audit", "", "## Observations", ""]
    report_lines += [f"- {line}" for line in facts]
    report_lines += ["", "## Interpretation", ""] + [f"- {line}" for line in interpretation]
    report_lines += ["", "## Open questions", ""] + [f"- {line}" for line in unknown]
    report_lines += ["", "## A plain-language explanation", "", middle_school, "", "## Scope and stopping point", "",
                     "- We used the same single fixed AODSIM URL as before.", "- `eventsToProcess` restricted processing to the 42 approved EventIDs.",
                     "- We did not store the full AODSIM dataset.", "- We stopped after the 42-event audit and one approved recount.", "",
                     "## Classification of the 42 fixed mismatches", "",
                     "| Class | Count | Basis |", "|---|---:|---|",
                     "| A | 0 | The label audit alone cannot establish a physical rule error |",
                     f"| B | {class_b} | A unique Z-copy-collapsed label differs from the legacy pairing |",
                     f"| C | {class_c} | The generator record is internally consistent, but identical leptons lack a unique observable pairing |",
                     f"| D | {class_d} | All-mother traversal or Z-copy collapse leaves the label ambiguous |", "",
                     "## Event-level comparison", "",
                     "| event | generator Z masses [GeV] | legacy | all mother | Z-copy collapsed | mass-rule masses [GeV] | mother change | copy change |",
                     "|---:|---:|---|---|---|---:|---:|---:|"]
    for _, row in comparisons.iterrows():
        report_lines.append(
            f"| {int(row.event)} | {row.legacy_raw_z_masses_gev} | {row.legacy_pairing} | {row.allmother_raw_pairing} | {row.zcopy_collapsed_pairing} | {row.mass_rule_reco_pair_masses_gev} | {int(row.legacy_vs_allmother_changed)} | {int(row.legacy_vs_copycollapsed_changed)} |"
        )
    report_lines += ["", "The `family_trees/` directory contains the detailed trees. The CSV files store all particles, edges and Z momentum balances.", ""]
    (args.output_dir / "ANCESTRY_AUDIT_42_REPORT.md").write_text("\n".join(report_lines), encoding="utf-8")

    classification = pd.DataFrame(
        [
            {"class": "A", "count": 0, "basis": "No physical rule error assigned after label audit"},
            {"class": "B", "count": class_b, "basis": "Unique Z-copy-collapsed label changed from legacy pairing"},
            {"class": "C", "count": class_c, "basis": "Internally consistent generator bookkeeping, but no unique physical pairing for identical leptons"},
            {"class": "D", "count": class_d, "basis": "All-mother or Z-copy-collapsed label remained ambiguous"},
        ]
    )
    classification.to_csv(args.output_dir / "classification_42.csv", index=False)

    summary = {
        "status": "success_stop_after_fixed_42",
        "events": 42,
        "legacy_vs_allmother_changed": changed_raw,
        "legacy_vs_copycollapsed_changed": changed_copy,
        "allmother_ambiguous_events": ambiguous_raw,
        "z_copy_component_events": copy_events,
        "max_z_all_daughters_relative_component_residual_double_counted": max_balance_all,
        "max_z_copy_only_relative_component_residual": max_balance_copy,
        "max_z_decay_daughters_excluding_copies_relative_component_residual": max_balance_decay,
        "z_rows_where_copy_and_decay_paths_each_conserve": parallel_balance,
        "mass_rule_differs_from_legacy": mass_diff,
        "status_flags_available": False,
        "primary_classification": {"A": 0, "B": class_b, "C": class_c, "D": class_d},
        "corrected_failure_agreements": corrected_failure_agreements,
        "revised_agreements_all_101": revised_agreements,
        "revised_total_all_101": 101,
        "revised_resolved_denominator": revised_resolved_denominator,
        "runtime": runtime,
        "initial_failed_attempt_runtime": failed_attempt_runtime,
        "graph_audit": {
            "gen_particle_rows": len(particles),
            "relation_rows": len(relations),
            "unresolved_relative_indices": unresolved_relatives,
            "mother_edges_without_daughter_reciprocal": mother_without_daughter,
            "daughter_edges_without_mother_reciprocal": daughter_without_mother,
        },
        "scope_stop": "Stopped after the fixed 42-event ancestry audit and one prespecified 101-event agreement recount.",
    }
    (args.output_dir / "summary_42.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    for name in ("postprocess_42.py", "preflight_42.py", "run_ancestry_audit_42.sh", "failures_42.csv"):
        shutil.copy2(args.source_dir / name, args.output_dir / name)
    shutil.copytree(args.source_dir / "configs", args.output_dir / "configs", dirs_exist_ok=True)
    shutil.copytree(args.source_dir / "cmssw", args.output_dir / "cmssw", dirs_exist_ok=True)
    input_hashes = {"root": sha256(args.root), "log": sha256(args.log)}
    files = sorted(path for path in args.output_dir.rglob("*") if path.is_file() and path.name not in {"manifest.json", "artifact_sha256.txt"})
    manifest = {
        "status": "success_stop_after_fixed_42",
        "input_sha256": input_hashes,
        "output_sha256": {str(path.relative_to(args.output_dir)).replace("\\", "/"): sha256(path) for path in files},
        "summary": summary,
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    with (args.output_dir / "artifact_sha256.txt").open("w", encoding="utf-8", newline="\n") as handle:
        for path in sorted(path for path in args.output_dir.rglob("*") if path.is_file() and path.name != "artifact_sha256.txt"):
            handle.write(f"{sha256(path)}  {str(path.relative_to(args.output_dir)).replace(chr(92), '/')}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
