from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd

import stage_p_scoring_kernel as kernel


HERE = Path(__file__).resolve().parent
PLAN = HERE / "PLAN.md"
AMENDMENT = HERE / "PREPARATION_AMENDMENT_01.md"
AMENDMENT_02 = HERE / "PREPARATION_AMENDMENT_02.md"
CONTRACT = HERE / "stage_p_execution_contract.json"
MANIFEST = HERE / "stage_p_input_sha256_manifest.csv"
APPROVAL = HERE / "STAGE_P_EXECUTION_APPROVAL.json"
SELECTION = HERE / "candidate_selection_manifest.csv"
EXPOSURE_INVENTORY = HERE / "target_exposure_inventory.csv"
EXPOSURE_ROOTS = HERE / "target_exposure_scan_roots.csv"
EXPOSURE_ERRORS = HERE / "target_exposure_scan_errors.csv"
EXPOSURE_SUMMARY = HERE / "target_exposure_summary.json"
KERNEL = HERE / "stage_p_scoring_kernel.py"
RUNTIME_IMPORT_AUDIT = HERE / "stage_p_runtime_import_audit.json"
FORBIDDEN_REFERENCE_AUDIT = HERE / "stage_p_forbidden_reference_audit.csv"

INDEPENDENT_SUMMARY = (Path(__file__).resolve().parents[3] / "experiments/5q_independent_file_candidate_source/event_summary_by_pass.csv")
INDEPENDENT_INTEGRITY = (Path(__file__).resolve().parents[3] / "experiments/5q_independent_file_candidate_source/execution_integrity.json")
ROOT_INPUT = (Path(__file__).resolve().parents[3] / "experiments/5l_independent_availability_replication/independent_replication_1000.root")
TRUTH_INPUT = (Path(__file__).resolve().parents[3] / "experiments/5l_independent_availability_replication/truth/truth_leptons.csv")

LEGACY_RUNNER_SHA256_PROVENANCE_ONLY = (
    "99D890BB5CD61691DE98B3E249589E7DA654052DAC25AA6F7156BEC7E5BA23A0"
)
EVENTS = ("1:120:35923", "1:120:35961")
CHANNELS = {"1:120:35923": "4e", "1:120:35961": "4mu"}
EXCLUDED_TARGET_EVENTS = {"1:604:181002", "1:608:182137", "1:119:35599"}
PASSES = ("fixed_run_1", "deterministic_rerun_2")
G0_REFERENCE = {
    "1:120:35923": 9.59699379137485,
    "1:120:35961": 2.847160437618882,
}
DLIN_REFERENCE = {
    "1:120:35923": 4.4556550982574485,
    "1:120:35961": 4.509850534297044,
}
MZ = 91.2
TIE_TOL_GEV = 1e-8
DLIN_ABS_TOL = 5e-12
H = 0.25
HALF_H = 0.125
EVENT_SCORE_CAP = 20
PAIRING_SCORE_CALLS_EXPECTED = 40
WALL_CAP_SECONDS = 15.0

RESULT_FILES = (
    "stage_p_score_ledger.jsonl",
    "stage_p_curvature_scores.csv",
    "quadratic_predictions_pretarget.json",
    "quadratic_predictions_pretarget.sha256",
    "stage_p_deterministic_repeat.json",
    "stage_p_execution_integrity.json",
    "stage_p_artifact_sha256.txt",
)


class JobWideStop(RuntimeError):
    pass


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
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.bool_, np.integer, np.floating)):
        return value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


