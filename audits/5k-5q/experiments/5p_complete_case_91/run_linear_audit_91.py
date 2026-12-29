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
FIXED6 = HERE.parent / "5p_fixed6_preflight"
FIXED6_RUNNER = FIXED6 / "run_benchmark.py"
MANIFEST = HERE / "complete_case_91_manifest.csv"
PASS_NAMES = ("fixed_run_1", "deterministic_rerun_2")
SCORE_CAP = 4550
WALL_CAP_SECONDS = 120.0
FD_STEP = 1e-5
MZ = 91.2
TIE_TOL_GEV = 1e-8
SCORE_ABS_TOL = 1e-10
COMP_ABS_TOL = 1e-5
VECTOR_REL_TOL = 1e-7

RANKING = (Path(__file__).resolve().parents[2] / "experiments/5l_pt_projection_sensitivity_101/official_complete_case_91.csv")
ROOT_INPUT = (Path(__file__).resolve().parents[2] / "experiments/5l_uncertainty_availability_101/uncertainty_availability_audit_101.root")
AVAILABILITY = (Path(__file__).resolve().parents[2] / "experiments/5l_uncertainty_availability_101/selected_lepton_availability_404.csv")
TRUTH = (Path(__file__).resolve().parents[2] / "shared_inputs/fixed_1000_truth/truth_leptons.csv")

