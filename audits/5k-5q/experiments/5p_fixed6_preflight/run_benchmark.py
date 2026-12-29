from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import uproot


HERE = Path(__file__).resolve().parent
START = time.perf_counter()
EVENTS = [
    "1:604:181002", "1:608:182255", "1:616:184538",
    "1:608:182137", "1:604:181053", "1:611:183149",
]
PASS_NAMES = ("fixed_run_1", "deterministic_rerun_2")
SCORE_CAP = 300
WALL_CAP_SECONDS = 120.0
FD_STEP = 1e-5
MZ = 91.2
TIE_TOL_GEV = 1e-8
SCORE_ABS_TOL = 1e-10
COMP_ABS_TOL = 1e-5
VECTOR_REL_TOL = 1e-7
DIRECTION_COMPONENT_TOL = 1e-3
DIRECTION_DR_TOL = 1.5e-3

RANKING = (Path(__file__).resolve().parents[2] / "experiments/5l_pt_projection_sensitivity_101/official_complete_case_91.csv")
ROOT_INPUT = (Path(__file__).resolve().parents[2] / "experiments/5l_uncertainty_availability_101/uncertainty_availability_audit_101.root")
AVAILABILITY = (Path(__file__).resolve().parents[2] / "experiments/5l_uncertainty_availability_101/selected_lepton_availability_404.csv")
TRUTH = (Path(__file__).resolve().parents[2] / "shared_inputs/fixed_1000_truth/truth_leptons.csv")
BASE_SCRIPT = (Path(__file__).resolve().parents[2] / "experiments/5o_detector_aware_3event_benchmark/run_benchmark.py")