class Ledger:
    def __init__(self, path: Path, start_time: float):
        self.path = path
        self.start_time = start_time
        self.event_score_evaluations = 0
        self.pairing_score_calls = 0
        self.pass_counts = {name: 0 for name in PASSES}
        self.event_counts = {name: {event: 0 for event in EVENTS} for name in PASSES}

    def check_wall(self, boundary: str) -> None:
        if time.perf_counter() - self.start_time >= WALL_CAP_SECONDS:
            raise JobWideStop(f"15-second wall cap reached before {boundary}")

    def authorize(self, pass_name: str, event_id: str, call_kind: str, t_sigma: float) -> int:
        self.check_wall("next event-level score evaluation")
        next_index = self.event_score_evaluations + 1
        if next_index > EVENT_SCORE_CAP:
            raise JobWideStop(
                "event-score evaluation 21 rejected before ledger append and score call"
            )
        if pass_name not in PASSES or event_id not in EVENTS:
            raise JobWideStop("score intent outside fixed pass/event scope")
        expected_order = (
            "origin",
            "plus_h",
            "minus_h",
            "plus_h_over_2",
            "minus_h_over_2",
        )
        event_index = self.event_counts[pass_name][event_id]
        if event_index >= len(expected_order) or call_kind != expected_order[event_index]:
            raise JobWideStop("event-score call order differs from fixed five-call sequence")
        record = {
            "event_score_evaluation_index": next_index,
            "pass_event_score_evaluation_index": self.pass_counts[pass_name] + 1,
            "within_event_evaluation_index": event_index + 1,
            "pairing_score_calls_authorized": 2,
            "status": "recorded_before_call",
            "pass": pass_name,
            "event_id": event_id,
            "call_kind": call_kind,
            "t_sigma": t_sigma,
        }
        with self.path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.event_score_evaluations = next_index
        self.pass_counts[pass_name] += 1
        self.event_counts[pass_name][event_id] += 1
        return next_index

    def record_pairing_calls(self, count: int) -> None:
        if count != 2:
            raise JobWideStop("each event-score evaluation must make exactly two pairing calls")
        self.pairing_score_calls += count
        if self.pairing_score_calls > PAIRING_SCORE_CALLS_EXPECTED:
            raise JobWideStop("pairing-score call cap exceeded")


class ScoreModel:
    def __init__(
        self,
        rows: pd.DataFrame,
        ledger: Ledger,
        pass_name: str,
        event_id: str,
        score_rows: list[dict],
    ):
        self.rows = rows
        self.ledger = ledger
        self.pass_name = pass_name
        self.event_id = event_id
        self.score_rows = score_rows
        self.pt0 = rows.reco_pt.to_numpy(float)
        self.eta0 = rows.reco_eta.to_numpy(float)
        self.phi0 = rows.reco_phi.to_numpy(float)
        self.mass = rows.reco_mass.to_numpy(float)
        self.pairings = kernel.valid_pairings(rows)
        if len(self.pairings) != 2:
            raise JobWideStop(f"{event_id}: expected exactly two valid OSSF matchings")
        self.baseline = None
        self.other = None

    def evaluate(self, delta, call_kind: str, t_sigma: float):
        index = self.ledger.authorize(
            self.pass_name, self.event_id, call_kind, t_sigma
        )
        displacement = np.asarray(delta, float).reshape(4, 3)
        pt = self.pt0 * np.exp(displacement[:, 0])
        eta = self.eta0 + displacement[:, 1]
        phi = kernel.wrap_phi(self.phi0 + displacement[:, 2])
        details = [
            kernel.matching_score(pt, eta, phi, self.mass, pairing)
            for pairing in self.pairings
        ]
        self.ledger.record_pairing_calls(len(details))
        if call_kind == "origin":
            if self.baseline is not None:
                raise JobWideStop("baseline matching was already fixed")
            self.baseline = int(np.argmin([detail[0] for detail in details]))
            self.other = 1 - self.baseline
        elif self.baseline is None or self.other is None:
            raise JobWideStop("origin evaluation did not fix matching order")
        score = float(details[self.other][0] - details[self.baseline][0])
        state = detail_state(details, self)
        self.score_rows.append(
            {
                "event_score_evaluation_index": index,
                "pairing_score_calls": 2,
                "pass": self.pass_name,
                "event_id": self.event_id,
                "call_kind": call_kind,
                "t_sigma": t_sigma,
                "g_gev": score,
                "baseline_active_pair": state["active_pairs"][0],
                "other_active_pair": state["active_pairs"][1],
                "baseline_internal_gap_gev": state["internal_gaps_gev"][0],
                "other_internal_gap_gev": state["internal_gaps_gev"][1],
                "baseline_selected_pair_mass_gev": state["selected_pair_masses_gev"][0],
                "other_selected_pair_mass_gev": state["selected_pair_masses_gev"][1],
                "baseline_selected_abs_mass_minus_mz_gev": state[
                    "selected_abs_mass_minus_mz_gev"
                ][0],
                "other_selected_abs_mass_minus_mz_gev": state[
                    "selected_abs_mass_minus_mz_gev"
                ][1],
                "baseline_selected_mass_minus_mz_sign": state[
                    "selected_mass_minus_mz_signs"
                ][0],
                "other_selected_mass_minus_mz_sign": state[
                    "selected_mass_minus_mz_signs"
                ][1],
            }
        )
        return score, state


