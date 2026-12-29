"""Numerical replay of Stage T from run_stage_t_targets.py in v3.0_5r."""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

import stage_p_scoring_kernel as kernel


INPUTS = Path(__file__).resolve().parent / "inputs"
INDEPENDENT_SUMMARY = INPUTS / "event_summary_by_pass.csv"
INDEPENDENT_INTEGRITY = INPUTS / "independent_execution_integrity.json"
ROOT_INPUT = INPUTS / "independent_replication_1000.root"
TRUTH_INPUT = INPUTS / "truth_leptons.csv"
STAGE_P_SELECTION = INPUTS / "candidate_selection_manifest.csv"

EVENTS = (
    "1:120:35708", "1:122:36379", "1:120:35957", "1:120:35803",
    "1:119:35470", "1:120:35808", "1:119:35590", "1:120:35878",
    "1:120:35766", "1:122:36334", "1:121:36153", "1:120:35872",
    "1:122:36357", "1:121:36234", "1:121:36059", "1:120:35793",
)
CHANNELS = {event: ("4e" if index < 8 else "4mu") for index, event in enumerate(EVENTS)}
EXCLUDED_TARGET_EVENTS = {
    "1:604:181002", "1:608:182137", "1:119:35599",
    "1:120:35923", "1:120:35961",
}
PASSES = ("fixed_run_1", "deterministic_rerun_2")
SCALES = (1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0)
BISECTION_EVALUATIONS = 40
G0_REFERENCE = {
    "1:120:35708": 13.838097218659357,
    "1:122:36379": 14.716553037945438,
    "1:120:35957": 11.615622547609654,
    "1:120:35803": 32.83500437571637,
    "1:119:35470": 25.889307289491384,
    "1:120:35808": 22.82634999032593,
    "1:119:35590": 16.82105166361768,
    "1:120:35878": 44.14877716744073,
    "1:120:35766": 4.8264963441122575,
    "1:122:36334": 15.3549603149781,
    "1:121:36153": 41.9512976608351,
    "1:120:35872": 19.2636529943087,
    "1:122:36357": 9.282530179475522,
    "1:121:36234": 25.80260991830435,
    "1:121:36059": 60.284946784821045,
    "1:120:35793": 9.981905289380734,
}
DLIN_REFERENCE = {
    "1:120:35708": 7.166033170570912,
    "1:122:36379": 9.57717911047607,
    "1:120:35957": 10.76049426267912,
    "1:120:35803": 10.936547528872817,
    "1:119:35470": 12.457759724446623,
    "1:120:35808": 13.140720027271726,
    "1:119:35590": 13.234040414517981,
    "1:120:35878": 13.645839146817398,
    "1:120:35766": 11.03052536076364,
    "1:122:36334": 11.65435862812242,
    "1:121:36153": 13.916481347837024,
    "1:120:35872": 14.571247872601147,
    "1:122:36357": 16.81348628117387,
    "1:121:36234": 17.347301718820596,
    "1:121:36059": 19.67606099726065,
    "1:120:35793": 20.078860661151072,
}
PREDICTION_SHA256 = "C70EBE2D8C8F091592CDE19F3CC00CE7D4C67174BE76A1BB31DF8952A658BD1E"
KERNEL_SHA256 = "857B32BC743A8638692FB01690C33B86C0B52A8D95FBC58172C7EE934B1C2005"
MZ = 91.2
TIE_TOL_GEV = 1e-8
DLIN_ABS_TOL = 5e-12
EVENT_SCORE_HARD_CAP = 1632
PAIRING_SCORE_CALL_HARD_CAP = 3264
WALL_CAP_SECONDS = 3600.0  # Portability allowance used by the original replay.


class JobWideStop(RuntimeError):
    pass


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
            raise JobWideStop(f"Replay wall cap reached before {boundary}")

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
                "event-score evaluation 1633 rejected before ledger append and score call"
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
            "g_sign_code": sign_code(score),
            "exact_zero": score == 0.0,
            "zero_bracket_established": False,
            "zero_endpoint_assignment": None,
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
    selected = []
    for channel in ("4e", "4mu"):
        group = admitted[admitted.channel == channel].sort_values(
            ["hybrid_d_lin", "event_id"], kind="mergesort"
        )
        selected.extend(group.head(8).event_id.astype(str).tolist())
    if selected != list(EVENTS):
        raise JobWideStop("frozen per-channel lowest-eight selection no longer reproduces")


def load_fixed_events():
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
    scale_search_exact_zero_bracket_established: bool = False,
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
        "scale_search_exact_zero_bracket_established": (
            scale_search_exact_zero_bracket_established
        ),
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
    scale_search_exact_zero_bracket_established = False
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
                pass_name,
                event_id,
                g0,
                dlin,
                delta_lin,
                origin,
                failure,
                count,
                scale_search_exact_zero_bracket_established,
            )
        if score == 0.0:
            high_scale, high_score = scale, score
            scale_search_exact_zero_bracket_established = True
            row["zero_bracket_established"] = True
            row["zero_endpoint_assignment"] = "high"
            row["bracket_low_after"] = low_scale
            row["bracket_high_after"] = high_scale
            row["bracket_update"] = "exact_zero_first_bracket_use_as_high"
            break
        if sign_code(score) != sign_code(low_score):
            high_scale, high_score = scale, score
            row["bracket_low_after"] = low_scale
            row["bracket_high_after"] = high_scale
            row["bracket_update"] = "first_sign_change_bracket_established"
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
                pass_name,
                event_id,
                g0,
                dlin,
                delta_lin,
                origin,
                failure,
                count,
                scale_search_exact_zero_bracket_established,
            )
        if score == 0.0:
            high_scale, high_score = midpoint, score
            row["zero_endpoint_assignment"] = "high"
            row["bracket_update"] = "exact_zero_high_to_mid"
        elif sign_code(score) == sign_code(low_score):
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
            scale_search_exact_zero_bracket_established,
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
        "scale_search_exact_zero_bracket_established": (
            scale_search_exact_zero_bracket_established
        ),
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