EXPECTED_SHA = {
    RANKING: "C08627069BAC54304B9987D62309659E175F7AA96A7F0CB5958C3575654FF7A8",
    ROOT_INPUT: "087C01F83E1C5BCB8252BA291840558D0D3D3757A05FF0E4C019686E646B6AB4",
    AVAILABILITY: "18D7C6AEDB904C0D765862C6BDEDE8A06FB87AB4C27F49A4F917B3E19AB0A680",
    TRUTH: "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
    BASE_SCRIPT: "5911E653BFBCA1FC55377D6F196CFA806D7B523051DAE149F3A4EFC79DCEC7D4",
}
IMMUTABLE_SHA = {
    HERE / "PLAN.md": "3DE78F64CA1D8DE63151762993FC91DCCA7B1642B6B523CBCCA8E9D88975C065",
    HERE / "selected_events.csv": "58F1D0B179AA17F18403031157D23FDA8B9F9D694719066EFCBE1A85D151924D",
    HERE / "execution_contract.json": "4F199A4C44AE3CE628D79EFE322C8EFCB4E7422E7FA74745F9A84D609A33EB30",
}
RESULT_FILES = [
    "score_ledger.jsonl", "event_summary.csv", "jacobian_audit.csv",
    "stencil_branch_audit.csv", "covariance_audit.csv",
    "candidate_gsf_direction_audit.csv", "deterministic_repeat.json",
    "summary.json", "REPORT.md", "artifact_sha256.txt", "RUN_FAILURE.json",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def json_ready(value):
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    if isinstance(value, (np.bool_, np.integer, np.floating)):
        return value.item()
    return value


def check_wall():
    if time.perf_counter() - START >= WALL_CAP_SECONDS:
        raise RuntimeError("wall-clock cap reached before next exact-score call")


def load_base():
    spec = importlib.util.spec_from_file_location("fixed6_base", BASE_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def preflight():
    for name in RESULT_FILES:
        if (HERE / name).exists():
            raise RuntimeError(f"refusing to overwrite existing result: {name}")
    all_expected = {**EXPECTED_SHA, **IMMUTABLE_SHA}
    actual = {str(path): sha256(path) for path in all_expected}
    for path, expected in all_expected.items():
        if actual[str(path)] != expected:
            raise RuntimeError(f"SHA-256 mismatch: {path}")

    selected = pd.read_csv(HERE / "selected_events.csv", dtype={"event_id": str})
    if selected.event_id.tolist() != EVENTS or selected.event_id.nunique() != 6:
        raise RuntimeError("selected-event manifest mismatch")
    ranking = pd.read_csv(RANKING, dtype={"event_id": str})
    expected_rows = []
    for channel, indices in (("4e", (0, 15, 31)), ("4mu", (0, 29, 58))):
        group = ranking[ranking.channel == channel].sort_values(
            ["pt_projected_z", "event_id"], kind="mergesort"
        ).reset_index(drop=True)
        expected_n = 32 if channel == "4e" else 59
        if len(group) != expected_n:
            raise RuntimeError(f"unexpected {channel} ranking count")
        expected_rows.extend(group.iloc[list(indices)].event_id.tolist())
    if expected_rows != EVENTS:
        raise RuntimeError("ranking-derived event selection mismatch")
    return actual


def load_inputs():
    truth = pd.read_csv(TRUTH)
    truth["event_id"] = (truth.run.astype(str) + ":" +
                         truth.luminosityBlock.astype(str) + ":" + truth.event.astype(str))
    selected = []
    for event_id in EVENTS:
        rows = truth[truth.event_id == event_id].sort_values(
            ["reco_type", "reco_index"]
        ).reset_index(drop=True)
        if len(rows) != 4:
            raise RuntimeError(f"{event_id}: expected four selected leptons")
        rows["lepton_slot"] = np.arange(4)
        selected.append(rows)
    selected = pd.concat(selected, ignore_index=True)

    arrays = uproot.open(ROOT_INPUT)["audit/objects"].arrays(library="np")
    root = pd.DataFrame({key: list(value) if value.ndim > 1 else value
                         for key, value in arrays.items()})
    root["event_id"] = (root.run.astype(str) + ":" +
                        root.luminosityBlock.astype(str) + ":" + root.event.astype(str))
    root = root[root.event_id.isin(EVENTS)].copy()
    merged = selected.merge(
        root,
        left_on=["event_id", "reco_type", "reco_index"],
        right_on=["event_id", "object_type", "reco_index"],
        suffixes=("_saved", "_audit"), validate="one_to_one",
    )
    if len(merged) != 24:
        raise RuntimeError(f"expected 24 merged leptons, got {len(merged)}")
    return merged.sort_values(["event_id", "lepton_slot"]).reset_index(drop=True)


class Ledger:
    def __init__(self, path: Path):
        self.path = path
        self.count = 0

    def authorize_and_record(self, context):
        check_wall()
        next_index = self.count + 1
        if next_index > SCORE_CAP:
            raise RuntimeError("exact-score cap: evaluation 301 was not started")
        record = {"evaluation_index": next_index, "status": "recorded_before_call", **context}
        with self.path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.count = next_index


class ScoreModel:
    def __init__(self, base, rows, ledger, pass_name, event_id):
        self.base = base
        self.rows = rows
        self.ledger = ledger
        self.pass_name = pass_name
        self.event_id = event_id
        self.pt0 = rows.reco_pt.to_numpy(float)
        self.eta0 = rows.reco_eta.to_numpy(float)
        self.phi0 = rows.reco_phi.to_numpy(float)
        self.mass = rows.reco_mass.to_numpy(float)
        self.pairings = base.valid_pairings(rows)
        if len(self.pairings) != 2:
            raise RuntimeError(f"{event_id}: expected exactly two valid OSSF matchings")
        scores = [base.matching_score(self.pt0, self.eta0, self.phi0, self.mass, p)[0]
                  for p in self.pairings]
        self.baseline = int(np.argmin(scores))
        self.other = 1 - self.baseline

    def evaluate(self, delta, call_kind, coordinate=None, side=None):
        self.ledger.authorize_and_record({
            "pass": self.pass_name, "event_id": self.event_id,
            "call_kind": call_kind, "coordinate": coordinate, "side": side,
        })
        d = np.asarray(delta, float).reshape(4, 3)
        pt = self.pt0 * np.exp(d[:, 0])
        eta = self.eta0 + d[:, 1]
        phi = self.base.wrap_phi(self.phi0 + d[:, 2])
        details = [self.base.matching_score(pt, eta, phi, self.mass, p)
                   for p in self.pairings]
        g = details[self.other][0] - details[self.baseline][0]
        return float(g), details


def detail_state(details, model):
    active = (int(details[model.baseline][1]), int(details[model.other][1]))
    gaps = []
    for matching_index in (model.baseline, model.other):
        masses = details[matching_index][2]
        scores = [abs(float(mass) - MZ) for mass in masses]
        gaps.append(float(max(scores) - min(scores)))
    return active, tuple(gaps)


def analytic_state(base, model, delta):
    d = np.asarray(delta, float).reshape(4, 3)
    pt = model.pt0 * np.exp(d[:, 0])
    eta = model.eta0 + d[:, 1]
    phi = base.wrap_phi(model.phi0 + d[:, 2])
    energy, px, py, pz = base.four_vectors(pt, eta, phi, model.mass)
    matching = []
    for pairing in model.pairings:
        items = []
        for pair in pairing:
            i, j = pair
            et, pxt, pyt, pzt = (energy[i] + energy[j], px[i] + px[j],
                                  py[i] + py[j], pz[i] + pz[j])
            m2 = et * et - pxt * pxt - pyt * pyt - pzt * pzt
            if not math.isfinite(float(m2)) or m2 <= 0:
                raise RuntimeError("non-positive or non-finite pair mass")
            pair_mass = math.sqrt(float(m2))
            gradient = np.zeros(12)
            for lepton in pair:
                derivatives = (
                    (pt[lepton] ** 2 * math.cosh(float(eta[lepton])) ** 2 / energy[lepton],
                     px[lepton], py[lepton], pz[lepton]),
                    (pt[lepton] ** 2 * math.sinh(float(eta[lepton])) * math.cosh(float(eta[lepton])) / energy[lepton],
                     0.0, 0.0, pt[lepton] * math.cosh(float(eta[lepton]))),
                    (0.0, -py[lepton], px[lepton], 0.0),
                )
                for coordinate, (de, dpx, dpy, dpz) in enumerate(derivatives):
                    gradient[3 * lepton + coordinate] = (
                        et * de - pxt * dpx - pyt * dpy - pzt * dpz
                    ) / pair_mass
            score = abs(pair_mass - MZ)
            if score <= TIE_TOL_GEV:
                raise RuntimeError("mass is at the absolute-value cusp")
            sign = 1.0 if pair_mass > MZ else -1.0
            items.append({"score": score, "gradient": sign * gradient})
        scores = [item["score"] for item in items]
        active = int(np.argmin(scores))
        gap = float(max(scores) - min(scores))
        matching.append({"active": active, "gap": gap, "item": items[active]})
    baseline, other = matching[model.baseline], matching[model.other]
    return (float(other["item"]["score"] - baseline["item"]["score"]),
            other["item"]["gradient"] - baseline["item"]["gradient"],
            (baseline["active"], other["active"]),
            (baseline["gap"], other["gap"]))


def covariance_audit(base, rows):
    audit, direction, matrices, statuses = [], [], {}, {}
    for event_id in EVENTS:
        group = rows[rows.event_id == event_id].sort_values("lepton_slot").reset_index(drop=True)
        blocks, reasons = [], []
        for _, row in group.iterrows():
            track = base.track_covariance_to_x(
                row.track_covariance, float(row.track_qoverp), float(row.track_lambda)
            )
            deta = float(row.candidate_eta - row.track_eta)
            dphi = float(base.wrap_phi(row.candidate_phi - row.track_phi))
            dr = math.hypot(deta, dphi)
            direction_pass = (abs(deta) <= DIRECTION_COMPONENT_TOL and
                              abs(dphi) <= DIRECTION_COMPONENT_TOL and dr <= DIRECTION_DR_TOL)
            if int(row.reco_type) == 13:
                block = track
                source = "muon_best_track_full_3x3"
            else:
                error = float(row.electron_candidate_p4_error)
                block = np.zeros((3, 3))
                if math.isfinite(error) and error > 0:
                    block[0, 0] = (error / float(row.candidate_p)) ** 2
                else:
                    reasons.append(f"slot {int(row.lepton_slot)} missing candidate-P4 error")
                block[1:, 1:] = track[1:, 1:]
                source = "electron_candidate_scale_plus_gsf_angular_2x2"
                direction.append({
                    "event_id": event_id, "lepton_slot": int(row.lepton_slot),
                    "delta_eta": deta, "delta_phi_wrapped": dphi, "delta_r": dr,
                    "pass": direction_pass,
                })
                if not direction_pass:
                    reasons.append(f"slot {int(row.lepton_slot)} candidate-GSF direction mismatch")
            eig = np.linalg.eigvalsh(block)
            positive = bool(np.all(eig > 0))
            if not positive:
                reasons.append(f"slot {int(row.lepton_slot)} covariance not positive definite")
            blocks.append(block)
            audit.append({
                "scope": "lepton_block", "event_id": event_id,
                "lepton_slot": int(row.lepton_slot), "source": source,
                "symmetric": bool(np.allclose(block, block.T, atol=1e-14, rtol=0)),
                "positive_definite": positive, "min_eigenvalue": float(eig.min()),
                "max_eigenvalue": float(eig.max()),
                "condition_number": float(np.linalg.cond(block)),
            })
        sigma = scipy.linalg.block_diag(*blocks)
        eig = np.linalg.eigvalsh(sigma)
        positive = bool(np.all(eig > 0))
        if not positive:
            reasons.append("12x12 covariance not positive definite")
        matrices[event_id] = sigma
        statuses[event_id] = {"pass": not reasons, "reasons": reasons}
        audit.append({
            "scope": "event_12x12", "event_id": event_id, "lepton_slot": -1,
            "source": "block_diagonal_hybrid", "symmetric": bool(np.allclose(sigma, sigma.T, atol=1e-14, rtol=0)),
            "positive_definite": positive, "min_eigenvalue": float(eig.min()),
            "max_eigenvalue": float(eig.max()), "condition_number": float(np.linalg.cond(sigma)),
        })
    return pd.DataFrame(audit), pd.DataFrame(direction), matrices, statuses


def run_event(base, rows, sigma, covariance_status, pass_name, event_id, ledger):
    group = rows[rows.event_id == event_id].sort_values("lepton_slot").reset_index(drop=True)
    model = ScoreModel(base, group, ledger, pass_name, event_id)
    zero = np.zeros(12)
    g_exact, centre_details = model.evaluate(zero, "centre")
    centre_active_exact, centre_gaps_exact = detail_state(centre_details, model)
    g_analytic, jacobian, centre_active, centre_gaps = analytic_state(base, model, zero)
    finite = np.zeros(12)
    jac_rows, stencil_rows = [], []
    switch_any = False
    gap_fail_any = any(gap <= TIE_TOL_GEV for gap in centre_gaps)
    for coordinate in range(12):
        plus, minus = zero.copy(), zero.copy()
        plus[coordinate] += FD_STEP
        minus[coordinate] -= FD_STEP
        gp, dp = model.evaluate(plus, "central_finite_difference", coordinate, "plus")
        gm, dm = model.evaluate(minus, "central_finite_difference", coordinate, "minus")
        active_p, gaps_p = detail_state(dp, model)
        active_m, gaps_m = detail_state(dm, model)
        finite[coordinate] = (gp - gm) / (2 * FD_STEP)
        for side, value, active, gaps in (("plus", gp, active_p, gaps_p), ("minus", gm, active_m, gaps_m)):
            switched = active != centre_active
            switch_any |= switched
            gap_fail_any |= any(gap <= TIE_TOL_GEV for gap in gaps)
            stencil_rows.append({
                "pass": pass_name, "event_id": event_id, "coordinate": coordinate,
                "side": side, "g_gev": value,
                "baseline_active_pair": active[0], "other_active_pair": active[1],
                "baseline_internal_gap_gev": gaps[0], "other_internal_gap_gev": gaps[1],
                "active_pair_switched_from_centre": switched,
            })
    differences = jacobian - finite
    max_abs = float(np.max(np.abs(differences)))
    relative_l2 = float(np.linalg.norm(differences) / max(np.linalg.norm(finite), 1e-300))
    for coordinate in range(12):
        jac_rows.append({
            "pass": pass_name, "event_id": event_id, "coordinate": coordinate,
            "lepton_slot": coordinate // 3, "coordinate_name": ("delta_lnpt", "delta_eta", "delta_phi")[coordinate % 3],
            "analytic": jacobian[coordinate], "central_finite_difference": finite[coordinate],
            "difference": differences[coordinate], "absolute_difference": abs(differences[coordinate]),
        })
    variance = float(jacobian @ sigma @ jacobian)
    d_lin = abs(g_analytic) / math.sqrt(variance) if math.isfinite(variance) and variance > 0 else math.nan
    reasons = list(covariance_status["reasons"])
    if abs(g_exact - g_analytic) > SCORE_ABS_TOL:
        reasons.append("analytic/exact centre score mismatch")
    if centre_active_exact != centre_active:
        reasons.append("analytic/exact centre active-pair mismatch")
    if switch_any:
        reasons.append("active-pair stencil switch")
    if gap_fail_any:
        reasons.append("internal branch gap at or below tolerance")
    if max_abs > COMP_ABS_TOL:
        reasons.append("Jacobian maximum component difference above tolerance")
    if relative_l2 > VECTOR_REL_TOL:
        reasons.append("Jacobian relative L2 difference above tolerance")
    if not math.isfinite(variance) or variance <= 0:
        reasons.append("non-positive or non-finite projected variance")
    summary = {
        "pass": pass_name, "event_id": event_id,
        "channel": "4e" if int(group.iloc[0].reco_type) == 11 else "4mu",
        "status": "PASS" if not reasons else "FAIL",
        "reason": "; ".join(reasons), "g0_gev": g_exact,
        "analytic_g0_gev": g_analytic, "analytic_exact_abs_difference_gev": abs(g_exact - g_analytic),
        "hybrid_d_lin_sigma": d_lin, "projected_variance_gev2": variance,
        "baseline_active_pair": centre_active[0], "other_active_pair": centre_active[1],
        "baseline_internal_gap_gev": centre_gaps[0], "other_internal_gap_gev": centre_gaps[1],
        "active_pair_stencil_switch": switch_any,
        "jacobian_max_component_abs_difference": max_abs,
        "jacobian_relative_l2_difference": relative_l2,
        "exact_score_evaluations": 25,
    }
    return summary, jac_rows, stencil_rows


def canonical_event(row):
    excluded = {"pass"}
    return {key: json_ready(value) for key, value in row.items() if key not in excluded}


def write_report(summary):
    rows = pd.read_csv(HERE / "event_summary.csv")
    first = rows[rows["pass"] == PASS_NAMES[0]]
    lines = [
        "# Fixed-six-event analytic-Jacobian and hybrid-linear benchmark", "",
        "## Outcome", "",
        f"- Status: **{summary['status']}**",
        f"- Exact-score evaluations: **{summary['exact_score_evaluations']} / 300**",
        f"- Wall time: **{summary['wall_seconds']:.6f} s / 120 s**",
        "- Pass 2 is a deterministic rerun under the identical fixed condition, not independent validation.",
        f"- Deterministic rerun match: **{summary['deterministic_rerun_match']}**", "",
        "## Six-event QC (fixed run 1)", "",
        "| channel | event | status | hybrid d_lin | max abs Jacobian diff | relative L2 diff | stencil switch |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for _, row in first.iterrows():
        lines.append(
            f"| {row.channel} | `{row.event_id}` | {row.status} | {row.hybrid_d_lin_sigma:.9g} | "
            f"{row.jacobian_max_component_abs_difference:.3g} | {row.jacobian_relative_l2_difference:.3g} | "
            f"{bool(row.active_pair_stencil_switch)} |"
        )
    lines += [
        "", "## Scope", "",
        "No nonlinear SLSQP, cmsRun, missing-electron imputation, adaptive step, extra direction, fallback, outside event, or 91-event calculation was performed.",
        "QC failures, if any, are retained as FAIL without changing the condition.", "",
        "## Proposed 91-event linear-audit timing only", "",
        f"- Benchmark-scaled ETA for the same two-pass 25-score/event structure: **{summary['eta_91_seconds']:.6f} s**.",
        "- Proposed score count would be 4,550, but no 91-event calculation was started.",
    ]
    (HERE / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    input_hashes = preflight()
    base = load_base()
    rows = load_inputs()
    covariance, direction, matrices, covariance_status = covariance_audit(base, rows)
    covariance.to_csv(HERE / "covariance_audit.csv", index=False)
    direction.to_csv(HERE / "candidate_gsf_direction_audit.csv", index=False)
    ledger = Ledger(HERE / "score_ledger.jsonl")
    event_rows, jacobian_rows, stencil_rows = [], [], []
    per_pass = {}
    for pass_name in PASS_NAMES:
        pass_results = []
        for event_id in EVENTS:
            result, jac, stencil = run_event(
                base, rows, matrices[event_id], covariance_status[event_id],
                pass_name, event_id, ledger,
            )
            event_rows.append(result)
            jacobian_rows.extend(jac)
            stencil_rows.extend(stencil)
            pass_results.append(canonical_event(result))
        per_pass[pass_name] = pass_results
    if ledger.count != SCORE_CAP:
        raise RuntimeError(f"expected exactly 300 exact-score evaluations, got {ledger.count}")
    pd.DataFrame(event_rows).to_csv(HERE / "event_summary.csv", index=False)
    pd.DataFrame(jacobian_rows).to_csv(HERE / "jacobian_audit.csv", index=False)
    pd.DataFrame(stencil_rows).to_csv(HERE / "stencil_branch_audit.csv", index=False)
    repeat_match = per_pass[PASS_NAMES[0]] == per_pass[PASS_NAMES[1]]
    repeat = {
        "description": "deterministic rerun under the identical fixed condition; not independent validation",
        "match": repeat_match, "fixed_run_1": per_pass[PASS_NAMES[0]],
        "deterministic_rerun_2": per_pass[PASS_NAMES[1]],
    }
    (HERE / "deterministic_repeat.json").write_text(
        json.dumps(json_ready(repeat), indent=2, sort_keys=True), encoding="utf-8"
    )
    post_immutable = {str(path): sha256(path) for path in IMMUTABLE_SHA}
    immutable_match = all(post_immutable[str(path)] == expected for path, expected in IMMUTABLE_SHA.items())
    wall = time.perf_counter() - START
    if wall > WALL_CAP_SECONDS:
        raise RuntimeError("wall-clock cap exceeded")
    all_pass = all(row["status"] == "PASS" for row in event_rows)
    status = "PASS" if all_pass and repeat_match and immutable_match else "FAIL"
    summary = {
        "status": status, "exact_score_evaluations": ledger.count,
        "effective_score_cap": SCORE_CAP, "wall_seconds": wall,
        "wall_cap_seconds": WALL_CAP_SECONDS, "six_event_qc_pass": all_pass,
        "electron_event_qc": [row for row in event_rows if row["channel"] == "4e" and row["pass"] == PASS_NAMES[0]],
        "deterministic_rerun_match": repeat_match,
        "immutable_plan_manifest_contract_match": immutable_match,
        "input_sha256": input_hashes, "post_immutable_sha256": post_immutable,
        "eta_91_seconds": wall * 91.0 / 6.0,
        "eta_formula": "benchmark wall seconds * 91 / 6 for identical two-pass 25-score/event structure",
        "proposed_91_exact_score_evaluations": 4550,
        "forbidden_actions_performed": [],
        "runtime": {"python": sys.version, "platform": platform.platform(),
                    "numpy": np.__version__, "pandas": pd.__version__,
                    "scipy": scipy.__version__, "uproot": uproot.__version__},
    }
    (HERE / "summary.json").write_text(
        json.dumps(json_ready(summary), indent=2, sort_keys=True), encoding="utf-8"
    )
    write_report(summary)
    artifact_names = [
        "EXECUTION_APPROVAL_2026-08-08.md", "run_benchmark.py", "score_ledger.jsonl",
        "event_summary.csv", "jacobian_audit.csv", "stencil_branch_audit.csv",
        "covariance_audit.csv", "candidate_gsf_direction_audit.csv",
        "deterministic_repeat.json", "summary.json", "REPORT.md",
    ]
    lines = [f"{sha256(HERE / name)}  {name}" for name in artifact_names]
    (HERE / "artifact_sha256.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": status, "exact_score_evaluations": ledger.count,
        "wall_seconds": wall, "six_event_qc_pass": all_pass,
        "deterministic_rerun_match": repeat_match,
        "eta_91_seconds": summary["eta_91_seconds"],
    }, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        failure = {"status": "FAIL", "error": str(exc), "wall_seconds": time.perf_counter() - START}
        try:
            (HERE / "RUN_FAILURE.json").write_text(json.dumps(failure, indent=2), encoding="utf-8")
        finally:
            raise
