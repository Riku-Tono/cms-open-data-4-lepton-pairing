"""Describe pairing-rule behavior in five fixed absolute-Delta-m bins."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, norm


WORKSPACE = Path(__file__).resolve().parent.parent
OUTPUT = WORKSPACE / "outputs" / "delta-m-bin-rule-behavior-101"
DELTA_M = WORKSPACE / "delta-m-distribution-101" / "event_delta_m_101.csv"
SELECTIONS = Path(__file__).resolve().parent.parent / "physical-pairing-rules-101/rule_selections_101.csv"
PERTURBATIONS = Path(__file__).resolve().parent.parent / "minimum-observable-perturbation-101/event_minimum_perturbations_101.csv"
EXPECTED = {
    "event_delta_m_101.csv": "DF6903972CAD67C8E915C2541FFC36A1F4F98E7EAECB12F3DDA1B80FAE0C8EEA",
    "rule_selections_101.csv": "44D691E884969E6AC0A456AFB7F2F15F77D0CA14B6ECA5938EDEB6108307AB91",
    "event_minimum_perturbations_101.csv": "BCACDB30638E8ECDB286AC2EC1F6CAE1DF244173AADC91E8D0B568E90C5DC961",
}
BINS = [-math.inf, 1.0, 2.0, 5.0, 10.0, math.inf]
LABELS = ["<1", "1-2", "2-5", "5-10", ">=10"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def cochran_armitage(successes: np.ndarray, totals: np.ndarray) -> tuple[float, float]:
    scores = np.arange(len(totals), dtype=float)
    total_success = successes.sum()
    total = totals.sum()
    proportion = total_success / total
    centered = scores - np.average(scores, weights=totals)
    numerator = float(np.sum(centered * successes))
    denominator = math.sqrt(float(proportion * (1.0 - proportion) * np.sum(totals * centered**2)))
    if denominator == 0.0:
        return math.nan, math.nan
    z = numerator / denominator
    return z, float(2.0 * norm.sf(abs(z)))


def build_events() -> pd.DataFrame:
    delta = pd.read_csv(DELTA_M)
    selections = pd.read_csv(SELECTIONS)
    perturbations = pd.read_csv(PERTURBATIONS)
    events = delta.merge(selections, on=["run", "luminosityBlock", "event", "event_id", "channel"], validate="one_to_one")
    events["delta_m_bin"] = pd.cut(events.delta_m_gev, bins=BINS, labels=LABELS, right=False, ordered=True)
    events["on_shell_symmetric_agree"] = events.on_shell_z_matching_id == events.symmetric_propagator_matching_id
    events["on_shell_compact_agree"] = events.on_shell_z_matching_id == events.compact_delta_r_matching_id
    events["symmetric_compact_agree"] = events.symmetric_propagator_matching_id == events.compact_delta_r_matching_id
    events["on_shell_generator_agree"] = events.on_shell_z_matching_id == events.generator_record_matching_id
    events["symmetric_generator_agree"] = events.symmetric_propagator_matching_id == events.generator_record_matching_id
    events["compact_generator_agree"] = events.compact_delta_r_matching_id == events.generator_record_matching_id
    ids = events[["generator_record_matching_id", "on_shell_z_matching_id", "symmetric_propagator_matching_id", "compact_delta_r_matching_id"]].to_numpy(int)
    majority = np.maximum((ids == 0).sum(axis=1), (ids == 1).sum(axis=1))
    events["vote_split"] = np.where(majority == 4, "4-0", np.where(majority == 3, "3-1", "2-2"))

    on_shell = perturbations[perturbations.rule == "on_shell_z"].copy()
    single_pt = on_shell[on_shell.family == "single_pt"][["event_id", "status", "minimum_absolute_change"]].rename(
        columns={"status": "on_shell_single_pt_status", "minimum_absolute_change": "on_shell_single_pt_boundary_fraction"}
    )
    any_single = (
        on_shell[on_shell.family.isin(["single_pt", "single_eta", "single_phi"])]
        .assign(found=lambda frame: frame.status == "boundary_found")
        .groupby("event_id", as_index=False).found.any()
        .rename(columns={"found": "on_shell_any_single_observable_flip"})
    )
    events = events.merge(single_pt, on="event_id", validate="one_to_one").merge(any_single, on="event_id", validate="one_to_one")
    events["on_shell_single_pt_flip"] = events.on_shell_single_pt_status == "boundary_found"
    return events


def aggregate(events: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for label in LABELS:
        group = events[events.delta_m_bin == label]
        row = {
            "delta_m_bin_gev": label,
            "events": len(group),
            "events_4e": int((group.channel == "4e").sum()),
            "events_4mu": int((group.channel == "4mu").sum()),
        }
        metrics = [
            "on_shell_symmetric_agree", "on_shell_compact_agree", "symmetric_compact_agree",
            "on_shell_generator_agree", "symmetric_generator_agree", "compact_generator_agree",
            "on_shell_single_pt_flip", "on_shell_any_single_observable_flip",
        ]
        for metric in metrics:
            count = int(group[metric].sum())
            row[f"{metric}_count"] = count
            row[f"{metric}_rate"] = count / len(group) if len(group) else math.nan
        for split in ("4-0", "3-1", "2-2"):
            count = int((group.vote_split == split).sum())
            row[f"vote_{split}_count"] = count
            row[f"vote_{split}_rate"] = count / len(group) if len(group) else math.nan
        rows.append(row)
    return pd.DataFrame(rows)


def contingency_tests(events: pd.DataFrame, table: pd.DataFrame) -> dict[str, object]:
    small = events.delta_m_gev < 5.0
    outcomes = {
        "on_shell_single_pt_flip": events.on_shell_single_pt_flip,
        "on_shell_symmetric_disagree": ~events.on_shell_symmetric_agree,
        "vote_2_2": events.vote_split == "2-2",
    }
    fisher = {}
    trend = {}
    totals = table.events.to_numpy(int)
    for name, outcome in outcomes.items():
        matrix = np.array([
            [int((small & outcome).sum()), int((small & ~outcome).sum())],
            [int((~small & outcome).sum()), int((~small & ~outcome).sum())],
        ])
        result = fisher_exact(matrix, alternative="two-sided")
        fisher[name] = {
            "comparison": "Delta m <5 GeV versus >=5 GeV",
            "table_rows_small_large_columns_yes_no": matrix.tolist(),
            "odds_ratio": None if not np.isfinite(result.statistic) else float(result.statistic),
            "p_two_sided_unadjusted": float(result.pvalue),
        }
        successes = np.array([
            int(outcome[events.delta_m_bin == label].sum()) for label in LABELS
        ])
        z, p = cochran_armitage(successes, totals)
        trend[name] = {
            "successes_by_ascending_delta_m_bin": successes.tolist(),
            "totals_by_bin": totals.tolist(),
            "z": z,
            "p_two_sided_unadjusted": p,
        }
    return {"fisher_exact_exploratory": fisher, "ordered_trend_exploratory": trend}


def make_figure(table: pd.DataFrame) -> None:
    x = np.arange(len(table))
    tick_labels = [f"{label}\n(n={int(count)})" for label, count in zip(LABELS, table.events)]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), constrained_layout=True)
    ax = axes[0, 0]
    ax.bar(x, table.events, color="#777777", alpha=0.75)
    for i, value in enumerate(table.events):
        ax.text(i, value + 1, str(int(value)), ha="center", va="bottom")
    ax.set_xticks(x, tick_labels)
    ax.set(ylabel="Events")
    ax.grid(axis="y", alpha=0.2)

    ax = axes[0, 1]
    ax.plot(x, 100 * table.on_shell_symmetric_agree_rate, marker="o", label="On-shell = Symmetric", color="#0072B2")
    ax.plot(x, 100 * table.on_shell_compact_agree_rate, marker="s", label="On-shell = Compact DeltaR", color="#D55E00")
    ax.set_xticks(x, tick_labels)
    ax.set(ylim=(-3, 103), ylabel="Agreement (%)")
    ax.legend()
    ax.grid(alpha=0.2)

    ax = axes[1, 0]
    bottom = np.zeros(len(table))
    for split, color in (("4-0", "#009E73"), ("3-1", "#56B4E9"), ("2-2", "#CC79A7")):
        values = 100 * table[f"vote_{split}_rate"].to_numpy()
        ax.bar(x, values, bottom=bottom, label=split, color=color, alpha=0.85)
        bottom += values
    ax.set_xticks(x, tick_labels)
    ax.set(ylim=(0, 100), ylabel="Events in bin (%)")
    ax.legend(title="4-rule vote")
    ax.grid(axis="y", alpha=0.2)

    ax = axes[1, 1]
    ax.plot(x, 100 * table.on_shell_single_pt_flip_rate, marker="o", label="Single-pT flip within +/-20%", color="#0072B2")
    ax.plot(x, 100 * table.on_shell_any_single_observable_flip_rate, marker="s", label="Any single-observable flip", color="#D55E00")
    ax.set_xticks(x, tick_labels)
    ax.set(ylim=(-3, 103), ylabel="Events with boundary (%)")
    ax.legend()
    ax.grid(alpha=0.2)
    fig.suptitle("Pairing-rule behavior by fixed Delta m bin (101 events)", fontsize=15, fontweight="bold")
    fig.savefig(OUTPUT / "delta_m_bin_rule_behavior.png", dpi=180)
    fig.savefig(OUTPUT / "delta_m_bin_rule_behavior.pdf", metadata={"Creator": Path(__file__).name, "CreationDate": None, "ModDate": None})
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for path, name in ((DELTA_M, "event_delta_m_101.csv"), (SELECTIONS, "rule_selections_101.csv"), (PERTURBATIONS, "event_minimum_perturbations_101.csv")):
        if sha256(path) != EXPECTED[name]:
            raise RuntimeError(f"Input hash mismatch: {name}")
    events = build_events()
    if len(events) != 101 or events.delta_m_bin.isna().any():
        raise RuntimeError("Expected 101 fully binned events")
    table = aggregate(events)
    if table.events.sum() != 101:
        raise RuntimeError("Bin count mismatch")
    tests = contingency_tests(events, table)
    events.to_csv(OUTPUT / "event_bin_rule_behavior_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    table.to_csv(OUTPUT / "delta_m_bin_rule_behavior.csv", index=False)
    (OUTPUT / "exploratory_tests.json").write_text(json.dumps(tests, indent=2), encoding="utf-8")
    make_figure(table)

    summary = {
        "status": "success", "fixed_events": 101,
        "bins_gev": LABELS,
        "bin_counts": dict(zip(LABELS, table.events.astype(int))),
        "key_rates": {
            label: {
                "events": int(row.events),
                "on_shell_symmetric_agreement": float(row.on_shell_symmetric_agree_rate),
                "vote_2_2": float(row["vote_2-2_rate"]),
                "on_shell_single_pt_flip_within_20_percent": float(row.on_shell_single_pt_flip_rate),
                "on_shell_generator_record_agreement": float(row.on_shell_generator_agree_rate),
            }
            for label, (_, row) in zip(LABELS, table.iterrows())
        },
        "exploratory_tests": tests,
        "input_sha256": EXPECTED,
        "limitations": [
            "Sparse first four bins; report counts with rates.",
            "Delta m and the On-shell perturbation boundary are mechanically related, so association is not independent validation.",
            "Generator-record agreement is not physical correctness.",
            "Tests are exploratory, unadjusted, and bin thresholds are descriptive rather than preregistered.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    report = [
        "# Pairing rules by Δm bin for the fixed 101 events", "",
        "## Counts in the fixed bins", "",
        "| Delta m bin | n | On-shell=Symmetric | 2-2 vote | On-shell single-pT flip | On-shell=Generator record |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, row in table.iterrows():
        report.append(
            f"| {row.delta_m_bin_gev} GeV | {int(row.events)} | "
            f"{int(row.on_shell_symmetric_agree_count)}/{int(row.events)} ({100*row.on_shell_symmetric_agree_rate:.1f}%) | "
            f"{int(row['vote_2-2_count'])}/{int(row.events)} ({100*row['vote_2-2_rate']:.1f}%) | "
            f"{int(row.on_shell_single_pt_flip_count)}/{int(row.events)} ({100*row.on_shell_single_pt_flip_rate:.1f}%) | "
            f"{int(row.on_shell_generator_agree_count)}/{int(row.events)} ({100*row.on_shell_generator_agree_rate:.1f}%) |"
        )
    flip_fisher = tests["fisher_exact_exploratory"]["on_shell_single_pt_flip"]
    flip_trend = tests["ordered_trend_exploratory"]["on_shell_single_pt_flip"]
    report += [
        "", "## Descriptive results", "",
        "- A change of at most ±20% in a single pT flipped the on-shell selection in all five events with Δm < 5 GeV and in none of the 96 events with Δm ≥ 5 GeV.",
        f"- Fisher exact test for <5 vs ≥5 GeV, unadjusted p={flip_fisher['p_two_sided_unadjusted']:.3e}.",
        f"- Ordered trend across the five fixed bins, z={flip_trend['z']:.3f}, unadjusted p={flip_trend['p_two_sided_unadjusted']:.3e}.",
        "- Δm closely tracks the on-shell score difference. Its relationship to flip distance does not independently validate a predictor.", "",
        "## Limitations", "",
        "Report counts alongside rates because the first four bins contain only 2, 1, 2 and 6 events.",
        "Agreement with the generator record measures a bookkeeping convention. All tests are exploratory and unadjusted. The bin edges were not preregistered.", "",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / Path(__file__).name)
    artifacts = [
        "REPORT.md", "event_bin_rule_behavior_101.csv", "delta_m_bin_rule_behavior.csv",
        "exploratory_tests.json", "delta_m_bin_rule_behavior.png", "delta_m_bin_rule_behavior.pdf",
        "summary.json", Path(__file__).name,
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n", encoding="ascii"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
