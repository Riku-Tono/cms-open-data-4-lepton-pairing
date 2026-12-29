from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "5o_detector_aware_3event_benchmark"
PREVIOUS_SCRIPT = PREVIOUS / "run_benchmark.py"
BASE_SNAPSHOT = HERE / "base_run_benchmark_snapshot.py"
LEDGER = HERE / "score_ledger.jsonl"
SUMMARY = HERE / "compute_summary.json"
TARGET = "1:608:182137"
DEBUG_CAP = 100
FORMAL_CAP = 214
REPRO_CAP = 214
CUMULATIVE_CAP = 528
WALL_CAP_SECONDS = 120.0
OPT_SCORE_CAP = 100
COMP_ABS_TOL = 1e-5
VECTOR_REL_TOL = 1e-7
TIE_TOL_GEV = 1e-8
G_TOL = 1e-8
KKT_REL_TOL = 1e-5
FD_STEP = 1e-5
HALF_STEP = 5e-6
SAVED_RAY_SCALE = 1.0038062239136707
EXPECTED_PREVIOUS = {
    "artifact_sha256.txt": "DF59F0D37092C9AC1C34D19DC4F1EC190FD739890B79FC28883C4DFB6183A8EF",
    "run_benchmark.py": "5911E653BFBCA1FC55377D6F196CFA806D7B523051DAE149F3A4EFC79DCEC7D4",
    "summary.json": "5EA5427F4A96625664406CB6EFF0025FD0E8E16ED4AECFA9A8B533DAF1A37028",
    "REPORT.md": "A21635D9BD07DAC879491F47841856C4523E3600E5B2972E73BEC77511F4B912",
}


