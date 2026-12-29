"""Local multivariate pairing-boundary audit for four fragile events.

Coordinates reuse the fixed artificial audit bounds:
  u_pt  = fractional pT change / 0.20
  u_eta = eta change / 0.10 rad
  u_phi = phi change / 0.10 rad
The combined Euclidean metric is therefore an audit-coordinate distance, not a
CMS covariance/Mahalanobis distance.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize


WORKSPACE = Path(__file__).resolve().parent.parent
OUTPUT = WORKSPACE / "outputs" / "local-multivariate-boundaries-top4"
BASE_SCRIPT = Path(__file__).resolve().parent.parent / "minimum-observable-perturbation-101/analyze_minimum_perturbation_101.py"
MINIMUMS = Path(__file__).resolve().parent.parent / "minimum-observable-perturbation-101/event_minimum_perturbations_101.csv"
LEPTONS = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_leptons.csv"
EXPECTED = {
    "truth_leptons.csv": "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
}
EVENTS = ("1:604:181079", "1:604:181002", "1:604:181159", "1:608:182172")
PT_SCALE = 0.20
ANGLE_SCALE = 0.10
FINITE_DIFFERENCE_STEP = 1e-5
SUBSPACES = {
    "pt_only": np.arange(0, 4),
    "angle_only": np.arange(4, 12),
    "combined": np.arange(0, 12),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def load_base_module():
    spec = importlib.util.spec_from_file_location("minimum_perturbation_base", BASE_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def perturb(base_arrays, u: np.ndarray):
    pt, eta, phi, mass = (array.copy() for array in base_arrays)
    pt *= 1.0 + PT_SCALE * u[:4]
    eta += ANGLE_SCALE * u[4:8]
    phi += ANGLE_SCALE * u[8:12]
    return pt, eta, phi, mass


def finite_gradient(function, x: np.ndarray, active: np.ndarray) -> np.ndarray:
    gradient = np.zeros_like(x)
    for index in active:
        forward = x.copy()
        backward = x.copy()
        forward[index] += FINITE_DIFFERENCE_STEP
        backward[index] -= FINITE_DIFFERENCE_STEP
        gradient[index] = (function(forward) - function(backward)) / (2.0 * FINITE_DIFFERENCE_STEP)
    return gradient


def summarize_vector(u: np.ndarray) -> dict[str, float]:
    pt_fraction = PT_SCALE * u[:4]
    eta_rad = ANGLE_SCALE * u[4:8]
    phi_rad = ANGLE_SCALE * u[8:12]
    angle_components = np.concatenate([eta_rad, phi_rad])
    return {
        "pt_l2_percent": 100.0 * float(np.linalg.norm(pt_fraction)),
        "pt_max_abs_percent": 100.0 * float(np.max(np.abs(pt_fraction))),
        "eta_phi_l2_mrad": 1000.0 * float(np.linalg.norm(angle_components)),
        "eta_phi_max_abs_mrad": 1000.0 * float(np.max(np.abs(angle_components))),
    }


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if sha256(LEPTONS) != EXPECTED["truth_leptons.csv"]:
        raise RuntimeError("truth_leptons.csv hash mismatch")
    base = load_base_module()
    leptons = pd.read_csv(LEPTONS)
    minimums = pd.read_csv(MINIMUMS)
    found = minimums[minimums.status == "boundary_found"].copy()
    found["normalized"] = found.minimum_absolute_change / found.search_bound

    result_rows = []
    contribution_rows = []
    for event_id in EVENTS:
        driver = found[found.event_id == event_id].sort_values("normalized").iloc[0]
        run, lumi, event = map(int, event_id.split(":"))
        rows = (
            leptons[(leptons.run == run) & (leptons.luminosityBlock == lumi) & (leptons.event == event)]
            .sort_values(["reco_type", "reco_index"])
            .reset_index(drop=True)
        )
        arrays = tuple(rows[column].to_numpy(float) for column in ("reco_pt", "reco_eta", "reco_phi", "reco_mass"))
        pairings = base.valid_pairings(rows)
        baseline_scores = base.scores(*arrays, pairings)
        rule = str(driver.rule)
        baseline_id = int(base.chosen_ids(baseline_scores)[rule])
        other_id = 1 - baseline_id

        def difference(u: np.ndarray) -> float:
            values = base.scores(*perturb(arrays, u), pairings)[rule]
            return float(values[other_id] - values[baseline_id])

        origin = np.zeros(12)
        margin = difference(origin)
        if margin <= 0.0:
            raise RuntimeError(f"Non-positive baseline margin for {event_id}: {margin}")

        for subspace, active in SUBSPACES.items():
            gradient = finite_gradient(difference, origin, active)
            gradient_norm = float(np.linalg.norm(gradient[active]))
            if gradient_norm <= 1e-14:
                linear = np.zeros(12)
                optimized = np.zeros(12)
                applicable = False
                success = None
                message = "structurally invariant in this subspace"
                linear_distance = optimized_distance = math.inf
                residual = margin
            else:
                applicable = True
                linear = -margin * gradient / (gradient_norm**2)
                linear_distance = float(np.linalg.norm(linear[active]))

                # Optimize only active coordinates, seeded by the local-gradient projection.
                def expand(y: np.ndarray) -> np.ndarray:
                    full = np.zeros(12)
                    full[active] = y
                    return full

                def objective(y: np.ndarray) -> float:
                    return 0.5 * float(np.dot(y, y))

                def objective_jac(y: np.ndarray) -> np.ndarray:
                    return y

                start = linear[active]
                optimization = minimize(
                    objective,
                    start,
                    jac=objective_jac,
                    method="SLSQP",
                    bounds=[(-1.0, 1.0)] * len(active),
                    constraints={"type": "eq", "fun": lambda y: difference(expand(y))},
                    options={"ftol": 1e-13, "maxiter": 1000, "disp": False},
                )
                optimized = expand(optimization.x)
                optimized_distance = float(np.linalg.norm(optimization.x))
                residual = difference(optimized)
                success = bool(optimization.success and abs(residual) < 1e-8)
                message = str(optimization.message)

            linear_summary = summarize_vector(linear)
            optimized_summary = summarize_vector(optimized)
            result_rows.append({
                "event_id": event_id,
                "channel": driver.channel,
                "rule": rule,
                "subspace": subspace,
                "baseline_matching_id": baseline_id,
                "other_matching_id": other_id,
                "baseline_score_margin": margin,
                "gradient_norm_audit_coordinates": gradient_norm,
                "linear_distance_audit_coordinates": linear_distance,
                "optimized_distance_audit_coordinates": optimized_distance,
                "nonlinear_to_linear_distance_ratio": optimized_distance / linear_distance if math.isfinite(linear_distance) and linear_distance > 0 else None,
                "boundary_residual": residual,
                "applicable": applicable,
                "optimization_success": success,
                "optimization_message": message,
                **{f"linear_{key}": value for key, value in linear_summary.items()},
                **{f"optimized_{key}": value for key, value in optimized_summary.items()},
            })
            names = [f"lepton_{i}_pt_fraction" for i in range(4)] + [f"lepton_{i}_eta_rad" for i in range(4)] + [f"lepton_{i}_phi_rad" for i in range(4)]
            physical_linear = np.concatenate([PT_SCALE * linear[:4], ANGLE_SCALE * linear[4:]])
            physical_optimized = np.concatenate([PT_SCALE * optimized[:4], ANGLE_SCALE * optimized[4:]])
            for index, name in enumerate(names):
                contribution_rows.append({
                    "event_id": event_id,
                    "rule": rule,
                    "subspace": subspace,
                    "variable": name,
                    "active": bool(index in active),
                    "gradient_in_audit_coordinates": gradient[index],
                    "linear_audit_coordinate_change": linear[index],
                    "optimized_audit_coordinate_change": optimized[index],
                    "linear_physical_change": physical_linear[index],
                    "optimized_physical_change": physical_optimized[index],
                    "physical_unit": "fraction" if index < 4 else "rad",
                })

    results = pd.DataFrame(result_rows)
    contributions = pd.DataFrame(contribution_rows)
    results.to_csv(OUTPUT / "local_boundary_results.csv", index=False)
    contributions.to_csv(OUTPUT / "local_boundary_variable_contributions.csv", index=False)

    combined = results[results.subspace == "combined"].copy()
    applicable_results = results[results.applicable].copy()
    passed = int(applicable_results.optimization_success.fillna(False).sum())
    summary = {
        "status": "success" if passed == len(applicable_results) else "partial",
        "events": list(EVENTS),
        "optimization_checks": {
            "passed": passed,
            "applicable_total": int(len(applicable_results)),
            "structurally_invariant_or_not_applicable": int((~results.applicable).sum()),
            "maximum_absolute_boundary_residual": float(applicable_results.boundary_residual.abs().max()),
        },
        "coordinate_definition": {
            "pt": "fractional pT change divided by 0.20",
            "eta": "eta change divided by 0.10 rad",
            "phi": "phi change divided by 0.10 rad",
        },
        "combined_results": combined[[
            "event_id", "rule", "linear_distance_audit_coordinates", "optimized_distance_audit_coordinates",
            "optimized_pt_l2_percent", "optimized_pt_max_abs_percent",
            "optimized_eta_phi_l2_mrad", "optimized_eta_phi_max_abs_mrad",
        ]].to_dict("records"),
        "limitation": "Audit-coordinate Euclidean distance, not a CMS covariance/Mahalanobis distance.",
        "input_sha256": EXPECTED,
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    report = [
        "# Local gradients and multivariate boundary distances for the four leading events", "",
        "## Conclusion", "",
        "Using the same fixed artificial perturbation coordinates, we estimated a linear boundary from the local gradient and minimised the L2 distance to the boundary using the original nonlinear score.", "",
        "| event | rule | combined audit distance | pT L2 | max | angle L2 | max | nonlinear/linear |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, row in combined.iterrows():
        report.append(
            f"| {row.event_id} | {row.rule} | {row.optimized_distance_audit_coordinates:.6f} | "
            f"{row.optimized_pt_l2_percent:.3f}% | {row.optimized_pt_max_abs_percent:.3f}% | "
            f"{row.optimized_eta_phi_l2_mrad:.3f} mrad | {row.optimized_eta_phi_max_abs_mrad:.3f} mrad | "
            f"{row.nonlinear_to_linear_distance_ratio:.4f} |"
        )
    report += [
        "", "## Coordinates and interpretation", "",
        "- u_pt = fractional change in each lepton pT / 20%.",
        "- u_eta, u_phi = angular changes for each lepton / 0.1 rad.",
        "- The combined distance is the L2 norm of the 12 components of u.",
        "- The files report separate results for pT only, angles only and the combined fit.",
        "- Several variables can move together, so distances can fall below the earlier thresholds for changing one variable at a time.", "",
        "## Checks", "",
        f"- Nonlinear boundary optimisation passed {summary['optimization_checks']['passed']}/{summary['optimization_checks']['applicable_total']} applicable checks.",
        f"- Number of structurally invariant or inapplicable cases (pT only for Compact DeltaR) = {summary['optimization_checks']['structurally_invariant_or_not_applicable']}.",
        f"- Maximum boundary residual = {summary['optimization_checks']['maximum_absolute_boundary_residual']:.3e}.",
        "- The distance uses no CMS resolution or covariance weighting and cannot quantify experimental measurement uncertainty.", "",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    shutil.copy2(Path(__file__).resolve(), OUTPUT / Path(__file__).name)
    artifacts = ["REPORT.md", "local_boundary_results.csv", "local_boundary_variable_contributions.csv", "summary.json", Path(__file__).name]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n", encoding="ascii"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