def detail_state(details, model: ScoreModel) -> dict:
    active_pairs, gaps, masses, distances, signs = [], [], [], [], []
    for matching_index in (model.baseline, model.other):
        _, active, pair_masses = details[matching_index]
        pair_masses = [float(value) for value in pair_masses]
        pair_distances = [abs(value - MZ) for value in pair_masses]
        selected = pair_masses[int(active)]
        active_pairs.append(int(active))
        gaps.append(float(max(pair_distances) - min(pair_distances)))
        masses.append(selected)
        distances.append(abs(selected - MZ))
        signs.append(1 if selected > MZ else -1)
    return {
        "active_pairs": tuple(active_pairs),
        "internal_gaps_gev": tuple(gaps),
        "selected_pair_masses_gev": tuple(masses),
        "selected_abs_mass_minus_mz_gev": tuple(distances),
        "selected_mass_minus_mz_signs": tuple(signs),
    }


def smoothness_failure(state: dict, origin: dict) -> str | None:
    if state["active_pairs"] != origin["active_pairs"]:
        return "active-pair switch from origin"
    if any(
        not math.isfinite(value) or value <= TIE_TOL_GEV
        for value in state["internal_gaps_gev"]
    ):
        return "non-finite or insufficient internal active-pair gap"
    if any(
        not math.isfinite(value) or value <= TIE_TOL_GEV
        for value in state["selected_abs_mass_minus_mz_gev"]
    ):
        return "selected pair at absolute-value cusp"
    if state["selected_mass_minus_mz_signs"] != origin["selected_mass_minus_mz_signs"]:
        return "selected pair mass-minus-MZ sign changed from origin"
    return None


def stable_positive_root(g0: float, dlin: float, curvature: float):
    linear = -g0 / dlin
    coefficient_a, coefficient_b, coefficient_c = 0.5 * curvature, linear, g0
    discriminant = (
        coefficient_b * coefficient_b
        - 4.0 * coefficient_a * coefficient_c
    )
    if not all(
        math.isfinite(value)
        for value in (coefficient_a, coefficient_b, coefficient_c, discriminant)
    ):
        return None, "non-finite quadratic coefficient or discriminant"
    if coefficient_a == 0.0:
        root = (
            -coefficient_c / coefficient_b
            if coefficient_b != 0.0
            else math.nan
        )
        return (
            (root, None)
            if math.isfinite(root) and root > 0.0
            else (None, "no finite positive linear root")
        )
    if discriminant < 0.0:
        return None, "negative quadratic discriminant"
    square = math.sqrt(discriminant)
    q_value = -0.5 * (
        coefficient_b + (1.0 if coefficient_b >= 0.0 else -1.0) * square
    )
    roots = [q_value / coefficient_a]
    if q_value != 0.0:
        roots.append(coefficient_c / q_value)
    positive = [value for value in roots if math.isfinite(value) and value > 0.0]
    return (min(positive), None) if positive else (None, "no finite positive quadratic root")


