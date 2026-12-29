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

PROCESS_START = time.perf_counter()
sys.dont_write_bytecode = True

import numpy as np
import pandas as pd
import scipy
import uproot


HERE = Path(__file__).resolve().parent
FIXED6 = (Path(__file__).resolve().parents[2] / "experiments/5p_fixed6_preflight")
FIXED6_RUNNER = FIXED6 / "run_benchmark.py"
MANIFEST = HERE / "independent_complete_case_115_manifest.csv"
CONTRACT = HERE / "execution_contract.json"
APPROVAL = HERE / "PHASE_B_EXECUTION_APPROVAL.json"
PASS_NAMES = ("fixed_run_1", "deterministic_rerun_2")
EVENT_COUNT = 115
CHANNEL_COUNTS = {"4e": 56, "4mu": 59}
SCORE_CAP = 5750
WALL_CAP_SECONDS = 150.0
FD_STEP = 1e-5
MZ = 91.2
TIE_TOL_GEV = 1e-8
SCORE_ABS_TOL = 1e-10
COMP_ABS_TOL = 1e-5
VECTOR_REL_TOL = 1e-7

ROOT_INPUT = (Path(__file__).resolve().parents[2] / "experiments/5l_independent_availability_replication/independent_replication_1000.root")
TRUTH = (Path(__file__).resolve().parents[2] / "experiments/5l_independent_availability_replication/truth/truth_leptons.csv")
SELECTED_LEPTONS = (Path(__file__).resolve().parents[2] / "experiments/5l_independent_availability_replication/replication/independent_selected_leptons.csv")
PHASE_A0_SUMMARY = HERE / "zero_score_preflight_summary.json"
ORIGINAL_DIRECTION = (Path(__file__).resolve().parents[2] / "experiments/5p_complete_case_91/candidate_gsf_direction_audit.csv")
ORIGINAL_SUMMARY = (Path(__file__).resolve().parents[2] / "experiments/5p_complete_case_91/summary.json")
EXPECTED_FIXED6_SHA = {
    "artifact_sha256.txt": "F839CAF86146D882C81D50C62F40B30937CBB68EB02F34568F128CE73ED6A997",
    "candidate_gsf_direction_audit.csv": "1775F5A38677011BDFAF67B810585041C7270DCE0645E554F49482FB75ED5B00",
    "covariance_audit.csv": "05B01D144A67B2DC33757328E3A68BB9579E0DA4401EE934015017436C6AE377",
    "deterministic_repeat.json": "B2298B0209D719F80A874634B38EC81F8F22197BE9D13343EF10F41166BFE8F6",
    "event_summary.csv": "004698D303571087D97B2C5DD98E00EBDBFC18BA6FB947A622524F98B0B30BEC",
    "EXECUTION_APPROVAL_2026-08-08.md": "90E95F6C2FB676904A31D6117FF83748B307AEBF0161A8E758161AE66E0ED5A6",
    "execution_contract.json": "4F199A4C44AE3CE628D79EFE322C8EFCB4E7422E7FA74745F9A84D609A33EB30",
    "jacobian_audit.csv": "F182C26873CDC2A0AF4BAF76CED1BFF750682FFDCDB2194C7BE162F133688D37",
    "PLAN.md": "3DE78F64CA1D8DE63151762993FC91DCCA7B1642B6B523CBCCA8E9D88975C065",
    "REPORT.md": "19EDFBB7F3D1B2F8D969395E2EB4CD4EC75F15F9E6998011C2EAEDC944530BB2",
    "run_benchmark.py": "EB9ED9678DBA958120B97104275AD0EF0B0258ECCBAA15C9A6DB0C17B5B4B64F",
    "score_ledger.jsonl": "2CBCBD26C86DA9E1BFB8EEF1511DA0D3EC0F5BC759ED4BE43B5502273FC0F12F",
    "selected_events.csv": "58F1D0B179AA17F18403031157D23FDA8B9F9D694719066EFCBE1A85D151924D",
    "stencil_branch_audit.csv": "EA01B3E52320ECA2C4D2561E2110BFB37943F51B49EB6748E459FF3340C62A82",
    "summary.json": "6C64F09F854B894FF36AF39609EBCA1205D28084937894D71BB01A53B1B018E1",
}
RESULT_NAMES = [
    "score_ledger.jsonl", "event_summary_by_pass.csv", "event_results_115.csv",
    "jacobian_audit.csv", "stencil_branch_audit.csv", "covariance_audit.csv",
    "candidate_gsf_direction_audit.csv", "channel_summary.csv",
    "candidate_screening_audit.csv", "local_nonlinear_candidates.csv",
    "transportability_denominator_cascade.csv", "direction_gate_file_comparison.csv",
    "screening_yield_summary.csv",
    "deterministic_rerun.json", "execution_integrity.json", "summary.json",
    "PHASE_B_REPORT.md", "phase_b_artifact_sha256.txt",
]


