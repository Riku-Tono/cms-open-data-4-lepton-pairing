from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy.optimize import minimize
import uproot


OUT = Path(__file__).resolve().parent
ROOT_INPUT = (Path(__file__).resolve().parents[2] / "experiments/5l_uncertainty_availability_101/uncertainty_availability_audit_101.root")
AVAILABILITY = (Path(__file__).resolve().parents[2] / "experiments/5l_uncertainty_availability_101/selected_lepton_availability_404.csv")
TRUTH = (Path(__file__).resolve().parents[2] / "shared_inputs/fixed_1000_truth/truth_leptons.csv")

EXPECTED_SHA = {
    ROOT_INPUT: "087C01F83E1C5BCB8252BA291840558D0D3D3757A05FF0E4C019686E646B6AB4",
    TRUTH: "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
    AVAILABILITY: "18D7C6AEDB904C0D765862C6BDEDE8A06FB87AB4C27F49A4F917B3E19AB0A680",
}
EVENTS = ["1:604:181002", "1:604:181079", "1:608:182137"]
PT_REFERENCES = {"1:604:181002": 0.772356341133369, "1:608:182137": 1.607839727414928}
MZ = 91.2
PAIRINGS = (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2)))
FD_STEP = 1e-5
DIRECTION_COMPONENT_TOL = 1e-3
DIRECTION_DR_TOL = 1.5e-3
PT_ABS_TOL = 5e-6
PT_REL_TOL = 1e-5
MAX_EXPANSIONS = 8
BISECTION_STEPS = 40
MAX_OPT_ITER = 20
MAX_OPT_SCORE = 300
OPT_FTOL = 1e-12
G_TOL = 1e-8
KKT_REL_TOL = 1e-5
WHITENED_BOUND = 8.0
TOTAL_SCORE_CAP = 1494
WALL_CAP_SECONDS = 300.0


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def wrap_phi(value):
    return (value + np.pi) % (2 * np.pi) - np.pi


def valid_pairings(rows: pd.DataFrame):
    return [p for p in PAIRINGS if all(int(rows.iloc[i].reco_type) == int(rows.iloc[j].reco_type) and int(rows.iloc[i].reco_charge) == -int(rows.iloc[j].reco_charge) for i, j in p)]


def four_vectors(pt, eta, phi, mass):
    px = pt * np.cos(phi)
    py = pt * np.sin(phi)
    pz = pt * np.sinh(eta)
    energy = np.sqrt(np.maximum(0.0, px * px + py * py + pz * pz + mass * mass))
    return energy, px, py, pz


def pair_mass(pt, eta, phi, mass, pair):
    e, px, py, pz = four_vectors(pt, eta, phi, mass)
    i, j = pair
    m2 = (e[i] + e[j]) ** 2 - (px[i] + px[j]) ** 2 - (py[i] + py[j]) ** 2 - (pz[i] + pz[j]) ** 2
    return math.sqrt(max(0.0, float(m2)))


def matching_score(pt, eta, phi, mass, pairing):
    masses = [pair_mass(pt, eta, phi, mass, pair) for pair in pairing]
    scores = [abs(value - MZ) for value in masses]
    active = int(np.argmin(scores))
    return float(scores[active]), active, masses


class ScoreLimit(RuntimeError):
    pass


class SolveFailure(RuntimeError):
    def __init__(self, reason, score_evaluations, trace=None, partial=None):
        super().__init__(reason)
        self.reason = reason
        self.score_evaluations = int(score_evaluations)
        self.trace = list(trace or [])
        self.partial = dict(partial or {})