def validate_fixed_selection() -> None:
    integrity = json.loads(INDEPENDENT_INTEGRITY.read_text(encoding="utf-8"))
    if (
        integrity.get("status") != "PASS"
        or integrity.get("row_counts", {}).get("event_results") != 115
        or not integrity.get("deterministic_rerun_match")
    ):
        raise JobWideStop("independent linear-audit integrity mismatch")
    saved = pd.read_csv(SELECTION, dtype={"event_id": str})
    if saved.event_id.tolist() != list(EVENTS) or saved.channel.tolist() != [
        CHANNELS[event] for event in EVENTS
    ]:
        raise JobWideStop("candidate-selection manifest mismatch")
    summary = pd.read_csv(INDEPENDENT_SUMMARY, dtype={"event_id": str})
    gate_columns = (
        "covariance_pass",
        "jacobian_pass",
        "branch_pass",
        "electron_direction_pass",
    )
    gate_mask = np.logical_and.reduce(
        [
            summary[column].astype(str).str.lower().eq("true").to_numpy()
            for column in gate_columns
        ]
    )
    admitted = summary[
        (summary["pass"] == PASSES[0]) & (summary.status == "PASS") & gate_mask
    ].copy()
    if len(admitted) != 96:
        raise JobWideStop("independent QC-PASS population is not 96")
    admitted = admitted[~admitted.event_id.isin(EXCLUDED_TARGET_EVENTS)]
    minima = []
    for channel in ("4e", "4mu"):
        group = admitted[admitted.channel == channel].sort_values(
            ["hybrid_d_lin", "event_id"], kind="mergesort"
        )
        minima.append(str(group.iloc[0].event_id))
    if minima != list(EVENTS):
        raise JobWideStop("frozen channel-minimum selection no longer reproduces")
    for event_id in EVENTS:
        rows = summary[summary.event_id == event_id].sort_values("pass")
        if len(rows) != 2:
            raise JobWideStop(f"{event_id}: deterministic source row count mismatch")
        comparable = rows.drop(columns=["pass", "exact_score_evaluations"])
        if not comparable.iloc[0].equals(comparable.iloc[1]):
            raise JobWideStop(f"{event_id}: independent deterministic rows differ")


def verify_sealed_static_audits(contract: dict) -> None:
    if not RUNTIME_IMPORT_AUDIT.is_file() or not FORBIDDEN_REFERENCE_AUDIT.is_file():
        raise JobWideStop("sealed static audit file is absent")
    if (
        sha256(RUNTIME_IMPORT_AUDIT) != contract.get("runtime_import_audit_sha256")
        or sha256(FORBIDDEN_REFERENCE_AUDIT)
        != contract.get("forbidden_reference_audit_sha256")
    ):
        raise JobWideStop("sealed static audit SHA mismatch")

    runtime = json.loads(RUNTIME_IMPORT_AUDIT.read_text(encoding="utf-8"))
    parsed = {
        item.get("path"): item.get("sha256")
        for item in runtime.get("ast_parsed_files", [])
        if isinstance(item, dict)
    }
    if (
        runtime.get("status") != "PASS"
        or parsed.get(Path(__file__).name) != sha256(Path(__file__).resolve())
        or parsed.get(KERNEL.name) != sha256(KERNEL)
        or runtime.get("runtime_local_graph")
        != [Path(__file__).name, KERNEL.name]
        or runtime.get("dynamic_module_loader_calls") != 0
        or runtime.get("legacy_runner_runtime_imports") != 0
        or runtime.get("target_artifact_read_calls") != 0
        or runtime.get("target_semantic_parse_counts") != 0
        or runtime.get("disallowed_runtime_imports") != []
    ):
        raise JobWideStop("runtime import audit content mismatch")

    forbidden = pd.read_csv(FORBIDDEN_REFERENCE_AUDIT, dtype=str)
    required_checks = {
        "doubling implementation",
        "bisection implementation",
        "SLSQP implementation",
        "target artifact path literal",
        "target artifact read call",
        "importlib or exec_module loader",
        "legacy runner runtime import",
        "detector-aware base runner path literal",
        "comparison processing",
        "REPORT generation",
        "matching_score call in ScoreModel.__init__",
        "imports outside approved runtime graph",
        "Stage P runner invocation",
        "event-level exact-score evaluation",
    }
    required_columns = {"role", "check", "method", "match_count", "status", "evidence"}
    if (
        set(forbidden.columns) != required_columns
        or forbidden.empty
        or forbidden[["role", "check"]].duplicated().any()
        or not required_checks.issubset(set(forbidden["check"]))
        or not forbidden["status"].eq("PASS").all()
        or not pd.to_numeric(forbidden["match_count"], errors="coerce").eq(0).all()
    ):
        raise JobWideStop("forbidden-reference audit content mismatch")