class ValidationFailure(RuntimeError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def json_ready(value):
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def load_base():
    hashes = {}
    for name, expected in EXPECTED_PREVIOUS.items():
        actual = sha256(PREVIOUS / name)
        if actual != expected:
            raise RuntimeError(f"predecessor hash mismatch: {name}")
        hashes[name] = actual
    (HERE / "previous_artifact_snapshot.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
    shutil.copy2(PREVIOUS_SCRIPT, BASE_SNAPSHOT)
    spec = importlib.util.spec_from_file_location("analytic_base", BASE_SNAPSHOT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, hashes


def analytic_state(base, model, delta):
    d = np.asarray(delta, float).reshape(4, 3)
    pt = model.pt0 * np.exp(d[:, 0])
    eta = model.eta0 + d[:, 1]
    phi = base.wrap_phi(model.phi0 + d[:, 2])
    mass = model.mass
    energy, px, py, pz = base.four_vectors(pt, eta, phi, mass)
    matching = []
    for pairing in model.pairings:
        pair_items = []
        for pair in pairing:
            i, j = pair
            et = energy[i] + energy[j]
            pxt = px[i] + px[j]
            pyt = py[i] + py[j]
            pzt = pz[i] + pz[j]
            m2 = et * et - pxt * pxt - pyt * pyt - pzt * pzt
            if not math.isfinite(float(m2)) or m2 <= 0:
                raise ValidationFailure("non-positive or non-finite pair mass")
            pair_mass = math.sqrt(float(m2))
            grad_m = np.zeros(12)
            for lepton in pair:
                derivatives = (
                    (pt[lepton] ** 2 * math.cosh(float(eta[lepton])) ** 2 / energy[lepton], px[lepton], py[lepton], pz[lepton]),
                    (pt[lepton] ** 2 * math.sinh(float(eta[lepton])) * math.cosh(float(eta[lepton])) / energy[lepton], 0.0, 0.0, pt[lepton] * math.cosh(float(eta[lepton]))),
                    (0.0, -py[lepton], px[lepton], 0.0),
                )
                for coordinate, (de, dpx, dpy, dpz) in enumerate(derivatives):
                    grad_m[3 * lepton + coordinate] = (et * de - pxt * dpx - pyt * dpy - pzt * dpz) / pair_mass
            score = abs(pair_mass - base.MZ)
            if score <= TIE_TOL_GEV:
                raise ValidationFailure("mass is too close to the absolute-value cusp")
            sign = 1.0 if pair_mass > base.MZ else -1.0
            pair_items.append({"pair": pair, "mass": pair_mass, "score": score, "gradient": sign * grad_m})
        scores = [item["score"] for item in pair_items]
        active = int(np.argmin(scores))
        internal_gap = float(max(scores) - min(scores))
        if internal_gap <= TIE_TOL_GEV:
            raise ValidationFailure("active-pair tie or near-tie")
        matching.append({"active": active, "internal_gap": internal_gap, "item": pair_items[active]})
    baseline = matching[model.baseline]
    other = matching[model.other]
    g = float(other["item"]["score"] - baseline["item"]["score"])
    gradient = other["item"]["gradient"] - baseline["item"]["gradient"]
    if not math.isfinite(g) or not np.all(np.isfinite(gradient)):
        raise ValidationFailure("non-finite analytic score or gradient")
    return g, gradient, (baseline["active"], other["active"]), (baseline["internal_gap"], other["internal_gap"])


def finite_difference(base, model, delta, step, expected_active):
    gradient = np.zeros(12)
    for index in range(12):
        plus = np.asarray(delta, float).copy(); minus = np.asarray(delta, float).copy()
        plus[index] += step; minus[index] -= step
        gp, detail_p = model.evaluate(plus)
        gm, detail_m = model.evaluate(minus)
        active_p = (detail_p[model.baseline][1], detail_p[model.other][1])
        active_m = (detail_m[model.baseline][1], detail_m[model.other][1])
        if active_p != expected_active or active_m != expected_active:
            raise ValidationFailure(f"active-pair switch in coordinate stencil {index}")
        gradient[index] = (gp - gm) / (2.0 * step)
    return gradient


def compare_gradient(analytic, finite):
    difference = analytic - finite
    max_abs = float(np.max(np.abs(difference)))
    relative = float(np.linalg.norm(difference) / max(np.linalg.norm(finite), 1e-300))
    passed = max_abs <= COMP_ABS_TOL and relative <= VECTOR_REL_TOL
    return {"max_component_abs_difference": max_abs, "relative_l2_difference": relative, "pass": passed}


def validate_point(base, model, delta, label):
    exact_g, exact_details = model.evaluate(delta)
    analytic_g, analytic_grad, active, gaps = analytic_state(base, model, delta)
    exact_active = (exact_details[model.baseline][1], exact_details[model.other][1])
    if exact_active != active:
        raise ValidationFailure(f"{label}: analytic/exact active-pair mismatch")
    if abs(exact_g - analytic_g) > 1e-10:
        raise ValidationFailure(f"{label}: analytic/exact score mismatch")
    finite = finite_difference(base, model, delta, FD_STEP, active)
    metrics = compare_gradient(analytic_grad, finite)
    if not metrics["pass"]:
        raise ValidationFailure(f"{label}: component gradient validation failed: {metrics}")
    return {"label": label, "g_gev": exact_g, "active_pairs": active, "internal_gaps_gev": gaps, **metrics}, analytic_grad, finite


def fixed_directions():
    rng = np.random.default_rng(182137)
    directions = []
    for _ in range(6):
        vector = rng.choice(np.array([-1.0, 1.0]), size=12)
        directions.append(vector / np.linalg.norm(vector))
    return directions


def directional_checks(base, model, delta, analytic_grad, steps):
    _, _, active, _ = analytic_state(base, model, delta)
    rows = []
    for direction_id, direction in enumerate(fixed_directions()):
        analytic_value = float(analytic_grad @ direction)
        for step in steps:
            gp, dp = model.evaluate(np.asarray(delta) + step * direction)
            gm, dm = model.evaluate(np.asarray(delta) - step * direction)
            if (dp[model.baseline][1], dp[model.other][1]) != active or (dm[model.baseline][1], dm[model.other][1]) != active:
                raise ValidationFailure(f"direction {direction_id}: active-pair switch")
            finite_value = (gp - gm) / (2.0 * step)
            absolute = abs(analytic_value - finite_value)
            relative = absolute / max(abs(finite_value), 1.0)
            passed = absolute <= COMP_ABS_TOL and relative <= VECTOR_REL_TOL
            rows.append({"direction": direction_id, "step": step, "analytic": analytic_value, "finite_difference": finite_value,
                         "absolute_difference": absolute, "scaled_relative_difference": relative, "pass": passed})
            if not passed:
                raise ValidationFailure(f"direction {direction_id} at step {step}: derivative validation failed")
    return rows


def linear_delta(g0, gradient, sigma):
    variance = float(gradient @ sigma @ gradient)
    if not math.isfinite(variance) or variance <= 0:
        raise ValidationFailure("non-positive projected variance")
    return -g0 * (sigma @ gradient) / variance, g0 / math.sqrt(variance)


def ray_boundary(model, delta_linear, g0):
    lo, glo = 0.0, g0
    hi = 1.0
    ghi = model.evaluate(hi * delta_linear)[0]
    expansions = 0
    while glo * ghi > 0 and expansions < 8:
        hi *= 2.0
        ghi = model.evaluate(hi * delta_linear)[0]
        expansions += 1
    if glo * ghi > 0:
        raise ValidationFailure("failed to bracket ray boundary")
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        gmid = model.evaluate(mid * delta_linear)[0]
        if glo * gmid <= 0:
            hi, ghi = mid, gmid
        else:
            lo, glo = mid, gmid
    scale = 0.5 * (lo + hi)
    delta = scale * delta_linear
    final_g = model.evaluate(delta)[0]
    return delta, scale, final_g, expansions


def run_debug(base, rows, sigma):
    model = base.ScoreModel(rows)
    origin = np.zeros(12)
    origin_result, origin_analytic, origin_fd = validate_point(base, model, origin, "origin")
    delta_linear, linear_distance = linear_delta(origin_result["g_gev"], origin_fd, sigma)
    saved_ray = SAVED_RAY_SCALE * delta_linear
    half_ray = 0.5 * saved_ray
    checks = [origin_result]
    for label, point in (("half_saved_ray", half_ray), ("saved_ray", saved_ray)):
        result, _, _ = validate_point(base, model, point, label)
        checks.append(result)
    direction_rows = directional_checks(base, model, origin, origin_analytic, (FD_STEP, HALF_STEP))
    return {"status": "success", "linear_distance_sigma": linear_distance, "point_checks": checks, "direction_checks": direction_rows}


def solve_formal(base, rows, sigma):
    model = base.ScoreModel(rows)
    origin = np.zeros(12)
    origin_result, origin_analytic, origin_fd = validate_point(base, model, origin, "origin")
    delta_linear, linear_distance = linear_delta(origin_result["g_gev"], origin_fd, sigma)
    delta_ray, ray_scale, ray_g, expansions = ray_boundary(model, delta_linear, origin_result["g_gev"])
    L = np.linalg.cholesky(sigma)
    y0 = np.linalg.solve(L, delta_ray)
    origin_active = analytic_state(base, model, origin)[2]
    trace = []
    opt_calls = 0

    def constraint(y):
        nonlocal opt_calls
        if opt_calls >= OPT_SCORE_CAP:
            raise base.ScoreLimit("analytic-Jacobian SLSQP score cap reached")
        opt_calls += 1
        return model.evaluate(L @ np.asarray(y))[0]

    def constraint_jac(y):
        _, grad, active, _ = analytic_state(base, model, L @ np.asarray(y))
        if active != origin_active:
            raise ValidationFailure("active-pair switch during SLSQP Jacobian evaluation")
        return L.T @ grad

    def objective(y):
        return 0.5 * float(np.asarray(y) @ np.asarray(y))

    def objective_jac(y):
        return np.asarray(y, float)

    def callback(y):
        value = constraint(y)
        _, _, active, _ = analytic_state(base, model, L @ np.asarray(y))
        trace.append({"iteration": len(trace) + 1, "mahalanobis_distance": float(np.linalg.norm(y)), "g_gev": value,
                      "baseline_active_pair": active[0], "other_active_pair": active[1], "optimizer_score_calls": opt_calls})

    result = minimize(objective, y0, jac=objective_jac, method="SLSQP", bounds=[(-8.0, 8.0)] * 12,
                      constraints={"type": "eq", "fun": constraint, "jac": constraint_jac}, callback=callback,
                      options={"maxiter": 20, "ftol": 1e-12, "disp": False})
    y = np.asarray(result.x, float)
    delta = L @ y
    final_result, final_analytic, _ = validate_point(base, model, delta, "final")
    final_directions = directional_checks(base, model, delta, final_analytic, (FD_STEP,))
    grad_y = L.T @ final_analytic
    lam = -float(y @ grad_y) / float(grad_y @ grad_y)
    kkt = y + lam * grad_y
    kkt_relative = float(np.linalg.norm(kkt) / max(1.0, np.linalg.norm(y)))
    distance = float(np.linalg.norm(y))
    accepted = bool(result.success and abs(final_result["g_gev"]) <= G_TOL and kkt_relative <= KKT_REL_TOL and math.isfinite(distance) and distance > 0 and final_result["active_pairs"] == origin_active)
    if not accepted:
        raise ValidationFailure(f"formal acceptance failed: success={result.success}, g={final_result['g_gev']}, kkt={kkt_relative}")
    return {
        "status": "success", "event_id": TARGET, "g0_gev": origin_result["g_gev"], "linear_distance_sigma": linear_distance,
        "ray_boundary_scale_vs_linear": ray_scale, "ray_distance_sigma": float(np.linalg.norm(y0)), "ray_final_g_gev": ray_g,
        "ray_expansions": expansions, "iterative_distance_sigma": distance, "relative_iterative_minus_linear": (distance-linear_distance)/linear_distance,
        "final_g_gev": final_result["g_gev"], "kkt_relative_residual": kkt_relative, "optimizer_iterations": int(result.nit),
        "optimizer_score_evaluations": opt_calls, "branch_switched": False, "message": str(result.message),
        "origin_gradient_check": origin_result, "final_gradient_check": final_result, "final_direction_checks": final_directions,
        "trace": trace,
        "displacements": [{"lepton_slot": i, "delta_lnpt": delta[3*i], "delta_eta": delta[3*i+1], "delta_phi": delta[3*i+2]} for i in range(4)],
    }


def canonical(result):
    copy = json_ready(result)
    copy.pop("message", None)
    return copy


def main():
    if LEDGER.exists() or SUMMARY.exists() or (HERE / "debug_result.json").exists():
        raise RuntimeError("write-once guard: analytic computation was already attempted")
    start = time.perf_counter()
    base, previous_hashes = load_base()
    rows, input_hashes = base.load_inputs()
    _, covariances, statuses = base.audit_and_covariances(rows)
    target_rows = rows[rows.event_id == TARGET].sort_values("lepton_slot").reset_index(drop=True)
    if len(target_rows) != 4 or not statuses[TARGET]["usable"]:
        raise RuntimeError("target input unavailable before exact-score execution")
    sigma = covariances[TARGET]
    state = {"phase": "none", "phase_calls": 0, "total_calls": 0}
    caps = {"debug": DEBUG_CAP, "formal": FORMAL_CAP, "reproduction": REPRO_CAP}
    original_evaluate = base.ScoreModel.evaluate

    def metered(self, delta, counted=True):
        if counted:
            elapsed = time.perf_counter() - start
            cap = caps[state["phase"]]
            if elapsed >= WALL_CAP_SECONDS:
                raise base.ScoreLimit("shared wall-clock cap reached")
            if state["total_calls"] >= CUMULATIVE_CAP:
                raise base.ScoreLimit("shared cumulative exact-score cap reached")
            if state["phase_calls"] >= cap:
                raise base.ScoreLimit(f"{state['phase']} exact-score cap reached")
            state["total_calls"] += 1; state["phase_calls"] += 1
            with LEDGER.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"global_call": state["total_calls"], "phase": state["phase"], "phase_call": state["phase_calls"], "elapsed_seconds_before_call": elapsed}, separators=(",", ":")) + "\n")
        return original_evaluate(self, delta, counted=counted)

    base.ScoreModel.evaluate = metered

    def begin(phase):
        state["phase"] = phase; state["phase_calls"] = 0

    begin("debug")
    try:
        debug = run_debug(base, target_rows, sigma)
    except Exception as exc:
        debug = {"status": "NA", "reason": f"{type(exc).__name__}: {exc}"}
    (HERE / "debug_result.json").write_text(json.dumps(json_ready(debug), indent=2), encoding="utf-8")

    formal = None; reproduction = None; repeat_match = None
    if debug["status"] == "success":
        begin("formal")
        gate = base.pt_only_gate(target_rows, TARGET)
        if gate["pass"]:
            try:
                formal = solve_formal(base, target_rows, sigma)
                formal["pt_only_gate"] = gate
            except Exception as exc:
                formal = {"status": "NA", "reason": f"{type(exc).__name__}: {exc}", "pt_only_gate": gate}
        else:
            formal = {"status": "NA", "reason": "mandatory pT-only gate failed", "pt_only_gate": gate}
        (HERE / "formal_result.json").write_text(json.dumps(json_ready(formal), indent=2), encoding="utf-8")
        if formal["status"] == "success":
            begin("reproduction")
            gate2 = base.pt_only_gate(target_rows, TARGET)
            if gate2["pass"]:
                try:
                    reproduction = solve_formal(base, target_rows, sigma)
                    reproduction["pt_only_gate"] = gate2
                except Exception as exc:
                    reproduction = {"status": "NA", "reason": f"{type(exc).__name__}: {exc}", "pt_only_gate": gate2}
            else:
                reproduction = {"status": "NA", "reason": "mandatory pT-only gate failed", "pt_only_gate": gate2}
            (HERE / "reproduction_result.json").write_text(json.dumps(json_ready(reproduction), indent=2), encoding="utf-8")
            repeat_match = reproduction["status"] == "success" and canonical(formal) == canonical(reproduction)

    status = "debug_failed_NA"
    if formal is not None:
        status = "formal_failed_NA" if formal["status"] != "success" else ("success" if repeat_match else "reproduction_failed_or_mismatched")
    ledger_records = [json.loads(line) for line in LEDGER.read_text(encoding="utf-8").splitlines()]
    counts = {phase: sum(record["phase"] == phase for record in ledger_records) for phase in caps}
    summary = {
        "status": status,
        "positioning": "analytic-Jacobian numerical-completion test after the preceding failure; not an independently prespecified confirmation from the beginning",
        "event_id": TARGET, "debug": debug, "formal": formal, "reproduction": reproduction, "repeat_match": repeat_match,
        "score_evaluations": {**counts, "cumulative": len(ledger_records), "caps": {**caps, "cumulative": CUMULATIVE_CAP}},
        "wall_seconds": time.perf_counter() - start, "wall_cap_seconds": WALL_CAP_SECONDS,
        "input_sha256": input_hashes, "previous_artifact_sha256": previous_hashes, "previous_artifacts_modified": False,
        "forbidden_actions": {"cap400_option": False, "alternate_start": False, "fallback": False, "additional_event": False,
                              "101_event_extension": False, "cmsRun": False, "tolerance_change": False},
    }
    SUMMARY.write_text(json.dumps(json_ready(summary), indent=2), encoding="utf-8")
    print(json.dumps({"status": status, "repeat_match": repeat_match, "score_evaluations": summary["score_evaluations"], "wall_seconds": summary["wall_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