@dataclass
class ScoreModel:
    rows: pd.DataFrame
    count: int = 0
    limit: int | None = None

    def __post_init__(self):
        self.pt0 = self.rows.reco_pt.to_numpy(float)
        self.eta0 = self.rows.reco_eta.to_numpy(float)
        self.phi0 = self.rows.reco_phi.to_numpy(float)
        self.mass = self.rows.reco_mass.to_numpy(float)
        self.pairings = valid_pairings(self.rows)
        if len(self.pairings) != 2:
            raise RuntimeError("expected exactly two valid OSSF matchings")
        scores = [matching_score(self.pt0, self.eta0, self.phi0, self.mass, p)[0] for p in self.pairings]
        self.baseline = int(np.argmin(scores))
        self.other = 1 - self.baseline

    def evaluate(self, delta, counted=True):
        if counted:
            self.count += 1
            if self.limit is not None and self.count > self.limit:
                raise ScoreLimit(f"score evaluation limit {self.limit} exceeded")
        d = np.asarray(delta, float).reshape(4, 3)
        pt = self.pt0 * np.exp(d[:, 0])
        eta = self.eta0 + d[:, 1]
        phi = wrap_phi(self.phi0 + d[:, 2])
        details = [matching_score(pt, eta, phi, self.mass, p) for p in self.pairings]
        g = details[self.other][0] - details[self.baseline][0]
        return float(g), details


def track_covariance_to_x(cov5, qoverp, lam):
    cov5 = np.asarray(cov5, float).reshape(5, 5)
    jac = np.zeros((3, 5))
    jac[0, 0] = -1.0 / qoverp
    jac[0, 1] = -math.tan(lam)
    jac[1, 1] = 1.0 / math.cos(lam)
    jac[2, 2] = 1.0
    return jac @ cov5 @ jac.T


def load_inputs():
    hashes = {str(path): sha256(path) for path in EXPECTED_SHA}
    for path, expected in EXPECTED_SHA.items():
        if hashes[str(path)] != expected:
            raise RuntimeError(f"input hash mismatch: {path}")
    truth = pd.read_csv(TRUTH)
    truth["event_id"] = truth.run.astype(str) + ":" + truth.luminosityBlock.astype(str) + ":" + truth.event.astype(str)
    truth = truth[truth.event_id.isin(EVENTS)].copy()
    selected = []
    for event_id in EVENTS:
        rows = truth[truth.event_id == event_id].sort_values(["reco_type", "reco_index"]).reset_index(drop=True)
        if len(rows) != 4:
            raise RuntimeError(f"{event_id}: expected four selected leptons")
        rows["lepton_slot"] = np.arange(4)
        selected.append(rows)
    selected = pd.concat(selected, ignore_index=True)

    tree = uproot.open(ROOT_INPUT)["audit/objects"]
    root_arrays = tree.arrays(library="np")
    # Avoid the optional awkward-pandas adapter: scalar branches become normal
    # columns and the fixed 25-element covariance stays as one ndarray per row.
    root = pd.DataFrame({
        key: list(value) if value.ndim > 1 else value
        for key, value in root_arrays.items()
    })
    root["event_id"] = root.run.astype(str) + ":" + root.luminosityBlock.astype(str) + ":" + root.event.astype(str)
    root = root[root.event_id.isin(EVENTS)].copy()
    merged = selected.merge(root, left_on=["event_id", "reco_type", "reco_index"], right_on=["event_id", "object_type", "reco_index"], suffixes=("_saved", "_audit"), validate="one_to_one")
    if len(merged) != 12:
        raise RuntimeError(f"expected 12 merged leptons, got {len(merged)}")
    return merged.sort_values(["event_id", "lepton_slot"]).reset_index(drop=True), hashes