def verify_preflight():
    if sys.argv[1:] != ["--execute-approved"]:
        raise JobWideStop("Stage P is not authorized: required --execute-approved")
    if not APPROVAL.is_file():
        raise JobWideStop("Stage P is not authorized: approval artifact is absent")
    for name in RESULT_FILES:
        if (HERE / name).exists():
            raise JobWideStop(f"refusing to overwrite existing result: {name}")

    manifest = pd.read_csv(MANIFEST, dtype=str)
    if manifest.empty or manifest.role.duplicated().any() or manifest.path.duplicated().any():
        raise JobWideStop("input manifest is empty or has duplicate roles/paths")
    required_roles = {
        "plan",
        "preparation_amendment_01",
        "preparation_amendment_02",
        "stage_p_runner",
        "target_free_scoring_kernel",
        "stage_p_contract",
        "stage_p_runtime_import_audit",
        "stage_p_forbidden_reference_audit",
        "candidate_selection",
        "target_exposure_inventory",
        "target_exposure_roots",
        "target_exposure_errors",
        "target_exposure_summary",
        "independent_event_summary",
        "independent_execution_integrity",
        "independent_root_input",
        "independent_truth_input",
    }
    if set(manifest.role) != required_roles:
        raise JobWideStop("input manifest role set mismatch")
    for row in manifest.itertuples(index=False):
        path = Path(row.path)
        if (
            not path.is_file()
            or path.stat().st_size != int(row.size_bytes)
            or sha256(path) != row.sha256
        ):
            raise JobWideStop(f"input SHA/size mismatch: {path}")

    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
    if (
        contract.get("status") != "AWAITING_STAGE_P_EXECUTION_APPROVAL"
        or contract.get("events") != list(EVENTS)
        or contract.get("passes") != list(PASSES)
        or contract.get("event_score_evaluations_expected") != EVENT_SCORE_CAP
        or contract.get("pairing_score_calls_expected") != PAIRING_SCORE_CALLS_EXPECTED
        or contract.get("first_forbidden_event_score_evaluation") != 21
        or contract.get("prepared_exact_score_evaluations") != 0
        or contract.get("runtime_exact_ray_runner_import_allowed") is not False
        or contract.get("runtime_target_artifact_read_allowed") is not False
        or contract.get("runtime_imports_target_free_verified") is not True
    ):
        raise JobWideStop("Stage P contract mismatch")
    if (
        contract.get("plan_sha256") != sha256(PLAN)
        or contract.get("amendment_sha256") != sha256(AMENDMENT)
        or contract.get("amendment_02_sha256") != sha256(AMENDMENT_02)
        or contract.get("runner_sha256") != sha256(Path(__file__).resolve())
        or contract.get("kernel_sha256") != sha256(KERNEL)
        or contract.get("runtime_import_audit_sha256") != sha256(RUNTIME_IMPORT_AUDIT)
        or contract.get("forbidden_reference_audit_sha256")
        != sha256(FORBIDDEN_REFERENCE_AUDIT)
        or contract.get("candidate_selection_sha256") != sha256(SELECTION)
        or contract.get("target_exposure_inventory_sha256")
        != sha256(EXPOSURE_INVENTORY)
        or contract.get("target_exposure_scan_roots_sha256") != sha256(EXPOSURE_ROOTS)
        or contract.get("target_exposure_scan_errors_sha256") != sha256(EXPOSURE_ERRORS)
        or contract.get("target_exposure_summary_sha256") != sha256(EXPOSURE_SUMMARY)
    ):
        raise JobWideStop("Stage P planning SHA mismatch")
    verify_sealed_static_audits(contract)
    if (
        approval.get("authorization") != "approved"
        or approval.get("job_name") != contract.get("job_name")
        or approval.get("contract_sha256") != sha256(CONTRACT)
        or approval.get("input_manifest_sha256") != sha256(MANIFEST)
        or approval.get("event_score_evaluations") != EVENT_SCORE_CAP
        or approval.get("pairing_score_calls") != PAIRING_SCORE_CALLS_EXPECTED
        or approval.get("wall_clock_hard_cap_seconds") != WALL_CAP_SECONDS
    ):
        raise JobWideStop("Stage P approval scope mismatch")

    exposure = json.loads(EXPOSURE_SUMMARY.read_text(encoding="utf-8"))
    inventory = pd.read_csv(EXPOSURE_INVENTORY, dtype=str)
    if (
        exposure.get("status") != "PASS"
        or exposure.get("exact_score_evaluations") != 0
        or exposure.get("plain_and_archive_candidate_hit_rows") != 31
        or exposure.get("exact_target_exposure_rows") != 0
        or exposure.get("scan_error_rows") != 0
        or exposure.get("inventory_sha256") != sha256(EXPOSURE_INVENTORY)
        or exposure.get("scan_roots_sha256") != sha256(EXPOSURE_ROOTS)
        or exposure.get("scan_errors_sha256") != sha256(EXPOSURE_ERRORS)
        or inventory.exact_target_exposure.str.lower().eq("true").any()
    ):
        raise JobWideStop("candidate exposure preflight STOP")
    validate_fixed_selection()
    return contract, sha256(MANIFEST)


