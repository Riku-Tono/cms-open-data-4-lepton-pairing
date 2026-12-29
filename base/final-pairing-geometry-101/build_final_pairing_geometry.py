"""Build the fixed 101-event rule-agreement and decision-geometry summary."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
os.environ.setdefault("MPLCONFIGDIR", str(PROJECT / "work" / "mpl-cache-final-pairing"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


OUTPUT = PROJECT / "outputs" / "final-pairing-geometry-101"
SELECTIONS = PROJECT / "physical-pairing-rules-101" / "rule_selections_101.csv"
SCORES = PROJECT / "physical-pairing-rules-101" / "pairing_rule_scores_202.csv"
CLASSIFICATIONS = PROJECT / "pairing-rule-strength-101" / "event_classification_101.csv"
EXPECTED = {
    "rule_selections_101.csv": "44D691E884969E6AC0A456AFB7F2F15F77D0CA14B6ECA5938EDEB6108307AB91",
    "pairing_rule_scores_202.csv": "4CB779E3177E2A901D7E03E8DFC37DF5BCA503B4F22155FA318F213FB5214E72",
    "event_classification_101.csv": "5032164C27187A346E0E92C2A2564D874AF59445C8A93628FD7A99537A57360C",
}
MZ = 91.2
RULES = ("generator", "on_shell_z", "symmetric", "compact_delta_r")
RULE_LABELS = {
    "generator": "Generator\nrecord*",
    "on_shell_z": "On-shell Z",
    "symmetric": "Symmetric\npropagator",
    "compact_delta_r": "Compact ΔR",
}
RULE_COLUMNS = {
    "generator": "generator_record_matching_id",
    "on_shell_z": "on_shell_z_matching_id",
    "symmetric": "symmetric_propagator_matching_id",
    "compact_delta_r": "compact_delta_r_matching_id",
}
CLASS_COLORS = {"stable": "#2b6f9f", "rule_dependent": "#d07a36", "near_tie": "#a33f3f"}
CLASS_LABELS = {"stable": "Stable (65)", "rule_dependent": "Rule-dependent (34)", "near_tie": "Near tie (2)"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def verify_inputs() -> None:
    for path in (SELECTIONS, SCORES, CLASSIFICATIONS):
        actual = sha256(path)
        if actual != EXPECTED[path.name]:
            raise RuntimeError(f"Input hash mismatch for {path.name}: {actual}")


def build_agreement(selections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    counts = pd.DataFrame(index=RULES, columns=RULES, dtype=int)
    for first in RULES:
        for second in RULES:
            counts.loc[first, second] = int(
                (selections[RULE_COLUMNS[first]] == selections[RULE_COLUMNS[second]]).sum()
            )
    counts = counts.astype(int)
    return counts, 100.0 * counts / len(selections)


def build_votes(selections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    for _, event in selections.iterrows():
        selected = {rule: int(event[RULE_COLUMNS[rule]]) for rule in RULES}
        sizes = sorted(pd.Series(list(selected.values())).value_counts().tolist(), reverse=True)
        split = "4-0" if sizes == [4] else "3-1" if sizes == [3, 1] else "2-2"
        rows.append({
            "event_id": event.event_id, "channel": event.channel,
            **{f"{rule}_matching_id": value for rule, value in selected.items()},
            "vote_split": split,
        })
    event_votes = pd.DataFrame(rows)
    vote_counts = (
        event_votes.vote_split.value_counts().reindex(["4-0", "3-1", "2-2"], fill_value=0)
        .rename_axis("vote_split").reset_index(name="events")
    )
    vote_counts["fraction"] = vote_counts.events / len(event_votes)
    return event_votes, vote_counts


def build_geometry(scores: pd.DataFrame, classifications: pd.DataFrame) -> pd.DataFrame:
    classes = classifications.set_index("event_id")
    rows = []
    for event_id, group in scores.groupby("event_id", sort=True):
        group = group.sort_values("matching_id").reset_index(drop=True)
        if len(group) != 2 or list(group.matching_id.astype(int)) != [0, 1]:
            raise RuntimeError(f"Bad pairing rows for {event_id}")
        a, b = group.iloc[0], group.iloc[1]
        a_d1 = abs(float(a.m_z1_gev) - MZ)
        b_d1 = abs(float(b.m_z1_gev) - MZ)
        a_d2 = abs(float(a.m_z2_gev) - MZ)
        b_d2 = abs(float(b.m_z2_gev) - MZ)
        delta_d1_sq = a_d1**2 - b_d1**2
        delta_d2_sq = a_d2**2 - b_d2**2
        denominator = delta_d1_sq - delta_d2_sq
        crossing = -delta_d2_sq / denominator if abs(denominator) > 1e-12 else np.nan
        info = classes.loc[event_id]
        rows.append({
            "event_id": event_id, "channel": str(info.channel),
            "classification": str(info.classification),
            "matching_0_pairing": str(a.pairing), "matching_1_pairing": str(b.pairing),
            "delta_d1_squared_gev2": delta_d1_sq,
            "delta_d2_squared_gev2": delta_d2_sq,
            "delta_d1_squared_over_100": delta_d1_sq / 100.0,
            "delta_d2_squared_over_100": delta_d2_sq / 100.0,
            "selected_at_w0p50": int(info.selected_at_w0p50),
            "selected_at_w1p00": int(info.selected_at_w1p00),
            "selection_flips_in_scan": bool(info.selection_flips_in_scan),
            "analytic_crossing_from_masses": float(crossing),
            "stored_analytic_flip_weight": (
                float(info.analytic_flip_weight) if pd.notna(info.analytic_flip_weight) else np.nan
            ),
        })
    geometry = pd.DataFrame(rows)
    if len(geometry) != 101:
        raise RuntimeError("Expected 101 geometry rows")
    stored = geometry.dropna(subset=["stored_analytic_flip_weight"])
    max_diff = float(
        np.max(np.abs(stored.analytic_crossing_from_masses - stored.stored_analytic_flip_weight))
    )
    if max_diff > 1e-12:
        raise RuntimeError(f"Analytic crossing mismatch: {max_diff}")
    return geometry


def plot_final(
    counts: pd.DataFrame, percentages: pd.DataFrame, vote_counts: pd.DataFrame,
    geometry: pd.DataFrame, output_png: Path, output_pdf: Path,
) -> None:
    fig = plt.figure(figsize=(16.6, 6.2))
    grid = fig.add_gridspec(1, 3, width_ratios=[1.05, 0.72, 1.55], wspace=0.34)
    ax_matrix = fig.add_subplot(grid[0, 0])
    ax_votes = fig.add_subplot(grid[0, 1])
    ax_geo = fig.add_subplot(grid[0, 2])

    matrix = counts.to_numpy(float)
    image = ax_matrix.imshow(matrix, cmap="Blues", vmin=0, vmax=101)
    for row in range(4):
        for col in range(4):
            value = int(matrix[row, col])
            color = "white" if value >= 70 else "#222222"
            ax_matrix.text(
                col, row, f"{value}\n({percentages.iloc[row, col]:.1f}%)",
                ha="center", va="center", color=color, fontsize=10,
            )
    labels = [RULE_LABELS[rule] for rule in RULES]
    ax_matrix.set_xticks(range(4), labels, rotation=32, ha="right")
    ax_matrix.set_yticks(range(4), labels)
    ax_matrix.set_title("A  Pairwise agreement (n=101)", loc="left", fontweight="bold")
    ax_matrix.tick_params(length=0)
    for spine in ax_matrix.spines.values():
        spine.set_visible(False)
    colorbar = fig.colorbar(image, ax=ax_matrix, fraction=0.046, pad=0.03)
    colorbar.set_label("Agreement count")
    ax_matrix.text(
        0.0, -0.30, "*Generator record is an internal reference,\nnot an observable rule.",
        transform=ax_matrix.transAxes, fontsize=8, color="#444444",
    )

    positions = np.arange(3)
    values = vote_counts.events.to_numpy(int)
    bars = ax_votes.bar(positions, values, color=["#2b6f9f", "#6f8fa6", "#d07a36"], width=0.68)
    for bar, value in zip(bars, values, strict=True):
        ax_votes.text(bar.get_x() + bar.get_width() / 2, value + 1.2, str(value), ha="center", fontsize=12)
    ax_votes.set_xticks(positions, vote_counts.vote_split)
    ax_votes.set_ylim(0, max(values) + 10)
    ax_votes.set_ylabel("Events")
    ax_votes.set_title("B  Four-way vote split", loc="left", fontweight="bold")
    ax_votes.spines[["top", "right"]].set_visible(False)
    ax_votes.grid(axis="y", alpha=0.2)
    ax_votes.set_axisbelow(True)
    ax_votes.text(
        0.0, -0.22, "Only two valid pairings exist per event;\na four-way ABCD split is impossible.",
        transform=ax_votes.transAxes, fontsize=8, color="#444444",
    )

    for classification in ("stable", "rule_dependent", "near_tie"):
        group = geometry[geometry.classification == classification]
        marker = "o" if classification == "stable" else "s" if classification == "rule_dependent" else "*"
        size = 30 if classification == "stable" else 42 if classification == "rule_dependent" else 150
        ax_geo.scatter(
            group.delta_d1_squared_over_100, group.delta_d2_squared_over_100,
            c=CLASS_COLORS[classification], marker=marker, s=size, alpha=0.78,
            edgecolors="white", linewidths=0.45, label=CLASS_LABELS[classification], zorder=3,
        )
    xlim = (-65.0, 65.0)
    ylim = (-60.0, 50.0)
    xs = np.linspace(*xlim, 400)
    for weight, style, label in (
        (0.50, "-", "w=0.50"), (0.75, "--", "w=0.75"), (0.90, ":", "w=0.90")
    ):
        ys = -(weight / (1.0 - weight)) * xs
        mask = (ys >= ylim[0]) & (ys <= ylim[1])
        ax_geo.plot(xs[mask], ys[mask], linestyle=style, color="#555555", lw=1.2, label=label, zorder=1)
    ax_geo.axvline(0.0, color="#111111", lw=1.3, label="w=1.00", zorder=1)
    ax_geo.axhline(0.0, color="#bbbbbb", lw=0.8, zorder=0)
    edge_labels = {"1:604:181002": "181002", "1:608:182172": "182172"}
    offsets = {"1:604:181002": (10, -16), "1:608:182172": (10, 12)}
    for event_id, label in edge_labels.items():
        row = geometry[geometry.event_id == event_id].iloc[0]
        ax_geo.annotate(
            label, (row.delta_d1_squared_over_100, row.delta_d2_squared_over_100),
            xytext=offsets[event_id], textcoords="offset points", fontsize=8, fontweight="bold",
            arrowprops={"arrowstyle": "-", "color": "#555555", "lw": 0.7},
        )
    ax_geo.set_xlim(*xlim)
    ax_geo.set_ylim(*ylim)
    ax_geo.set_xlabel(r"$\Delta d_1^2 / 100$  [GeV$^2$]  (matching 0 − matching 1)")
    ax_geo.set_ylabel(r"$\Delta d_2^2 / 100$  [GeV$^2$]  (matching 0 − matching 1)")
    ax_geo.set_title("C  Mass-rule decision geometry", loc="left", fontweight="bold")
    ax_geo.spines[["top", "right"]].set_visible(False)
    ax_geo.grid(alpha=0.16)
    class_handles = [
        Line2D([0], [0], marker="o" if key == "stable" else "s" if key == "rule_dependent" else "*",
               color="none", markerfacecolor=CLASS_COLORS[key], markeredgecolor="white",
               markersize=7 if key != "near_tie" else 10, label=CLASS_LABELS[key])
        for key in ("stable", "rule_dependent", "near_tie")
    ]
    line_handles = [
        Line2D([0], [0], color="#555555", lw=1.2, ls=style, label=label)
        for style, label in (("-", "w=0.50"), ("--", "w=0.75"), (":", "w=0.90"))
    ] + [Line2D([0], [0], color="#111111", lw=1.3, label="w=1.00")]
    first_legend = ax_geo.legend(handles=class_handles, frameon=False, loc="upper left", fontsize=8)
    ax_geo.add_artist(first_legend)
    ax_geo.legend(handles=line_handles, frameon=False, loc="lower right", fontsize=8, ncol=2)
    ax_geo.text(
        0.0, -0.22,
        "Boundary: " + r"$w\Delta d_1^2 + (1-w)\Delta d_2^2 = 0$" + "\nSides select matching 0 or 1.",
        transform=ax_geo.transAxes, fontsize=8, color="#444444",
    )

    fig.suptitle("Fixed 101-event pairing-rule geometry", fontsize=15, fontweight="bold", y=1.02)
    fig.subplots_adjust(bottom=0.27, top=0.88)
    fig.savefig(output_png, dpi=210, bbox_inches="tight")
    fig.savefig(
        output_pdf,
        bbox_inches="tight",
        metadata={"Creator": "build_final_pairing_geometry.py", "CreationDate": None, "ModDate": None},
    )
    plt.close(fig)


def main() -> None:
    verify_inputs()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    selections = pd.read_csv(SELECTIONS)
    scores = pd.read_csv(SCORES)
    classifications = pd.read_csv(CLASSIFICATIONS)
    if len(selections) != 101 or len(scores) != 202 or len(classifications) != 101:
        raise RuntimeError("Input row count drift")

    counts, percentages = build_agreement(selections)
    event_votes, vote_counts = build_votes(selections)
    geometry = build_geometry(scores, classifications)
    if geometry.classification.value_counts().to_dict() != {
        "stable": 65, "rule_dependent": 34, "near_tie": 2
    }:
        raise RuntimeError("Classification count drift")
    if vote_counts.set_index("vote_split").events.to_dict() != {"4-0": 12, "3-1": 56, "2-2": 33}:
        raise RuntimeError("Vote split count drift")

    labeled_counts = counts.rename(index=RULE_LABELS, columns=RULE_LABELS)
    labeled_percentages = percentages.rename(index=RULE_LABELS, columns=RULE_LABELS)
    labeled_counts.to_csv(OUTPUT / "agreement_counts_4x4.csv", index_label="rule")
    labeled_percentages.to_csv(OUTPUT / "agreement_percent_4x4.csv", index_label="rule", float_format="%.3f")
    vote_counts.to_csv(OUTPUT / "vote_split_counts.csv", index=False)
    event_votes.to_csv(OUTPUT / "event_rule_votes_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    geometry.to_csv(OUTPUT / "decision_geometry_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    plot_final(
        counts, percentages, vote_counts, geometry,
        OUTPUT / "final_pairing_geometry.png", OUTPUT / "final_pairing_geometry.pdf",
    )

    report = [
        "# Pairing-rule geometry in 101 events", "",
        "## Scope", "",
        "- The analysis reuses the fixed 101 same-flavour events without further downloads, CMS processing or random draws.",
        "- Every event admits two complete OSSF pairings.",
        "- The generator record serves as an internal reference. It cannot establish a unique observable history.",
        "", "## 1. Agreement counts for four choices", "",
        "| | Generator record | On-shell Z | Symmetric propagator | Compact DeltaR |",
        "|---|---:|---:|---:|---:|",
        "| Generator record | 101 | 59 | 59 | 43 |",
        "| On-shell Z | 59 | 101 | 99 | 23 |",
        "| Symmetric propagator | 59 | 99 | 101 | 23 |",
        "| Compact DeltaR | 43 | 23 | 23 | 101 |",
        "", "The two mass rules agree in 99/101 events. Each agrees with Compact DeltaR in 23/101.",
        "", "## 2. Four-way vote split", "",
        "| vote split | events |",
        "|---|---:|",
        "| 4-0 | 12 |",
        "| 3-1 | 56 |",
        "| 2-2 | 33 |",
        "", "The two available pairings preclude four distinct choices (ABCD).",
        "", "## 3. Decision boundaries", "",
        "For matchings 0 and 1, set `x=Delta(d1^2)` and `y=Delta(d2^2)`.",
        "The mass rule with weight w changes selection across `w*x+(1-w)*y=0`.",
        "These coordinates show differences between the candidates directly. A single selected (mZ1,mZ2) point would omit the alternative.",
        "Colours show the fixed classes of 65 stable, 34 rule-dependent and 2 near-tie events.",
        "", "## Interpretation", "",
        "- Panels A and B summarise existing choices. They imply no new physical law or performance gain.",
        "- Panel C expresses the existing weight scan as decision boundaries.",
        "- Agreement and disagreement between rules do not establish physical correctness or error.",
        "- This analysis omitted matrix elements, interference, detector systematics and background distributions.",
        "- A subsequent perturbation audit can use these files as input. This run ended before that step.",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / "build_final_pairing_geometry.py")
    max_crossing_diff = float(
        np.max(np.abs(
            geometry.dropna(subset=["stored_analytic_flip_weight"]).analytic_crossing_from_masses
            - geometry.dropna(subset=["stored_analytic_flip_weight"]).stored_analytic_flip_weight
        ))
    )
    summary = {
        "status": "success", "fixed_events": 101, "valid_pairings_per_event": 2,
        "agreement_counts": counts.to_dict(),
        "vote_split_counts": vote_counts.set_index("vote_split").events.astype(int).to_dict(),
        "classification_counts": geometry.classification.value_counts().to_dict(),
        "decision_coordinates": {
            "x": "(d1_matching0^2 - d1_matching1^2) / 100 GeV^2",
            "y": "(d2_matching0^2 - d2_matching1^2) / 100 GeV^2",
            "boundary": "w*x + (1-w)*y = 0",
        },
        "analytic_crossing_max_abs_reproduction_error": max_crossing_diff,
        "input_sha256": EXPECTED,
        "next_stage_perturbation_audit_executed": False,
        "limitations": [
            "Generator record is an internal reference, not unique physical truth.",
            "No matrix elements, interference, detector systematics, or backgrounds were calculated.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    artifacts = [
        "REPORT.md", "agreement_counts_4x4.csv", "agreement_percent_4x4.csv",
        "vote_split_counts.csv", "event_rule_votes_101.csv", "decision_geometry_101.csv",
        "final_pairing_geometry.png", "final_pairing_geometry.pdf", "summary.json",
        "build_final_pairing_geometry.py",
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n",
        encoding="ascii",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
