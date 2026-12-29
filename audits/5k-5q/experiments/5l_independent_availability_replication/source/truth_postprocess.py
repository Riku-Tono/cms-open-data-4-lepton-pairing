#!/usr/bin/env python3
"""Postprocess the fixed Stage-4T CMSSW truth-matching ROOT output."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Mapping, Sequence

Z_MASS_GEV = 91.2
SCORE_SIGMA_GEV = 10.0
SOFTMAX_TEMPERATURE = 1.0

LEPTON_FIELDS = [
    "run",
    "luminosityBlock",
    "event",
    "reco_type",
    "reco_index",
    "reco_charge",
    "reco_pt",
    "reco_eta",
    "reco_phi",
    "reco_mass",
    "gen_index",
    "gen_pdg_id",
    "z_index",
    "higgs_index",
    "match_delta_r",
]

EVENT_FIELDS = [
    "run",
    "luminosityBlock",
    "event",
    "channel",
    "valid_matching_count",
    "truth_matching_count",
    "best_matching_id",
    "best_is_truth",
    "best_score",
    "second_score",
    "score_gap",
    "best_second_z1_distance_gap_gev",
    "matching_entropy",
]

MATCHING_FIELDS = [
    "run",
    "luminosityBlock",
    "event",
    "channel",
    "matching_id",
    "pairing",
    "m_z1_gev",
    "m_z2_gev",
    "z1_distance_gev",
    "score",
    "is_truth",
]


def _as_python(value):
    return value.item() if hasattr(value, "item") else value


def _four_vector(row: Mapping[str, object]) -> tuple[float, float, float, float]:
    pt = float(row["reco_pt"])
    eta = float(row["reco_eta"])
    phi = float(row["reco_phi"])
    mass = float(row["reco_mass"])
    px = pt * math.cos(phi)
    py = pt * math.sin(phi)
    pz = pt * math.sinh(eta)
    energy = math.sqrt(max(0.0, px * px + py * py + pz * pz + mass * mass))
    return energy, px, py, pz


def _pair_mass(a: Mapping[str, object], b: Mapping[str, object]) -> float:
    va = _four_vector(a)
    vb = _four_vector(b)
    energy = va[0] + vb[0]
    px = va[1] + vb[1]
    py = va[2] + vb[2]
    pz = va[3] + vb[3]
    return math.sqrt(max(0.0, energy * energy - px * px - py * py - pz * pz))


def _is_ossf(a: Mapping[str, object], b: Mapping[str, object]) -> bool:
    return (
        int(a["reco_type"]) == int(b["reco_type"])
        and int(a["reco_charge"]) == -int(b["reco_charge"])
    )


def valid_ossf_matchings(
    rows: Sequence[Mapping[str, object]],
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    if len(rows) != 4:
        return []
    candidates = [
        ((0, 1), (2, 3)),
        ((0, 2), (1, 3)),
        ((0, 3), (1, 2)),
    ]
    return [
        pairing
        for pairing in candidates
        if _is_ossf(rows[pairing[0][0]], rows[pairing[0][1]])
        and _is_ossf(rows[pairing[1][0]], rows[pairing[1][1]])
    ]


def _channel(rows: Sequence[Mapping[str, object]]) -> str:
    types = sorted(int(row["reco_type"]) for row in rows)
    if types == [11, 11, 11, 11]:
        return "4e"
    if types == [13, 13, 13, 13]:
        return "4mu"
    if types == [11, 11, 13, 13]:
        return "2e2mu"
    return "other"


def _truth_pairing(
    rows: Sequence[Mapping[str, object]],
    pairing: tuple[tuple[int, int], tuple[int, int]],
) -> bool:
    z_pairs = []
    for i, j in pairing:
        zi = int(rows[i]["z_index"])
        zj = int(rows[j]["z_index"])
        if zi < 0 or zi != zj:
            return False
        z_pairs.append(zi)
    return z_pairs[0] != z_pairs[1]


def analyze_event(
    rows: Sequence[Mapping[str, object]],
) -> tuple[dict[str, object] | None, list[dict[str, object]], str | None]:
    if len(rows) != 4:
        return None, [], "matched_lepton_count_not_four"
    if len({(int(r["reco_type"]), int(r["reco_index"])) for r in rows}) != 4:
        return None, [], "duplicate_reco_object"
    if len({int(r["gen_index"]) for r in rows}) != 4:
        return None, [], "duplicate_gen_object"
    higgs_indices = {int(r["higgs_index"]) for r in rows}
    if len(higgs_indices) != 1 or min(higgs_indices) < 0:
        return None, [], "not_one_higgs_ancestor"
    z_counts = Counter(int(r["z_index"]) for r in rows)
    if len(z_counts) != 2 or sorted(z_counts.values()) != [2, 2] or min(z_counts) < 0:
        return None, [], "not_two_z_ancestors_with_two_leptons_each"

    channel = _channel(rows)
    if channel == "other":
        return None, [], "unsupported_channel"
    pairings = valid_ossf_matchings(rows)
    if not pairings:
        return None, [], "no_valid_ossf_matching"

    key = {
        "run": int(rows[0]["run"]),
        "luminosityBlock": int(rows[0]["luminosityBlock"]),
        "event": int(rows[0]["event"]),
        "channel": channel,
    }
    matching_rows = []
    for matching_id, pairing in enumerate(pairings):
        mass_a = _pair_mass(rows[pairing[0][0]], rows[pairing[0][1]])
        mass_b = _pair_mass(rows[pairing[1][0]], rows[pairing[1][1]])
        if abs(mass_a - Z_MASS_GEV) <= abs(mass_b - Z_MASS_GEV):
            m_z1, m_z2 = mass_a, mass_b
        else:
            m_z1, m_z2 = mass_b, mass_a
        distance = abs(m_z1 - Z_MASS_GEV)
        score = (distance / SCORE_SIGMA_GEV) ** 2
        matching_rows.append(
            {
                **key,
                "matching_id": matching_id,
                "pairing": "%d-%d|%d-%d" % (
                    pairing[0][0], pairing[0][1], pairing[1][0], pairing[1][1]
                ),
                "m_z1_gev": m_z1,
                "m_z2_gev": m_z2,
                "z1_distance_gev": distance,
                "score": score,
                "is_truth": int(_truth_pairing(rows, pairing)),
            }
        )

    ranked = sorted(matching_rows, key=lambda row: (float(row["score"]), int(row["matching_id"])))
    best = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None
    min_score = float(best["score"])
    weights = [
        math.exp(-(float(row["score"]) - min_score) / SOFTMAX_TEMPERATURE)
        for row in matching_rows
    ]
    normalizer = sum(weights)
    probabilities = [weight / normalizer for weight in weights]
    entropy = -sum(p * math.log(p) for p in probabilities if p > 0.0)
    event_row = {
        **key,
        "valid_matching_count": len(matching_rows),
        "truth_matching_count": sum(int(row["is_truth"]) for row in matching_rows),
        "best_matching_id": int(best["matching_id"]),
        "best_is_truth": int(best["is_truth"]),
        "best_score": float(best["score"]),
        "second_score": "" if second is None else float(second["score"]),
        "score_gap": "" if second is None else float(second["score"]) - float(best["score"]),
        "best_second_z1_distance_gap_gev": (
            ""
            if second is None
            else float(second["z1_distance_gev"]) - float(best["z1_distance_gev"])
        ),
        "matching_entropy": entropy,
    }
    return event_row, matching_rows, None


def _write_csv(path: Path, fieldnames: Sequence[str], rows: Iterable[Mapping[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _tree_rows(tree) -> list[dict[str, object]]:
    arrays = tree.arrays(library="np", how=dict)
    if not arrays:
        return []
    names = list(arrays.keys())
    return [
        {name: _as_python(arrays[name][index]) for name in names}
        for index in range(len(arrays[names[0]]))
    ]


def run(input_path: Path, output_dir: Path, lepton_tree: str, event_tree: str) -> dict[str, object]:
    import uproot

    output_dir.mkdir(parents=True, exist_ok=True)
    with uproot.open(input_path) as root_file:
        lepton_rows = _tree_rows(root_file[lepton_tree])
        input_event_rows = _tree_rows(root_file[event_tree])

    lepton_rows.sort(
        key=lambda row: (
            int(row["run"]),
            int(row["luminosityBlock"]),
            int(row["event"]),
            int(row["reco_type"]),
            int(row["reco_index"]),
        )
    )
    grouped: dict[tuple[int, int, int], list[dict[str, object]]] = defaultdict(list)
    for row in lepton_rows:
        grouped[(int(row["run"]), int(row["luminosityBlock"]), int(row["event"]))].append(row)

    event_rows: list[dict[str, object]] = []
    matching_rows: list[dict[str, object]] = []
    exclusions: Counter[str] = Counter()
    for rows in grouped.values():
        event_row, event_matchings, exclusion = analyze_event(rows)
        if exclusion is not None:
            exclusions[exclusion] += 1
            continue
        assert event_row is not None
        event_rows.append(event_row)
        matching_rows.extend(event_matchings)

    event_rows.sort(key=lambda row: (int(row["run"]), int(row["luminosityBlock"]), int(row["event"])))
    matching_rows.sort(
        key=lambda row: (
            int(row["run"]),
            int(row["luminosityBlock"]),
            int(row["event"]),
            int(row["matching_id"]),
        )
    )

    lepton_path = output_dir / "truth_leptons.csv"
    event_path = output_dir / "truth_events.csv"
    matching_path = output_dir / "truth_matchings.csv"
    summary_path = output_dir / "truth_summary.json"
    _write_csv(lepton_path, LEPTON_FIELDS, lepton_rows)
    _write_csv(event_path, EVENT_FIELDS, event_rows)
    _write_csv(matching_path, MATCHING_FIELDS, matching_rows)

    channel_counts = Counter(str(row["channel"]) for row in event_rows)
    same_flavor = [row for row in event_rows if row["channel"] in ("4e", "4mu")]
    mixed = [row for row in event_rows if row["channel"] == "2e2mu"]
    summary: dict[str, object] = {
        "status": "success",
        "input_root": str(input_path.resolve()),
        "input_events_processed": len(input_event_rows),
        "events_with_any_matched_lepton": len(grouped),
        "eligible_four_lepton_events": len(event_rows),
        "matched_lepton_rows": len(lepton_rows),
        "matching_rows": len(matching_rows),
        "channel_counts": dict(sorted(channel_counts.items())),
        "exclusions_after_any_match": dict(sorted(exclusions.items())),
        "same_flavor_primary": {
            "events": len(same_flavor),
            "best_truth_correct": sum(int(row["best_is_truth"]) for row in same_flavor),
            "accuracy": (
                None
                if not same_flavor
                else sum(int(row["best_is_truth"]) for row in same_flavor) / len(same_flavor)
            ),
        },
        "two_e_two_mu_descriptive": {
            "events": len(mixed),
            "best_truth_correct": sum(int(row["best_is_truth"]) for row in mixed),
            "note": "One OSSF matching by flavour; excluded from primary accuracy.",
        },
        "constants": {
            "z_mass_gev": Z_MASS_GEV,
            "score_sigma_gev": SCORE_SIGMA_GEV,
            "softmax_temperature": SOFTMAX_TEMPERATURE,
            "reco_gen_max_delta_r": 0.1,
        },
        "limitations": [
            "MC generator ancestry only; no truth is defined for collision data.",
            "Baseline reco kinematics plus DeltaR matching; not the full Stage-4 object selection.",
            "Generator ancestry is bookkeeping, not an observable unique quantum history.",
            "This finite same-dataset sample is a reconstruction/availability replication, not a standalone physics result.",
        ],
    }
    summary["output_sha256"] = {
        lepton_path.name: _sha256(lepton_path),
        event_path.name: _sha256(event_path),
        matching_path.name: _sha256(matching_path),
    }
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--lepton-tree", default="truth/truthLeptons")
    parser.add_argument("--event-tree", default="truth/eventSummary")
    args = parser.parse_args()
    print(json.dumps(run(args.input, args.output_dir, args.lepton_tree, args.event_tree), indent=2))


if __name__ == "__main__":
    main()