def audit_and_covariances(rows):
    audit_rows = []
    event_cov = {}
    event_status = {}
    for event_id in EVENTS:
        group = rows[rows.event_id == event_id].sort_values("lepton_slot").reset_index(drop=True)
        blocks = []
        usable = True
        reasons = []
        for _, row in group.iterrows():
            cov_track = track_covariance_to_x(row.track_covariance, float(row.track_qoverp), float(row.track_lambda))
            deta = float(row.candidate_eta - row.track_eta)
            dphi = float(wrap_phi(row.candidate_phi - row.track_phi))
            dr = math.hypot(deta, dphi)
            direction_pass = abs(deta) <= DIRECTION_COMPONENT_TOL and abs(dphi) <= DIRECTION_COMPONENT_TOL and dr <= DIRECTION_DR_TOL
            missing = False
            if int(row.reco_type) == 13:
                block = cov_track
                source = "muon_best_track_full_3x3"
            else:
                error = float(row.electron_candidate_p4_error)
                missing = not (math.isfinite(error) and error > 0.0)
                block = np.zeros((3, 3))
                if not missing:
                    block[0, 0] = (error / float(row.candidate_p)) ** 2
                block[1:, 1:] = cov_track[1:, 1:]
                source = "electron_candidate_scale_plus_gsf_angular_2x2"
                if not direction_pass:
                    usable = False
                    reasons.append(f"slot {int(row.lepton_slot)} candidate-GSF direction mismatch")
                if missing:
                    usable = False
                    reasons.append(f"slot {int(row.lepton_slot)} active candidate-P4 error missing")
            eig = np.linalg.eigvalsh(block)
            positive = bool(np.all(eig > 0.0))
            if not positive:
                usable = False
                reasons.append(f"slot {int(row.lepton_slot)} hybrid covariance not positive definite")
            blocks.append(block)
            audit_rows.append({
                "event_id": event_id, "channel": "4e" if int(row.reco_type) == 11 else "4mu", "lepton_slot": int(row.lepton_slot),
                "reco_type": int(row.reco_type), "reco_index": int(row.reco_index), "candidate_pt": float(row.candidate_pt),
                "candidate_eta": float(row.candidate_eta), "candidate_phi": float(row.candidate_phi), "track_eta": float(row.track_eta),
                "track_phi": float(row.track_phi), "delta_eta_candidate_minus_track": deta, "delta_phi_wrapped_candidate_minus_track": dphi,
                "delta_r_candidate_track": dr, "direction_pass": direction_pass, "candidate_p4_kind": int(row.electron_candidate_p4_kind),
                "candidate_p4_error": float(row.electron_candidate_p4_error), "missing_active_candidate_error": missing,
                "covariance_source": source, "cov_x00": block[0,0], "cov_x01": block[0,1], "cov_x02": block[0,2],
                "cov_x11": block[1,1], "cov_x12": block[1,2], "cov_x22": block[2,2],
                "covariance_min_eigenvalue": float(eig.min()), "covariance_positive_definite": positive,
            })
        sigma = scipy.linalg.block_diag(*blocks)
        event_cov[event_id] = sigma
        event_status[event_id] = {"usable": usable, "reason": "; ".join(dict.fromkeys(reasons)) if reasons else "complete"}
    return pd.DataFrame(audit_rows), event_cov, event_status


def pt_only_gate(rows, event_id):
    group = rows[rows.event_id == event_id].sort_values("lepton_slot").reset_index(drop=True)
    model = ScoreModel(group)
    zero = np.zeros(12)
    g0, _ = model.evaluate(zero)
    gradient = np.zeros(4)
    for i in range(4):
        plus = zero.copy(); minus = zero.copy()
        plus[3*i] = FD_STEP; minus[3*i] = -FD_STEP
        gradient[i] = (model.evaluate(plus)[0] - model.evaluate(minus)[0]) / (2 * FD_STEP)
    sigma = []
    for _, row in group.iterrows():
        if int(row.reco_type) == 13:
            sigma.append(float(row.track_pt_error / row.track_pt))
        else:
            sigma.append(float(row.electron_candidate_p4_error / row.candidate_p))
    projected = math.sqrt(float(np.sum((gradient * np.asarray(sigma)) ** 2)))
    value = g0 / projected
    ref = PT_REFERENCES[event_id]
    tol = max(PT_ABS_TOL, PT_REL_TOL * abs(ref))
    return {"event_id": event_id, "g0_gev": g0, "pt_projected_sigma_g_gev": projected, "reproduced_z": value, "reference_z": ref, "absolute_difference": abs(value-ref), "tolerance": tol, "pass": abs(value-ref) <= tol, "score_evaluations": model.count}


def gradient_fd(model, delta):
    gradient = np.zeros(12)
    for i in range(12):
        plus = delta.copy(); minus = delta.copy()
        plus[i] += FD_STEP; minus[i] -= FD_STEP
        gradient[i] = (model.evaluate(plus)[0] - model.evaluate(minus)[0]) / (2 * FD_STEP)
    return gradient


