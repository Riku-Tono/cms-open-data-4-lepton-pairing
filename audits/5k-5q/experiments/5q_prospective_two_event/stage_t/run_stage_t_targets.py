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
PLAN = HERE / "PLAN_STAGE_T.md"
CONTRACT = HERE / "stage_t_execution_contract.json"
MANIFEST = HERE / "stage_t_input_sha256_manifest.csv"
APPROVAL = HERE / "STAGE_T_EXECUTION_APPROVAL.json"
RUNTIME_AUDIT = HERE / "stage_t_runtime_isolation_audit.json"
FORBIDDEN_AUDIT = HERE / "stage_t_forbidden_reference_audit.csv"
KERNEL = HERE / "stage_p_scoring_kernel.py"

STAGE_P_DIR = (Path(__file__).resolve().parents[3] / "experiments/5q_prospective_two_event/stage_p")
STAGE_P_INTEGRITY = STAGE_P_DIR / "stage_p_execution_integrity.json"
STAGE_P_REPEAT = STAGE_P_DIR / "stage_p_deterministic_repeat.json"
STAGE_P_PREDICTION = STAGE_P_DIR / "quadratic_predictions_pretarget.json"
STAGE_P_PREDICTION_SHA = STAGE_P_DIR / "quadratic_predictions_pretarget.sha256"
STAGE_P_SELECTION = STAGE_P_DIR / "candidate_selection_manifest.csv"
STAGE_P_INPUT_MANIFEST = STAGE_P_DIR / "stage_p_input_sha256_manifest.csv"
STAGE_P_ARTIFACT_MANIFEST = STAGE_P_DIR / "stage_p_artifact_sha256.txt"

INDEPENDENT_SUMMARY = (Path(__file__).resolve().parents[3] / "experiments/5q_independent_file_candidate_source/event_summary_by_pass.csv")
INDEPENDENT_INTEGRITY = (Path(__file__).resolve().parents[3] / "experiments/5q_independent_file_candidate_source/execution_integrity.json")
ROOT_INPUT = (Path(__file__).resolve().parents[3] / "experiments/5l_independent_availability_replication/independent_replication_1000.root")
TRUTH_INPUT = (Path(__file__).resolve().parents[3] / "experiments/5l_independent_availability_replication/truth/truth_leptons.csv")

EVENTS = ("1:120:35923", "1:120:35961")
CHANNELS = {"1:120:35923": "4e", "1:120:35961": "4mu"}
EXCLUDED_TARGET_EVENTS = {"1:604:181002", "1:608:182137", "1:119:35599"}
PASSES = ("fixed_run_1", "deterministic_rerun_2")
SCALES = (1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0)
BISECTION_EVALUATIONS = 40
G0_REFERENCE = {
    "1:120:35923": 9.59699379137485,
    "1:120:35961": 2.847160437618882,
}
DLIN_REFERENCE = {
    "1:120:35923": 4.4556550982574485,
    "1:120:35961": 4.509850534297044,
}
PREDICTION_SHA256 = "EFF53FB41D60537E75670413DE9DEE25035FB12A20AEE0223ED446AA2AD5A19E"
KERNEL_SHA256 = "857B32BC743A8638692FB01690C33B86C0B52A8D95FBC58172C7EE934B1C2005"
MZ = 91.2
TIE_TOL_GEV = 1e-8
DLIN_ABS_TOL = 5e-12
EVENT_SCORE_HARD_CAP = 204
PAIRING_SCORE_CALL_HARD_CAP = 408
WALL_CAP_SECONDS = 30.0

