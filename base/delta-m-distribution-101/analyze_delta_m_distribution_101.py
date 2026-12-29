"""Absolute and relative Z1-candidate degeneracy distributions for 101 events."""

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
from scipy.stats import spearmanr


WORKSPACE = Path(__file__).resolve().parent.parent
OUTPUT = WORKSPACE / "outputs" / "delta-m-distribution-101"
SCORES = Path(__file__).resolve().parent.parent / "physical-pairing-rules-101/pairing_rule_scores_202.csv"
LEPTONS = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_leptons.csv"
EXPECTED = {
    "pairing_rule_scores_202.csv": "4CB779E3177E2A901D7E03E8DFC37DF5BCA503B4F22155FA318F213FB5214E72",
    "truth_leptons.csv": "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
}
ABS_BINS = [-math.inf, 1, 2, 5, 10, 20, 40, 60, math.inf]
ABS_LABELS = ["<1", "1-2", "2-5", "5-10", "10-20", "20-40", "40-60", ">=60"]
REL_BINS = [-math.inf, 0.02, 0.05, 0.10, 0.20, 0.40, 0.80, math.inf]
REL_LABELS = ["<2%", "2-5%", "5-10%", "10-20%", "20-40%", "40-80%", ">=80%"]
TARGETS = {"1:604:181079", "1:604:181002"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def m4l_table(leptons: pd.DataFrame) -> pd.DataFrame:
    table = leptons.copy()
    table["px"] = table.reco_pt * np.cos(table.reco_phi)
    table["py"] = table.reco_pt * np.sin(table.reco_phi)
    table["pz"] = table.reco_pt * np.sinh(table.reco_eta)
    table["energy"] = np.sqrt(table.px**2 + table.py**2 + table.pz**2 + table.reco_mass**2)
    grouped = table.groupby(["run", "luminosityBlock", "event"], as_index=False)[["energy", "px", "py", "pz"]].sum()
    grouped["m4l_gev"] = np.sqrt(np.maximum(0.0, grouped.energy**2 - grouped.px**2 - grouped.py**2 - grouped.pz**2))
    return grouped[["run", "luminosityBlock", "event", "m4l_gev"]]


def build_events(scores: pd.DataFrame, leptons: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for event_id, group in scores.groupby("event_id", sort=False):
        group = group.sort_values("matching_id")
        if len(group) != 2:
            raise RuntimeError(f"Expected two pairings for {event_id}")
        first, second = group.iloc[0], group.iloc[1]
        mean = 0.5 * (float(first.m_z1_gev) + float(second.m_z1_gev))
        delta = abs(float(first.m_z1_gev) - float(second.m_z1_gev))
        rows.append({
            "run": int(first.run), "luminosityBlock": int(first.luminosityBlock), "event": int(first.event),
            "event_id": event_id, "channel": first.channel,
            "m_z1_matching_0_gev": float(first.m_z1_gev),
            "m_z1_matching_1_gev": float(second.m_z1_gev),
            "mean_z1_gev": mean,
            "delta_m_gev": delta,
            "relative_delta_m": delta / mean,
            "delta_m_over_m4l": np.nan,
            "closest_z1_distance_to_91p2_gev": min(abs(float(first.m_z1_gev) - 91.2), abs(float(second.m_z1_gev) - 91.2)),
        })
    events = pd.DataFrame(rows).merge(m4l_table(leptons), on=["run", "luminosityBlock", "event"], how="left")
    events["delta_m_over_m4l"] = events.delta_m_gev / events.m4l_gev
    events["absolute_rank"] = events.delta_m_gev.rank(method="first").astype(int)
    events["relative_rank"] = events.relative_delta_m.rank(method="first").astype(int)
    return events.sort_values("absolute_rank").reset_index(drop=True)


def distribution_stats(events: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for channel, group in [("all", events), *events.groupby("channel")]:
        rows.append({
            "channel": channel, "events": len(group),
            "delta_m_min_gev": group.delta_m_gev.min(),
            "delta_m_q10_gev": group.delta_m_gev.quantile(0.10),
            "delta_m_q25_gev": group.delta_m_gev.quantile(0.25),
            "delta_m_median_gev": group.delta_m_gev.median(),
            "delta_m_q75_gev": group.delta_m_gev.quantile(0.75),
            "delta_m_q90_gev": group.delta_m_gev.quantile(0.90),
            "delta_m_max_gev": group.delta_m_gev.max(),
            "relative_min": group.relative_delta_m.min(),
            "relative_q25": group.relative_delta_m.quantile(0.25),
            "relative_median": group.relative_delta_m.median(),
            "relative_q75": group.relative_delta_m.quantile(0.75),
            "relative_max": group.relative_delta_m.max(),
        })
    return pd.DataFrame(rows)


def bin_counts(events: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for metric, bins, labels in (
        ("delta_m_gev", ABS_BINS, ABS_LABELS),
        ("relative_delta_m", REL_BINS, REL_LABELS),
    ):
        for channel, group in [("all", events), *events.groupby("channel")]:
            categories = pd.cut(group[metric], bins=bins, labels=labels, right=False)
            counts = categories.value_counts(sort=False)
            for label, count in counts.items():
                rows.append({
                    "metric": metric, "channel": channel, "bin": str(label),
                    "events": int(count), "fraction": float(count / len(group)),
                })
    return pd.DataFrame(rows)


def make_figure(events: pd.DataFrame) -> None:
    colors = {"4e": "#0072B2", "4mu": "#D55E00"}
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), constrained_layout=True)
    ax = axes[0, 0]
    bins = np.arange(0, 85, 5)
    for channel in ("4e", "4mu"):
        values = events.loc[events.channel == channel, "delta_m_gev"]
        ax.hist(values, bins=bins, histtype="step", linewidth=2, label=f"{channel} (n={len(values)})", color=colors[channel])
    for _, row in events[events.event_id.isin(TARGETS)].iterrows():
        ax.axvline(row.delta_m_gev, color="#009E73", linewidth=1.5, alpha=0.8)
    ax.set(xlabel="Absolute Z1-candidate gap, Delta m (GeV)", ylabel="Events")
    ax.legend()
    ax.grid(alpha=0.2)

    ax = axes[0, 1]
    for channel in ("4e", "4mu"):
        values = np.sort(events.loc[events.channel == channel, "delta_m_gev"].to_numpy())
        ax.step(values, np.arange(1, len(values) + 1) / len(values), where="post", label=channel, color=colors[channel])
    ax.set(xlabel="Absolute Z1-candidate gap, Delta m (GeV)", ylabel="Empirical cumulative fraction")
    ax.legend()
    ax.grid(alpha=0.2)

    ax = axes[1, 0]
    for channel in ("4e", "4mu"):
        subset = events[events.channel == channel]
        ax.scatter(subset.m4l_gev, subset.delta_m_gev, s=32, alpha=0.75, label=channel, color=colors[channel])
    for _, row in events[events.event_id.isin(TARGETS)].iterrows():
        ax.scatter(row.m4l_gev, row.delta_m_gev, s=100, facecolors="none", edgecolors="#009E73", linewidths=2)
        offset = (-42, 8) if row.event_id.endswith("181079") else (8, 8)
        ax.annotate(row.event_id.split(":")[-1], (row.m4l_gev, row.delta_m_gev), xytext=offset, textcoords="offset points", fontsize=8)
    ax.axvspan(118, 130, color="gray", alpha=0.10, label="118-130 GeV")
    ax.set(xlabel="Reconstructed m4l (GeV)", ylabel="Absolute Delta m (GeV)")
    ax.legend()
    ax.grid(alpha=0.2)

    ax = axes[1, 1]
    for channel in ("4e", "4mu"):
        subset = events[events.channel == channel]
        ax.scatter(subset.mean_z1_gev, 100 * subset.relative_delta_m, s=32, alpha=0.75, label=channel, color=colors[channel])
    for _, row in events[events.event_id.isin(TARGETS)].iterrows():
        ax.scatter(row.mean_z1_gev, 100 * row.relative_delta_m, s=100, facecolors="none", edgecolors="#009E73", linewidths=2)
    ax.set(xlabel="Mean of the two Z1 candidate masses (GeV)", ylabel="Relative gap (%)")
    ax.legend()
    ax.grid(alpha=0.2)
    fig.suptitle("Fixed 101-event Z1-candidate degeneracy distribution", fontsize=15, fontweight="bold")
    fig.savefig(OUTPUT / "delta_m_distribution_101.png", dpi=180)
    fig.savefig(OUTPUT / "delta_m_distribution_101.pdf", metadata={"Creator": Path(__file__).name, "CreationDate": None, "ModDate": None})
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for path, name in ((SCORES, "pairing_rule_scores_202.csv"), (LEPTONS, "truth_leptons.csv")):
        if sha256(path) != EXPECTED[name]:
            raise RuntimeError(f"Input hash mismatch: {name}")
    scores = pd.read_csv(SCORES)
    leptons = pd.read_csv(LEPTONS)
    events = build_events(scores, leptons)
    if len(events) != 101 or set(events.channel) != {"4e", "4mu"}:
        raise RuntimeError("Expected fixed 101 same-flavour events")
    stats = distribution_stats(events)
    bins = bin_counts(events)
    events.to_csv(OUTPUT / "event_delta_m_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    stats.to_csv(OUTPUT / "distribution_statistics.csv", index=False)
    bins.to_csv(OUTPUT / "fixed_bin_counts.csv", index=False)
    make_figure(events)

    rho_m4l = spearmanr(events.m4l_gev, events.delta_m_gev)
    rho_abs125 = spearmanr(abs(events.m4l_gev - 125.0), events.delta_m_gev)
    targets = events[events.event_id.isin(TARGETS)].sort_values("absolute_rank")
    summary = {
        "status": "success", "fixed_events": 101,
        "channels": {str(k): int(v) for k, v in events.channel.value_counts().items()},
        "absolute_delta_m_gev": stats[stats.channel == "all"].iloc[0].to_dict(),
        "targets": targets[["event_id", "delta_m_gev", "relative_delta_m", "absolute_rank", "relative_rank", "m4l_gev"]].to_dict("records"),
        "descriptive_correlations": {
            "spearman_m4l_vs_delta_m": {"rho": float(rho_m4l.statistic), "p_unadjusted": float(rho_m4l.pvalue)},
            "spearman_abs_m4l_minus_125_vs_delta_m": {"rho": float(rho_abs125.statistic), "p_unadjusted": float(rho_abs125.pvalue)},
        },
        "fixed_bins": {"absolute_gev": ABS_LABELS, "relative": REL_LABELS},
        "input_sha256": EXPECTED,
        "limitations": [
            "Exploratory fixed 101-event M-125 signal-MC sample, not a background sideband comparison.",
            "Relative delta m is descriptive and not a detector-covariance distance.",
            "P-values are unadjusted exploratory descriptors, not confirmatory evidence.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    overall = stats[stats.channel == "all"].iloc[0]
    report = [
        "# Z1 candidate mass differences for the fixed 101 events", "",
        "## Definition", "",
        "- Absolute: Delta m = |mZ1,A - mZ1,B|.",
        "- Relative: delta_rel = Delta m / ((mZ1,A + mZ1,B)/2).", "",
        "## Overall summary", "",
        f"- 101 events (4e={int((events.channel == '4e').sum())}, 4mu={int((events.channel == '4mu').sum())}).",
        f"- Absolute Delta m: min={overall.delta_m_min_gev:.3f}, Q25={overall.delta_m_q25_gev:.3f}, median={overall.delta_m_median_gev:.3f}, Q75={overall.delta_m_q75_gev:.3f}, max={overall.delta_m_max_gev:.3f} GeV.",
        f"- Relative delta: min={100*overall.relative_min:.3f}%, median={100*overall.relative_median:.3f}%, max={100*overall.relative_max:.3f}%.", "",
        "## Selected events", "",
        "| event | absolute Delta m | relative delta | absolute rank | relative rank | m4l |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, row in targets.iterrows():
        report.append(f"| {row.event_id} | {row.delta_m_gev:.3f} GeV | {100*row.relative_delta_m:.3f}% | {int(row.absolute_rank)}/101 | {int(row.relative_rank)}/101 | {row.m4l_gev:.3f} GeV |")
    report += [
        "", "## Descriptive correlations", "",
        f"- m4l vs Absolute Delta m: Spearman rho={rho_m4l.statistic:.3f}, unadjusted p={rho_m4l.pvalue:.4f}.",
        f"- |m4l-125| vs Absolute Delta m: Spearman rho={rho_abs125.statistic:.3f}, unadjusted p={rho_abs125.pvalue:.4f}.",
        "- These exploratory statistics have no multiple-testing corrections or background control.", "",
        "## Limitations", "",
        "The input is M-125 Higgs signal MC. Events outside 118–130 GeV do not constitute a background sideband in collision data.",
        "Agreement with the generator record cannot establish physical correctness.", "",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / Path(__file__).name)
    artifacts = [
        "REPORT.md", "event_delta_m_101.csv", "distribution_statistics.csv", "fixed_bin_counts.csv",
        "delta_m_distribution_101.png", "delta_m_distribution_101.pdf", "summary.json", Path(__file__).name,
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n", encoding="ascii"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
