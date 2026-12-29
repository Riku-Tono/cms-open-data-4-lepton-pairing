"""Fixed 101-event sensitivity scan of two same-flavour pairings."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import shutil
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parent.parent
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / "work" / "mpl-cache-pairing-strength"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


OUTPUT = (
    PROJECT_ROOT / "outputs" / "pairing-rule-strength-101"
)
INPUT = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/truth_validation/outputs/fixed_1000"
MATCHINGS = INPUT / "truth_matchings.csv"
EVENTS = INPUT / "truth_events.csv"
EXPECTED = {
    "truth_matchings.csv": "098EE259C5C25ABFBE31E77B92B3F0C7F85F7DE3E5AD6D764598C633EEFEE7BA",
    "truth_events.csv": "431CD1DABBE8485F6A53EA37E8FE64C122AEABF6498CC497125B3894F3C30D1D",
}
MZ = 91.2
WEIGHTS = np.linspace(0.50, 1.00, 501)
NEAR_TIE_GEV = 1.0


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def cost(row: pd.Series, weight: float) -> float:
    return weight * float(row.d1_gev) ** 2 + (1.0 - weight) * float(row.d2_gev) ** 2


def winner(group: pd.DataFrame, weight: float) -> pd.Series:
    values = group.apply(lambda row: cost(row, weight), axis=1).to_numpy(float)
    return group.iloc[int(np.argmin(values))]


def analytic_crossing(a: pd.Series, b: pd.Series) -> float | None:
    # Solve w*a.d1^2 + (1-w)*a.d2^2 = w*b.d1^2 + (1-w)*b.d2^2.
    delta_d1 = float(a.d1_gev) ** 2 - float(b.d1_gev) ** 2
    delta_d2 = float(a.d2_gev) ** 2 - float(b.d2_gev) ** 2
    denominator = delta_d1 - delta_d2
    if abs(denominator) < 1e-12:
        return None
    return -delta_d2 / denominator


def build_tables(matchings: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    pairs = matchings[matchings.channel.isin(["4e", "4mu"])].copy()
    pairs["event_id"] = (
        pairs.run.astype(str) + ":" + pairs.luminosityBlock.astype(str) + ":" + pairs.event.astype(str)
    )
    pairs["d1_gev"] = (pairs.m_z1_gev - MZ).abs()
    pairs["d2_gev"] = (pairs.m_z2_gev - MZ).abs()
    pairs["cost_w0p50"] = 0.5 * (pairs.d1_gev**2 + pairs.d2_gev**2)
    pairs["cost_w1p00"] = pairs.d1_gev**2
    pairs = pairs.sort_values(["run", "luminosityBlock", "event", "matching_id"]).reset_index(drop=True)
    group_cols = ["run", "luminosityBlock", "event", "event_id", "channel"]
    groups = list(pairs.groupby(group_cols, sort=True))
    if len(groups) != 101 or any(len(group) != 2 for _, group in groups):
        raise RuntimeError("Expected exactly 101 same-flavour events with two pairings each")

    event_rows: list[dict[str, object]] = []
    scan_rows: list[dict[str, object]] = []
    for key, group in groups:
        group = group.sort_values("matching_id").reset_index(drop=True)
        a, b = group.iloc[0], group.iloc[1]
        current = winner(group, 1.0)
        equal = winner(group, 0.5)
        crossing = analytic_crossing(a, b)
        current_gap = abs(float(a.d1_gev) - float(b.d1_gev))
        flips_in_scan = (
            int(current.matching_id) != int(equal.matching_id)
            and crossing is not None and 0.5 <= crossing <= 1.0
        )
        if current_gap <= NEAR_TIE_GEV:
            classification = "near_tie"
        elif flips_in_scan:
            classification = "rule_dependent"
        else:
            classification = "stable"
        event_rows.append({
            "run": key[0], "luminosityBlock": key[1], "event": key[2], "event_id": key[3],
            "channel": key[4], "classification": classification,
            "current_z1_gap_gev": current_gap,
            "selected_at_w0p50": int(equal.matching_id), "selected_at_w1p00": int(current.matching_id),
            "pairing_at_w0p50": str(equal.pairing), "pairing_at_w1p00": str(current.pairing),
            "generator_pairing_id": int(group.loc[group.is_truth == 1, "matching_id"].iloc[0]),
            "generator_pairing": str(group.loc[group.is_truth == 1, "pairing"].iloc[0]),
            "selection_flips_in_scan": bool(flips_in_scan),
            "analytic_flip_weight": float(crossing) if flips_in_scan else None,
        })
        for weight in WEIGHTS:
            costs = np.array([cost(a, weight), cost(b, weight)])
            selected_local = int(np.argmin(costs))
            selected = group.iloc[selected_local]
            other = group.iloc[1 - selected_local]
            scan_rows.append({
                "run": key[0], "luminosityBlock": key[1], "event": key[2], "event_id": key[3],
                "channel": key[4], "weight": float(weight),
                "selected_matching_id": int(selected.matching_id), "selected_pairing": str(selected.pairing),
                "selected_is_generator_pairing": int(selected.is_truth),
                "selected_cost": float(costs[selected_local]), "other_cost": float(costs[1 - selected_local]),
                "cost_margin": float(costs[1 - selected_local] - costs[selected_local]),
                "selected_mz1_gev": float(selected.m_z1_gev), "selected_mz2_gev": float(selected.m_z2_gev),
                "other_matching_id": int(other.matching_id),
            })

    events = pd.DataFrame(event_rows).sort_values(["run", "luminosityBlock", "event"]).reset_index(drop=True)
    scan = pd.DataFrame(scan_rows)
    return pairs, events, scan


def select_representatives(events: pd.DataFrame, scan: pd.DataFrame) -> dict[str, str]:
    near = events[events.classification == "near_tie"].sort_values("current_z1_gap_gev").iloc[0]
    dependent = events[events.classification == "rule_dependent"].copy()
    median_flip = float(dependent.analytic_flip_weight.median())
    dep = dependent.iloc[(dependent.analytic_flip_weight - median_flip).abs().argsort().iloc[0]]
    stable = events[events.classification == "stable"].copy()
    min_margin = scan.groupby("event_id").cost_margin.min()
    stable["min_scan_margin"] = stable.event_id.map(min_margin)
    sta = stable.sort_values("min_scan_margin", ascending=False).iloc[0]
    return {"stable": str(sta.event_id), "rule_dependent": str(dep.event_id), "near_tie": str(near.event_id)}


def plot_scan(events: pd.DataFrame, scan: pd.DataFrame, output: Path) -> None:
    aggregate = scan.groupby("weight").agg(
        generator_record_agreement=("selected_is_generator_pairing", "sum"),
    ).reset_index()
    current_ids = events.set_index("event_id").selected_at_w1p00
    scan["differs_from_current"] = scan.apply(
        lambda row: int(row.selected_matching_id) != int(current_ids.loc[row.event_id]), axis=1
    )
    changed = scan.groupby("weight").differs_from_current.sum().reset_index()
    flips = events.loc[events.classification == "rule_dependent", "analytic_flip_weight"].dropna()

    fig, axes = plt.subplots(2, 1, figsize=(9.2, 6.6), sharex=True, gridspec_kw={"height_ratios": [1.25, 1]})
    axes[0].plot(aggregate.weight, aggregate.generator_record_agreement, color="#245f8f", lw=2)
    axes[0].axhline(59, color="#777777", ls="--", lw=1, label="current rule: 59/101")
    axes[0].set_ylabel("Agreement with generator record / 101")
    axes[0].set_title("Pairing sensitivity to on-shell-Z emphasis")
    axes[0].legend(frameon=False, loc="best")
    axes[1].plot(changed.weight, changed.differs_from_current, color="#a4473d", lw=2)
    axes[1].scatter(flips, np.zeros(len(flips)), marker="|", s=90, color="#333333", alpha=0.6,
                    label="analytic flip points")
    axes[1].set_ylabel("Selections different from w=1")
    axes[1].set_xlabel("On-shell-Z emphasis w  (0.5 = equal Z1/Z2, 1 = Z1 only)")
    axes[1].legend(frameon=False, loc="upper right")
    for ax in axes:
        ax.grid(alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlim(0.5, 1.0)
    fig.tight_layout()
    fig.savefig(output, dpi=190, bbox_inches="tight")
    plt.close(fig)


def plot_representatives(
    pairs: pd.DataFrame, events: pd.DataFrame, representatives: dict[str, str], output: Path
) -> None:
    labels = {"stable": "Stable", "rule_dependent": "Rule-dependent", "near_tie": "Near tie"}
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.3), sharex=True)
    for ax, category in zip(axes, ("stable", "rule_dependent", "near_tie"), strict=True):
        event_id = representatives[category]
        group = pairs[pairs.event_id == event_id].sort_values("matching_id")
        event = events[events.event_id == event_id].iloc[0]
        a, b = group.iloc[0], group.iloc[1]
        delta = np.array([cost(b, w) - cost(a, w) for w in WEIGHTS]) / 100.0
        ax.plot(WEIGHTS, delta, color="#245f8f", lw=2)
        ax.axhline(0, color="#333333", lw=1)
        if bool(event.selection_flips_in_scan):
            ax.axvline(float(event.analytic_flip_weight), color="#a4473d", ls="--", lw=1.5)
        ax.fill_between(WEIGHTS, 0, delta, where=delta >= 0, color="#6fa8c9", alpha=0.25)
        ax.fill_between(WEIGHTS, 0, delta, where=delta < 0, color="#cf8a82", alpha=0.25)
        ax.set_title(f"{labels[category]}\nevent {int(event.event)} ({event.channel})")
        ax.set_xlabel("w")
        ax.grid(alpha=0.18)
        ax.spines[["top", "right"]].set_visible(False)
        ax.text(
            0.02, 0.98,
            f"A {a.pairing}: ({a.m_z1_gev:.1f}, {a.m_z2_gev:.1f}) GeV\n"
            f"B {b.pairing}: ({b.m_z1_gev:.1f}, {b.m_z2_gev:.1f}) GeV",
            transform=ax.transAxes, va="top", fontsize=8,
        )
    axes[0].set_ylabel("Cost(B) - Cost(A), divided by 100")
    fig.suptitle("Representative two-pairing score crossings", y=1.02)
    fig.tight_layout()
    fig.savefig(output, dpi=190, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for path in (MATCHINGS, EVENTS):
        if sha256(path) != EXPECTED[path.name]:
            raise RuntimeError(f"Input hash mismatch: {path.name}")
    raw_matchings = pd.read_csv(MATCHINGS)
    pairs, events, scan = build_tables(raw_matchings)
    representatives = select_representatives(events, scan)

    pairs.to_csv(OUTPUT / "pairings_202.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    events.to_csv(OUTPUT / "event_classification_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    scan.to_csv(OUTPUT / "strength_scan_50601.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    plot_scan(events, scan, OUTPUT / "strength_scan_overview.png")
    plot_representatives(pairs, events, representatives, OUTPUT / "representative_examples.png")

    counts = events.classification.value_counts().to_dict()
    flip_values = events.loc[events.selection_flips_in_scan, "analytic_flip_weight"].dropna()
    aggregate = scan.groupby("weight").selected_is_generator_pairing.sum()
    report = [
        "# Pairing-rule weight scan in 101 events", "",
        "## Conclusion", "",
        f"- Stable in {counts.get('stable', 0)}/101 events.",
        f"- Rule-dependent in {counts.get('rule_dependent', 0)}/101 events.",
        f"- Near ties in {counts.get('near_tie', 0)}/101 events (Z1 distance gap at most 1 GeV at w=1).",
        f"- The scan contained {int(events.selection_flips_in_scan.sum())} flip points. Near ties take classification priority, so this count can differ from the rule-dependent count.",
        "", "## Fixed sensitivity test", "",
        "For each pairing, define `d1=|mZ1-91.2|` and `d2=|mZ2-91.2|`.",
        "Choose the pairing that minimises `C(w)=w*d1^2+(1-w)*d2^2` at 501 values of w from 0.50 to 1.00 in steps of 0.001.",
        "At w=0.50 both Z candidates receive equal weight. At w=1.00 only the original Z1 distance matters. This simplified test represents neither an official CMS rule nor a matrix element.",
        "Multiplying the entire score by a positive constant preserves ranks. Adjusting the relative Z1/Z2 weights gives a simple test in which the ranking can change.",
        "", "## Classes in priority order", "",
        "1. Near tie if the two Z1 distances differ by at most 1 GeV at w=1.",
        "2. Rule-dependent if the event is outside the near-tie class and has an analytic flip point in 0.50 ≤ w ≤ 1.00.",
        "3. Stable otherwise.",
        "", "## Results", "",
        f"- Across all flip points, min={flip_values.min():.4f}, median={flip_values.median():.4f}, max={flip_values.max():.4f}.",
        f"- Agreement with the generator record was {int(aggregate.loc[0.5])}/101 at w=0.50 and {int(aggregate.loc[1.0])}/101 at w=1.00.",
        f"- The scan reached a maximum of {int(aggregate.max())}/101. This post hoc peak on the same events does not validate performance.",
        "", "## Examples", "",
        f"- Stable event {representatives['stable']}.",
        f"- Rule-dependent event {representatives['rule_dependent']}.",
        f"- Near-tie event {representatives['near_tie']}.",
        "", "## Limits of interpretation", "",
        "The generator stores one pairing for bookkeeping. It may have no unique observable counterpart for 4e/4mu.",
        "This scan measures sensitivity to the rule. It omits matrix elements, interference and signal sensitivity.",
        "Stability does not establish physical correctness and a flip does not establish error.",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / "analyze_pairing_strength_101.py")
    summary = {
        "status": "success", "fixed_events": 101, "pairing_rows": 202,
        "scan_weights": 501, "scan_rows": len(scan), "weight_min": 0.5, "weight_max": 1.0,
        "weight_step": 0.001, "near_tie_threshold_gev": NEAR_TIE_GEV,
        "classification_counts": counts, "events_with_flip_in_scan": int(events.selection_flips_in_scan.sum()),
        "flip_weight_min": float(flip_values.min()), "flip_weight_median": float(flip_values.median()),
        "flip_weight_max": float(flip_values.max()), "representatives": representatives,
        "generator_record_agreement_at_w0p50": int(aggregate.loc[0.5]),
        "generator_record_agreement_at_w1p00": int(aggregate.loc[1.0]),
        "posthoc_max_generator_record_agreement": int(aggregate.max()),
        "input_sha256": EXPECTED,
        "limitations": [
            "Sensitivity scan, not an official CMS pairing rule.",
            "Generator record is not assumed to be the unique observable physical truth.",
            "No matrix elements or interference were calculated.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    artifact_names = [
        "REPORT.md", "pairings_202.csv", "event_classification_101.csv", "strength_scan_50601.csv",
        "strength_scan_overview.png", "representative_examples.png", "summary.json",
        "analyze_pairing_strength_101.py",
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifact_names) + "\n",
        encoding="ascii",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