RESULT_FILES = (
    "stage_t_score_ledger.jsonl",
    "stage_t_ray_scores.csv",
    "exact_ray_targets_precomparison.json",
    "exact_ray_targets_precomparison.sha256",
    "stage_t_deterministic_repeat.json",
    "stage_t_execution_integrity.json",
    "stage_t_artifact_sha256.txt",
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
            raise JobWideStop(f"30-second wall cap reached before {boundary}")

    def authorize(
        self,
        pass_name: str,
        event_id: str,
        call_kind: str,
        scale: float,
        iteration: int | None,
    ) -> int:
        self.check_wall("next event-level score evaluation")
        next_index = self.event_score_evaluations + 1
        if next_index > EVENT_SCORE_HARD_CAP:
            raise JobWideStop(
                "event-score evaluation 205 rejected before ledger append and score call"
            )
        if pass_name not in PASSES or event_id not in EVENTS:
            raise JobWideStop("score intent outside fixed pass/event scope")
        record = {
            "event_score_evaluation_index": next_index,
            "pass_event_score_evaluation_index": self.pass_counts[pass_name] + 1,
            "within_event_evaluation_index": self.event_counts[pass_name][event_id] + 1,
            "pairing_score_calls_authorized": 2,
            "status": "recorded_before_call",
            "pass": pass_name,
            "event_id": event_id,
            "call_kind": call_kind,
            "scale_vs_linear": scale,
            "bisection_iteration": iteration,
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
            raise JobWideStop("each event-score evaluation must make two pairing-score calls")
        self.pairing_score_calls += count
        if self.pairing_score_calls > PAIRING_SCORE_CALL_HARD_CAP:
            raise JobWideStop("pairing-score call hard cap exceeded")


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

    def evaluate(
        self,
        delta,
        call_kind: str,
        scale: float,
        iteration: int | None = None,
    ):
        index = self.ledger.authorize(
            self.pass_name, self.event_id, call_kind, scale, iteration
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
        row = {
            "event_score_evaluation_index": index,
            "pairing_score_calls": 2,
            "pass": self.pass_name,
            "event_id": self.event_id,
            "call_kind": call_kind,
            "scale_vs_linear": scale,
            "bisection_iteration": iteration,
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
            "bracket_low_before": None,
            "bracket_high_before": None,
            "bracket_low_after": None,
            "bracket_high_after": None,
            "bracket_update": None,
        }
        self.score_rows.append(row)
        return score, state, row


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


def sign_code(value: float) -> int:
    if value == 0.0:
        return 0
    return 1 if value > 0.0 else -1


def validate_fixed_selection() -> None:
    integrity = json.loads(INDEPENDENT_INTEGRITY.read_text(encoding="utf-8"))
    if (
        integrity.get("status") != "PASS"
        or integrity.get("row_counts", {}).get("event_results") != 115
        or not integrity.get("deterministic_rerun_match")
    ):
        raise JobWideStop("independent linear-audit integrity mismatch")
    saved = pd.read_csv(STAGE_P_SELECTION, dtype={"event_id": str})
    if saved.event_id.tolist() != list(EVENTS) or saved.channel.tolist() != [
        CHANNELS[event] for event in EVENTS
    ]:
        raise JobWideStop("candidate-selection manifest mismatch")
    summary = pd.read_csv(INDEPENDENT_SUMMARY, dtype={"event_id": str})
    gates = (
        "covariance_pass",
        "jacobian_pass",
        "branch_pass",
        "electron_direction_pass",
    )
    gate_mask = np.logical_and.reduce(
        [
            summary[column].astype(str).str.lower().eq("true").to_numpy()
            for column in gates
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


def verify_static_audits(contract: dict) -> None:
    if not RUNTIME_AUDIT.is_file() or not FORBIDDEN_AUDIT.is_file():
        raise JobWideStop("Stage T static audit file is absent")
    if (
        sha256(RUNTIME_AUDIT) != contract.get("runtime_isolation_audit_sha256")
        or sha256(FORBIDDEN_AUDIT) != contract.get("forbidden_reference_audit_sha256")
    ):
        raise JobWideStop("Stage T static audit SHA mismatch")
    runtime = json.loads(RUNTIME_AUDIT.read_text(encoding="utf-8"))
    parsed = {
        item.get("path"): item.get("sha256")
        for item in runtime.get("ast_parsed_files", [])
        if isinstance(item, dict)
    }
    if (
        runtime.get("status") != "PASS"
        or runtime.get("runtime_local_graph")
        != [Path(__file__).name, KERNEL.name]
        or parsed.get(Path(__file__).name) != sha256(Path(__file__).resolve())
        or parsed.get(KERNEL.name) != sha256(KERNEL)
        or runtime.get("prediction_semantic_parse_calls") != 0
        or runtime.get("prediction_binary_sha_reads") != 2
        or runtime.get("dynamic_module_loader_calls") != 0
        or runtime.get("comparison_calls") != 0
        or runtime.get("disallowed_runtime_imports") != []
    ):
        raise JobWideStop("Stage T runtime isolation audit content mismatch")
    forbidden = pd.read_csv(FORBIDDEN_AUDIT, dtype=str)
    required_checks = {
        "prediction JSON semantic parse",
        "prediction text read",
        "prediction and target comparison",
        "Stage C processing",
        "SLSQP or optimizer",
        "alternate direction search",
        "candidate addition or substitution",
        "scale above 256",
        "README write",
        "Stage T runner invocation",
        "exact-ray score evaluation during preparation",
        "target generation during preparation",
    }
    if (
        forbidden.empty
        or set(forbidden.columns)
        != {"role", "check", "method", "match_count", "status", "evidence"}
        or forbidden[["role", "check"]].duplicated().any()
        or not required_checks.issubset(set(forbidden["check"]))
        or not forbidden.status.eq("PASS").all()
        or not pd.to_numeric(forbidden.match_count, errors="coerce").eq(0).all()
    ):
        raise JobWideStop("Stage T forbidden-reference audit content mismatch")


def validate_stage_p_seal() -> None:
    integrity = json.loads(STAGE_P_INTEGRITY.read_text(encoding="utf-8"))
    repeat = json.loads(STAGE_P_REPEAT.read_text(encoding="utf-8"))
    if (
        integrity.get("status") != "PASS"
        or integrity.get("event_score_evaluations") != 20
        or integrity.get("pairing_score_calls") != 40
        or not integrity.get("deterministic_repeat_match")
        or integrity.get("target_semantic_parse_counts", {}).get("prediction") != 0
        or not integrity.get("prediction_artifact_sealed")
        or repeat.get("status") != "PASS"
        or not repeat.get("deterministic_repeat_match")
    ):
        raise JobWideStop("Stage P sealed integrity mismatch")
    actual_prediction_sha = sha256(STAGE_P_PREDICTION)
    if actual_prediction_sha != PREDICTION_SHA256:
        raise JobWideStop("opaque Stage P prediction SHA mismatch")
    sidecar_line = STAGE_P_PREDICTION_SHA.read_text(encoding="utf-8").strip()
    fields = sidecar_line.split("  ", 1)
    if (
        len(fields) != 2
        or fields[0] != PREDICTION_SHA256
        or fields[1] != STAGE_P_PREDICTION.name
        or fields[0] != actual_prediction_sha
    ):
        raise JobWideStop("Stage P prediction SHA sidecar mismatch")


def verify_preflight():
    if sys.argv[1:] != ["--execute-approved"]:
        raise JobWideStop("Stage T is not authorized: required --execute-approved")
    if not APPROVAL.is_file():
        raise JobWideStop("Stage T is not authorized: approval artifact is absent")
    for name in RESULT_FILES:
        if (HERE / name).exists():
            raise JobWideStop(f"refusing to overwrite existing result: {name}")

    manifest = pd.read_csv(MANIFEST, dtype=str)
    required_roles = {
        "stage_t_plan",
        "stage_t_runner",
        "target_free_scoring_kernel",
        "stage_t_contract",
        "stage_t_runtime_isolation_audit",
        "stage_t_forbidden_reference_audit",
        "stage_p_execution_integrity",
        "stage_p_deterministic_repeat",
        "stage_p_prediction_opaque",
        "stage_p_prediction_sha_sidecar",
        "stage_p_candidate_selection",
        "stage_p_input_manifest",
        "stage_p_artifact_manifest",
        "independent_event_summary",
        "independent_execution_integrity",
        "independent_root_input",
        "independent_truth_input",
    }
    if (
        manifest.empty
        or len(manifest) != len(required_roles)
        or manifest.role.duplicated().any()
        or manifest.path.str.lower().duplicated().any()
        or set(manifest.role) != required_roles
    ):
        raise JobWideStop("Stage T input manifest role/path mismatch")
    for row in manifest.itertuples(index=False):
        path = Path(row.path)
        if (
            not path.is_file()
            or path.stat().st_size != int(row.size_bytes)
            or sha256(path) != row.sha256
        ):
            raise JobWideStop(f"Stage T input SHA/size mismatch: {path}")

    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
    if (
        contract.get("status") != "AWAITING_STAGE_T_EXECUTION_APPROVAL"
        or contract.get("stage") != "T_exact_target_generation_precomparison"
        or contract.get("events") != list(EVENTS)
        or contract.get("passes") != list(PASSES)
        or contract.get("prediction_semantic_parse_allowed") is not False
        or contract.get("prediction_opaque_sha_verification_required") is not True
        or contract.get("comparison_allowed") is not False
        or contract.get("stage_c_allowed") is not False
        or contract.get("event_score_hard_cap") != EVENT_SCORE_HARD_CAP
        or contract.get("pairing_score_call_hard_cap") != PAIRING_SCORE_CALL_HARD_CAP
        or contract.get("first_forbidden_event_score_evaluation") != 205
        or contract.get("wall_clock_hard_cap_seconds") != WALL_CAP_SECONDS
        or contract.get("prepared_exact_ray_score_evaluations") != 0
    ):
        raise JobWideStop("Stage T contract mismatch")
    if (
        contract.get("plan_sha256") != sha256(PLAN)
        or contract.get("runner_sha256") != sha256(Path(__file__).resolve())
        or contract.get("kernel_sha256") != sha256(KERNEL)
        or contract.get("stage_p_prediction_sha256") != PREDICTION_SHA256
    ):
        raise JobWideStop("Stage T fixed SHA mismatch")
    verify_static_audits(contract)
    if (
        approval.get("authorization") != "approved"
        or approval.get("job_name") != contract.get("job_name")
        or approval.get("contract_sha256") != sha256(CONTRACT)
        or approval.get("input_manifest_sha256") != sha256(MANIFEST)
        or approval.get("event_score_hard_cap") != EVENT_SCORE_HARD_CAP
        or approval.get("pairing_score_call_hard_cap") != PAIRING_SCORE_CALL_HARD_CAP
        or approval.get("wall_clock_hard_cap_seconds") != WALL_CAP_SECONDS
    ):
        raise JobWideStop("Stage T approval scope mismatch")
    validate_stage_p_seal()
    validate_fixed_selection()
    return contract, sha256(MANIFEST)


def load_two_events():
    rows = kernel.load_root_truth_join(ROOT_INPUT, TRUTH_INPUT, EVENTS)
    _, _, matrices, statuses = kernel.hybrid_covariance(rows, EVENTS)
    if not all(statuses[event]["pass"] for event in EVENTS):
        raise JobWideStop("frozen hybrid covariance admission failed")
    return rows, matrices


def event_na_result(
    pass_name: str,
    event_id: str,
    g0: float,
    dlin: float,
    delta_lin,
    origin: dict,
    reason: str,
    evaluation_count: int,
) -> dict:
    return {
        "pass": pass_name,
        "event_id": event_id,
        "channel": CHANNELS[event_id],
        "status": "NA",
        "reason": reason,
        "g0_gev": g0,
        "d_lin_sigma": dlin,
        "delta_lin": np.asarray(delta_lin, float).tolist(),
        "origin_active_pairs": list(origin["active_pairs"]),
        "origin_selected_mass_minus_mz_signs": list(
            origin["selected_mass_minus_mz_signs"]
        ),
        "event_score_evaluations": evaluation_count,
    }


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
    start_count = ledger.event_counts[pass_name][event_id]
    zero = np.zeros(12)
    g0, origin, origin_row = model.evaluate(zero, "origin", 0.0)
    if not math.isfinite(g0):
        raise JobWideStop(f"{event_id}: non-finite origin score")
    origin_failure = smoothness_failure(origin, origin)
    if origin_failure:
        origin_row["bracket_update"] = "event_NA"
        return event_na_result(
            pass_name, event_id, g0, math.nan, zero, origin, origin_failure, 1
        )
    analytic_g, gradient, active_pairs, gaps = kernel.analytic_state(model, zero)
    if (
        analytic_g != g0
        or tuple(active_pairs) != origin["active_pairs"]
        or any(not math.isfinite(value) or value <= TIE_TOL_GEV for value in gaps)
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
            f"{event_id}: frozen-ray reproduction failed: g0={g0!r}, dlin={dlin!r}"
        )

    low_scale, low_score = 0.0, g0
    high_scale = None
    high_score = None
    for scale in SCALES:
        score, state, row = model.evaluate(scale * delta_lin, "scale_search", scale)
        if not math.isfinite(score):
            raise JobWideStop(f"{event_id}: non-finite score at scale {scale:g}")
        failure = smoothness_failure(state, origin)
        row["bracket_low_before"] = low_scale
        row["bracket_high_before"] = scale
        if failure:
            row["bracket_update"] = "event_NA"
            count = ledger.event_counts[pass_name][event_id] - start_count
            return event_na_result(
                pass_name, event_id, g0, dlin, delta_lin, origin, failure, count
            )
        if sign_code(score) == 0 or sign_code(score) != sign_code(low_score):
            high_scale, high_score = scale, score
            row["bracket_low_after"] = low_scale
            row["bracket_high_after"] = high_scale
            row["bracket_update"] = "first_bracket_established"
            break
        row["bracket_low_after"] = scale
        row["bracket_high_after"] = None
        row["bracket_update"] = "advance_scale_search"
        low_scale, low_score = scale, score

    if high_scale is None:
        count = ledger.event_counts[pass_name][event_id] - start_count
        return event_na_result(
            pass_name,
            event_id,
            g0,
            dlin,
            delta_lin,
            origin,
            "no sign reversal through scale 256",
            count,
        )

    for iteration in range(1, BISECTION_EVALUATIONS + 1):
        midpoint = (low_scale + high_scale) / 2.0
        score, state, row = model.evaluate(
            midpoint * delta_lin, "bisection", midpoint, iteration
        )
        if not math.isfinite(score):
            raise JobWideStop(
                f"{event_id}: non-finite score at bisection iteration {iteration}"
            )
        failure = smoothness_failure(state, origin)
        row["bracket_low_before"] = low_scale
        row["bracket_high_before"] = high_scale
        if failure:
            row["bracket_update"] = "event_NA"
            count = ledger.event_counts[pass_name][event_id] - start_count
            return event_na_result(
                pass_name, event_id, g0, dlin, delta_lin, origin, failure, count
            )
        if sign_code(score) != 0 and sign_code(score) == sign_code(low_score):
            low_scale, low_score = midpoint, score
            row["bracket_update"] = "low_to_mid"
        else:
            high_scale, high_score = midpoint, score
            row["bracket_update"] = "high_to_mid"
        row["bracket_low_after"] = low_scale
        row["bracket_high_after"] = high_scale

    target_scale = (low_scale + high_scale) / 2.0
    endpoint_score, endpoint, endpoint_row = model.evaluate(
        target_scale * delta_lin, "endpoint_audit", target_scale
    )
    if not math.isfinite(endpoint_score):
        raise JobWideStop(f"{event_id}: non-finite endpoint score")
    endpoint_failure = smoothness_failure(endpoint, origin)
    endpoint_row["bracket_low_before"] = low_scale
    endpoint_row["bracket_high_before"] = high_scale
    endpoint_row["bracket_low_after"] = low_scale
    endpoint_row["bracket_high_after"] = high_scale
    endpoint_row["bracket_update"] = "endpoint_audit"
    if endpoint_failure:
        endpoint_row["bracket_update"] = "event_NA"
        count = ledger.event_counts[pass_name][event_id] - start_count
        return event_na_result(
            pass_name,
            event_id,
            g0,
            dlin,
            delta_lin,
            origin,
            endpoint_failure,
            count,
        )
    count = ledger.event_counts[pass_name][event_id] - start_count
    return {
        "pass": pass_name,
        "event_id": event_id,
        "channel": CHANNELS[event_id],
        "status": "TARGETED",
        "reason": None,
        "g0_gev": g0,
        "d_lin_sigma": dlin,
        "delta_lin": delta_lin.tolist(),
        "ray_boundary_scale_vs_linear": target_scale,
        "d_ray_sigma": target_scale * dlin,
        "final_bracket_low_scale": low_scale,
        "final_bracket_high_scale": high_scale,
        "final_bracket_width_scale": high_scale - low_scale,
        "endpoint_g_gev": endpoint_score,
        "origin_active_pairs": list(origin["active_pairs"]),
        "endpoint_active_pairs": list(endpoint["active_pairs"]),
        "origin_internal_gaps_gev": list(origin["internal_gaps_gev"]),
        "endpoint_internal_gaps_gev": list(endpoint["internal_gaps_gev"]),
        "origin_selected_pair_masses_gev": list(origin["selected_pair_masses_gev"]),
        "endpoint_selected_pair_masses_gev": list(endpoint["selected_pair_masses_gev"]),
        "origin_selected_mass_minus_mz_signs": list(
            origin["selected_mass_minus_mz_signs"]
        ),
        "endpoint_selected_mass_minus_mz_signs": list(
            endpoint["selected_mass_minus_mz_signs"]
        ),
        "event_score_evaluations": count,
    }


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
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_artifact_manifest() -> None:
    fixed = [
        "PLAN_STAGE_T.md",
        "run_stage_t_targets.py",
        "stage_p_scoring_kernel.py",
        "stage_t_execution_contract.json",
        "stage_t_input_sha256_manifest.csv",
        "stage_t_runtime_isolation_audit.json",
        "stage_t_forbidden_reference_audit.csv",
        "stage_t_static_preparation_audit.json",
        "stage_t_preparation_sha256.txt",
        "STAGE_T_EXECUTION_APPROVAL.json",
    ]
    names = fixed + [name for name in RESULT_FILES if (HERE / name).is_file()]
    (HERE / "stage_t_artifact_sha256.txt").write_text(
        "\n".join(
            f"{sha256(HERE / name)}  {name}"
            for name in names
            if name != "stage_t_artifact_sha256.txt"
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
    ledger = Ledger(HERE / "stage_t_score_ledger.jsonl", start)
    score_rows: list[dict] = []
    pass_results = {name: [] for name in PASSES}
    repeat_match = False
    target_sealed = False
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
            and ledger.event_counts[PASSES[0]] == ledger.event_counts[PASSES[1]]
        )
        if not repeat_match:
            raise JobWideStop("deterministic Stage T repeat mismatch")
        if (
            ledger.event_score_evaluations > EVENT_SCORE_HARD_CAP
            or ledger.pairing_score_calls != 2 * ledger.event_score_evaluations
        ):
            raise JobWideStop("Stage T score accounting mismatch")
        ledger.check_wall("target artifact sealing")
        payload = {
            "status": "PASS",
            "stage": "T_exact_target_generation_precomparison",
            "prediction_semantic_parse_performed": False,
            "prediction_semantic_parse_counts": 0,
            "prediction_opaque_sha256_verified": PREDICTION_SHA256,
            "fixed_events": list(EVENTS),
            "deterministic_repeat_match": True,
            "event_score_evaluations": ledger.event_score_evaluations,
            "pairing_score_calls": ledger.pairing_score_calls,
            "targets": pass_results[PASSES[0]],
        }
        target = HERE / "exact_ray_targets_precomparison.json"
        target.write_text(
            json.dumps(json_ready(payload), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        target_sha = sha256(target)
        (HERE / "exact_ray_targets_precomparison.sha256").write_text(
            f"{target_sha}  {target.name}\n", encoding="utf-8"
        )
        target_sealed = True
    except Exception as exc:
        failure_reason = f"{type(exc).__name__}: {exc}"
    finally:
        if score_rows:
            write_csv(HERE / "stage_t_ray_scores.csv", score_rows)
        repeat_payload = {
            "status": "PASS" if repeat_match else "FAIL",
            "deterministic_repeat_match": repeat_match,
            "pass_event_score_counts": ledger.pass_counts,
            "pass_event_detail_counts": ledger.event_counts,
            "event_score_evaluations": ledger.event_score_evaluations,
            "pairing_score_calls": ledger.pairing_score_calls,
        }
        (HERE / "stage_t_deterministic_repeat.json").write_text(
            json.dumps(repeat_payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        try:
            ledger.check_wall("integrity and artifact sealing")
        except Exception as exc:
            if failure_reason is None:
                failure_reason = f"{type(exc).__name__}: {exc}"
        integrity_ok = (
            failure_reason is None
            and repeat_match
            and target_sealed
            and ledger.event_score_evaluations <= EVENT_SCORE_HARD_CAP
            and ledger.pairing_score_calls == 2 * ledger.event_score_evaluations
        )
        integrity = {
            "status": "PASS" if integrity_ok else "FAIL",
            "failure_reason": failure_reason,
            "stage": "T_exact_target_generation_precomparison",
            "event_score_evaluations": ledger.event_score_evaluations,
            "event_score_hard_cap": EVENT_SCORE_HARD_CAP,
            "pairing_score_calls": ledger.pairing_score_calls,
            "pairing_score_call_hard_cap": PAIRING_SCORE_CALL_HARD_CAP,
            "first_forbidden_event_score_evaluation": 205,
            "evaluation_205_started": ledger.event_score_evaluations
            > EVENT_SCORE_HARD_CAP,
            "wall_clock_seconds": time.perf_counter() - start,
            "wall_clock_hard_cap_seconds": WALL_CAP_SECONDS,
            "deterministic_repeat_match": repeat_match,
            "target_artifact_sealed": target_sealed,
            "prediction_semantic_parse_performed": False,
            "prediction_semantic_parse_counts": 0,
            "input_manifest_sha256": manifest_sha,
        }
        (HERE / "stage_t_execution_integrity.json").write_text(
            json.dumps(json_ready(integrity), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        write_artifact_manifest()
    if failure_reason:
        print(failure_reason, file=sys.stderr)
    return 0 if integrity_ok and failure_reason is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
