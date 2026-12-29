"""Fixed numerical-stability audit for the 101 same-flavour pairing events.

This is an artificial perturbation study, not a CMS detector-resolution model.
The protocol constants below are fixed before inspecting perturbation results.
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
from scipy.optimize import brentq


PROJECT = Path(__file__).resolve().parent.parent
OUTPUT = PROJECT / "outputs" / "minimum-observable-perturbation-101"
INPUT = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/truth_validation/outputs/fixed_1000"
LEPTONS = INPUT / "truth_leptons.csv"
MATCHINGS = INPUT / "truth_matchings.csv"
EXPECTED = {
    "truth_leptons.csv": "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
    "truth_matchings.csv": "098EE259C5C25ABFBE31E77B92B3F0C7F85F7DE3E5AD6D764598C633EEFEE7BA",
}

MZ = 91.2
GAMMA_Z = 2.4952
RULES = ("on_shell_z", "symmetric_mass_cost", "compact_delta_r")
RULE_LABELS = {
    "on_shell_z": "On-shell Z",
    "symmetric_mass_cost": "Symmetric mass cost",
    "compact_delta_r": "Compact DeltaR",
}
PAIRINGS = (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2)))

# Preregistered numerical protocol. Bounds are audit ranges, not uncertainties.
PT_SEARCH_MAX_FRACTION = 0.20
ANGLE_SEARCH_MAX_RAD = 0.10
ROOT_GRID_POINTS = 180
PT_WIDTHS_FRACTION = np.array([0.001, 0.002, 0.005, 0.010, 0.020])
ANGLE_WIDTHS_RAD = np.array([0.0005, 0.001, 0.002, 0.005, 0.010])
TRIALS = 5000
SEED = 20260803


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def delta_phi(a: np.ndarray | float, b: np.ndarray | float) -> np.ndarray:
    return (np.asarray(a) - np.asarray(b) + np.pi) % (2.0 * np.pi) - np.pi


def valid_pairings(rows: pd.DataFrame) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    result = []
    for pairing in PAIRINGS:
        if all(
            int(rows.iloc[i].reco_type) == int(rows.iloc[j].reco_type)
            and int(rows.iloc[i].reco_charge) == -int(rows.iloc[j].reco_charge)
            for i, j in pairing
        ):
            result.append(pairing)
    return result


def pair_mass(pt: np.ndarray, eta: np.ndarray, phi: np.ndarray, mass: np.ndarray, i: int, j: int) -> np.ndarray:
    px_i, px_j = pt[..., i] * np.cos(phi[..., i]), pt[..., j] * np.cos(phi[..., j])
    py_i, py_j = pt[..., i] * np.sin(phi[..., i]), pt[..., j] * np.sin(phi[..., j])
    pz_i, pz_j = pt[..., i] * np.sinh(eta[..., i]), pt[..., j] * np.sinh(eta[..., j])
    e_i = np.sqrt(np.maximum(0.0, px_i**2 + py_i**2 + pz_i**2 + mass[..., i] ** 2))
    e_j = np.sqrt(np.maximum(0.0, px_j**2 + py_j**2 + pz_j**2 + mass[..., j] ** 2))
    m2 = (e_i + e_j) ** 2 - (px_i + px_j) ** 2 - (py_i + py_j) ** 2 - (pz_i + pz_j) ** 2
    return np.sqrt(np.maximum(0.0, m2))


def scores(pt: np.ndarray, eta: np.ndarray, phi: np.ndarray, mass: np.ndarray, pairings) -> dict[str, np.ndarray]:
    values = {rule: [] for rule in RULES}
    for pairing in pairings:
        m_a = pair_mass(pt, eta, phi, mass, *pairing[0])
        m_b = pair_mass(pt, eta, phi, mass, *pairing[1])
        values["on_shell_z"].append(np.minimum(np.abs(m_a - MZ), np.abs(m_b - MZ)))
        den_a = (m_a * m_a - MZ * MZ) ** 2 + (MZ * GAMMA_Z) ** 2
        den_b = (m_b * m_b - MZ * MZ) ** 2 + (MZ * GAMMA_Z) ** 2
        values["symmetric_mass_cost"].append(np.log(den_a) + np.log(den_b))
        drs = []
        for i, j in pairing:
            drs.append(np.hypot(eta[..., i] - eta[..., j], delta_phi(phi[..., i], phi[..., j])))
        values["compact_delta_r"].append(0.5 * (drs[0] + drs[1]))
    return {rule: np.stack(rule_values, axis=-1) for rule, rule_values in values.items()}


def chosen_ids(score_map: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    # np.argmin supplies the same lower-matching-id tie-break as the baseline script.
    return {rule: np.argmin(values, axis=-1) for rule, values in score_map.items()}


def first_boundary(function, max_abs: float) -> tuple[float | None, float | None]:
    at_zero = float(function(0.0))
    if abs(at_zero) <= 1e-13:
        return 0.0, 0.0
    magnitudes = np.geomspace(1e-8, max_abs, ROOT_GRID_POINTS)
    candidates: list[float] = []
    for sign in (-1.0, 1.0):
        previous_x, previous_y = 0.0, at_zero
        for magnitude in magnitudes:
            x = sign * float(magnitude)
            y = float(function(x))
            if y == 0.0 or previous_y * y < 0.0:
                lo, hi = sorted((previous_x, x))
                candidates.append(float(brentq(function, lo, hi, xtol=1e-13, rtol=1e-13)))
                break
            previous_x, previous_y = x, y
    if not candidates:
        return None, None
    signed = min(candidates, key=abs)
    return abs(signed), signed


def scalar_rule_difference(base_arrays, pairings, rule: str, baseline_id: int, family: str, lepton_index: int | None):
    other_id = 1 - baseline_id
    base_pt, base_eta, base_phi, base_mass = base_arrays

    def difference(value: float) -> float:
        pt, eta, phi = base_pt.copy(), base_eta.copy(), base_phi.copy()
        if family == "common_pt":
            pt *= 1.0 + value
        elif family == "single_pt":
            pt[lepton_index] *= 1.0 + value
        elif family == "single_eta":
            eta[lepton_index] += value
        elif family == "single_phi":
            phi[lepton_index] += value
        else:
            raise ValueError(family)
        values = scores(pt, eta, phi, base_mass, pairings)[rule]
        return float(values[other_id] - values[baseline_id])

    return difference


def minimum_rows_for_event(key, channel, arrays, pairings, baseline_ids) -> list[dict[str, object]]:
    run, lumi, event = key
    rows = []
    for rule in RULES:
        for family, bound, indices, unit in (
            ("common_pt", PT_SEARCH_MAX_FRACTION, [None], "fraction"),
            ("single_pt", PT_SEARCH_MAX_FRACTION, range(4), "fraction"),
            ("single_eta", ANGLE_SEARCH_MAX_RAD, range(4), "rad"),
            ("single_phi", ANGLE_SEARCH_MAX_RAD, range(4), "rad"),
        ):
            structural_invariant = rule == "compact_delta_r" and family in {"common_pt", "single_pt"}
            if structural_invariant:
                rows.append({
                    "run": run, "luminosityBlock": lumi, "event": event,
                    "event_id": f"{run}:{lumi}:{event}", "channel": channel,
                    "rule": rule, "family": family, "unit": unit,
                    "baseline_matching_id": baseline_ids[rule],
                    "minimum_absolute_change": None, "signed_change": None,
                    "lepton_index": None, "search_bound": bound,
                    "score_difference_before_boundary": None,
                    "score_difference_after_boundary": None,
                    "boundary_sign_change_verified": None,
                    "status": "structurally_invariant",
                })
                continue
            candidates = []
            for index in indices:
                function = scalar_rule_difference(arrays, pairings, rule, baseline_ids[rule], family, index)
                absolute, signed = first_boundary(function, bound)
                if absolute is not None:
                    candidates.append((absolute, signed, index))
            best = min(candidates, default=(None, None, None), key=lambda item: item[0] if item[0] is not None else math.inf)
            difference_before = difference_after = verified = None
            if best[0] is not None:
                function = scalar_rule_difference(arrays, pairings, rule, baseline_ids[rule], family, best[2])
                step = max(1e-10, abs(best[1]) * 1e-7)
                direction = math.copysign(1.0, best[1])
                difference_before = float(function(best[1] - direction * step))
                difference_after = float(function(best[1] + direction * step))
                verified = difference_before > 0.0 and difference_after < 0.0
            rows.append({
                "run": run, "luminosityBlock": lumi, "event": event,
                "event_id": f"{run}:{lumi}:{event}", "channel": channel,
                "rule": rule, "family": family, "unit": unit,
                "baseline_matching_id": baseline_ids[rule],
                "minimum_absolute_change": best[0], "signed_change": best[1],
                "lepton_index": best[2], "search_bound": bound,
                "score_difference_before_boundary": difference_before,
                "score_difference_after_boundary": difference_after,
                "boundary_sign_change_verified": verified,
                "status": "structurally_invariant" if structural_invariant else "boundary_found" if best[0] is not None else "no_flip_within_bound",
            })
    return rows


def trial_perturbations(rng, arrays, family: str, width: float):
    pt, eta, phi, mass = arrays
    shape = (TRIALS, 4)
    pt_out = np.broadcast_to(pt, shape).copy()
    eta_out = np.broadcast_to(eta, shape).copy()
    phi_out = np.broadcast_to(phi, shape).copy()
    mass_out = np.broadcast_to(mass, shape)
    if family == "common_pt":
        pt_out *= 1.0 + rng.normal(0.0, width, size=(TRIALS, 1))
    elif family == "independent_pt":
        pt_out *= 1.0 + rng.normal(0.0, width, size=shape)
    elif family == "independent_direction":
        eta_out += rng.normal(0.0, width, size=shape)
        phi_out += rng.normal(0.0, width, size=shape)
    else:
        raise ValueError(family)
    return pt_out, eta_out, phi_out, mass_out


def make_figure(minimums: pd.DataFrame, flip_summary: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), constrained_layout=True)
    colors = {"on_shell_z": "#0072B2", "symmetric_mass_cost": "#D55E00", "compact_delta_r": "#009E73"}
    for ax, family, scale, xlabel in (
        (axes[0, 0], "single_pt", 100.0, "Minimum single-lepton pT change (%)"),
        (axes[0, 1], "single_phi", 1000.0, "Minimum single-lepton phi change (mrad)"),
    ):
        for rule in RULES:
            values = minimums[(minimums.family == family) & (minimums.rule == rule)].minimum_absolute_change.dropna().to_numpy() * scale
            if len(values):
                values = np.sort(values)
                ax.step(values, np.arange(1, len(values) + 1) / 101.0, where="post", label=RULE_LABELS[rule], color=colors[rule])
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Fraction of all 101 events")
        ax.set_ylim(0, 1.02)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)

    for ax, family, xscale, xlabel in (
        (axes[1, 0], "independent_pt", 100.0, "Independent pT Gaussian width (%)"),
        (axes[1, 1], "independent_direction", 1000.0, "Independent eta/phi Gaussian width (mrad)"),
    ):
        subset = flip_summary[flip_summary.family == family]
        for rule in RULES:
            rows = subset[subset.rule == rule].sort_values("width")
            ax.plot(rows.width * xscale, 100.0 * rows.mean_event_flip_rate, marker="o", label=RULE_LABELS[rule], color=colors[rule])
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Mean event flip probability (%)")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    fig.suptitle("Fixed 101-event numerical pairing stability audit", fontsize=15, fontweight="bold")
    fig.savefig(OUTPUT / "minimum_perturbation_stability.png", dpi=180)
    fig.savefig(OUTPUT / "minimum_perturbation_stability.pdf", metadata={"Creator": Path(__file__).name, "CreationDate": None, "ModDate": None})
    plt.close(fig)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, expected in EXPECTED.items():
        path = INPUT / name
        if sha256(path) != expected:
            raise RuntimeError(f"Input hash mismatch: {name}")

    leptons = pd.read_csv(LEPTONS)
    matchings = pd.read_csv(MATCHINGS)
    selected = matchings[matchings.channel.isin(["4e", "4mu"])].copy()
    event_keys = list(selected[["run", "luminosityBlock", "event", "channel"]].drop_duplicates().itertuples(index=False, name=None))
    if len(event_keys) != 101:
        raise RuntimeError(f"Expected 101 events, got {len(event_keys)}")

    minimum_rows = []
    flip_rows = []
    baseline_check_rows = []
    rng = np.random.default_rng(SEED)
    for run, lumi, event, channel in event_keys:
        rows = leptons[(leptons.run == run) & (leptons.luminosityBlock == lumi) & (leptons.event == event)].sort_values(["reco_type", "reco_index"]).reset_index(drop=True)
        if len(rows) != 4:
            raise RuntimeError(f"Expected four leptons for {run}:{lumi}:{event}")
        pairings = valid_pairings(rows)
        if len(pairings) != 2:
            raise RuntimeError(f"Expected two OSSF pairings for {run}:{lumi}:{event}")
        arrays = tuple(rows[column].to_numpy(float) for column in ("reco_pt", "reco_eta", "reco_phi", "reco_mass"))
        baseline_scores = scores(*arrays, pairings)
        baseline_ids = {rule: int(value) for rule, value in chosen_ids(baseline_scores).items()}
        original = selected[(selected.run == run) & (selected.luminosityBlock == lumi) & (selected.event == event)].sort_values("matching_id")
        for matching_id, (_, source) in enumerate(original.iterrows()):
            baseline_check_rows.append({
                "event_id": f"{run}:{lumi}:{event}", "matching_id": matching_id,
                "mass_a_recomputed": float(pair_mass(*arrays, *pairings[matching_id][0])),
                "mass_b_recomputed": float(pair_mass(*arrays, *pairings[matching_id][1])),
                "stored_m_z1": float(source.m_z1_gev), "stored_m_z2": float(source.m_z2_gev),
            })
        minimum_rows.extend(minimum_rows_for_event((run, lumi, event), channel, arrays, pairings, baseline_ids))

        for family, widths in (("common_pt", PT_WIDTHS_FRACTION), ("independent_pt", PT_WIDTHS_FRACTION), ("independent_direction", ANGLE_WIDTHS_RAD)):
            for width in widths:
                perturbed = trial_perturbations(rng, arrays, family, float(width))
                selections = chosen_ids(scores(*perturbed, pairings))
                for rule in RULES:
                    flips = selections[rule] != baseline_ids[rule]
                    flip_rows.append({
                        "run": run, "luminosityBlock": lumi, "event": event,
                        "event_id": f"{run}:{lumi}:{event}", "channel": channel,
                        "family": family, "width": float(width), "rule": rule,
                        "trials": TRIALS, "flips": int(flips.sum()), "flip_rate": float(flips.mean()),
                    })

    minimums = pd.DataFrame(minimum_rows)
    flips = pd.DataFrame(flip_rows)
    checks = pd.DataFrame(baseline_check_rows)
    mass_reproduction_error = float(np.max(np.minimum(
        np.maximum(abs(checks.mass_a_recomputed - checks.stored_m_z1), abs(checks.mass_b_recomputed - checks.stored_m_z2)),
        np.maximum(abs(checks.mass_a_recomputed - checks.stored_m_z2), abs(checks.mass_b_recomputed - checks.stored_m_z1)),
    )))
    flip_summary = flips.groupby(["family", "width", "rule"], as_index=False).agg(
        mean_event_flip_rate=("flip_rate", "mean"),
        median_event_flip_rate=("flip_rate", "median"),
        events_with_any_flip=("flips", lambda values: int((values > 0).sum())),
        total_flips=("flips", "sum"), total_trials=("trials", "sum"),
    )
    flip_summary["pooled_flip_rate"] = flip_summary.total_flips / flip_summary.total_trials
    channel_summary = minimums.groupby(["channel", "rule", "family", "status"], as_index=False).agg(
        events=("event_id", "count"),
        median_minimum_change=("minimum_absolute_change", "median"),
        minimum_observed_change=("minimum_absolute_change", "min"),
    )

    minimums.to_csv(OUTPUT / "event_minimum_perturbations_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    flips.to_csv(OUTPUT / "event_flip_rates_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    flip_summary.to_csv(OUTPUT / "flip_rate_summary.csv", index=False)
    channel_summary.to_csv(OUTPUT / "channel_minimum_summary.csv", index=False)
    checks.to_csv(OUTPUT / "baseline_reproduction_check.csv", index=False)
    protocol = {
        "interpretation": "Artificial numerical perturbation audit; not a CMS resolution or covariance model.",
        "minimum_search": {
            "common_pt_fraction_bound": PT_SEARCH_MAX_FRACTION,
            "single_lepton_pt_fraction_bound": PT_SEARCH_MAX_FRACTION,
            "single_lepton_eta_phi_rad_bound": ANGLE_SEARCH_MAX_RAD,
            "root_grid_points_per_sign": ROOT_GRID_POINTS,
        },
        "flip_rate_trials": {
            "pt_widths_fraction": PT_WIDTHS_FRACTION.tolist(),
            "eta_phi_widths_rad": ANGLE_WIDTHS_RAD.tolist(),
            "trials_per_event_width_family": TRIALS,
            "seed": SEED,
        },
        "rules": {
            "on_shell_z": "minimize the smaller of the two |m_pair - 91.2 GeV| values",
            "symmetric_mass_cost": "minimize the sum of log Breit-Wigner denominators for both pair masses",
            "compact_delta_r": "minimize mean within-pair DeltaR",
        },
    }
    (OUTPUT / "perturbation_protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")
    make_figure(minimums, flip_summary)

    found = minimums[minimums.status == "boundary_found"].copy()
    boundary_checks_passed = int(found.boundary_sign_change_verified.fillna(False).sum())
    headline = {}
    for rule in RULES:
        headline[rule] = {}
        for family in ("common_pt", "single_pt", "single_eta", "single_phi"):
            values = found[(found.rule == rule) & (found.family == family)].minimum_absolute_change
            headline[rule][family] = {
                "boundaries_found": int(len(values)),
                "median": None if values.empty else float(values.median()),
                "minimum": None if values.empty else float(values.min()),
            }
    summary = {
        "status": "success", "fixed_events": 101,
        "channels": {str(k): int(v) for k, v in selected.drop_duplicates(["run", "luminosityBlock", "event"]).channel.value_counts().items()},
        "mass_reproduction_max_error_gev": mass_reproduction_error,
        "minimum_boundary_summary": headline,
        "compact_pt_structural_invariance_rows": int(((minimums.rule == "compact_delta_r") & minimums.family.isin(["common_pt", "single_pt"]) & (minimums.status == "structurally_invariant")).sum()),
        "boundary_sign_change_checks": {"passed": boundary_checks_passed, "total": int(len(found))},
        "input_sha256": EXPECTED, "protocol": protocol,
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    def fmt(rule, family, scale, suffix):
        item = headline[rule][family]
        if item["median"] is None:
            return f"0/101 found within the fixed bound"
        return f"{item['boundaries_found']}/101 found; median {item['median'] * scale:.4g}{suffix}, minimum {item['minimum'] * scale:.4g}{suffix}"

    report = [
        "# Numerical stability and minimum perturbations of observables in 101 events", "",
        "## Conclusion", "",
        "This audit measures numerical stability under fixed artificial perturbations. It does not estimate CMS detector resolution, systematics or covariance.", "",
        "### Smallest selection flips found in the fixed range", "",
        "| rule | common pT scale | one-lepton pT | one-lepton eta | one-lepton phi |",
        "|---|---|---|---|---|",
    ]
    for rule in RULES:
        report.append(
            f"| {RULE_LABELS[rule]} | {fmt(rule, 'common_pt', 100, '%')} | {fmt(rule, 'single_pt', 100, '%')} | "
            f"{fmt(rule, 'single_eta', 1000, ' mrad')} | {fmt(rule, 'single_phi', 1000, ' mrad')} |"
        )
    report += [
        "", "`minimum` gives the smallest threshold among the 101 events. The median uses only events with a boundary inside the search range. A missing boundary does not imply infinite distance.", "",
        "## Design", "",
        f"- The input comprises the fixed 101 existing events, with 4e/4mu counts {summary['channels']}. No additional downloads were needed.",
        f"- The search covers ±{100*PT_SEARCH_MAX_FRACTION:.0f}% for common and single pT changes and ±{1000*ANGLE_SEARCH_MAX_RAD:.0f} mrad for one eta or phi.",
        f"- For each event and width we estimated flip rates with {TRIALS:,} trials and seed {SEED}. The pT widths were 0.1, 0.2, 0.5, 1 and 2%, and the eta/phi widths were 0.5, 1, 2, 5 and 10 mrad.",
        "- A common pT change scales all four leptons together. Independent pT changes scale them separately. Directional perturbations vary each eta and phi independently.",
        "- Electrons and muons share one fractional and angular perturbation protocol. We saved channel-specific tables without assuming measured resolutions for either species.", "",
        "## Checks", "",
        f"- Largest error in reproducing the stored masses = {mass_reproduction_error:.3e} GeV.",
        f"- Compact DeltaR was invariant under pT perturbations by construction in {summary['compact_pt_structural_invariance_rows']}/202 rows.",
        f"- Sign checks immediately before and after the minimum boundary passed in {boundary_checks_passed}/{len(found)} cases.",
        "- Every rule received the same perturbation trials. The output includes flip counts and rates per event.", "",
        "## Limits of interpretation", "",
        "Each minimum applies within a specified one-dimensional perturbation family. It does not minimise the distance globally over all observables.",
        "Gaussian widths define stress tests and do not represent CMS electron or muon calibration or resolution uncertainties.",
        "We neither perturbed the generator record nor used it to judge correctness.", "",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / Path(__file__).name)
    artifacts = [
        "REPORT.md", "event_minimum_perturbations_101.csv", "event_flip_rates_101.csv",
        "flip_rate_summary.csv", "channel_minimum_summary.csv", "baseline_reproduction_check.csv",
        "perturbation_protocol.json", "minimum_perturbation_stability.png",
        "minimum_perturbation_stability.pdf", "summary.json", Path(__file__).name,
    ]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n", encoding="ascii"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
