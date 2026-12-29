"""Analytic fractional-pT gradient audit for the fixed 101-event sample.

This is a derived, read-only audit. It does not modify any upstream artifact.
"""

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


THREAD = Path(__file__).resolve().parent.parent
OUTPUT = THREAD / "outputs" / "analytic-gradient-audit-101"
LEPTONS = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_leptons.csv"
SELECTIONS = Path(__file__).resolve().parent.parent / "physical-pairing-rules-101/rule_selections_101.csv"
SAVED_GRADIENTS = Path(__file__).resolve().parent.parent / "delta-m-local-pt-boundary-101/event_local_pt_boundary_101.csv"
EXPECTED_SHA256 = {
    LEPTONS: "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
    SELECTIONS: "44D691E884969E6AC0A456AFB7F2F15F77D0CA14B6ECA5938EDEB6108307AB91",
    SAVED_GRADIENTS: "585CB5E04B9FAA44987305A58C7D0C35B99CAF52E2181202A4D29F2BC3B07F84",
}
MZ = 91.2
PAIRINGS = (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2)))
FD_STEP = 1e-5
BRANCH_STENCIL_STEP = 1e-4
ZERO_TOL = 1e-12
TARGETS = {"1:604:181079", "1:604:181002"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def valid_pairings(rows: pd.DataFrame):
    return [
        pairing
        for pairing in PAIRINGS
        if all(
            int(rows.iloc[i].reco_type) == int(rows.iloc[j].reco_type)
            and int(rows.iloc[i].reco_charge) == -int(rows.iloc[j].reco_charge)
            for i, j in pairing
        )
    ]


def four_vectors(pt, eta, phi, rest_mass):
    px = pt * np.cos(phi)
    py = pt * np.sin(phi)
    pz = pt * np.sinh(eta)
    energy = np.sqrt(np.maximum(0.0, px**2 + py**2 + pz**2 + rest_mass**2))
    return energy, px, py, pz


def pair_mass_and_derivatives(arrays, pair):
    """Return pair mass and dmass/du for massless and exact stored-mass models."""
    pt, eta, phi, rest_mass = arrays
    energy, px, py, pz = four_vectors(pt, eta, phi, rest_mass)
    i, j = pair
    total_e = energy[i] + energy[j]
    total_px = px[i] + px[j]
    total_py = py[i] + py[j]
    total_pz = pz[i] + pz[j]
    mass = math.sqrt(
        max(0.0, total_e**2 - total_px**2 - total_py**2 - total_pz**2)
    )
    if mass <= 0.0:
        raise RuntimeError("Non-positive pair mass")

    # The main approximation is a genuinely massless four-vector model, not
    # merely m_exact/2.  This keeps the massless-vs-stored-mass comparison clean.
    massless_mass_sq = 2.0 * pt[i] * pt[j] * (
        math.cosh(float(eta[i] - eta[j])) - math.cos(float(phi[i] - phi[j]))
    )
    massless_mass = math.sqrt(max(0.0, massless_mass_sq))
    massless = np.zeros(4)
    massless[i] = massless_mass / 2.0
    massless[j] = massless_mass / 2.0

    exact = np.zeros(4)
    for varied, partner in ((i, j), (j, i)):
        spatial_sq = pt[varied] ** 2 * math.cosh(float(eta[varied])) ** 2
        denergy_du = spatial_sq / energy[varied]
        cross_spatial = (
            px[partner] * px[varied]
            + py[partner] * py[varied]
            + pz[partner] * pz[varied]
        )
        exact[varied] = (energy[partner] * denergy_du - cross_spatial) / mass
    return mass, massless_mass, massless, exact


def matching_details(arrays, pairing):
    pairs = []
    for pair in pairing:
        mass, massless_mass, massless, exact = pair_mass_and_derivatives(arrays, pair)
        pairs.append(
            {
                "pair": pair,
                "mass": mass,
                "massless_mass": massless_mass,
                "score": abs(mass - MZ),
                "massless_score": abs(massless_mass - MZ),
                "q": 1.0 if mass > MZ else -1.0,
                "massless_q": 1.0 if massless_mass > MZ else -1.0,
                "dm_massless": massless,
                "dm_exact": exact,
            }
        )
    active_index = int(np.argmin([item["score"] for item in pairs]))
    inactive_index = 1 - active_index
    return {
        "pairs": pairs,
        "active_index": active_index,
        "active": pairs[active_index],
        "inactive": pairs[inactive_index],
        "internal_score_gap": pairs[inactive_index]["score"] - pairs[active_index]["score"],
    }


def matching_active_index(arrays, pairing, u):
    pt, eta, phi, rest_mass = arrays
    shifted = (pt * (1.0 + u), eta, phi, rest_mass)
    scores = []
    for pair in pairing:
        mass, _, _, _ = pair_mass_and_derivatives(shifted, pair)
        scores.append(abs(mass - MZ))
    return int(np.argmin(scores)), float(min(scores))


def central_fd_gradient(arrays, pairings, baseline_id):
    other_id = 1 - baseline_id

    def difference(u):
        scores = [matching_active_index(arrays, pairing, u)[1] for pairing in pairings]
        return scores[other_id] - scores[baseline_id]

    gradient = np.zeros(4)
    for index in range(4):
        forward = np.zeros(4)
        backward = np.zeros(4)
        forward[index] = FD_STEP
        backward[index] = -FD_STEP
        gradient[index] = (difference(forward) - difference(backward)) / (2.0 * FD_STEP)
    return gradient


def internal_branch_audit(arrays, pairing, details):
    active = details["active"]
    inactive = details["inactive"]
    margin = float(details["internal_score_gap"])
    grad = inactive["q"] * inactive["dm_massless"] - active["q"] * active["dm_massless"]
    grad_norm = float(np.linalg.norm(grad))
    linear_distance = margin / grad_norm if grad_norm > ZERO_TOL else math.inf
    origin_index = int(details["active_index"])
    stencil_switch = False
    for coordinate in range(4):
        for direction in (-1.0, 1.0):
            u = np.zeros(4)
            u[coordinate] = direction * BRANCH_STENCIL_STEP
            shifted_index, _ = matching_active_index(arrays, pairing, u)
            stencil_switch = stencil_switch or shifted_index != origin_index
    return {
        "margin": margin,
        "linear_distance": linear_distance,
        "origin_tie": abs(margin) <= ZERO_TOL,
        "stencil_switch": stencil_switch,
    }


def event_rows():
    saved = pd.read_csv(SAVED_GRADIENTS)
    leptons = pd.read_csv(LEPTONS)
    selections = pd.read_csv(SELECTIONS)[["event_id", "on_shell_z_matching_id"]]
    saved = saved.merge(selections, on="event_id", validate="one_to_one")
    leptons["event_id"] = (
        leptons.run.astype(str)
        + ":"
        + leptons.luminosityBlock.astype(str)
        + ":"
        + leptons.event.astype(str)
    )
    outputs = []
    component_rows = []
    branch_rows = []
    checks = {
        "event_count": len(saved),
        "unexpected_event_structure": 0,
        "baseline_selection_mismatches": 0,
        "saved_gradient_recompute_max_abs_difference": 0.0,
        "closed_form_norm_max_abs_difference": 0.0,
        "massless_active_pair_mismatches": 0,
        "massless_q_mismatches_for_active_pairs": 0,
    }

    for _, event in saved.iterrows():
        rows = (
            leptons[leptons.event_id == event.event_id]
            .sort_values(["reco_type", "reco_index"])
            .reset_index(drop=True)
        )
        pairings = valid_pairings(rows)
        if len(rows) != 4 or len(pairings) != 2:
            checks["unexpected_event_structure"] += 1
            raise RuntimeError(f"Unexpected event structure: {event.event_id}")
        arrays = tuple(
            rows[column].to_numpy(float)
            for column in ("reco_pt", "reco_eta", "reco_phi", "reco_mass")
        )
        details = [matching_details(arrays, pairing) for pairing in pairings]
        for detail in details:
            massless_active_index = int(
                np.argmin([item["massless_score"] for item in detail["pairs"]])
            )
            if massless_active_index != int(detail["active_index"]):
                checks["massless_active_pair_mismatches"] += 1
            if detail["active"]["massless_q"] != detail["active"]["q"]:
                checks["massless_q_mismatches_for_active_pairs"] += 1
        scores = [item["active"]["score"] for item in details]
        baseline_id = int(np.argmin(scores))
        if baseline_id != int(event.on_shell_z_matching_id):
            checks["baseline_selection_mismatches"] += 1
        other_id = 1 - baseline_id
        chosen = details[baseline_id]["active"]
        other = details[other_id]["active"]
        q_a, q_b = float(other["q"]), float(chosen["q"])
        m_a, m_b = float(other["mass"]), float(chosen["mass"])
        m_a_massless = float(other["massless_mass"])
        m_b_massless = float(chosen["massless_mass"])

        analytic_massless = q_a * other["dm_massless"] - q_b * chosen["dm_massless"]
        analytic_exact = q_a * other["dm_exact"] - q_b * chosen["dm_exact"]
        saved_fd = np.array([float(event[f"gradient_u{i}"]) for i in range(4)])
        recomputed_fd = central_fd_gradient(arrays, pairings, baseline_id)
        checks["saved_gradient_recompute_max_abs_difference"] = max(
            checks["saved_gradient_recompute_max_abs_difference"],
            float(np.max(np.abs(saved_fd - recomputed_fd))),
        )

        other_pair = set(other["pair"])
        chosen_pair = set(chosen["pair"])
        shared = sorted(other_pair & chosen_pair)
        other_unique = sorted(other_pair - chosen_pair)
        chosen_unique = sorted(chosen_pair - other_pair)
        if len(shared) != 1 or len(other_unique) != 1 or len(chosen_unique) != 1:
            raise RuntimeError(f"Unexpected shared-pair topology: {event.event_id}")
        shared_index = shared[0]
        other_unique_index = other_unique[0]
        chosen_unique_index = chosen_unique[0]

        closed_norm_sq = 0.25 * (
            m_a_massless**2
            + m_b_massless**2
            + (q_a * m_a_massless - q_b * m_b_massless) ** 2
        )
        closed_norm = math.sqrt(closed_norm_sq)
        massless_norm = float(np.linalg.norm(analytic_massless))
        exact_norm = float(np.linalg.norm(analytic_exact))
        fd_norm = float(np.linalg.norm(saved_fd))
        checks["closed_form_norm_max_abs_difference"] = max(
            checks["closed_form_norm_max_abs_difference"], abs(closed_norm - massless_norm)
        )
        total_sq = massless_norm**2
        shared_sq = float(analytic_massless[shared_index] ** 2)
        other_unique_sq = float(analytic_massless[other_unique_index] ** 2)
        chosen_unique_sq = float(analytic_massless[chosen_unique_index] ** 2)
        relation = "difference" if q_a == q_b else "sum"

        branch_audits = [
            internal_branch_audit(arrays, pairings[index], details[index]) for index in range(2)
        ]
        min_branch_distance = min(item["linear_distance"] for item in branch_audits)
        origin_branch = any(item["origin_tie"] for item in branch_audits)
        stencil_switch = any(item["stencil_switch"] for item in branch_audits)
        for matching_id, audit in enumerate(branch_audits):
            branch_rows.append(
                {
                    "event_id": event.event_id,
                    "side_class": event.side_class,
                    "matching_id": matching_id,
                    "internal_score_gap_gev": audit["margin"],
                    "local_linear_branch_distance_fractional_pt_l2": audit["linear_distance"],
                    "origin_nondifferentiable_tie": audit["origin_tie"],
                    "active_pair_switch_in_plus_minus_1e_4_coordinate_stencil": audit["stencil_switch"],
                }
            )

        massless_error = analytic_massless - saved_fd
        exact_error = analytic_exact - saved_fd
        mass_correction = analytic_massless - analytic_exact
        output = {
            "event_id": event.event_id,
            "channel": event.channel,
            "side_class": event.side_class,
            "baseline_matching_id": baseline_id,
            "other_matching_id": other_id,
            "chosen_active_pair": "-".join(map(str, chosen["pair"])),
            "other_active_pair": "-".join(map(str, other["pair"])),
            "shared_lepton_index": shared_index,
            "other_unique_lepton_index": other_unique_index,
            "chosen_unique_lepton_index": chosen_unique_index,
            "m_other_gev": m_a,
            "m_chosen_gev": m_b,
            "m_other_massless_gev": m_a_massless,
            "m_chosen_massless_gev": m_b_massless,
            "q_other": int(q_a),
            "q_chosen": int(q_b),
            "shared_term_relation": relation,
            "score_margin_gev": float(event.on_shell_score_margin_gev),
            "closed_form_other_mass_sq_term": m_a_massless**2,
            "closed_form_chosen_mass_sq_term": m_b_massless**2,
            "closed_form_shared_signed_mass_sq_term": (q_a * m_a_massless - q_b * m_b_massless) ** 2,
            "closed_form_gradient_norm": closed_norm,
            "analytic_massless_gradient_norm": massless_norm,
            "analytic_exact_mass_gradient_norm": exact_norm,
            "saved_fd_gradient_norm": fd_norm,
            "massless_vs_fd_vector_abs_error": float(np.linalg.norm(massless_error)),
            "massless_vs_fd_vector_relative_error": float(np.linalg.norm(massless_error) / fd_norm),
            "exact_vs_fd_vector_abs_error": float(np.linalg.norm(exact_error)),
            "exact_vs_fd_vector_relative_error": float(np.linalg.norm(exact_error) / fd_norm),
            "massless_vs_exact_vector_abs_difference": float(np.linalg.norm(mass_correction)),
            "massless_vs_exact_vector_relative_difference": float(np.linalg.norm(mass_correction) / exact_norm),
            "shared_component_squared_fraction": shared_sq / total_sq,
            "other_unique_component_squared_fraction": other_unique_sq / total_sq,
            "chosen_unique_component_squared_fraction": chosen_unique_sq / total_sq,
            "unique_components_squared_fraction": (other_unique_sq + chosen_unique_sq) / total_sq,
            "minimum_internal_z1_branch_linear_distance_fractional_pt_l2": min_branch_distance,
            "origin_internal_z1_branch_tie": origin_branch,
            "internal_z1_pair_switch_in_fd_stencil": stencil_switch,
        }
        for index in range(4):
            output[f"analytic_massless_u{index}"] = analytic_massless[index]
            output[f"analytic_exact_mass_u{index}"] = analytic_exact[index]
            output[f"saved_fd_u{index}"] = saved_fd[index]
            output[f"massless_minus_fd_u{index}"] = massless_error[index]
            output[f"exact_minus_fd_u{index}"] = exact_error[index]
            component_rows.extend(
                [
                    {
                        "event_id": event.event_id,
                        "side_class": event.side_class,
                        "component": index,
                        "comparison": "massless_vs_saved_fd",
                        "estimate": analytic_massless[index],
                        "reference": saved_fd[index],
                        "error": massless_error[index],
                    },
                    {
                        "event_id": event.event_id,
                        "side_class": event.side_class,
                        "component": index,
                        "comparison": "exact_mass_vs_saved_fd",
                        "estimate": analytic_exact[index],
                        "reference": saved_fd[index],
                        "error": exact_error[index],
                    },
                    {
                        "event_id": event.event_id,
                        "side_class": event.side_class,
                        "component": index,
                        "comparison": "massless_vs_exact_mass",
                        "estimate": analytic_massless[index],
                        "reference": analytic_exact[index],
                        "error": mass_correction[index],
                    },
                ]
            )
        outputs.append(output)
    return pd.DataFrame(outputs), pd.DataFrame(component_rows), pd.DataFrame(branch_rows), checks


def error_summary(components: pd.DataFrame, events: pd.DataFrame):
    rows = []
    subsets = {
        "all_101": components,
        "both_below_79": components[components.side_class == "both_below"],
        "straddle_22": components[components.side_class == "straddle_91p2"],
    }
    event_metric_columns = {
        "massless_vs_saved_fd": "massless_vs_fd_vector_relative_error",
        "exact_mass_vs_saved_fd": "exact_vs_fd_vector_relative_error",
        "massless_vs_exact_mass": "massless_vs_exact_vector_relative_difference",
    }
    for subset_name, subset in subsets.items():
        side = None
        if subset_name == "both_below_79":
            side = "both_below"
        elif subset_name == "straddle_22":
            side = "straddle_91p2"
        event_subset = events if side is None else events[events.side_class == side]
        for comparison, group in subset.groupby("comparison"):
            nonzero = group[np.abs(group.reference) > 1e-12]
            relative = np.abs(nonzero.error / nonzero.reference)
            vector_relative = event_subset[event_metric_columns[comparison]]
            rows.append(
                {
                    "subset": subset_name,
                    "events": len(event_subset),
                    "comparison": comparison,
                    "components": len(group),
                    "nonzero_reference_components": len(nonzero),
                    "component_rms_abs_error_gev_per_fraction": math.sqrt(float(np.mean(group.error**2))),
                    "component_max_abs_error_gev_per_fraction": float(np.max(np.abs(group.error))),
                    "component_max_relative_error_nonzero_reference": float(relative.max()),
                    "event_vector_median_relative_error": float(vector_relative.median()),
                    "event_vector_max_relative_error": float(vector_relative.max()),
                }
            )
    return pd.DataFrame(rows)


def side_summary(events: pd.DataFrame):
    rows = []
    for side, group in events.groupby("side_class"):
        rows.append(
            {
                "side_class": side,
                "events": len(group),
                "difference_relation_events": int((group.shared_term_relation == "difference").sum()),
                "sum_relation_events": int((group.shared_term_relation == "sum").sum()),
                "mean_saved_fd_gradient_norm": float(group.saved_fd_gradient_norm.mean()),
                "median_saved_fd_gradient_norm": float(group.saved_fd_gradient_norm.median()),
                "mean_shared_squared_fraction": float(group.shared_component_squared_fraction.mean()),
                "median_shared_squared_fraction": float(group.shared_component_squared_fraction.median()),
                "mean_unique_squared_fraction": float(group.unique_components_squared_fraction.mean()),
                "massless_vs_fd_rms_event_vector_abs_error": math.sqrt(float(np.mean(group.massless_vs_fd_vector_abs_error**2))),
                "exact_vs_fd_rms_event_vector_abs_error": math.sqrt(float(np.mean(group.exact_vs_fd_vector_abs_error**2))),
                "maximum_massless_vs_exact_vector_relative_difference": float(group.massless_vs_exact_vector_relative_difference.max()),
            }
        )
    return pd.DataFrame(rows)


def contribution_summary(events: pd.DataFrame):
    rows = []
    for relation, group in events.groupby("shared_term_relation"):
        for component_group, column in (
            ("shared", "shared_component_squared_fraction"),
            ("other_unique", "other_unique_component_squared_fraction"),
            ("chosen_unique", "chosen_unique_component_squared_fraction"),
            ("both_unique", "unique_components_squared_fraction"),
        ):
            values = group[column]
            rows.append(
                {
                    "shared_term_relation": relation,
                    "events": len(group),
                    "component_group": component_group,
                    "mean_squared_norm_fraction": float(values.mean()),
                    "median_squared_norm_fraction": float(values.median()),
                    "minimum_squared_norm_fraction": float(values.min()),
                    "maximum_squared_norm_fraction": float(values.max()),
                }
            )
    return pd.DataFrame(rows)


def target_examples(events: pd.DataFrame):
    columns = [
        "event_id",
        "side_class",
        "m_other_gev",
        "m_chosen_gev",
        "m_other_massless_gev",
        "m_chosen_massless_gev",
        "q_other",
        "q_chosen",
        "shared_term_relation",
        "score_margin_gev",
        "shared_lepton_index",
        "closed_form_other_mass_sq_term",
        "closed_form_chosen_mass_sq_term",
        "closed_form_shared_signed_mass_sq_term",
        "closed_form_gradient_norm",
        "saved_fd_gradient_norm",
    ]
    for index in range(4):
        columns += [f"analytic_massless_u{index}", f"saved_fd_u{index}"]
    return events[events.event_id.isin(TARGETS)][columns].sort_values("event_id")


def make_figure(events: pd.DataFrame, components: pd.DataFrame):
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 9), constrained_layout=True)
    colors = {"both_below": "#0072B2", "straddle_91p2": "#D55E00"}

    ax = axes[0, 0]
    for side, group in events.groupby("side_class"):
        ax.scatter(
            group.saved_fd_gradient_norm,
            group.analytic_massless_gradient_norm,
            s=34,
            alpha=0.75,
            label=side,
            color=colors[side],
        )
    limits = [events.saved_fd_gradient_norm.min() * 0.98, events.saved_fd_gradient_norm.max() * 1.02]
    ax.plot(limits, limits, color="black", linewidth=1, linestyle="--")
    ax.set(xlabel="Saved finite-difference norm", ylabel="Analytic massless norm", title="Norm agreement")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)

    ax = axes[0, 1]
    for comparison, label, color in (
        ("massless_vs_saved_fd", "massless - FD", "#0072B2"),
        ("exact_mass_vs_saved_fd", "exact-mass - FD", "#009E73"),
    ):
        values = np.abs(components[components.comparison == comparison].error.to_numpy())
        positive = values[values > 0]
        ax.hist(np.log10(positive), bins=35, alpha=0.58, label=label, color=color)
    ax.set(xlabel="log10 absolute component error", ylabel="Components", title="Component error distribution")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)

    ax = axes[1, 0]
    data = [
        events[events.side_class == "both_below"].shared_component_squared_fraction,
        events[events.side_class == "straddle_91p2"].shared_component_squared_fraction,
    ]
    ax.boxplot(data, tick_labels=["same side / difference", "straddle / sum"], showmeans=True)
    ax.set(ylabel="Shared component fraction of squared norm", title="Shared-lepton contribution")
    ax.grid(alpha=0.2, axis="y")

    ax = axes[1, 1]
    for side, group in events.groupby("side_class"):
        ax.scatter(
            group.massless_vs_exact_vector_relative_difference,
            group.exact_vs_fd_vector_relative_error,
            s=34,
            alpha=0.75,
            label=side,
            color=colors[side],
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set(
        xlabel="Massless vs exact-mass vector relative difference",
        ylabel="Exact-mass vs FD vector relative error",
        title="Stored-mass correction and numerical residual",
    )
    ax.grid(alpha=0.2, which="both")
    ax.legend(fontsize=8)

    fig.suptitle("Analytic fractional-pT gradient audit — fixed 101 events", fontweight="bold")
    fig.savefig(OUTPUT / "analytic_gradient_error_distributions.png", dpi=180)
    fig.savefig(
        OUTPUT / "analytic_gradient_error_distributions.pdf",
        metadata={"Creator": Path(__file__).name, "CreationDate": None, "ModDate": None},
    )
    plt.close(fig)


def fmt(value: float) -> str:
    return f"{value:.6g}"


def write_reports(events, errors, sides, contributions, branches, targets, checks):
    all_massless = errors[
        (errors.subset == "all_101") & (errors.comparison == "massless_vs_saved_fd")
    ].iloc[0]
    all_exact = errors[
        (errors.subset == "all_101") & (errors.comparison == "exact_mass_vs_saved_fd")
    ].iloc[0]
    all_mass_correction = errors[
        (errors.subset == "all_101") & (errors.comparison == "massless_vs_exact_mass")
    ].iloc[0]
    difference = events[events.shared_term_relation == "difference"]
    summed = events[events.shared_term_relation == "sum"]
    origin_ties = int(branches.origin_nondifferentiable_tie.sum())
    stencil_switches = int(branches.active_pair_switch_in_plus_minus_1e_4_coordinate_stencil.sum())
    nearest_branch = branches.sort_values(
        "local_linear_branch_distance_fractional_pt_l2"
    ).iloc[0]

    derivation = """# From analytic derivatives to finite differences

## Local coordinates

For lepton i, write `u_i = Delta pT_i / pT_i` and hold eta, phi and the stored mass fixed.
The massless approximation gives

`m_ij^2 = 2 pT_i pT_j [cosh(Delta eta) - cos(Delta phi)]`

so at the origin `partial m_ij / partial u_i = partial m_ij / partial u_j = m_ij/2`.

## On-shell score difference

`s_k = |m_k - mZ|`, `q_k = sign(m_k - mZ)`, 
and `g = s_other - s_chosen`. The competing Z1 pairs share one lepton.
Order the components as shared, other only, chosen only and unused. This gives

`grad g = (1/2) (q_a m_a - q_b m_b, q_a m_a, -q_b m_b, 0)`

and hence

`||grad g||^2 = (1/4) [m_a^2 + m_b^2 + (q_a m_a - q_b m_b)^2]`.

All three terms are squared components and enter with a plus sign. The shared term involves a mass difference on the same side and a mass sum for straddling pairs.

## Exact derivative with stored masses

Apply `pT -> pT(1+u)` at fixed eta, phi and rest mass. For the four-vector sum `P = p_i + p_j`, evaluate
`dm/du_i = (P dot dp_i/du_i) / m` directly. The massless limit gives `m/2`.

## Scope

This local derivative applies within a region where the active Z1 pair at the origin stays fixed. A tie between the two pairs within a candidate makes the score nondifferentiable.
The closed form requires modification for absolute pT coordinates, angular variations or a detector covariance metric.
"""
    (OUTPUT / "DERIVATION.md").write_text(derivation, encoding="utf-8")

    target_lines = []
    for _, row in targets.iterrows():
        analytic = ", ".join(fmt(row[f"analytic_massless_u{i}"]) for i in range(4))
        fd = ", ".join(fmt(row[f"saved_fd_u{i}"]) for i in range(4))
        target_lines += [
            f"### {row.event_id}",
            "",
            f"- Masses using stored lepton masses (other/chosen) in GeV, {row.m_other_gev:.6f} / {row.m_chosen_gev:.6f}",
            f"- Masses in the massless approximation (other/chosen) in GeV, {row.m_other_massless_gev:.6f} / {row.m_chosen_massless_gev:.6f}",
            f"- q_other/q_chosen = {int(row.q_other)} / {int(row.q_chosen)}, shared term = {row.shared_term_relation}",
            "- Substitution into the norm gives sqrt{1/4 × "
            f"[{row.closed_form_other_mass_sq_term:.6f} + {row.closed_form_chosen_mass_sq_term:.6f} + "
            f"{row.closed_form_shared_signed_mass_sq_term:.6f}]}} = {row.closed_form_gradient_norm:.9f}",
            f"- Analytic gradient ({analytic}) GeV per unit fractional pT",
            f"- Saved finite differences ({fd}) GeV per unit fractional pT",
            f"- Closed-form norm / finite-difference norm = {row.closed_form_gradient_norm:.9f} / {row.saved_fd_gradient_norm:.9f}",
            "",
        ]

    report = [
        "# Analytic fractional-pT gradient audit for the fixed 101 events",
        "",
        "## Conclusion",
        "",
        "With fractional-pT coordinates and fixed eta, phi and active Z1 pairs,",
        "the two competing masses and the shared lepton determine the local gradient of the on-shell score difference.",
        "Correcting a sign error in the initial expression gives a sum of all three squared terms.",
        "",
        "## Scope and checks",
        "",
        f"- {len(events)} fixed events ({len(difference)} both below, {len(summed)} straddling)",
        f"- Largest difference after recomputing saved finite differences = {checks['saved_gradient_recompute_max_abs_difference']:.3e}",
        f"- Largest difference between the closed-form norm and the norm of the four analytic components = {checks['closed_form_norm_max_abs_difference']:.3e}",
        f"- {checks['massless_active_pair_mismatches']} candidates changed active Z1 pair in the massless limit.",
        f"- {checks['massless_q_mismatches_for_active_pairs']} candidates changed q sign for the active pair in the massless limit.",
        f"- {origin_ties} internal Z1 ties at the origin.",
        f"- {stencil_switches} candidates changed active pair within the ±1e-4 finite-difference stencil along a coordinate.",
        f"- Nearest within-candidate branch change at local linear distance {nearest_branch.local_linear_branch_distance_fractional_pt_l2:.6%} "
        f"({nearest_branch.event_id}, matching {int(nearest_branch.matching_id)})",
        "",
        "## Errors for 101 events and 404 components",
        "",
        "| Comparison | RMS absolute error | Maximum absolute error | Maximum relative error* | Maximum event-vector relative error |",
        "|---|---:|---:|---:|---:|",
        f"| Massless derivative vs saved FD | {all_massless.component_rms_abs_error_gev_per_fraction:.3e} | {all_massless.component_max_abs_error_gev_per_fraction:.3e} | {all_massless.component_max_relative_error_nonzero_reference:.3e} | {all_massless.event_vector_max_relative_error:.3e} |",
        f"| Exact stored-mass derivative vs saved FD | {all_exact.component_rms_abs_error_gev_per_fraction:.3e} | {all_exact.component_max_abs_error_gev_per_fraction:.3e} | {all_exact.component_max_relative_error_nonzero_reference:.3e} | {all_exact.event_vector_max_relative_error:.3e} |",
        f"| Massless vs exact stored-mass derivative | {all_mass_correction.component_rms_abs_error_gev_per_fraction:.3e} | {all_mass_correction.component_max_abs_error_gev_per_fraction:.3e} | {all_mass_correction.component_max_relative_error_nonzero_reference:.3e} | {all_mass_correction.event_vector_max_relative_error:.3e} |",
        "",
        "*Relative component errors include only reference components with absolute value above 1e-12. This excludes zero components.",
        "",
        "## Shared-lepton component",
        "",
        f"- Same side (difference), {len(difference)} events. The shared component accounts for a mean of {difference.shared_component_squared_fraction.mean():.4%} and a median of {difference.shared_component_squared_fraction.median():.4%} of the squared norm.",
        f"- Straddling (sum), {len(summed)} events. The shared component accounts for a mean of {summed.shared_component_squared_fraction.mean():.4%} and a median of {summed.shared_component_squared_fraction.median():.4%} of the squared norm.",
        "- On the same side, cancellation leaves a small mass difference. For straddling pairs the masses add. Both unshared contributions remain in either case.",
        "",
        "## Substitution for 181079 and 181002",
        "",
        *target_lines,
        "## Limits of interpretation",
        "",
        "- The reduction to two masses depends on the fractional-pT metric. With absolute pT coordinates or a detector covariance, individual lepton kinematics re-enter through the metric.",
        "- The analytic formula holds locally on a fixed active Z1 branch and does not give a global boundary distance.",
        "- Separate comparisons with exact stored-mass derivatives distinguish the massless approximation error from the numerical finite-difference residual.",
        "",
        "## Files",
        "",
        "- `analytic_vs_finite_difference_101.csv` gives four components and norms for 101 events.",
        "- `error_metrics.csv` gives errors overall and separately for the same-side and straddling cases.",
        "- `side_class_comparison.csv` compares the 79 and 22 events.",
        "- `component_contribution_summary.csv` gives shared and unshared contributions.",
        "- `internal_z1_branch_audit.csv` checks internal branch changes.",
        "- `target_examples_181079_181002.csv` gives numerical examples.",
        "- `analytic_gradient_error_distributions.png/.pdf` shows the error distributions.",
        "- `DERIVATION.md` gives the derivation.",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for path, expected in EXPECTED_SHA256.items():
        actual = sha256(path)
        if actual != expected:
            raise RuntimeError(f"Input hash mismatch: {path}\nexpected={expected}\nactual={actual}")

    events, components, branches, checks = event_rows()
    errors = error_summary(components, events)
    sides = side_summary(events)
    contributions = contribution_summary(events)
    targets = target_examples(events)

    if len(events) != 101:
        raise RuntimeError(f"Expected 101 events, got {len(events)}")
    if int((events.side_class == "both_below").sum()) != 79:
        raise RuntimeError("Expected 79 same-side events")
    if int((events.side_class == "straddle_91p2").sum()) != 22:
        raise RuntimeError("Expected 22 straddling events")

    events.to_csv(OUTPUT / "analytic_vs_finite_difference_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    errors.to_csv(OUTPUT / "error_metrics.csv", index=False)
    sides.to_csv(OUTPUT / "side_class_comparison.csv", index=False)
    contributions.to_csv(OUTPUT / "component_contribution_summary.csv", index=False)
    branches.to_csv(OUTPUT / "internal_z1_branch_audit.csv", index=False)
    targets.to_csv(OUTPUT / "target_examples_181079_181002.csv", index=False)
    make_figure(events, components)
    write_reports(events, errors, sides, contributions, branches, targets, checks)

    shutil.copy2(Path(__file__).resolve(), OUTPUT / Path(__file__).name)
    summary = {
        "status": "success",
        "fixed_events": len(events),
        "side_counts": events.side_class.value_counts().to_dict(),
        "shared_relation_counts": events.shared_term_relation.value_counts().to_dict(),
        "checks": checks,
        "origin_internal_z1_branch_ties": int(branches.origin_nondifferentiable_tie.sum()),
        "internal_z1_switches_in_plus_minus_1e_4_coordinate_stencil": int(
            branches.active_pair_switch_in_plus_minus_1e_4_coordinate_stencil.sum()
        ),
        "nearest_internal_z1_branch": {
            "event_id": str(branches.sort_values("local_linear_branch_distance_fractional_pt_l2").iloc[0].event_id),
            "side_class": str(branches.sort_values("local_linear_branch_distance_fractional_pt_l2").iloc[0].side_class),
            "matching_id": int(branches.sort_values("local_linear_branch_distance_fractional_pt_l2").iloc[0].matching_id),
            "local_linear_distance_fractional_pt_l2": float(
                branches.sort_values("local_linear_branch_distance_fractional_pt_l2").iloc[0].local_linear_branch_distance_fractional_pt_l2
            ),
        },
        "input_sha256": {str(path): expected for path, expected in EXPECTED_SHA256.items()},
        "formula": "norm2_massless = 0.25 * (m0_other^2 + m0_chosen^2 + (q_other*m0_other - q_chosen*m0_chosen)^2)",
        "limitations": [
            "fractional-pT coordinates only",
            "eta and phi fixed",
            "piecewise-local formula with the active Z1 pair fixed",
            "not a detector-covariance or global-boundary distance",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    artifact_names = [
        "REPORT.md",
        "DERIVATION.md",
        "analytic_vs_finite_difference_101.csv",
        "error_metrics.csv",
        "side_class_comparison.csv",
        "component_contribution_summary.csv",
        "internal_z1_branch_audit.csv",
        "target_examples_181079_181002.csv",
        "analytic_gradient_error_distributions.png",
        "analytic_gradient_error_distributions.pdf",
        "run_analytic_gradient_audit.py",
        "summary.json",
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifact_names) + "\n",
        encoding="ascii",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