def load_two_events():
    rows = kernel.load_root_truth_join(ROOT_INPUT, TRUTH_INPUT, EVENTS)
    _, _, matrices, statuses = kernel.hybrid_covariance(rows, EVENTS)
    if not all(statuses[event]["pass"] for event in EVENTS):
        raise JobWideStop("frozen hybrid covariance admission failed")
    return rows, matrices


def run_event(
    rows: pd.DataFrame,
    sigma,
    pass_name: str,
    event_id: str,
    ledger: Ledger,
    score_rows: list[dict],
) -> dict:
    group = (
        rows[rows.event_id == event_id]
        .sort_values("lepton_slot")
        .reset_index(drop=True)
    )
    model = ScoreModel(group, ledger, pass_name, event_id, score_rows)
    zero = np.zeros(12)
    g0, origin = model.evaluate(zero, "origin", 0.0)
    origin_failure = smoothness_failure(origin, origin)
    if origin_failure or not math.isfinite(g0):
        raise JobWideStop(
            f"{event_id}: invalid frozen origin: {origin_failure or 'non-finite g0'}"
        )
    analytic_g, gradient, analytic_active, analytic_gaps = kernel.analytic_state(
        model, zero
    )
    if (
        analytic_g != g0
        or tuple(analytic_active) != origin["active_pairs"]
        or any(
            not math.isfinite(value) or value <= TIE_TOL_GEV
            for value in analytic_gaps
        )
    ):
        raise JobWideStop(f"{event_id}: analytic origin geometry mismatch")
    gradient = np.asarray(gradient, float)
    variance = float(gradient @ sigma @ gradient)
    if not math.isfinite(variance) or variance <= 0.0:
        raise JobWideStop(f"{event_id}: non-positive projected variance")
    dlin = abs(g0) / math.sqrt(variance)
    delta_lin = -g0 * (sigma @ gradient) / variance
    if g0 != G0_REFERENCE[event_id] or abs(dlin - DLIN_REFERENCE[event_id]) > DLIN_ABS_TOL:
        raise JobWideStop(
            f"{event_id}: frozen ray reproduction failed: g0={g0!r}, dlin={dlin!r}"
        )

    values = {}
    reason = None
    sequence = (
        (H, "plus_h"),
        (-H, "minus_h"),
        (HALF_H, "plus_h_over_2"),
        (-HALF_H, "minus_h_over_2"),
    )
    for t_sigma, call_kind in sequence:
        value, state = model.evaluate(
            (t_sigma / dlin) * delta_lin, call_kind, t_sigma
        )
        values[t_sigma] = value
        failure = smoothness_failure(state, origin)
        if reason is None and (failure or not math.isfinite(value)):
            reason = failure or "non-finite curvature-point score"

    result = {
        "pass": pass_name,
        "event_id": event_id,
        "channel": CHANNELS[event_id],
        "g0_gev": g0,
        "projected_variance_gev2": variance,
        "d_lin_sigma": dlin,
        "delta_lin": delta_lin.tolist(),
        "origin_active_pairs": list(origin["active_pairs"]),
        "origin_selected_mass_minus_mz_signs": list(
            origin["selected_mass_minus_mz_signs"]
        ),
        "status": "NA" if reason else "PREDICTED",
        "reason": reason,
    }
    if reason:
        return result
    b_h = (values[H] - 2.0 * g0 + values[-H]) / (H * H)
    b_half = (
        values[HALF_H] - 2.0 * g0 + values[-HALF_H]
    ) / (HALF_H * HALF_H)
    delta_b = b_half - b_h
    b_richardson = (4.0 * b_half - b_h) / 3.0
    quadratic_distance, root_reason = stable_positive_root(
        g0, dlin, b_richardson
    )
    result.update(
        {
            "b_h_gev_per_sigma2": b_h,
            "b_h_over_2_gev_per_sigma2": b_half,
            "delta_b_gev_per_sigma2": delta_b,
            "b_richardson_gev_per_sigma2": b_richardson,
            "curvature_stability": abs(delta_b)
            / max(abs(b_h), abs(b_half), 1e-15),
            "d_ray_quadratic_sigma": quadratic_distance,
        }
    )
    if root_reason:
        result["status"] = "NA"
        result["reason"] = root_reason
    return result