def solve_event(rows, sigma, event_id):
    model = ScoreModel(rows)
    zero = np.zeros(12)
    g0, details0 = model.evaluate(zero)
    grad = gradient_fd(model, zero)
    variance = float(grad @ sigma @ grad)
    if not math.isfinite(variance) or variance <= 0:
        raise RuntimeError("non-positive projected score variance")
    dlin = g0 / math.sqrt(variance)
    delta_lin = -g0 * (sigma @ grad) / variance

    ray_count_start = model.count
    lo, glo = 0.0, g0
    hi = 1.0
    ghi = model.evaluate(hi * delta_lin)[0]
    expansions = 0
    while glo * ghi > 0 and expansions < MAX_EXPANSIONS:
        hi *= 2.0
        ghi = model.evaluate(hi * delta_lin)[0]
        expansions += 1
    if glo * ghi > 0:
        raise RuntimeError("failed to bracket boundary along linear direction")
    for _ in range(BISECTION_STEPS):
        mid = 0.5 * (lo + hi)
        gmid = model.evaluate(mid * delta_lin)[0]
        if glo * gmid <= 0:
            hi, ghi = mid, gmid
        else:
            lo, glo = mid, gmid
    ray_scale = 0.5 * (lo + hi)
    delta_ray = ray_scale * delta_lin
    ray_score = model.evaluate(delta_ray)[0]
    ray_evals = model.count - ray_count_start
    ray_distance = float(np.linalg.norm(np.linalg.solve(np.linalg.cholesky(sigma), delta_ray)))
    partial = {
        "g0_gev": g0,
        "linear_distance_sigma": dlin,
        "ray_boundary_scale_vs_linear": ray_scale,
        "ray_distance_sigma": ray_distance,
        "ray_final_g_gev": ray_score,
        "ray_score_evaluations": ray_evals,
    }

    L = np.linalg.cholesky(sigma)
    y0 = np.linalg.solve(L, delta_ray)
    trace = []
    opt_start = model.count
    model.limit = opt_start + MAX_OPT_SCORE

    def constraint(y):
        return model.evaluate(L @ np.asarray(y))[0]

    def objective(y):
        y = np.asarray(y)
        return 0.5 * float(y @ y)

    def objective_jac(y):
        return np.asarray(y, float)

    def callback(y):
        delta = L @ np.asarray(y)
        g, details = model.evaluate(delta)
        trace.append({"event_id": event_id, "iteration": len(trace)+1, "mahalanobis_distance": float(np.linalg.norm(y)), "g_gev": g,
                      "baseline_active_pair": details[model.baseline][1], "other_active_pair": details[model.other][1], "cumulative_score_evaluations": model.count})

    try:
        result = minimize(objective, y0, jac=objective_jac, method="SLSQP", bounds=[(-WHITENED_BOUND, WHITENED_BOUND)]*12,
                          constraints={"type": "eq", "fun": constraint}, callback=callback,
                          options={"maxiter": MAX_OPT_ITER, "ftol": OPT_FTOL, "disp": False})
    except ScoreLimit as exc:
        if trace:
            partial.update({"last_unaccepted_iterative_distance_sigma": trace[-1]["mahalanobis_distance"], "last_unaccepted_iterative_g_gev": trace[-1]["g_gev"], "optimizer_iterations_before_failure": trace[-1]["iteration"]})
        raise SolveFailure(str(exc), model.count, trace, partial) from exc
    finally:
        model.limit = None
    opt_evals = model.count - opt_start
    y = np.asarray(result.x, float)
    delta = L @ y
    g_final, details_final = model.evaluate(delta)
    grad_delta = gradient_fd(model, delta)
    grad_y = L.T @ grad_delta
    lam = -float(y @ grad_y) / float(grad_y @ grad_y)
    kkt = y + lam * grad_y
    kkt_relative = float(np.linalg.norm(kkt) / max(1.0, np.linalg.norm(y)))
    distance = float(np.linalg.norm(y))
    accepted = bool(result.success and abs(g_final) <= G_TOL and kkt_relative <= KKT_REL_TOL and math.isfinite(distance) and distance > 0 and opt_evals <= MAX_OPT_SCORE)
    reason = "accepted" if accepted else f"optimizer_success={result.success}; |g|={abs(g_final):.3e}; kkt_rel={kkt_relative:.3e}; opt_evals={opt_evals}"
    if not accepted:
        partial.update({"last_unaccepted_iterative_distance_sigma": distance, "last_unaccepted_iterative_g_gev": g_final, "optimizer_iterations_before_failure": int(result.nit)})
        raise SolveFailure(reason, model.count, trace, partial)
    comparison = {
        "event_id": event_id, "channel": "4e" if int(rows.iloc[0].reco_type) == 11 else "4mu", "status": "success",
        "g0_gev": g0, "linear_distance_sigma": dlin, "ray_boundary_scale_vs_linear": ray_scale,
        "ray_distance_sigma": ray_distance, "iterative_distance_sigma": distance,
        "iterative_minus_linear_sigma": distance-dlin, "relative_iterative_minus_linear": (distance-dlin)/dlin,
        "final_g_gev": g_final, "kkt_relative_residual": kkt_relative, "optimizer_iterations": int(result.nit),
        "optimizer_score_evaluations": opt_evals, "ray_score_evaluations": ray_evals, "total_score_evaluations": model.count,
        "origin_baseline_active_pair": details0[model.baseline][1], "origin_other_active_pair": details0[model.other][1],
        "final_baseline_active_pair": details_final[model.baseline][1], "final_other_active_pair": details_final[model.other][1],
        "branch_switched": bool(details0[model.baseline][1] != details_final[model.baseline][1] or details0[model.other][1] != details_final[model.other][1]),
        "message": str(result.message),
    }
    displacements = []
    for slot in range(4):
        displacements.append({"event_id": event_id, "lepton_slot": slot, "linear_delta_lnpt": delta_lin[3*slot], "linear_delta_eta": delta_lin[3*slot+1], "linear_delta_phi": delta_lin[3*slot+2],
                              "iterative_delta_lnpt": delta[3*slot], "iterative_delta_eta": delta[3*slot+1], "iterative_delta_phi": delta[3*slot+2]})
    return comparison, trace, displacements