class JobHardStop(RuntimeError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def finite_or_none(value):
    value = float(value)
    return value if math.isfinite(value) else None


def canonical_value(value):
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(float(value)) else "NA"
    return value


def canonical_row(row, excluded=("pass",)):
    return {key: canonical_value(value) for key, value in row.items() if key not in excluded}


def check_wall_before_call():
    if time.perf_counter() - PROCESS_START >= WALL_CAP_SECONDS:
        raise JobHardStop("wall cap reached before next exact-score call")


class Ledger:
    def __init__(self, path: Path):
        self.path = path
        self.count = 0

    def authorize_and_record(self, context):
        check_wall_before_call()
        next_index = self.count + 1
        if next_index > SCORE_CAP:
            raise JobHardStop("evaluation 5751 rejected before ledger append and score call")
        record = {"evaluation_index": next_index, "status": "recorded_before_call", **context}
        with self.path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.count = next_index


def load_fixed6_module():
    spec = importlib.util.spec_from_file_location("fixed6_reference", FIXED6_RUNNER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def validate_artifact_manifest():
    entries = []
    for line in (FIXED6 / "artifact_sha256.txt").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        actual = sha256(FIXED6 / name)
        entries.append({"name": name, "expected": expected, "actual": actual, "match": actual == expected})
    if len(entries) != 11 or not all(row["match"] for row in entries):
        raise JobHardStop("fixed-six artifact manifest mismatch")
    return entries


def preflight():
    if sys.argv[1:] != ["--execute-approved"]:
        raise JobHardStop("Phase B is not authorized: required --execute-approved")
    if not APPROVAL.is_file():
        raise JobHardStop("Phase B is not authorized: approval artifact is absent")
    for name in RESULT_NAMES:
        if (HERE / name).exists():
            raise JobHardStop(f"forbidden overwrite path: {name}")

    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
    if approval.get("authorization") != "approved" or approval.get("job_name") != contract.get("job_name"):
        raise JobHardStop("Phase B approval artifact is invalid")
    if approval.get("exact_score_evaluations") != SCORE_CAP or approval.get("wall_clock_hard_cap_seconds") != WALL_CAP_SECONDS:
        raise JobHardStop("Phase B approval scope mismatch")

    expected_inputs = {Path(path): expected for path, expected in contract["input_sha256"].items()}
    input_hashes = {str(path): sha256(path) for path in expected_inputs}
    if any(input_hashes[str(path)] != expected for path, expected in expected_inputs.items()):
        raise JobHardStop("input SHA mismatch")

    expected_planning = {Path(path): expected for path, expected in approval["planning_sha256"].items()}
    planning_hashes = {str(path): sha256(path) for path in expected_planning}
    if any(planning_hashes[str(path)] != expected for path, expected in expected_planning.items()):
        raise JobHardStop("planning SHA mismatch")
    fixed6_names = sorted(path.name for path in FIXED6.iterdir() if path.is_file())
    if fixed6_names != sorted(EXPECTED_FIXED6_SHA):
        raise JobHardStop("fixed-six file-set mismatch")
    fixed6_hashes = {name: sha256(FIXED6 / name) for name in fixed6_names}
    if fixed6_hashes != EXPECTED_FIXED6_SHA:
        raise JobHardStop("fixed-six SHA mismatch")
    artifact_entries = validate_artifact_manifest()

    manifest = pd.read_csv(MANIFEST, dtype={"event_id": str})
    if (len(manifest) != EVENT_COUNT or manifest.event_id.nunique() != EVENT_COUNT or
            int((manifest.channel == "4e").sum()) != CHANNEL_COUNTS["4e"] or
            int((manifest.channel == "4mu").sum()) != CHANNEL_COUNTS["4mu"] or
            manifest.execution_order.tolist() != list(range(1, EVENT_COUNT + 1)) or
            manifest.channel.tolist() != (["4e"] * CHANNEL_COUNTS["4e"] + ["4mu"] * CHANNEL_COUNTS["4mu"]) or
            not manifest.availability_status.eq("complete").all()):
        raise JobHardStop("115-event manifest composition mismatch")

    phase_a0 = json.loads(PHASE_A0_SUMMARY.read_text(encoding="utf-8"))
    if (phase_a0.get("status") != "PASS" or phase_a0.get("exact_score_evaluations") != 0 or
            not phase_a0.get("input_artifacts_unchanged") or phase_a0.get("phase_b_pre_jacobian_qc_pass") != 96):
        raise JobHardStop("Phase A0 admission status mismatch")
    return manifest, input_hashes, planning_hashes, fixed6_hashes, artifact_entries, contract, approval


def load_inputs(events):
    truth = pd.read_csv(TRUTH)
    truth["event_id"] = (truth.run.astype(str) + ":" + truth.luminosityBlock.astype(str) + ":" + truth.event.astype(str))
    selected = []
    for event_id in events:
        group = truth[truth.event_id == event_id].sort_values(["reco_type", "reco_index"]).reset_index(drop=True)
        if len(group) != 4:
            raise JobHardStop(f"{event_id}: four-lepton composition mismatch")
        group["lepton_slot"] = np.arange(4)
        selected.append(group)
    selected = pd.concat(selected, ignore_index=True)
    arrays = uproot.open(ROOT_INPUT)["audit/objects"].arrays(library="np")
    root = pd.DataFrame({key: list(value) if value.ndim > 1 else value for key, value in arrays.items()})
    root["event_id"] = (root.run.astype(str) + ":" + root.luminosityBlock.astype(str) + ":" + root.event.astype(str))
    root = root[root.event_id.isin(events)].copy()
    merged = selected.merge(
        root, left_on=["event_id", "reco_type", "reco_index"],
        right_on=["event_id", "object_type", "reco_index"],
        suffixes=("_saved", "_audit"), validate="one_to_one",
    )
    if len(merged) != 460:
        raise JobHardStop(f"expected 460 joined leptons, got {len(merged)}")
    counts = merged.groupby("event_id").size()
    if len(counts) != EVENT_COUNT or not bool((counts == 4).all()):
        raise JobHardStop("per-event four-lepton join mismatch")
    return merged.sort_values(["event_id", "lepton_slot"]).reset_index(drop=True)


def exact_stencils(model, pass_name, event_id):
    zero = np.zeros(12)
    g0, centre_details = model.evaluate(zero, "centre")
    centre_active, centre_gaps = model.base_module.detail_state(centre_details, model)
    finite = np.zeros(12)
    stencil_rows = []
    for coordinate in range(12):
        plus, minus = zero.copy(), zero.copy()
        plus[coordinate] += FD_STEP
        minus[coordinate] -= FD_STEP
        gp, dp = model.evaluate(plus, "central_finite_difference", coordinate, "plus")
        gm, dm = model.evaluate(minus, "central_finite_difference", coordinate, "minus")
        finite[coordinate] = (gp - gm) / (2.0 * FD_STEP)
        for side, score, details in (("plus", gp, dp), ("minus", gm, dm)):
            active, gaps = model.base_module.detail_state(details, model)
            stencil_rows.append({
                "pass": pass_name, "event_id": event_id, "coordinate": coordinate,
                "side": side, "g_gev": score,
                "baseline_active_pair": active[0], "other_active_pair": active[1],
                "baseline_internal_gap_gev": gaps[0], "other_internal_gap_gev": gaps[1],
                "active_pair_switched_from_centre": active != centre_active,
            })
    return g0, centre_active, centre_gaps, finite, stencil_rows


def run_event(fx, base, rows, sigma, covariance_status, direction_status, pass_name, event_id, ledger):
    group = rows[rows.event_id == event_id].sort_values("lepton_slot").reset_index(drop=True)
    model = fx.ScoreModel(base, group, ledger, pass_name, event_id)
    model.base_module = fx
    g0, exact_active, exact_gaps, finite, stencil_rows = exact_stencils(model, pass_name, event_id)
    reasons = list(covariance_status["reasons"])
    analytic_ok = True
    try:
        analytic_g, jacobian, analytic_active, analytic_gaps = fx.analytic_state(base, model, np.zeros(12))
    except Exception as exc:
        analytic_ok = False
        analytic_g, jacobian = math.nan, np.full(12, math.nan)
        analytic_active, analytic_gaps = (-1, -1), (math.nan, math.nan)
        reasons.append(f"analytic Jacobian unavailable: {exc}")
    differences = jacobian - finite
    max_abs = float(np.max(np.abs(differences))) if np.all(np.isfinite(differences)) else math.nan
    relative_l2 = (float(np.linalg.norm(differences) / max(np.linalg.norm(finite), 1e-300))
                   if np.all(np.isfinite(differences)) and np.all(np.isfinite(finite)) else math.nan)
    jacobian_rows = []
    for coordinate in range(12):
        jacobian_rows.append({
            "pass": pass_name, "event_id": event_id, "coordinate": coordinate,
            "lepton_slot": coordinate // 3,
            "coordinate_name": ("delta_lnpt", "delta_eta", "delta_phi")[coordinate % 3],
            "analytic": jacobian[coordinate], "central_finite_difference": finite[coordinate],
            "difference": differences[coordinate], "absolute_difference": abs(differences[coordinate]),
        })
    switches = sum(bool(row["active_pair_switched_from_centre"]) for row in stencil_rows)
    stencil_gap_min = min(
        min(float(row["baseline_internal_gap_gev"]), float(row["other_internal_gap_gev"]))
        for row in stencil_rows
    )
    centre_gap_min = min(exact_gaps)
    variance = float(jacobian @ sigma @ jacobian) if analytic_ok else math.nan
    raw_dlin = abs(analytic_g) / math.sqrt(variance) if math.isfinite(variance) and variance > 0 else math.nan
    score_difference = abs(g0 - analytic_g) if analytic_ok else math.nan
    if analytic_ok and score_difference > SCORE_ABS_TOL:
        reasons.append("analytic/exact centre score mismatch")
    if analytic_ok and exact_active != analytic_active:
        reasons.append("analytic/exact centre active-pair mismatch")
    if switches:
        reasons.append("active-pair stencil switch")
    if centre_gap_min <= TIE_TOL_GEV or stencil_gap_min <= TIE_TOL_GEV:
        reasons.append("internal branch gap at or below tolerance")
    if not math.isfinite(max_abs) or max_abs > COMP_ABS_TOL:
        reasons.append("Jacobian maximum component difference failure")
    if not math.isfinite(relative_l2) or relative_l2 > VECTOR_REL_TOL:
        reasons.append("Jacobian relative L2 difference failure")
    if not math.isfinite(variance) or variance <= 0:
        reasons.append("non-positive or non-finite projected variance")
    if not direction_status["pass"]:
        reasons.extend(direction_status["reasons"])
    covariance_pass = bool(covariance_status["pass"])
    jacobian_pass = bool(analytic_ok and math.isfinite(max_abs) and max_abs <= COMP_ABS_TOL and
                         math.isfinite(relative_l2) and relative_l2 <= VECTOR_REL_TOL and
                         math.isfinite(score_difference) and score_difference <= SCORE_ABS_TOL)
    branch_pass = switches == 0 and centre_gap_min > TIE_TOL_GEV and stencil_gap_min > TIE_TOL_GEV
    direction_pass = bool(direction_status["pass"])
    if not covariance_pass or not analytic_ok or not math.isfinite(raw_dlin):
        status = "NA"
    elif reasons:
        status = "FAIL"
    else:
        status = "PASS"
    summary = {
        "pass": pass_name, "event_id": event_id,
        "channel": "4e" if int(group.iloc[0].reco_type) == 11 else "4mu",
        "status": status, "reason": "; ".join(dict.fromkeys(reasons)),
        "g0_gev": g0, "analytic_g0_gev": analytic_g,
        "analytic_exact_abs_difference_gev": score_difference,
        "hybrid_d_lin_raw": raw_dlin,
        "hybrid_d_lin": raw_dlin if status == "PASS" else math.nan,
        "projected_variance_gev2": variance,
        "baseline_active_pair": exact_active[0], "other_active_pair": exact_active[1],
        "centre_internal_gap_min_gev": centre_gap_min,
        "stencil_internal_gap_min_gev": stencil_gap_min,
        "active_pair_stencil_switch_count": switches,
        "jacobian_max_component_abs_difference": max_abs,
        "jacobian_relative_l2_difference": relative_l2,
        "covariance_pass": covariance_pass, "jacobian_pass": jacobian_pass,
        "branch_pass": branch_pass, "electron_direction_pass": direction_pass,
        "exact_score_evaluations": 25,
    }
    return summary, jacobian_rows, stencil_rows


def make_event_results(manifest, per_pass):
    results, match_rows = [], []
    first_by_id = {row["event_id"]: row for row in per_pass[PASS_NAMES[0]]}
    second_by_id = {row["event_id"]: row for row in per_pass[PASS_NAMES[1]]}
    manifest_by_id = manifest.set_index("event_id")
    for event_id in manifest.event_id:
        first, second = first_by_id[event_id], second_by_id[event_id]
        match = canonical_row(first) == canonical_row(second)
        match_rows.append({"event_id": event_id, "match": match})
        if first["status"] == "NA" or second["status"] == "NA":
            status = "NA"
        elif first["status"] != "PASS" or second["status"] != "PASS" or not match:
            status = "FAIL"
        else:
            status = "PASS"
        raw = float(first["hybrid_d_lin_raw"])
        accepted = raw if status == "PASS" and math.isfinite(raw) else math.nan
        result = {
            "execution_order": int(manifest_by_id.loc[event_id, "execution_order"]),
            "channel": manifest_by_id.loc[event_id, "channel"], "event_id": event_id,
            "status": status, "fixed_run_1_status": first["status"],
            "deterministic_rerun_2_status": second["status"], "deterministic_rerun_match": match,
            "reason": first["reason"] if first["reason"] else second["reason"],
            "hybrid_d_lin_raw": raw, "hybrid_d_lin": accepted,
            "projected_variance_gev2": first["projected_variance_gev2"],
            "jacobian_max_component_abs_difference": first["jacobian_max_component_abs_difference"],
            "jacobian_relative_l2_difference": first["jacobian_relative_l2_difference"],
            "centre_internal_gap_min_gev": first["centre_internal_gap_min_gev"],
            "stencil_internal_gap_min_gev": first["stencil_internal_gap_min_gev"],
            "active_pair_stencil_switch_count": first["active_pair_stencil_switch_count"],
            "covariance_pass": first["covariance_pass"], "jacobian_pass": first["jacobian_pass"],
            "branch_pass": first["branch_pass"], "electron_direction_pass": first["electron_direction_pass"],
        }
        result["local_nonlinear_candidate"] = bool(status == "PASS" and accepted <= 3.0)
        results.append(result)
    return pd.DataFrame(results).sort_values("execution_order"), match_rows


def summarize_channels(results):
    rows = []
    for channel in ("4e", "4mu"):
        group = results[results.channel == channel]
        accepted = pd.to_numeric(group.hybrid_d_lin, errors="coerce").dropna()
        rows.append({
            "channel": channel, "events": len(group),
            "pass": int((group.status == "PASS").sum()),
            "fail": int((group.status == "FAIL").sum()),
            "na": int((group.status == "NA").sum()),
            "candidates": int(group.local_nonlinear_candidate.sum()),
            "hybrid_d_lin_min": accepted.min() if len(accepted) else math.nan,
            "hybrid_d_lin_median": accepted.median() if len(accepted) else math.nan,
            "hybrid_d_lin_max": accepted.max() if len(accepted) else math.nan,
            "jacobian_max_component_abs_difference_max": pd.to_numeric(group.jacobian_max_component_abs_difference, errors="coerce").max(),
            "stencil_switch_events": int((pd.to_numeric(group.active_pair_stencil_switch_count) > 0).sum()),
            "covariance_failures": int((~group.covariance_pass.astype(bool)).sum()),
            "jacobian_failures": int((~group.jacobian_pass.astype(bool)).sum()),
            "direction_failures": int((~group.electron_direction_pass.astype(bool)).sum()),
        })
    return pd.DataFrame(rows)


def wilson_interval(k, n, z=1.959963984540054):
    if n <= 0:
        return math.nan, math.nan
    p = k / n
    denominator = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denominator
    half_width = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denominator
    return centre - half_width, centre + half_width


def write_fixed_reporting_outputs(results, direction):
    cascade_rows = []
    fixed_counts = {
        "4e": {"eligible": 62, "availability_complete": 56, "availability_NA": 6,
               "direction_PASS": 37, "direction_FAIL": 19},
        "4mu": {"eligible": 59, "availability_complete": 59, "availability_NA": 0,
                 "direction_PASS": 59, "direction_FAIL": 0},
        "total": {"eligible": 121, "availability_complete": 115, "availability_NA": 6,
                  "direction_PASS": 96, "direction_FAIL": 19},
    }
    for channel_name in ("4e", "4mu", "total"):
        group = results if channel_name == "total" else results[results.channel == channel_name]
        final_pass = int((group.status == "PASS").sum())
        final_fail = int((group.status == "FAIL").sum())
        final_na = int((group.status == "NA").sum())
        candidate_count = int(group.local_nonlinear_candidate.sum())
        cascade_rows.append({
            "channel": channel_name,
            **fixed_counts[channel_name],
            "final_hybrid_QC_PASS": final_pass,
            "final_hybrid_QC_FAIL": final_fail,
            "final_hybrid_QC_NA": final_na,
            "d_lin_le_3_candidates": candidate_count,
        })
    cascade = pd.DataFrame(cascade_rows)
    cascade.to_csv(HERE / "transportability_denominator_cascade.csv", index=False)

    original_direction = pd.read_csv(ORIGINAL_DIRECTION, dtype={"event_id": str})
    original_event_pass = original_direction.groupby("event_id")["pass"].all()
    independent_event_pass = direction.groupby("event_id")["pass"].all()
    direction_counts = {
        "original": {
            "events": int(len(original_event_pass)),
            "fail_events": int((~original_event_pass).sum()),
            "fail_leptons": int((~original_direction["pass"].astype(bool)).sum()),
        },
        "independent": {
            "events": 56,
            "fail_events": int((~independent_event_pass).sum()),
            "fail_leptons": int((~direction["pass"].astype(bool)).sum()),
        },
    }
    if direction_counts != {
        "original": {"events": 32, "fail_events": 8, "fail_leptons": 11},
        "independent": {"events": 56, "fail_events": 19, "fail_leptons": 23},
    }:
        raise JobHardStop("direction-gate file comparison count mismatch")
    absolute_difference_pp = (19 / 56 - 8 / 32) * 100.0
    direction_rows = []
    for sample in ("original", "independent"):
        item = direction_counts[sample]
        low, high = wilson_interval(item["fail_events"], item["events"])
        direction_rows.append({
            "sample": sample,
            "primary_comparison_unit": "complete_4e_event",
            "complete_4e_events": item["events"],
            "direction_FAIL_events": item["fail_events"],
            "direction_FAIL_event_rate": item["fail_events"] / item["events"],
            "direction_FAIL_event_rate_percent": 100.0 * item["fail_events"] / item["events"],
            "wilson_95_lower": low,
            "wilson_95_upper": high,
            "direction_FAIL_leptons_descriptive_only": item["fail_leptons"],
            "lepton_count_independent_evidence": False,
            "independent_minus_original_percentage_points": absolute_difference_pp,
        })
    direction_comparison = pd.DataFrame(direction_rows)
    direction_comparison.to_csv(HERE / "direction_gate_file_comparison.csv", index=False)

    original_summary = json.loads(ORIGINAL_SUMMARY.read_text(encoding="utf-8"))
    if (original_summary.get("candidate_count") != 2 or
            original_summary.get("event_status_counts", {}).get("PASS") != 83):
        raise JobHardStop("original screening reference mismatch")
    screening_rows = []
    for sample, channel_name, denominator, candidates in (
        ("independent", "4e", int((results[results.channel == "4e"].status == "PASS").sum()),
         int(results[results.channel == "4e"].local_nonlinear_candidate.sum())),
        ("independent", "4mu", int((results[results.channel == "4mu"].status == "PASS").sum()),
         int(results[results.channel == "4mu"].local_nonlinear_candidate.sum())),
        ("independent", "total", int((results.status == "PASS").sum()),
         int(results.local_nonlinear_candidate.sum())),
        ("original", "4e", 24, 1),
        ("original", "4mu", 59, 1),
        ("original", "total", 83, 2),
    ):
        low, high = wilson_interval(candidates, denominator)
        screening_rows.append({
            "sample": sample,
            "channel": channel_name,
            "final_hybrid_QC_PASS_denominator": denominator,
            "d_lin_le_3_candidate_count": candidates,
            "screening_yield_k_over_n_QC": candidates / denominator if denominator else math.nan,
            "wilson_95_lower": low,
            "wilson_95_upper": high,
            "direction_FAIL_in_denominator": False,
            "comparison_role": "primary_independent_file_result" if sample == "independent" else "descriptive_original_reference",
        })
    screening = pd.DataFrame(screening_rows)
    screening.to_csv(HERE / "screening_yield_summary.csv", index=False)
    return cascade, direction_comparison, screening


def write_report(summary, channel, candidates):
    lines = [
        "# Independent-file 115 complete-case hybrid linear audit", "", "## Job integrity", "",
        f"- Status: **{summary['job_integrity_status']}**",
        f"- Exact-score evaluations: **{summary['exact_score_evaluations']} / 5750**",
        f"- Wall time: **{summary['wall_seconds']:.6f} s / 150 s**",
        f"- Deterministic rerun match: **{summary['deterministic_rerun_match']}**", "",
        "## Channel-separated event QC", "",
        "| channel | n | PASS | FAIL | NA | candidates | d_lin min | median | max |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, row in channel.iterrows():
        lines.append(
            f"| {row.channel} | {int(row.events)} | {int(row['pass'])} | {int(row.fail)} | {int(row.na)} | "
            f"{int(row.candidates)} | {row.hybrid_d_lin_min:.9g} | {row.hybrid_d_lin_median:.9g} | {row.hybrid_d_lin_max:.9g} |"
        )
    lines += ["", "## Fixed-rule nonlinear candidates (selection only)", ""]
    if len(candidates):
        for _, row in candidates.iterrows():
            lines.append(f"- `{row.event_id}` ({row.channel}), hybrid d_lin={row.hybrid_d_lin:.9g}")
    else:
        lines.append("- None")
    lines += [
        "", f"Candidate-count review trigger (0 or >=10): **{summary['candidate_count_review_trigger']}**", "",
        "## Reporting interpretation fixed before execution", "",
        "- The direction-gate file comparison is a secondary, descriptive pipeline-transportability observation.",
        "- The independent 19/56 (33.9%) versus original 8/32 (25.0%) direction-FAIL rates alone do not establish a difference in electron data quality, detector condition, or physics between files.",
        "- The limited interpretation is that the candidate-P4/GSF direction compatibility profile may differ descriptively between the two files.",
        "- Screening-yield denominators are the final hybrid-QC PASS counts. Direction-FAIL events are not entered as zero-candidate events and are not included in those denominators.",
        "- The 23 independent failed-electron rows are reported separately from the 19 failed events; multiple failed electrons in one event are not counted as independent evidence.",
        "- This is a same-dataset/different-file replication, not external validation.",
        "- A significance test of the file difference is not a primary result.", "",
        "No nonlinear optimizer, nonlinear candidate execution, cmsRun, missing-electron imputation, adaptive step, extra direction, fallback, retry, condition change, or outside-manifest event was run.",
    ]
    (HERE / "PHASE_B_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_artifact_manifest():
    artifact_names = [
        "PHASE_B_EXECUTION_APPROVAL.json", "run_independent_hybrid_linear_audit_115.py",
        "score_ledger.jsonl", "event_summary_by_pass.csv", "event_results_115.csv",
        "jacobian_audit.csv", "stencil_branch_audit.csv", "covariance_audit.csv",
        "candidate_gsf_direction_audit.csv", "channel_summary.csv",
        "candidate_screening_audit.csv", "local_nonlinear_candidates.csv",
        "transportability_denominator_cascade.csv", "direction_gate_file_comparison.csv",
        "screening_yield_summary.csv",
        "deterministic_rerun.json", "execution_integrity.json", "summary.json", "PHASE_B_REPORT.md",
    ]
    (HERE / "phase_b_artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(HERE / name)}  {name}" for name in artifact_names) + "\n",
        encoding="utf-8",
    )


def main():
    manifest, input_pre, planning_pre, fixed6_pre, fixed6_artifact_entries, contract, approval = preflight()
    events = manifest.event_id.tolist()
    fx = load_fixed6_module()
    fx.EVENTS = events
    base = fx.load_base()
    rows = load_inputs(events)
    covariance, direction, matrices, _combined_status = fx.covariance_audit(base, rows)
    if len(covariance) != 575 or len(direction) != 224:
        raise JobHardStop("covariance/direction audit composition mismatch")
    if (int(direction["pass"].astype(bool).sum()) != 201 or
            int((~direction["pass"].astype(bool)).sum()) != 23 or
            int((~direction.groupby("event_id")["pass"].all()).sum()) != 19):
        raise JobHardStop("Phase A0 direction audit mismatch")

    # Separate covariance validity from the electron candidate-P4/GSF direction gate
    # from the first saved Phase B row. The reference helper computes identical
    # matrices but historically combined these reasons in one status object.
    covariance_status = {}
    for event_id in events:
        audit = covariance[covariance.event_id == event_id]
        covariance_pass = bool(
            len(audit) == 5
            and audit.symmetric.astype(bool).all()
            and audit.positive_definite.astype(bool).all()
            and np.isfinite(matrices[event_id]).all()
        )
        covariance_status[event_id] = {
            "pass": covariance_pass,
            "reasons": [] if covariance_pass else ["covariance failure"],
        }
    covariance.to_csv(HERE / "covariance_audit.csv", index=False)
    direction.to_csv(HERE / "candidate_gsf_direction_audit.csv", index=False)
    direction_status = {}
    for event_id in events:
        group = direction[direction.event_id == event_id]
        if manifest.set_index("event_id").loc[event_id, "channel"] == "4e":
            failures = group[~group["pass"].astype(bool)]
            direction_status[event_id] = {
                "pass": len(group) == 4 and failures.empty,
                "reasons": [] if len(group) == 4 and failures.empty else ["electron candidate-GSF direction failure"],
            }
        else:
            direction_status[event_id] = {"pass": True, "reasons": []}

    ledger = Ledger(HERE / "score_ledger.jsonl")
    event_rows, jacobian_rows, stencil_rows = [], [], []
    per_pass = {name: [] for name in PASS_NAMES}
    for pass_name in PASS_NAMES:
        for event_id in events:
            result, jac, stencil = run_event(
                fx, base, rows, matrices[event_id], covariance_status[event_id],
                direction_status[event_id], pass_name, event_id, ledger,
            )
            event_rows.append(result)
            jacobian_rows.extend(jac)
            stencil_rows.extend(stencil)
            per_pass[pass_name].append(result)
    if ledger.count != SCORE_CAP:
        raise JobHardStop(f"expected 5750 evaluations, got {ledger.count}")
    event_by_pass = pd.DataFrame(event_rows)
    jacobian = pd.DataFrame(jacobian_rows)
    stencil = pd.DataFrame(stencil_rows)
    if len(event_by_pass) != 230 or len(jacobian) != 2760 or len(stencil) != 5520:
        raise JobHardStop("fixed output row-count mismatch")
    event_by_pass.to_csv(HERE / "event_summary_by_pass.csv", index=False)
    jacobian.to_csv(HERE / "jacobian_audit.csv", index=False)
    stencil.to_csv(HERE / "stencil_branch_audit.csv", index=False)

    results, repeat_rows = make_event_results(manifest, per_pass)
    results.to_csv(HERE / "event_results_115.csv", index=False)
    repeat_match = all(row["match"] for row in repeat_rows)
    repeat_payload = {
        "description": "deterministic rerun under the identical fixed condition; not independent validation",
        "all_events_match": repeat_match, "events": repeat_rows,
    }
    (HERE / "deterministic_rerun.json").write_text(json.dumps(repeat_payload, indent=2), encoding="utf-8")

    channel = summarize_channels(results)
    channel.to_csv(HERE / "channel_summary.csv", index=False)
    candidates = results[results.local_nonlinear_candidate].copy()
    candidate_columns = [
        "execution_order", "channel", "event_id", "status", "hybrid_d_lin",
        "deterministic_rerun_match",
    ]
    candidates[candidate_columns].to_csv(HERE / "local_nonlinear_candidates.csv", index=False)
    trigger = len(candidates) == 0 or len(candidates) >= 10
    cascade, direction_comparison, screening_yield = write_fixed_reporting_outputs(results, direction)
    screening_rows = []
    for channel_name in ("4e", "4mu"):
        group = results[results.channel == channel_name]
        direction_group = direction[direction.event_id.isin(group.event_id)]
        screening_rows.append({
            "channel": channel_name, "denominator_complete_cases": len(group),
            "event_qc_pass": int((group.status == "PASS").sum()),
            "candidates_hybrid_d_lin_le_3": int(group.local_nonlinear_candidate.sum()),
            "candidate_count_review_trigger_total": trigger,
            "covariance_failures": int((~group.covariance_pass.astype(bool)).sum()),
            "electron_direction_rows": len(direction_group),
            "electron_direction_failures": int((~direction_group["pass"].astype(bool)).sum()) if len(direction_group) else 0,
            "jacobian_failures": int((~group.jacobian_pass.astype(bool)).sum()),
            "branch_failures": int((~group.branch_pass.astype(bool)).sum()),
            "minimum_centre_internal_gap_gev": pd.to_numeric(group.centre_internal_gap_min_gev, errors="coerce").min(),
            "minimum_stencil_internal_gap_gev": pd.to_numeric(group.stencil_internal_gap_min_gev, errors="coerce").min(),
        })
    pd.DataFrame(screening_rows).to_csv(HERE / "candidate_screening_audit.csv", index=False)

    planning_post = {path: sha256(Path(path)) for path in planning_pre}
    fixed6_post_names = sorted(path.name for path in FIXED6.iterdir() if path.is_file())
    fixed6_post = {name: sha256(FIXED6 / name) for name in fixed6_post_names}
    input_post = {path: sha256(Path(path)) for path in input_pre}
    ledger_records = [json.loads(line) for line in (HERE / "score_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    ledger_indices = [row["evaluation_index"] for row in ledger_records]
    ledger_integrity = (
        len(ledger_records) == 5750 and ledger_indices == list(range(1, 5751)) and
        all(row["status"] == "recorded_before_call" for row in ledger_records)
    )
    per_pass_counts = pd.Series([row["pass"] for row in ledger_records]).value_counts().to_dict()
    event_pass_counts = pd.DataFrame(ledger_records).groupby(["pass", "event_id"]).size()
    fixed_counts = per_pass_counts == {PASS_NAMES[0]: 2875, PASS_NAMES[1]: 2875} and bool((event_pass_counts == 25).all()) and len(event_pass_counts) == 230
    elapsed = time.perf_counter() - PROCESS_START
    sha_match = planning_post == planning_pre and fixed6_post == fixed6_pre and input_post == input_pre
    row_counts = {
        "score_ledger": len(ledger_records), "event_summary_by_pass": len(event_by_pass),
        "event_results": len(results), "jacobian_audit": len(jacobian),
        "stencil_branch_audit": len(stencil), "covariance_audit": len(covariance),
        "candidate_gsf_direction_audit": len(direction), "channel_summary": len(channel),
        "candidate_screening_audit": 2, "local_nonlinear_candidates": len(candidates),
        "transportability_denominator_cascade": len(cascade),
        "direction_gate_file_comparison": len(direction_comparison),
        "screening_yield_summary": len(screening_yield),
    }
    reporting_rows_ok = len(cascade) == 3 and len(direction_comparison) == 2 and len(screening_yield) == 6
    cascade_denominator_conservation = bool((
        cascade["availability_complete"]
        == cascade["final_hybrid_QC_PASS"]
        + cascade["final_hybrid_QC_FAIL"]
        + cascade["final_hybrid_QC_NA"]
    ).all())
    cascade_candidates_subset_of_pass = bool((
        cascade["d_lin_le_3_candidates"] <= cascade["final_hybrid_QC_PASS"]
    ).all())
    cascade_integrity_ok = cascade_denominator_conservation and cascade_candidates_subset_of_pass
    integrity_ok = (
        ledger_integrity and fixed_counts and repeat_match and sha_match
        and reporting_rows_ok and cascade_integrity_ok and elapsed <= WALL_CAP_SECONDS
    )
    integrity = {
        "status": "PASS" if integrity_ok else "FAIL",
        "exact_score_evaluations": ledger.count, "effective_score_cap": SCORE_CAP,
        "evaluation_5751_started": False, "ledger_contiguous_1_to_5750": ledger_integrity,
        "per_pass_counts": per_pass_counts, "all_event_pass_counts_equal_25": fixed_counts,
        "wall_seconds": elapsed, "wall_cap_seconds": WALL_CAP_SECONDS,
        "deterministic_rerun_match": repeat_match, "manifest_events": 115,
        "manifest_outside_events": 0, "forbidden_paths_entered": [],
        "planning_sha_unchanged": planning_post == planning_pre,
        "fixed6_file_set_and_sha_unchanged": fixed6_post == fixed6_pre,
        "input_sha_unchanged": input_post == input_pre,
        "fixed6_artifact_manifest_entries": fixed6_artifact_entries,
        "availability_and_direction_classified_separately_from_first_pass": True,
        "phase_b_approval_sha256": sha256(APPROVAL),
        "row_counts": row_counts,
        "fixed_reporting_output_rows_match": reporting_rows_ok,
        "transportability_denominator_conservation_by_channel_and_total": cascade_denominator_conservation,
        "transportability_candidates_subset_of_final_hybrid_QC_PASS_by_channel_and_total": cascade_candidates_subset_of_pass,
        "transportability_denominator_cascade_integrity": "PASS" if cascade_integrity_ok else "FAIL",
    }
    (HERE / "execution_integrity.json").write_text(json.dumps(integrity, indent=2, sort_keys=True), encoding="utf-8")
    status_counts = results.status.value_counts().to_dict()
    summary = {
        "job_integrity_status": integrity["status"],
        "exact_score_evaluations": ledger.count, "wall_seconds": elapsed,
        "event_status_counts": {key: int(status_counts.get(key, 0)) for key in ("PASS", "FAIL", "NA")},
        "channel_summary": channel.to_dict(orient="records"),
        "deterministic_rerun_match": repeat_match,
        "candidate_count": len(candidates), "candidate_event_ids": candidates.event_id.tolist(),
        "candidate_count_review_trigger": trigger,
        "candidate_rule": "both passes QC PASS AND event repeat match AND finite hybrid d_lin <= 3",
        "nonlinear_execution_performed": False,
        "cmsrun_execution_performed": False,
        "pt_only_ranking_required": False,
        "sha_audit_pass": sha_match,
        "runtime": {"python": sys.version, "platform": platform.platform(),
                    "numpy": np.__version__, "pandas": pd.__version__,
                    "scipy": scipy.__version__, "uproot": uproot.__version__},
    }
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    write_report(summary, channel, candidates)
    write_artifact_manifest()
    print(json.dumps({
        "job_integrity_status": summary["job_integrity_status"],
        "exact_score_evaluations": ledger.count, "wall_seconds": elapsed,
        "event_status_counts": summary["event_status_counts"],
        "deterministic_rerun_match": repeat_match,
        "candidate_count": len(candidates), "candidate_event_ids": candidates.event_id.tolist(),
        "candidate_count_review_trigger": trigger, "sha_audit_pass": sha_match,
    }, indent=2))


if __name__ == "__main__":
    main()
