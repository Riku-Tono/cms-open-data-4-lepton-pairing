"""Structural relation between Delta m and local pT boundary distance."""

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
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import spearmanr


WORKSPACE = Path(__file__).resolve().parent.parent
OUTPUT = WORKSPACE / "outputs" / "delta-m-local-pt-boundary-101"
DELTA_M = WORKSPACE / "delta-m-distribution-101" / "event_delta_m_101.csv"
LEPTONS = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_leptons.csv"
SELECTIONS = Path(__file__).resolve().parent.parent / "physical-pairing-rules-101/rule_selections_101.csv"
EXPECTED = {
    "event_delta_m_101.csv": "DF6903972CAD67C8E915C2541FFC36A1F4F98E7EAECB12F3DDA1B80FAE0C8EEA",
    "truth_leptons.csv": "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
    "rule_selections_101.csv": "44D691E884969E6AC0A456AFB7F2F15F77D0CA14B6ECA5938EDEB6108307AB91",
}
MZ = 91.2
PAIRINGS = (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2)))
FD_STEPS = (1e-4, 1e-5, 1e-6)
EXACT_BOUND = 0.20
TARGETS = {"1:604:181079", "1:604:181002"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def valid_pairings(rows: pd.DataFrame):
    return [
        pairing for pairing in PAIRINGS
        if all(
            int(rows.iloc[i].reco_type) == int(rows.iloc[j].reco_type)
            and int(rows.iloc[i].reco_charge) == -int(rows.iloc[j].reco_charge)
            for i, j in pairing
        )
    ]


def pair_mass(pt, eta, phi, mass, i: int, j: int) -> float:
    px = pt * np.cos(phi)
    py = pt * np.sin(phi)
    pz = pt * np.sinh(eta)
    energy = np.sqrt(np.maximum(0.0, px**2 + py**2 + pz**2 + mass**2))
    total_e = energy[i] + energy[j]
    total_px = px[i] + px[j]
    total_py = py[i] + py[j]
    total_pz = pz[i] + pz[j]
    return math.sqrt(max(0.0, total_e**2 - total_px**2 - total_py**2 - total_pz**2))


def on_shell_scores(arrays, pairings, u: np.ndarray) -> np.ndarray:
    base_pt, eta, phi, mass = arrays
    pt = base_pt * (1.0 + u)
    if np.any(pt <= 0.0):
        return np.array([math.inf, math.inf])
    values = []
    for pairing in pairings:
        masses = [pair_mass(pt, eta, phi, mass, *pair) for pair in pairing]
        values.append(min(abs(value - MZ) for value in masses))
    return np.array(values)


def central_gradient(function, step: float) -> np.ndarray:
    gradient = np.zeros(4)
    for index in range(4):
        forward = np.zeros(4)
        backward = np.zeros(4)
        forward[index] = step
        backward[index] = -step
        gradient[index] = (function(forward) - function(backward)) / (2.0 * step)
    return gradient


def exact_boundary(function, linear: np.ndarray):
    max_abs = float(np.max(np.abs(linear)))
    # This is a local verification, not an exhaustive search of the full box.
    # Skip clearly nonlocal extrapolations to keep the audit bounded.
    if max_abs > 0.25:
        return None
    base_start = linear if max_abs <= 0.19 else linear * (0.19 / max_abs)
    starts = [base_start, 0.5 * base_start]
    candidates = []
    for start in starts:
        result = minimize(
            lambda u: 0.5 * float(np.dot(u, u)),
            start,
            jac=lambda u: u,
            method="SLSQP",
            bounds=[(-EXACT_BOUND, EXACT_BOUND)] * 4,
            constraints={"type": "eq", "fun": function},
            options={"ftol": 1e-13, "maxiter": 200, "disp": False},
        )
        residual = float(function(result.x))
        if result.success and abs(residual) < 1e-8:
            candidates.append((float(np.linalg.norm(result.x)), result.x.copy(), residual, str(result.message)))
    if not candidates:
        return None
    return min(candidates, key=lambda item: item[0])


def compute_events() -> tuple[pd.DataFrame, dict[str, object]]:
    delta = pd.read_csv(DELTA_M)
    leptons = pd.read_csv(LEPTONS)
    selections = pd.read_csv(SELECTIONS)
    merged = delta.merge(
        selections[["event_id", "on_shell_z_matching_id"]], on="event_id", validate="one_to_one"
    )
    rows_out = []
    baseline_mismatches = 0
    for _, event in merged.iterrows():
        rows = (
            leptons[
                (leptons.run == event.run)
                & (leptons.luminosityBlock == event.luminosityBlock)
                & (leptons.event == event.event)
            ]
            .sort_values(["reco_type", "reco_index"])
            .reset_index(drop=True)
        )
        arrays = tuple(rows[column].to_numpy(float) for column in ("reco_pt", "reco_eta", "reco_phi", "reco_mass"))
        pairings = valid_pairings(rows)
        if len(rows) != 4 or len(pairings) != 2:
            raise RuntimeError(f"Unexpected event structure: {event.event_id}")
        origin = np.zeros(4)
        scores = on_shell_scores(arrays, pairings, origin)
        baseline_id = int(np.argmin(scores))
        if baseline_id != int(event.on_shell_z_matching_id):
            baseline_mismatches += 1
        other_id = 1 - baseline_id

        def difference(u):
            perturbed = on_shell_scores(arrays, pairings, np.asarray(u, dtype=float))
            return float(perturbed[other_id] - perturbed[baseline_id])

        margin = difference(origin)
        gradients = [central_gradient(difference, step) for step in FD_STEPS]
        gradient = gradients[1]
        gradient_norm = float(np.linalg.norm(gradient))
        if margin <= 0.0 or gradient_norm <= 1e-14:
            raise RuntimeError(f"Invalid local geometry: {event.event_id}")
        linear = -margin * gradient / gradient_norm**2
        distance = float(np.linalg.norm(linear))
        step_stability = float(np.linalg.norm(gradients[0] - gradients[2]) / gradient_norm)
        linear_residual = difference(linear)
        exact = exact_boundary(difference, linear)
        exact_success = exact is not None
        exact_distance = exact[0] if exact_success else math.nan
        exact_vector = exact[1] if exact_success else np.full(4, np.nan)
        exact_residual = exact[2] if exact_success else math.nan
        same_side = (
            "both_below" if event.m_z1_matching_0_gev < MZ and event.m_z1_matching_1_gev < MZ
            else "straddle_91p2"
        )
        score_margin_identity = abs(float(event.delta_m_gev) - margin)
        output = {
            "event_id": event.event_id, "channel": event.channel, "m4l_gev": event.m4l_gev,
            "m_z1_matching_0_gev": event.m_z1_matching_0_gev,
            "m_z1_matching_1_gev": event.m_z1_matching_1_gev,
            "side_class": same_side,
            "delta_m_gev": event.delta_m_gev,
            "relative_delta_m": event.relative_delta_m,
            "on_shell_score_margin_gev": margin,
            "delta_m_minus_score_margin_abs_gev": score_margin_identity,
            "baseline_matching_id": baseline_id,
            "gradient_norm_gev_per_unit_fractional_pt_l2": gradient_norm,
            "local_linear_pt_boundary_l2_fraction": distance,
            "local_linear_pt_boundary_l2_percent": 100.0 * distance,
            "local_linear_max_abs_component_percent": 100.0 * float(np.max(np.abs(linear))),
            "linear_boundary_score_residual_gev": linear_residual,
            "gradient_step_relative_difference": step_stability,
            "exact_boundary_within_per_lepton_20_percent": exact_success,
            "exact_pt_boundary_l2_fraction": exact_distance,
            "exact_pt_boundary_l2_percent": 100.0 * exact_distance if exact_success else math.nan,
            "exact_max_abs_component_percent": 100.0 * float(np.nanmax(np.abs(exact_vector))) if exact_success else math.nan,
            "exact_boundary_score_residual_gev": exact_residual,
            "exact_to_linear_distance_ratio": exact_distance / distance if exact_success else math.nan,
        }
        for index in range(4):
            output[f"gradient_u{index}"] = gradient[index]
            output[f"linear_u{index}"] = linear[index]
            output[f"exact_u{index}"] = exact_vector[index]
        rows_out.append(output)
    events = pd.DataFrame(rows_out).sort_values("local_linear_pt_boundary_l2_fraction").reset_index(drop=True)
    events["local_distance_rank"] = np.arange(1, len(events) + 1)
    checks = {"baseline_selection_mismatches": baseline_mismatches}
    return events, checks


def correlation_rows(events: pd.DataFrame) -> pd.DataFrame:
    rows = []
    subsets = {
        "all": events,
        "both_below": events[events.side_class == "both_below"],
        "straddle_91p2": events[events.side_class == "straddle_91p2"],
        "4e": events[events.channel == "4e"],
        "4mu": events[events.channel == "4mu"],
    }
    for subset_name, group in subsets.items():
        for metric in ("delta_m_gev", "relative_delta_m", "on_shell_score_margin_gev", "gradient_norm_gev_per_unit_fractional_pt_l2"):
            result = spearmanr(group[metric], group.local_linear_pt_boundary_l2_fraction)
            rows.append({
                "subset": subset_name, "events": len(group), "x_metric": metric,
                "spearman_rho": float(result.statistic), "p_unadjusted": float(result.pvalue),
            })
    return pd.DataFrame(rows)


def make_figure(events: pd.DataFrame) -> None:
    colors = {"4e": "#0072B2", "4mu": "#D55E00"}
    markers = {"both_below": "o", "straddle_91p2": "^"}
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), constrained_layout=True)
    configurations = [
        (axes[0, 0], "delta_m_gev", "Absolute Delta m (GeV)", True),
        (axes[0, 1], "relative_delta_m", "Relative Delta m", True),
        (axes[1, 0], "on_shell_score_margin_gev", "On-shell score margin (GeV)", True),
        (axes[1, 1], "delta_m_gev", "Absolute Delta m (GeV)", False),
    ]
    for ax, x_column, x_label, boundary_panel in configurations:
        for channel in ("4e", "4mu"):
            for side in ("both_below", "straddle_91p2"):
                subset = events[(events.channel == channel) & (events.side_class == side)]
                if boundary_panel:
                    y = subset.local_linear_pt_boundary_l2_percent
                else:
                    y = subset.gradient_norm_gev_per_unit_fractional_pt_l2
                ax.scatter(subset[x_column], y, s=38, alpha=0.72, color=colors[channel], marker=markers[side])
        if boundary_panel:
            verified = events[events.exact_boundary_within_per_lepton_20_percent]
            ax.scatter(verified[x_column], verified.local_linear_pt_boundary_l2_percent, s=80, facecolors="none", edgecolors="#009E73", linewidths=1.8, label="Nonlinear boundary verified")
            ax.set_ylabel("Local linear pT boundary L2 (%)")
            ax.set_yscale("log")
        else:
            ax.set_ylabel("Local gradient norm (GeV / unit fractional pT L2)")
            ax.set_yscale("log")
        ax.set_xlabel(x_label)
        ax.set_xscale("log")
        ax.grid(alpha=0.2, which="both")
    axes[0, 0].axvline(5.0, color="gray", linestyle="--", linewidth=1.2, alpha=0.8)
    for _, row in events[events.event_id.isin(TARGETS)].iterrows():
        offset = (-42, 8) if row.event_id.endswith("181079") else (8, 8)
        axes[0, 0].annotate(row.event_id.split(":")[-1], (row.delta_m_gev, row.local_linear_pt_boundary_l2_percent), xytext=offset, textcoords="offset points", fontsize=8)
    legend = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=colors["4e"], label="4e", markersize=7),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=colors["4mu"], label="4mu", markersize=7),
        Line2D([0], [0], marker="o", color="gray", linestyle="none", label="Both below 91.2", markersize=7),
        Line2D([0], [0], marker="^", color="gray", linestyle="none", label="Straddles 91.2", markersize=7),
        Line2D([0], [0], marker="o", markerfacecolor="none", markeredgecolor="#009E73", color="none", label="Exact within +/-20%", markersize=8),
    ]
    axes[0, 0].legend(handles=legend, fontsize=8)
    fig.suptitle("Delta m and local pT pairing-boundary geometry (101 events)", fontsize=15, fontweight="bold")
    fig.savefig(OUTPUT / "delta_m_local_pt_boundary_101.png", dpi=180)
    fig.savefig(OUTPUT / "delta_m_local_pt_boundary_101.pdf", metadata={"Creator": Path(__file__).name, "CreationDate": None, "ModDate": None})
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for path, name in ((DELTA_M, "event_delta_m_101.csv"), (LEPTONS, "truth_leptons.csv"), (SELECTIONS, "rule_selections_101.csv")):
        if sha256(path) != EXPECTED[name]:
            raise RuntimeError(f"Input hash mismatch: {name}")
    events, checks = compute_events()
    correlations = correlation_rows(events)
    make_figure(events)
    events.to_csv(OUTPUT / "event_local_pt_boundary_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    correlations.to_csv(OUTPUT / "structural_correlations.csv", index=False)
    events.head(15).to_csv(OUTPUT / "nearest_local_boundaries_top15.csv", index=False)

    exact = events[events.exact_boundary_within_per_lepton_20_percent]
    same_side = events[events.side_class == "both_below"]
    straddle = events[events.side_class == "straddle_91p2"]
    corr = correlations.set_index(["subset", "x_metric"])
    targets = events[events.event_id.isin(TARGETS)][[
        "event_id", "delta_m_gev", "relative_delta_m", "local_linear_pt_boundary_l2_percent",
        "local_distance_rank", "exact_pt_boundary_l2_percent", "exact_to_linear_distance_ratio",
    ]].to_dict("records")
    summary = {
        "status": "success", "fixed_events": 101,
        "side_classes": {"both_below_91p2": len(same_side), "straddle_91p2": len(straddle)},
        "delta_m_equals_score_margin_within_1e_10_gev": int((events.delta_m_minus_score_margin_abs_gev < 1e-10).sum()),
        "baseline_selection_mismatches": checks["baseline_selection_mismatches"],
        "maximum_gradient_step_relative_difference": float(events.gradient_step_relative_difference.max()),
        "exact_boundary_within_each_lepton_plus_minus_20_percent": {
            "events": len(exact),
            "max_absolute_residual_gev": float(exact.exact_boundary_score_residual_gev.abs().max()) if len(exact) else None,
            "median_exact_to_linear_ratio": float(exact.exact_to_linear_distance_ratio.median()) if len(exact) else None,
            "max_exact_to_linear_ratio_deviation": float(abs(exact.exact_to_linear_distance_ratio - 1.0).max()) if len(exact) else None,
        },
        "spearman": {
            "absolute_delta_m_all": corr.loc[("all", "delta_m_gev")].to_dict(),
            "relative_delta_m_all": corr.loc[("all", "relative_delta_m")].to_dict(),
            "absolute_delta_m_both_below": corr.loc[("both_below", "delta_m_gev")].to_dict(),
            "absolute_delta_m_straddle": corr.loc[("straddle_91p2", "delta_m_gev")].to_dict(),
            "score_margin_all": corr.loc[("all", "on_shell_score_margin_gev")].to_dict(),
        },
        "targets": targets,
        "input_sha256": EXPECTED,
        "limitations": [
            "For 79 same-side events, Delta m equals the On-shell score margin algebraically.",
            "The all-event distance is a local linear extrapolation, not an exact global boundary distance.",
            "Exact nonlinear validation is restricted to local candidates and a per-lepton +/-20% pT box; it is not an exhaustive box search.",
            "No detector covariance or resolution model is used.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    report = [
        "# How Δm relates to the local pT boundary distance", "",
        "## Definition", "",
        "With coordinate `u_i = Delta pT_i / pT_i` for each lepton and on-shell score difference g, set `d_local = g(0) / ||grad_u g(0)||_2`.", "",
        "## Main results", "",
        f"- {len(same_side)}/101 events had both Z1 candidates below 91.2 GeV and {len(straddle)}/101 straddled 91.2 GeV.",
        f"- Δm equalled the on-shell score difference numerically in {summary['delta_m_equals_score_margin_within_1e_10_gev']}/101 events.",
        f"- Absolute Delta m vs local distance: Spearman rho={summary['spearman']['absolute_delta_m_all']['spearman_rho']:.4f}.",
        f"- Relative Delta m vs local distance: Spearman rho={summary['spearman']['relative_delta_m_all']['spearman_rho']:.4f}.",
        f"- Same side (79 events), rho={summary['spearman']['absolute_delta_m_both_below']['spearman_rho']:.4f}. Straddling (22 events), rho={summary['spearman']['absolute_delta_m_straddle']['spearman_rho']:.4f}.",
        f"- The nonlinear boundary check for local candidates within ±20% per lepton succeeded in {len(exact)}/101 events.", "",
        "## Selected events", "",
        "| event | Delta m | relative Delta m | local pT L2 | rank | exact pT L2 | exact/linear |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in targets:
        report.append(
            f"| {row['event_id']} | {row['delta_m_gev']:.3f} GeV | {100*row['relative_delta_m']:.3f}% | "
            f"{row['local_linear_pt_boundary_l2_percent']:.3f}% | {int(row['local_distance_rank'])}/101 | "
            f"{row['exact_pt_boundary_l2_percent']:.3f}% | {row['exact_to_linear_distance_ratio']:.4f} |"
        )
    report += [
        "", "## Interpretation", "",
        "Most of the correlation follows from the definition. In the 79 same-side events Δm is the numerator of the distance. Differences in gradient norms account for most of the remaining scatter.",
        "In the 22 straddling events Δm differs from the score gap, offering a stricter test of how widely this relationship holds.",
        "All 101 distances are local linear estimates. Their global accuracy far from the boundary is unknown.", "",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / Path(__file__).name)
    artifacts = [
        "REPORT.md", "event_local_pt_boundary_101.csv", "structural_correlations.csv",
        "nearest_local_boundaries_top15.csv", "delta_m_local_pt_boundary_101.png",
        "delta_m_local_pt_boundary_101.pdf", "summary.json", Path(__file__).name,
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n", encoding="ascii"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