def execute_pass(rows, covariances, statuses, pass_name):
    gate_rows = [pt_only_gate(rows, event_id) for event_id in PT_REFERENCES]
    if not all(item["pass"] for item in gate_rows):
        raise RuntimeError("mandatory pT-only reproduction gate failed")
    comparisons, traces, displacements = [], [], []
    for event_id in EVENTS:
        group = rows[rows.event_id == event_id].sort_values("lepton_slot").reset_index(drop=True)
        if not statuses[event_id]["usable"]:
            comparisons.append({"event_id": event_id, "channel": "4e" if int(group.iloc[0].reco_type) == 11 else "4mu", "status": "NA", "reason": statuses[event_id]["reason"]})
            continue
        try:
            comparison, trace, disp = solve_event(group, covariances[event_id], event_id)
            comparisons.append(comparison); traces.extend(trace); displacements.extend(disp)
        except SolveFailure as exc:
            comparisons.append({"event_id": event_id, "channel": "4e" if int(group.iloc[0].reco_type) == 11 else "4mu", "status": "NA", "reason": exc.reason, "total_score_evaluations": exc.score_evaluations, **exc.partial})
            traces.extend(exc.trace)
    return pd.DataFrame(gate_rows), pd.DataFrame(comparisons), pd.DataFrame(traces), pd.DataFrame(displacements)


def canonical_frame(df):
    return df.sort_values(list(df.columns[:2])).reset_index(drop=True) if len(df) else df