EXPECTED_INPUT_SHA = {
    RANKING: "C08627069BAC54304B9987D62309659E175F7AA96A7F0CB5958C3575654FF7A8",
    ROOT_INPUT: "087C01F83E1C5BCB8252BA291840558D0D3D3757A05FF0E4C019686E646B6AB4",
    AVAILABILITY: "18D7C6AEDB904C0D765862C6BDEDE8A06FB87AB4C27F49A4F917B3E19AB0A680",
    TRUTH: "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E",
}
EXPECTED_PLANNING_SHA = {
    HERE / "PLAN.md": "8D55DD60FFB71EE10A3EF9C2B58F123322E047AC33E30B1E51C5668D1DE1349A",
    MANIFEST: "C11EFDCB47DC60B777771D6670C0B2650BE3E14D3EA145BEDEFD0C63F1E6C20C",
    HERE / "execution_contract.json": "AE2D2E5A644843575687E067FC9470609574221FF09101666AD4889418963546",
}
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
    "score_ledger.jsonl", "event_summary_by_pass.csv", "event_results_91.csv",
    "jacobian_audit.csv", "stencil_branch_audit.csv", "covariance_audit.csv",
    "candidate_gsf_direction_audit.csv", "channel_summary.csv",
    "candidate_screening_audit.csv", "local_nonlinear_candidates.csv",
    "deterministic_rerun.json", "execution_integrity.json", "summary.json",
    "REPORT.md", "artifact_sha256.txt",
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
            raise JobHardStop("evaluation 4551 rejected before ledger append and score call")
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
    for name in RESULT_NAMES:
        if (HERE / name).exists():
            raise JobHardStop(f"forbidden overwrite path: {name}")
    input_hashes = {str(path): sha256(path) for path in EXPECTED_INPUT_SHA}
    if any(input_hashes[str(path)] != expected for path, expected in EXPECTED_INPUT_SHA.items()):
        raise JobHardStop("input SHA mismatch")
    planning_hashes = {str(path): sha256(path) for path in EXPECTED_PLANNING_SHA}
    if any(planning_hashes[str(path)] != expected for path, expected in EXPECTED_PLANNING_SHA.items()):
        raise JobHardStop("planning SHA mismatch")
    fixed6_names = sorted(path.name for path in FIXED6.iterdir() if path.is_file())
    if fixed6_names != sorted(EXPECTED_FIXED6_SHA):
        raise JobHardStop("fixed-six file-set mismatch")
    fixed6_hashes = {name: sha256(FIXED6 / name) for name in fixed6_names}
    if fixed6_hashes != EXPECTED_FIXED6_SHA:
        raise JobHardStop("fixed-six SHA mismatch")
    artifact_entries = validate_artifact_manifest()

    manifest = pd.read_csv(MANIFEST, dtype={"event_id": str})
    if (len(manifest) != 91 or manifest.event_id.nunique() != 91 or
            int((manifest.channel == "4e").sum()) != 32 or
            int((manifest.channel == "4mu").sum()) != 59 or
            manifest.execution_order.tolist() != list(range(1, 92))):
        raise JobHardStop("91-event manifest composition mismatch")
    ranking = pd.read_csv(RANKING, dtype={"event_id": str})
    source = []
    for channel in ("4e", "4mu"):
        source.append(ranking[ranking.channel == channel].sort_values("event_id", kind="mergesort"))
    source = pd.concat(source, ignore_index=True)
    columns = [
        ("event_id", "event_id"), ("channel", "channel"),
        ("pt_only_z", "pt_projected_z"),
        ("pt_only_projected_sigma_g_gev", "projected_sigma_g_gev"),
        ("score_margin_gev", "score_margin_gev"), ("side_class", "side_class"),
    ]
    for target, origin in columns:
        if target in ("event_id", "channel", "side_class"):
            equal = manifest[target].tolist() == source[origin].tolist()
        else:
            equal = np.array_equal(manifest[target].to_numpy(float), source[origin].to_numpy(float))
        if not equal:
            raise JobHardStop(f"manifest/source mismatch: {target}")
    return manifest, input_hashes, planning_hashes, fixed6_hashes, artifact_entries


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
    if len(merged) != 364:
        raise JobHardStop(f"expected 364 joined leptons, got {len(merged)}")
    counts = merged.groupby("event_id").size()
    if len(counts) != 91 or not bool((counts == 4).all()):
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
        pt_only = float(manifest_by_id.loc[event_id, "pt_only_z"])
        raw = float(first["hybrid_d_lin_raw"])
        accepted = raw if status == "PASS" and math.isfinite(raw) else math.nan
        signed = accepted - pt_only if math.isfinite(accepted) else math.nan
        result = {
            "execution_order": int(manifest_by_id.loc[event_id, "execution_order"]),
            "channel": manifest_by_id.loc[event_id, "channel"], "event_id": event_id,
            "status": status, "fixed_run_1_status": first["status"],
            "deterministic_rerun_2_status": second["status"], "deterministic_rerun_match": match,
            "reason": first["reason"] if first["reason"] else second["reason"],
            "pt_only_z": pt_only, "hybrid_d_lin_raw": raw,
            "hybrid_d_lin": accepted, "hybrid_minus_pt_only": signed,
            "absolute_hybrid_minus_pt_only": abs(signed) if math.isfinite(signed) else math.nan,
            "relative_hybrid_minus_pt_only": signed / pt_only if math.isfinite(signed) and pt_only > 0 else math.nan,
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
        signed = pd.to_numeric(group.hybrid_minus_pt_only, errors="coerce").dropna()
        rows.append({
            "channel": channel, "events": len(group),
            "pass": int((group.status == "PASS").sum()),
            "fail": int((group.status == "FAIL").sum()),
            "na": int((group.status == "NA").sum()),
            "candidates": int(group.local_nonlinear_candidate.sum()),
            "hybrid_d_lin_min": accepted.min() if len(accepted) else math.nan,
            "hybrid_d_lin_median": accepted.median() if len(accepted) else math.nan,
            "hybrid_d_lin_max": accepted.max() if len(accepted) else math.nan,
            "hybrid_minus_pt_only_median": signed.median() if len(signed) else math.nan,
            "jacobian_max_component_abs_difference_max": pd.to_numeric(group.jacobian_max_component_abs_difference, errors="coerce").max(),
            "stencil_switch_events": int((pd.to_numeric(group.active_pair_stencil_switch_count) > 0).sum()),
            "covariance_failures": int((~group.covariance_pass.astype(bool)).sum()),
            "jacobian_failures": int((~group.jacobian_pass.astype(bool)).sum()),
            "direction_failures": int((~group.electron_direction_pass.astype(bool)).sum()),
        })
    return pd.DataFrame(rows)


def write_report(summary, channel, candidates):
    lines = [
        "# 91 complete-case hybrid linear audit", "", "## Job integrity", "",
        f"- Status: **{summary['job_integrity_status']}**",
        f"- Exact-score evaluations: **{summary['exact_score_evaluations']} / 4550**",
        f"- Wall time: **{summary['wall_seconds']:.6f} s / 120 s**",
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
        "No nonlinear optimizer, nonlinear candidate execution, cmsRun, missing-electron imputation, adaptive step, extra direction, fallback, retry, condition change, or outside-manifest event was run.",
    ]
    (HERE / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_artifact_manifest():
    artifact_names = [
        "EXECUTION_APPROVAL_2026-08-08.md", "run_linear_audit_91.py",
        "score_ledger.jsonl", "event_summary_by_pass.csv", "event_results_91.csv",
        "jacobian_audit.csv", "stencil_branch_audit.csv", "covariance_audit.csv",
        "candidate_gsf_direction_audit.csv", "channel_summary.csv",
        "candidate_screening_audit.csv", "local_nonlinear_candidates.csv",
        "deterministic_rerun.json", "execution_integrity.json", "summary.json", "REPORT.md",
    ]
    (HERE / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(HERE / name)}  {name}" for name in artifact_names) + "\n",
        encoding="utf-8",
    )


def postprocess_existing_direction_classification():
    """Correct only event-level covariance/direction labels; performs zero score calls."""
    manifest = pd.read_csv(MANIFEST, dtype={"event_id": str})
    event_by_pass = pd.read_csv(HERE / "event_summary_by_pass.csv", dtype={"event_id": str})
    covariance = pd.read_csv(HERE / "covariance_audit.csv", dtype={"event_id": str})
    direction = pd.read_csv(HERE / "candidate_gsf_direction_audit.csv", dtype={"event_id": str})
    covariance_by_event = {}
    direction_by_event = {}
    for event_id in manifest.event_id:
        cov = covariance[covariance.event_id == event_id]
        covariance_by_event[event_id] = bool(
            len(cov) == 5 and cov.symmetric.astype(bool).all() and cov.positive_definite.astype(bool).all()
        )
        if manifest.set_index("event_id").loc[event_id, "channel"] == "4e":
            audit = direction[direction.event_id == event_id]
            failed_slots = audit.loc[~audit["pass"].astype(bool), "lepton_slot"].astype(int).tolist()
            direction_by_event[event_id] = (len(audit) == 4 and not failed_slots, failed_slots)
        else:
            direction_by_event[event_id] = (True, [])
    for index, row in event_by_pass.iterrows():
        event_id = row.event_id
        covariance_pass = covariance_by_event[event_id]
        direction_pass, failed_slots = direction_by_event[event_id]
        reasons = [
            item for item in str(row.reason).split("; ")
            if item and item != "nan" and "candidate-GSF direction mismatch" not in item
            and item != "electron candidate-GSF direction failure"
        ]
        if not direction_pass:
            reasons.append("electron candidate-GSF direction failure slots " + ",".join(map(str, failed_slots)))
        raw = float(row.hybrid_d_lin_raw)
        if not covariance_pass or not math.isfinite(raw):
            status = "NA"
        elif reasons:
            status = "FAIL"
        else:
            status = "PASS"
        event_by_pass.at[index, "covariance_pass"] = covariance_pass
        event_by_pass.at[index, "electron_direction_pass"] = direction_pass
        event_by_pass.at[index, "status"] = status
        event_by_pass.at[index, "reason"] = "; ".join(reasons)
        event_by_pass.at[index, "hybrid_d_lin"] = raw if status == "PASS" else math.nan
    event_by_pass.to_csv(HERE / "event_summary_by_pass.csv", index=False)
    per_pass = {
        name: event_by_pass[event_by_pass["pass"] == name].to_dict(orient="records")
        for name in PASS_NAMES
    }
    results, repeat_rows = make_event_results(manifest, per_pass)
    results.to_csv(HERE / "event_results_91.csv", index=False)
    repeat_match = all(row["match"] for row in repeat_rows)
    (HERE / "deterministic_rerun.json").write_text(json.dumps({
        "description": "deterministic rerun under the identical fixed condition; not independent validation",
        "all_events_match": repeat_match, "events": repeat_rows,
    }, indent=2), encoding="utf-8")
    channel = summarize_channels(results)
    channel.to_csv(HERE / "channel_summary.csv", index=False)
    candidates = results[results.local_nonlinear_candidate].copy()
    candidate_columns = [
        "execution_order", "channel", "event_id", "status", "hybrid_d_lin",
        "pt_only_z", "hybrid_minus_pt_only", "deterministic_rerun_match",
    ]
    candidates[candidate_columns].to_csv(HERE / "local_nonlinear_candidates.csv", index=False)
    trigger = len(candidates) == 0 or len(candidates) >= 10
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
    integrity = json.loads((HERE / "execution_integrity.json").read_text(encoding="utf-8"))
    integrity["postprocessing_note"] = (
        "Zero-score correction separated electron direction failures from covariance status; "
        "the raw 4550-call ledger and numerical outputs were not rerun."
    )
    integrity["postprocessing_exact_score_evaluations"] = 0
    (HERE / "execution_integrity.json").write_text(json.dumps(integrity, indent=2, sort_keys=True), encoding="utf-8")
    status_counts = results.status.value_counts().to_dict()
    old_summary = json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
    summary = {
        **old_summary,
        "event_status_counts": {key: int(status_counts.get(key, 0)) for key in ("PASS", "FAIL", "NA")},
        "channel_summary": channel.to_dict(orient="records"),
        "deterministic_rerun_match": repeat_match,
        "candidate_count": len(candidates), "candidate_event_ids": candidates.event_id.tolist(),
        "candidate_count_review_trigger": trigger,
        "postprocessing_exact_score_evaluations": 0,
        "postprocessing_note": "Separated electron direction failures from covariance status; no score rerun.",
    }
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    write_report(summary, channel, candidates)
    write_artifact_manifest()
    print(json.dumps({
        "postprocessing_exact_score_evaluations": 0,
        "event_status_counts": summary["event_status_counts"],
        "candidate_count": len(candidates),
        "deterministic_rerun_match": repeat_match,
    }, indent=2))


def main():
    manifest, input_pre, planning_pre, fixed6_pre, fixed6_artifact_entries = preflight()
    events = manifest.event_id.tolist()
    fx = load_fixed6_module()
    fx.EVENTS = events
    base = fx.load_base()
    rows = load_inputs(events)
    covariance, direction, matrices, covariance_status = fx.covariance_audit(base, rows)
    if len(covariance) != 455 or len(direction) != 128:
        raise JobHardStop("covariance/direction audit composition mismatch")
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
        raise JobHardStop(f"expected 4550 evaluations, got {ledger.count}")
    event_by_pass = pd.DataFrame(event_rows)
    jacobian = pd.DataFrame(jacobian_rows)
    stencil = pd.DataFrame(stencil_rows)
    if len(event_by_pass) != 182 or len(jacobian) != 2184 or len(stencil) != 4368:
        raise JobHardStop("fixed output row-count mismatch")
    event_by_pass.to_csv(HERE / "event_summary_by_pass.csv", index=False)
    jacobian.to_csv(HERE / "jacobian_audit.csv", index=False)
    stencil.to_csv(HERE / "stencil_branch_audit.csv", index=False)

    results, repeat_rows = make_event_results(manifest, per_pass)
    results.to_csv(HERE / "event_results_91.csv", index=False)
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
        "pt_only_z", "hybrid_minus_pt_only", "deterministic_rerun_match",
    ]
    candidates[candidate_columns].to_csv(HERE / "local_nonlinear_candidates.csv", index=False)
    trigger = len(candidates) == 0 or len(candidates) >= 10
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

    planning_post = {str(path): sha256(path) for path in EXPECTED_PLANNING_SHA}
    fixed6_post_names = sorted(path.name for path in FIXED6.iterdir() if path.is_file())
    fixed6_post = {name: sha256(FIXED6 / name) for name in fixed6_post_names}
    input_post = {str(path): sha256(path) for path in EXPECTED_INPUT_SHA}
    ledger_records = [json.loads(line) for line in (HERE / "score_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    ledger_indices = [row["evaluation_index"] for row in ledger_records]
    ledger_integrity = (
        len(ledger_records) == 4550 and ledger_indices == list(range(1, 4551)) and
        all(row["status"] == "recorded_before_call" for row in ledger_records)
    )
    per_pass_counts = pd.Series([row["pass"] for row in ledger_records]).value_counts().to_dict()
    event_pass_counts = pd.DataFrame(ledger_records).groupby(["pass", "event_id"]).size()
    fixed_counts = per_pass_counts == {PASS_NAMES[0]: 2275, PASS_NAMES[1]: 2275} and bool((event_pass_counts == 25).all()) and len(event_pass_counts) == 182
    elapsed = time.perf_counter() - PROCESS_START
    sha_match = planning_post == planning_pre and fixed6_post == fixed6_pre and input_post == input_pre
    row_counts = {
        "score_ledger": len(ledger_records), "event_summary_by_pass": len(event_by_pass),
        "event_results": len(results), "jacobian_audit": len(jacobian),
        "stencil_branch_audit": len(stencil), "covariance_audit": len(covariance),
        "candidate_gsf_direction_audit": len(direction), "channel_summary": len(channel),
        "candidate_screening_audit": 2, "local_nonlinear_candidates": len(candidates),
    }
    integrity_ok = ledger_integrity and fixed_counts and repeat_match and sha_match and elapsed <= WALL_CAP_SECONDS
    integrity = {
        "status": "PASS" if integrity_ok else "FAIL",
        "exact_score_evaluations": ledger.count, "effective_score_cap": SCORE_CAP,
        "evaluation_4551_started": False, "ledger_contiguous_1_to_4550": ledger_integrity,
        "per_pass_counts": per_pass_counts, "all_event_pass_counts_equal_25": fixed_counts,
        "wall_seconds": elapsed, "wall_cap_seconds": WALL_CAP_SECONDS,
        "deterministic_rerun_match": repeat_match, "manifest_events": 91,
        "manifest_outside_events": 0, "forbidden_paths_entered": [],
        "planning_sha_unchanged": planning_post == planning_pre,
        "fixed6_file_set_and_sha_unchanged": fixed6_post == fixed6_pre,
        "input_sha_unchanged": input_post == input_pre,
        "fixed6_artifact_manifest_entries": fixed6_artifact_entries,
        "row_counts": row_counts,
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
    if sys.argv[1:] == ["--postprocess-existing-direction-classification"]:
        postprocess_existing_direction_classification()
    else:
        main()