def canonical_result(result: dict) -> dict:
    return {key: value for key, value in result.items() if key != "pass"}


def canonical_scores(rows: list[dict], pass_name: str) -> list[dict]:
    return [
        {
            key: value
            for key, value in row.items()
            if key not in {"event_score_evaluation_index", "pass"}
        }
        for row in rows
        if row["pass"] == pass_name
    ]


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(rows[0])
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_artifact_manifest() -> None:
    fixed = [
        "PLAN.md",
        "PREPARATION_AMENDMENT_01.md",
        "PREPARATION_AMENDMENT_02.md",
        "candidate_selection_manifest.csv",
        "target_exposure_inventory.csv",
        "target_exposure_scan_roots.csv",
        "target_exposure_scan_errors.csv",
        "target_exposure_summary.json",
        "stage_p_execution_contract.json",
        "stage_p_input_sha256_manifest.csv",
        "stage_p_runtime_import_audit.json",
        "stage_p_forbidden_reference_audit.csv",
        "STAGE_P_EXECUTION_APPROVAL.json",
        "stage_p_scoring_kernel.py",
        Path(__file__).name,
    ]
    names = fixed + [name for name in RESULT_FILES if (HERE / name).is_file()]
    (HERE / "stage_p_artifact_sha256.txt").write_text(
        "\n".join(
            f"{sha256(HERE / name)}  {name}"
            for name in names
            if name != "stage_p_artifact_sha256.txt"
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    start = time.perf_counter()
    try:
        _, manifest_sha = verify_preflight()
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    ledger = Ledger(HERE / "stage_p_score_ledger.jsonl", start)
    score_rows: list[dict] = []
    pass_results = {name: [] for name in PASSES}
    repeat_match = False
    prediction_sealed = False
    failure_reason = None
    try:
        rows, matrices = load_two_events()
        for pass_name in PASSES:
            for event_id in EVENTS:
                pass_results[pass_name].append(
                    run_event(
                        rows,
                        matrices[event_id],
                        pass_name,
                        event_id,
                        ledger,
                        score_rows,
                    )
                )
        repeat_match = (
            [canonical_result(value) for value in pass_results[PASSES[0]]]
            == [canonical_result(value) for value in pass_results[PASSES[1]]]
            and canonical_scores(score_rows, PASSES[0])
            == canonical_scores(score_rows, PASSES[1])
        )
        if not repeat_match:
            raise JobWideStop("deterministic Stage P repeat mismatch")
        if (
            ledger.event_score_evaluations != EVENT_SCORE_CAP
            or ledger.pairing_score_calls != PAIRING_SCORE_CALLS_EXPECTED
            or ledger.pass_counts != {name: 10 for name in PASSES}
        ):
            raise JobWideStop("Stage P completed with unexpected score counts")
        ledger.check_wall("prediction artifact sealing")
        payload = {
            "status": "PASS",
            "stage": "P_prediction_before_target",
            "artifact_verified_target_unseen": True,
            "target_values_semantically_parsed": False,
            "target_semantic_parse_counts": {"prediction": 0},
            "fixed_events": list(EVENTS),
            "fixed_steps_sigma": [H, HALF_H],
            "directional_second_derivative": "b_R=(4*b_{h/2}-b_h)/3",
            "delta_b_definition": "b_{h/2}-b_h",
            "deterministic_repeat_match": True,
            "event_score_evaluations": ledger.event_score_evaluations,
            "pairing_score_calls": ledger.pairing_score_calls,
            "predictions": pass_results[PASSES[0]],
        }
        prediction = HERE / "quadratic_predictions_pretarget.json"
        prediction.write_text(
            json.dumps(json_ready(payload), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        prediction_sha = sha256(prediction)
        (HERE / "quadratic_predictions_pretarget.sha256").write_text(
            f"{prediction_sha}  {prediction.name}\n", encoding="utf-8"
        )
        prediction_sealed = True
    except Exception as exc:
        failure_reason = f"{type(exc).__name__}: {exc}"
    finally:
        if score_rows:
            write_csv(HERE / "stage_p_curvature_scores.csv", score_rows)
        repeat_payload = {
            "status": "PASS" if repeat_match else "FAIL",
            "deterministic_repeat_match": repeat_match,
            "pass_event_score_counts": ledger.pass_counts,
            "pass_event_detail_counts": ledger.event_counts,
            "event_score_evaluations": ledger.event_score_evaluations,
            "pairing_score_calls": ledger.pairing_score_calls,
        }
        (HERE / "stage_p_deterministic_repeat.json").write_text(
            json.dumps(repeat_payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        integrity_ok = (
            failure_reason is None
            and repeat_match
            and prediction_sealed
            and ledger.event_score_evaluations == EVENT_SCORE_CAP
            and ledger.pairing_score_calls == PAIRING_SCORE_CALLS_EXPECTED
        )
        integrity = {
            "status": "PASS" if integrity_ok else "FAIL",
            "failure_reason": failure_reason,
            "stage": "P_prediction_before_target",
            "event_score_evaluations": ledger.event_score_evaluations,
            "event_score_evaluations_expected": EVENT_SCORE_CAP,
            "pairing_score_calls": ledger.pairing_score_calls,
            "pairing_score_calls_expected": PAIRING_SCORE_CALLS_EXPECTED,
            "first_forbidden_event_score_evaluation": 21,
            "evaluation_21_started": ledger.event_score_evaluations > EVENT_SCORE_CAP,
            "wall_clock_seconds": time.perf_counter() - start,
            "wall_clock_hard_cap_seconds": WALL_CAP_SECONDS,
            "deterministic_repeat_match": repeat_match,
            "prediction_artifact_sealed": prediction_sealed,
            "target_semantic_parse_counts": {"prediction": 0},
            "prediction_stage_target_semantic_parse_performed": False,
            "input_manifest_sha256": manifest_sha,
        }
        (HERE / "stage_p_execution_integrity.json").write_text(
            json.dumps(json_ready(integrity), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        write_artifact_manifest()
    if failure_reason:
        print(failure_reason, file=sys.stderr)
    return 0 if integrity_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