def write_report(summary):
    comps = pd.DataFrame(summary["results"])
    lines = [
        "# Fixed-three-event local hybrid-covariance sensitivity benchmark", "", "## Outcome", "",
        f"- Overall status: **{summary['status']}**.",
        "- The mandatory saved pT-only values were reproduced before iteration; otherwise this run would have stopped.",
        "- Candidate-P4 versus GSF-track centre directions were audited for every selected electron. A direction failure would be NA.",
        "- Missing electron candidate-P4 uncertainty was not imputed. `1:604:181079` remains NA.", "",
        "| EventID | channel | status | linear distance | ray distance | iterative distance | relative difference |", "|---|---|---|---:|---:|---:|---:|",
    ]
    for row in summary["results"]:
        if row["status"] == "success":
            lines.append(f"| `{row['event_id']}` | {row['channel']} | success | {row['linear_distance_sigma']:.9g} | {row['ray_distance_sigma']:.9g} | {row['iterative_distance_sigma']:.9g} | {row['relative_iterative_minus_linear']:.3%} |")
        elif isinstance(row.get("linear_distance_sigma"), (int, float)):
            lines.append(f"| `{row['event_id']}` | {row['channel']} | NA: {row['reason']} | {row['linear_distance_sigma']:.9g} | {row['ray_distance_sigma']:.9g} | NA | NA |")
        else:
            lines.append(f"| `{row['event_id']}` | {row['channel']} | NA: {row['reason']} | NA | NA | NA | NA |")
    lines += ["", "The 4mu ray-bisection value is a completed one-dimensional exact-score diagnostic, not an accepted 12-dimensional constrained result."]
    for row in summary["results"]:
        if isinstance(row.get("last_unaccepted_iterative_distance_sigma"), (int, float)):
            lines.append(f"Its last unaccepted SLSQP iterate was distance {row['last_unaccepted_iterative_distance_sigma']:.9g} with |g|={abs(row['last_unaccepted_iterative_g_gev']):.3e} GeV at iteration {int(row['optimizer_iterations_before_failure'])}; the next numerical-derivative evaluation crossed the fixed 300-evaluation optimizer cap, so it remains NA.")
    lines += ["", "## Fixed algorithm and stopping rules", "",
              "The algorithm, sole initial value, tolerances, termination criteria, and failure rules were fixed before execution in `PLAN.md`.",
              "It used a 12-coordinate central finite-difference linear projection, at most eight doublings, exactly 40 bisection steps, then one SLSQP run initialized only at that ray boundary.",
              "SLSQP was capped at 20 iterations and 300 exact-score evaluations per usable event, with `ftol=1e-12`, final `|g|<=1e-8 GeV`, and relative KKT residual `<=1e-5`.",
              "No alternate start, covariance, missing-error proxy, or fallback result was allowed.", "", "## Covariance interpretation", "",
              "Muon blocks use transformed best-track covariance. Electron blocks combine candidate-P4 scale variance with the GSF angular 2x2 covariance; unavailable cross terms and cross-lepton covariance are zero.",
              "Therefore these results are **local hybrid-covariance sensitivities**. They are not a complete detector covariance, not a global shortest distance, and not a measured probability of an incorrect pairing.",
              "The covariance is held fixed at the central point, and only the exact kinematics and active pairing branches are recomputed during variation.", "", "## Scope and reproducibility", "",
              f"- Electron centre-direction audit: {summary['direction_audit']['passed']}/{summary['direction_audit']['electrons']} passed; max |delta eta|={summary['direction_audit']['max_abs_delta_eta']:.6g}, max wrapped |delta phi|={summary['direction_audit']['max_abs_delta_phi']:.6g}, max deltaR={summary['direction_audit']['max_delta_r']:.6g}.",
              f"- Fixed events: 3; usable boundary calculations: {sum(r['status']=='success' for r in summary['results'])}; missing/NA controls: {sum(r['status']!='success' for r in summary['results'])}.",
              f"- Two deterministic passes agreed: {summary['repeat_match']}.",
              f"- Total exact-score evaluations: {summary['total_score_evaluations']} (authorized cap {TOTAL_SCORE_CAP}).",
              f"- Wall time: {summary['wall_seconds']:.3f} s (authorized cap {WALL_CAP_SECONDS:.0f} s).",
              "- No additional `cmsRun` was used and no scope extension was performed.", ""]
    (OUT / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    start = time.perf_counter()
    rows, input_hashes = load_inputs()
    audit, covariances, statuses = audit_and_covariances(rows)
    # Inputs are written before the numerical passes so an early stop remains auditable.
    rows.to_csv(OUT / "lepton_inputs.csv", index=False)
    audit.to_csv(OUT / "covariance_audit.csv", index=False)
    missing = audit[(audit.missing_active_candidate_error) | (~audit.direction_pass)].copy()
    missing.to_csv(OUT / "missing_electron_audit.csv", index=False)

    gate1, comp1, trace1, disp1 = execute_pass(rows, covariances, statuses, "run1")
    gate2, comp2, trace2, disp2 = execute_pass(rows, covariances, statuses, "run2")
    gate1.to_csv(OUT / "pt_only_reproduction.csv", index=False)
    comp1.to_csv(OUT / "linear_vs_iterative.csv", index=False)
    trace1.to_csv(OUT / "iterative_trace.csv", index=False)
    disp1.to_csv(OUT / "coordinate_displacements.csv", index=False)

    compare_cols = [c for c in comp1.columns if c not in {"message"}]
    repeat_match = comp1[compare_cols].fillna("NA").to_dict("records") == comp2[compare_cols].fillna("NA").to_dict("records")
    repeat_match = repeat_match and gate1.fillna("NA").to_dict("records") == gate2.fillna("NA").to_dict("records")
    if not repeat_match:
        raise RuntimeError("independent deterministic repeat mismatch")
    total_score = int(gate1.score_evaluations.sum() + gate2.score_evaluations.sum())
    for frame in (comp1, comp2):
        if "total_score_evaluations" in frame:
            total_score += int(pd.to_numeric(frame.total_score_evaluations, errors="coerce").fillna(0).sum())
    elapsed = time.perf_counter() - start
    if total_score > TOTAL_SCORE_CAP:
        raise RuntimeError(f"total score cap exceeded: {total_score}")
    if elapsed > WALL_CAP_SECONDS:
        raise RuntimeError(f"wall-clock cap exceeded: {elapsed:.3f}s")
    electron_audit = audit[audit.channel == "4e"]
    all_results = comp1.fillna("NA").to_dict("records")
    overall_status = "success" if all(item["status"] == "success" for item in all_results) else "partial"
    summary = {
        "status": overall_status, "fixed_events": EVENTS, "results": all_results,
        "pt_only_gate": gate1.to_dict("records"), "event_availability": statuses,
        "direction_audit": {"electrons": len(electron_audit), "passed": int(electron_audit.direction_pass.sum()),
                            "max_abs_delta_eta": float(electron_audit.delta_eta_candidate_minus_track.abs().max()),
                            "max_abs_delta_phi": float(electron_audit.delta_phi_wrapped_candidate_minus_track.abs().max()),
                            "max_delta_r": float(electron_audit.delta_r_candidate_track.max())},
        "repeat_match": repeat_match, "total_score_evaluations": total_score, "wall_seconds": elapsed,
        "authorized_caps": {"score_evaluations": TOTAL_SCORE_CAP, "wall_seconds": WALL_CAP_SECONDS},
        "input_sha256": input_hashes,
        "limitations": ["local hybrid-covariance sensitivity", "not a complete detector covariance", "not a global shortest distance", "not a measured pairing-error probability"],
        "runtime": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__, "uproot": uproot.__version__},
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    write_report(summary)
    names = ["PLAN.md", "REPORT.md", "run_benchmark.py", "lepton_inputs.csv", "covariance_audit.csv", "missing_electron_audit.csv", "pt_only_reproduction.csv", "linear_vs_iterative.csv", "iterative_trace.csv", "coordinate_displacements.csv", "summary.json"]
    (OUT / "artifact_sha256.txt").write_text("\n".join(f"{sha256(OUT/name)}  {name}" for name in names) + "\n", encoding="ascii")
    print(json.dumps({"status": summary["status"], "results": summary["results"], "total_score_evaluations": total_score, "wall_seconds": elapsed}, indent=2))


if __name__ == "__main__":
    main()
