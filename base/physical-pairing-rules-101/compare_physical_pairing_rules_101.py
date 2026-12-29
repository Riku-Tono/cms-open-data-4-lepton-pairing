"""Compare three fixed, physically motivated pairing heuristics on 101 events."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT = Path(__file__).resolve().parent.parent
OUTPUT = PROJECT / "outputs" / "physical-pairing-rules-101"
INPUT = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/truth_validation/outputs/fixed_1000"
PATHS = {
    "truth_matchings.csv": INPUT / "truth_matchings.csv",
    "truth_leptons.csv": INPUT / "truth_leptons.csv",
}
EXPECTED = {
    "truth_matchings.csv": "098EE259C5C25ABFBE31E77B92B3F0C7F85F7DE3E5AD6D764598C633EEFEE7BA",
    "truth_leptons.csv": "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
}
MZ_GEV = 91.2
GAMMA_Z_GEV = 2.4952
RULES = ("on_shell_z", "symmetric_propagator", "compact_delta_r")
RULE_LABELS = {
    "on_shell_z": "On-shell Z",
    "symmetric_propagator": "Symmetric Z propagator",
    "compact_delta_r": "Compact DeltaR",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def delta_phi(a: float, b: float) -> float:
    return (a - b + math.pi) % (2.0 * math.pi) - math.pi


def delta_r(a: dict[str, object], b: dict[str, object]) -> float:
    return math.hypot(
        float(a["reco_eta"]) - float(b["reco_eta"]),
        delta_phi(float(a["reco_phi"]), float(b["reco_phi"])),
    )


def parse_pairing(text: str) -> list[tuple[int, int]]:
    pairs = []
    for part in text.split("|"):
        first, second = part.split("-")
        pairs.append((int(first), int(second)))
    if len(pairs) != 2:
        raise ValueError(text)
    return pairs


def compact_score(leptons: list[dict[str, object]], pairing: str) -> float:
    return float(np.mean([delta_r(leptons[i], leptons[j]) for i, j in parse_pairing(pairing)]))


def propagator_log_score(mass: float) -> float:
    denominator = (mass * mass - MZ_GEV * MZ_GEV) ** 2 + (MZ_GEV * GAMMA_Z_GEV) ** 2
    return math.log(denominator)


def choose(group: pd.DataFrame, score_column: str) -> pd.Series:
    # Stable matching_id tie-break makes every rule total and reproducible.
    return group.sort_values([score_column, "matching_id"], kind="mergesort").iloc[0]


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, path in PATHS.items():
        if sha256(path) != EXPECTED[name]:
            raise RuntimeError(f"Input hash mismatch: {name}")

    matchings = pd.read_csv(PATHS["truth_matchings.csv"])
    matchings = matchings[matchings.channel.isin(["4e", "4mu"])].copy()
    leptons = pd.read_csv(PATHS["truth_leptons.csv"])
    lepton_groups = {
        key: group.sort_values(["reco_type", "reco_index"]).to_dict("records")
        for key, group in leptons.groupby(["run", "luminosityBlock", "event"], sort=False)
    }
    group_columns = ["run", "luminosityBlock", "event", "channel"]
    matching_groups = list(matchings.groupby(group_columns, sort=True))
    if len(matching_groups) != 101 or any(len(group) != 2 for _, group in matching_groups):
        raise RuntimeError("Expected 101 events with exactly two valid pairings")

    selection_rows: list[dict[str, object]] = []
    scored_rows: list[dict[str, object]] = []
    for key, group in matching_groups:
        event_key = key[:3]
        event_leptons = lepton_groups[event_key]
        if len(event_leptons) != 4:
            raise RuntimeError(f"Expected four leptons for {event_key}")
        group = group.sort_values("matching_id").copy()
        group["on_shell_z_score"] = group.z1_distance_gev
        group["symmetric_propagator_score"] = group.apply(
            lambda row: propagator_log_score(float(row.m_z1_gev))
            + propagator_log_score(float(row.m_z2_gev)), axis=1
        )
        group["compact_delta_r_score"] = group.pairing.map(
            lambda pairing: compact_score(event_leptons, str(pairing))
        )
        chosen = {
            "on_shell_z": choose(group, "on_shell_z_score"),
            "symmetric_propagator": choose(group, "symmetric_propagator_score"),
            "compact_delta_r": choose(group, "compact_delta_r_score"),
        }
        selected_ids = [int(chosen[rule].matching_id) for rule in RULES]
        generator_id = int(group.loc[group.is_truth == 1, "matching_id"].iloc[0])
        event_id = f"{key[0]}:{key[1]}:{key[2]}"
        row: dict[str, object] = {
            "run": key[0], "luminosityBlock": key[1], "event": key[2], "event_id": event_id,
            "channel": key[3], "generator_record_matching_id": generator_id,
        }
        for rule in RULES:
            selected = chosen[rule]
            row[f"{rule}_matching_id"] = int(selected.matching_id)
            row[f"{rule}_pairing"] = str(selected.pairing)
            row[f"{rule}_agrees_generator_record"] = int(selected.matching_id) == generator_id
        row["all_three_agree"] = len(set(selected_ids)) == 1
        row["agreement_pattern"] = (
            "all_three"
            if row["all_three_agree"]
            else "on_shell_z=symmetric_propagator"
            if selected_ids[0] == selected_ids[1]
            else "on_shell_z=compact_delta_r"
            if selected_ids[0] == selected_ids[2]
            else "symmetric_propagator=compact_delta_r"
        )
        selection_rows.append(row)
        for _, pairing in group.iterrows():
            scored_rows.append({
                "run": key[0], "luminosityBlock": key[1], "event": key[2], "event_id": event_id,
                "channel": key[3], "matching_id": int(pairing.matching_id), "pairing": str(pairing.pairing),
                "m_z1_gev": float(pairing.m_z1_gev), "m_z2_gev": float(pairing.m_z2_gev),
                "is_generator_record_pairing": int(pairing.is_truth),
                "on_shell_z_score": float(pairing.on_shell_z_score),
                "symmetric_propagator_log_score": float(pairing.symmetric_propagator_score),
                "compact_delta_r_mean_score": float(pairing.compact_delta_r_score),
            })

    selections = pd.DataFrame(selection_rows)
    scored = pd.DataFrame(scored_rows)
    agreement = pd.DataFrame(index=RULES, columns=RULES, dtype=int)
    for first in RULES:
        for second in RULES:
            agreement.loc[first, second] = int(
                (selections[f"{first}_matching_id"] == selections[f"{second}_matching_id"]).sum()
            )
    agreement = agreement.astype(int)
    percentages = 100.0 * agreement / len(selections)
    pattern_counts = selections.agreement_pattern.value_counts().rename_axis("agreement_pattern").reset_index(name="events")
    generator_counts = {
        rule: int(selections[f"{rule}_agrees_generator_record"].sum()) for rule in RULES
    }

    selections.to_csv(OUTPUT / "rule_selections_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    scored.to_csv(OUTPUT / "pairing_rule_scores_202.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    agreement.rename(index=RULE_LABELS, columns=RULE_LABELS).to_csv(OUTPUT / "rule_agreement_counts.csv", index_label="rule")
    percentages.rename(index=RULE_LABELS, columns=RULE_LABELS).to_csv(
        OUTPUT / "rule_agreement_percent.csv", index_label="rule", float_format="%.3f"
    )
    pattern_counts.to_csv(OUTPUT / "agreement_patterns.csv", index=False)
    definitions = pd.DataFrame([
        {
            "rule": RULE_LABELS["on_shell_z"], "key": "on_shell_z",
            "selection": "minimize |mZ1 - 91.2 GeV|",
            "physical_motivation": "Prefer a Z near its on-shell mass in H→ZZ*",
            "limitation": "Ignores the other Z candidate and angular information when ranking",
        },
        {
            "rule": RULE_LABELS["symmetric_propagator"], "key": "symmetric_propagator",
            "selection": "minimize sum log(((m_i^2-mZ^2)^2+(mZ*GammaZ)^2)) for i=1,2",
            "physical_motivation": "Propagator-only approximation treating both Z propagator magnitudes symmetrically",
            "limitation": "Omits phase space and couplings as well as spin correlations and identical-particle interference",
        },
        {
            "rule": RULE_LABELS["compact_delta_r"], "key": "compact_delta_r",
            "selection": "minimize mean DeltaR of the two within-pair separations",
            "physical_motivation": "Kinematic preference for daughters close in angle from a common parent",
            "limitation": "Depends on boost and omits Z masses and the full decay distribution",
        },
    ])
    definitions.to_csv(OUTPUT / "rule_definitions.csv", index=False, quoting=csv.QUOTE_MINIMAL)

    all_three = int(selections.all_three_agree.sum())
    count_table = agreement.rename(index=RULE_LABELS, columns=RULE_LABELS)
    report = [
        "# Agreement between three physically motivated pairing rules in 101 events", "",
        "## Agreement counts", "",
        "| Rule | On-shell Z | Symmetric Z propagator | Compact DeltaR |",
        "|---|---:|---:|---:|",
    ]
    for label in RULE_LABELS.values():
        report.append(
            f"| {label} | {count_table.loc[label, RULE_LABELS['on_shell_z']]} | "
            f"{count_table.loc[label, RULE_LABELS['symmetric_propagator']]} | "
            f"{count_table.loc[label, RULE_LABELS['compact_delta_r']]} |"
        )
    report += [
        "", f"All three rules agreed in **{all_three}/101** events.", "",
        "## Fixed rules", "",
        "1. On-shell Z is the original rule minimising `|mZ1-91.2 GeV|`.",
        "2. The symmetric Z propagator rule maximises the product of the propagator magnitudes, applying Breit–Wigner denominators symmetrically with mZ=91.2 GeV and GammaZ=2.4952 GeV.",
        "3. Compact DeltaR minimises the mean of the two within-pair DeltaR values.",
        "", "## Additional counts", "",
        f"- Generator-record agreement was {generator_counts['on_shell_z']}/101 for On-shell Z, {generator_counts['symmetric_propagator']}/101 for Symmetric Z propagator and {generator_counts['compact_delta_r']}/101 for Compact DeltaR.",
    ]
    for _, row in pattern_counts.iterrows():
        report.append(f"- Event count for {row.agreement_pattern} = {int(row.events)}.")
    report += [
        "", "## Limits of interpretation", "",
        "These fixed heuristics approximate only selected features of the full H→ZZ*→4l matrix element.",
        "In particular, the propagator-only approximation omits phase space, couplings, spin correlations and interference.",
        "The generator record may have no uniquely observable counterpart for 4e/4mu. Agreement cannot establish physical accuracy.",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / "compare_physical_pairing_rules_101.py")
    summary = {
        "status": "success", "fixed_events": 101, "valid_pairings_per_event": 2,
        "rules": list(RULES), "rule_agreement_counts": agreement.to_dict(),
        "all_three_agree": all_three, "agreement_patterns": dict(zip(pattern_counts.agreement_pattern, pattern_counts.events.astype(int))),
        "generator_record_agreement": generator_counts, "m_z_gev": MZ_GEV, "gamma_z_gev": GAMMA_Z_GEV,
        "input_sha256": EXPECTED,
        "limitations": [
            "Fixed interpretable heuristics, not a full matrix-element calculation.",
            "Generator record agreement is not physical correctness.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    artifacts = [
        "REPORT.md", "rule_agreement_counts.csv", "rule_agreement_percent.csv",
        "rule_selections_101.csv", "pairing_rule_scores_202.csv", "agreement_patterns.csv",
        "rule_definitions.csv", "summary.json", "compare_physical_pairing_rules_101.py",
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n", encoding="ascii"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
