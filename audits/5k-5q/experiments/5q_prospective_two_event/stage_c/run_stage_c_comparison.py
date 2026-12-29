from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
import time
from pathlib import Path


HERE = Path(__file__).resolve().parent
PLAN = HERE / "PLAN_STAGE_C.md"
CONTRACT = HERE / "stage_c_execution_contract.json"
MANIFEST = HERE / "stage_c_input_sha256_manifest.csv"
APPROVAL = HERE / "STAGE_C_EXECUTION_APPROVAL.json"
RUNTIME_AUDIT = HERE / "stage_c_runtime_isolation_audit.json"
FORBIDDEN_AUDIT = HERE / "stage_c_forbidden_reference_audit.csv"

STAGE_P_DIR = (Path(__file__).resolve().parents[3] / "experiments/5q_prospective_two_event/stage_p")
PREDICTION = STAGE_P_DIR / "quadratic_predictions_pretarget.json"
PREDICTION_SIDECAR = STAGE_P_DIR / "quadratic_predictions_pretarget.sha256"
STAGE_P_INTEGRITY = STAGE_P_DIR / "stage_p_execution_integrity.json"
STAGE_P_REPEAT = STAGE_P_DIR / "stage_p_deterministic_repeat.json"
STAGE_P_ARTIFACT_MANIFEST = STAGE_P_DIR / "stage_p_artifact_sha256.txt"

STAGE_T_DIR = (Path(__file__).resolve().parents[3] / "experiments/5q_prospective_two_event/stage_t")
TARGET = STAGE_T_DIR / "exact_ray_targets_precomparison.json"
TARGET_SIDECAR = STAGE_T_DIR / "exact_ray_targets_precomparison.sha256"
STAGE_T_INTEGRITY = STAGE_T_DIR / "stage_t_execution_integrity.json"
STAGE_T_REPEAT = STAGE_T_DIR / "stage_t_deterministic_repeat.json"
STAGE_T_ARTIFACT_MANIFEST = STAGE_T_DIR / "stage_t_artifact_sha256.txt"

EVENTS = ("1:120:35923", "1:120:35961")
CHANNELS = {"1:120:35923": "4e", "1:120:35961": "4mu"}
PREDICTION_SHA256 = "EFF53FB41D60537E75670413DE9DEE25035FB12A20AEE0223ED446AA2AD5A19E"
TARGET_SHA256 = "D96432E5EA11F26E1A4120D359989A6FD8C675DDEA0BB2A675A6916390AD4FA8"
WALL_CAP_SECONDS = 10.0

RESULT_FILES = (
    "stage_c_comparison.json",
    "stage_c_comparison.csv",
    "stage_c_report.md",
    "stage_c_deterministic_repeat.json",
    "stage_c_execution_integrity.json",
    "stage_c_artifact_sha256.txt",
)


class JobWideStop(RuntimeError):
    pass


class ZeroScoreGuard:
    def reject(self, *_args, **_kwargs):
        raise JobWideStop("Stage C forbids every score or evaluator call")


SCORE_GUARD = ZeroScoreGuard()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def check_wall(start_time: float, boundary: str) -> None:
    if time.perf_counter() - start_time >= WALL_CAP_SECONDS:
        raise JobWideStop(f"10-second wall cap reached before {boundary}")


def json_ready(value):
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def parse_sha_sidecar(path: Path, expected_name: str, expected_sha: str) -> None:
    fields = path.read_text(encoding="utf-8").strip().split("  ", 1)
    if len(fields) != 2 or fields[0] != expected_sha or fields[1] != expected_name:
        raise JobWideStop(f"SHA sidecar mismatch: {path}")


def parse_artifact_manifest(path: Path) -> dict[str, str]:
    entries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        fields = line.split("  ", 1)
        if len(fields) != 2 or fields[1] in entries:
            raise JobWideStop(f"artifact manifest format mismatch: {path}")
        entries[fields[1]] = fields[0]
    return entries


def verify_static_audits(contract: dict) -> None:
    if (
        not RUNTIME_AUDIT.is_file()
        or not FORBIDDEN_AUDIT.is_file()
        or sha256(RUNTIME_AUDIT) != contract.get("runtime_isolation_audit_sha256")
        or sha256(FORBIDDEN_AUDIT) != contract.get("forbidden_reference_audit_sha256")
    ):
        raise JobWideStop("Stage C static audit file or SHA mismatch")
    runtime = json.loads(RUNTIME_AUDIT.read_text(encoding="utf-8"))
    parsed = {
        item.get("path"): item.get("sha256")
        for item in runtime.get("ast_parsed_files", [])
        if isinstance(item, dict)
    }
    if (
        runtime.get("status") != "PASS"
        or runtime.get("runtime_local_graph") != [Path(__file__).name]
        or parsed.get(Path(__file__).name) != sha256(Path(__file__).resolve())
        or runtime.get("prediction_semantic_reads") != 1
        or runtime.get("target_semantic_reads") != 1
        or runtime.get("exact_score_evaluator_calls") != 0
        or runtime.get("pairing_score_calls") != 0
        or runtime.get("root_reads") != 0
        or runtime.get("truth_csv_reads") != 0
        or runtime.get("scoring_kernel_imports") != 0
        or runtime.get("disallowed_runtime_imports") != []
    ):
        raise JobWideStop("Stage C runtime isolation audit content mismatch")
    forbidden = []
    with FORBIDDEN_AUDIT.open(encoding="utf-8", newline="") as stream:
        forbidden = list(csv.DictReader(stream))
    required = {
        "score or evaluator call",
        "pairing-score call",
        "ROOT read",
        "truth CSV read",
        "scoring kernel import",
        "ray reconstruction",
        "bisection",
        "optimizer",
        "target regeneration",
        "prediction regeneration",
        "additional metric",
        "README write",
        "joint semantic read during preparation",
        "Stage C runner invocation during preparation",
    }
    if (
        not forbidden
        or set(forbidden[0])
        != {"role", "check", "method", "match_count", "status", "evidence"}
        or len({(row["role"], row["check"]) for row in forbidden}) != len(forbidden)
        or not required.issubset({row["check"] for row in forbidden})
        or any(row["status"] != "PASS" or int(row["match_count"]) != 0 for row in forbidden)
    ):
        raise JobWideStop("Stage C forbidden-reference audit content mismatch")


def verify_preflight(start_time: float):
    if sys.argv[1:] != ["--execute-approved"]:
        raise JobWideStop("Stage C is not authorized: required --execute-approved")
    if not APPROVAL.is_file():
        raise JobWideStop("Stage C is not authorized: approval artifact is absent")
    for name in RESULT_FILES:
        if (HERE / name).exists():
            raise JobWideStop(f"refusing to overwrite existing result: {name}")

    manifest_sha = sha256(MANIFEST)
    approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if (
        approval.get("authorization") != "approved"
        or approval.get("job_name") != contract.get("job_name")
        or approval.get("contract_sha256") != sha256(CONTRACT)
        or approval.get("input_manifest_sha256") != manifest_sha
        or approval.get("wall_clock_hard_cap_seconds") != WALL_CAP_SECONDS
    ):
        raise JobWideStop("Stage C approval scope mismatch")
    if (
        contract.get("status") != "AWAITING_STAGE_C_EXECUTION_APPROVAL"
        or contract.get("stage") != "C_zero_score_comparison"
        or contract.get("exact_score_evaluations_allowed") != 0
        or contract.get("pairing_score_calls_allowed") != 0
        or contract.get("prediction_semantic_reads") != 1
        or contract.get("target_semantic_reads") != 1
        or contract.get("root_reads_allowed") != 0
        or contract.get("scoring_kernel_import_allowed") is not False
        or contract.get("target_generation_allowed") is not False
        or contract.get("prediction_generation_allowed") is not False
        or contract.get("additional_metrics_allowed") is not False
        or contract.get("scientific_accuracy_threshold") is not None
        or contract.get("wall_clock_hard_cap_seconds") != WALL_CAP_SECONDS
        or contract.get("prepared_joint_semantic_reads") != 0
        or contract.get("prepared_comparison_calculations") != 0
    ):
        raise JobWideStop("Stage C contract mismatch")
    if (
        contract.get("plan_sha256") != sha256(PLAN)
        or contract.get("runner_sha256") != sha256(Path(__file__).resolve())
        or contract.get("prediction_sha256") != PREDICTION_SHA256
        or contract.get("target_sha256") != TARGET_SHA256
    ):
        raise JobWideStop("Stage C fixed SHA mismatch")
    verify_static_audits(contract)

    required_roles = {
        "stage_c_plan",
        "stage_c_runner",
        "stage_c_contract",
        "stage_c_runtime_isolation_audit",
        "stage_c_forbidden_reference_audit",
        "stage_p_prediction",
        "stage_p_prediction_sidecar",
        "stage_p_execution_integrity",
        "stage_p_deterministic_repeat",
        "stage_p_artifact_manifest",
        "stage_p_input_manifest",
        "stage_p_contract",
        "stage_t_target",
        "stage_t_target_sidecar",
        "stage_t_execution_integrity",
        "stage_t_deterministic_repeat",
        "stage_t_artifact_manifest",
        "stage_t_input_manifest",
        "stage_t_contract",
    }
    with MANIFEST.open(encoding="utf-8", newline="") as stream:
        manifest = list(csv.DictReader(stream))
    if (
        len(manifest) != len(required_roles)
        or len({row["role"] for row in manifest}) != len(manifest)
        or len({row["path"].lower() for row in manifest}) != len(manifest)
        or {row["role"] for row in manifest} != required_roles
    ):
        raise JobWideStop("Stage C input manifest role/path mismatch")
    for row in manifest:
        path = Path(row["path"])
        if (
            not path.is_file()
            or path.stat().st_size != int(row["size_bytes"])
            or sha256(path) != row["sha256"]
        ):
            raise JobWideStop(f"Stage C input SHA/size mismatch: {path}")

    parse_sha_sidecar(PREDICTION_SIDECAR, PREDICTION.name, PREDICTION_SHA256)
    parse_sha_sidecar(TARGET_SIDECAR, TARGET.name, TARGET_SHA256)
    if sha256(PREDICTION) != PREDICTION_SHA256 or sha256(TARGET) != TARGET_SHA256:
        raise JobWideStop("prediction or target binary SHA mismatch")
    stage_p_artifacts = parse_artifact_manifest(STAGE_P_ARTIFACT_MANIFEST)
    stage_t_artifacts = parse_artifact_manifest(STAGE_T_ARTIFACT_MANIFEST)
    if (
        stage_p_artifacts.get(PREDICTION.name) != PREDICTION_SHA256
        or stage_t_artifacts.get(TARGET.name) != TARGET_SHA256
    ):
        raise JobWideStop("cross-stage artifact manifest seal mismatch")

    stage_p_integrity = json.loads(STAGE_P_INTEGRITY.read_text(encoding="utf-8"))
    stage_p_repeat = json.loads(STAGE_P_REPEAT.read_text(encoding="utf-8"))
    stage_t_integrity = json.loads(STAGE_T_INTEGRITY.read_text(encoding="utf-8"))
    stage_t_repeat = json.loads(STAGE_T_REPEAT.read_text(encoding="utf-8"))
    if (
        stage_p_integrity.get("status") != "PASS"
        or not stage_p_integrity.get("deterministic_repeat_match")
        or stage_p_integrity.get("target_semantic_parse_counts", {}).get("prediction") != 0
        or stage_p_repeat.get("status") != "PASS"
        or not stage_p_repeat.get("deterministic_repeat_match")
        or stage_t_integrity.get("status") != "PASS"
        or not stage_t_integrity.get("deterministic_repeat_match")
        or stage_t_integrity.get("prediction_semantic_parse_counts") != 0
        or stage_t_repeat.get("status") != "PASS"
        or not stage_t_repeat.get("deterministic_repeat_match")
    ):
        raise JobWideStop("cross-stage execution integrity mismatch")
    check_wall(start_time, "prediction and target semantic parse")
    return manifest_sha


def parse_numeric_inputs_once(parse_counts: dict[str, int]):
    if parse_counts != {"prediction": 0, "target": 0}:
        raise JobWideStop("numeric input parse count was nonzero before parse")
    prediction = json.loads(PREDICTION.read_text(encoding="utf-8"))
    parse_counts["prediction"] += 1
    target = json.loads(TARGET.read_text(encoding="utf-8"))
    parse_counts["target"] += 1
    if parse_counts != {"prediction": 1, "target": 1}:
        raise JobWideStop("numeric input parse count mismatch")
    return prediction, target


def validate_cross_stage(prediction: dict, target: dict):
    if prediction.get("status") != "PASS" or target.get("status") != "PASS":
        raise JobWideStop("prediction or target top-level status mismatch")
    predicted = prediction.get("predictions", [])
    targeted = target.get("targets", [])
    if len(predicted) != len(EVENTS) or len(targeted) != len(EVENTS):
        raise JobWideStop("cross-stage event count mismatch")
    for index, event_id in enumerate(EVENTS):
        p_row, t_row = predicted[index], targeted[index]
        if (
            p_row.get("event_id") != event_id
            or t_row.get("event_id") != event_id
            or p_row.get("channel") != CHANNELS[event_id]
            or t_row.get("channel") != CHANNELS[event_id]
            or p_row.get("status") != "PREDICTED"
            or t_row.get("status") != "TARGETED"
            or p_row.get("g0_gev") != t_row.get("g0_gev")
            or p_row.get("d_lin_sigma") != t_row.get("d_lin_sigma")
            or p_row.get("delta_lin") != t_row.get("delta_lin")
            or p_row.get("origin_active_pairs") != t_row.get("origin_active_pairs")
        ):
            raise JobWideStop(f"cross-stage fixed-state mismatch: {event_id}")
    return predicted, targeted


def finite_values(values) -> bool:
    return all(isinstance(value, (int, float)) and math.isfinite(float(value)) for value in values)


def compute_event(p_row: dict, t_row: dict) -> dict:
    event_id = p_row["event_id"]
    d_lin = p_row.get("d_lin_sigma")
    d_quad = p_row.get("d_ray_quadratic_sigma")
    d_ray = t_row.get("d_ray_sigma")
    base = {
        "event_id": event_id,
        "channel": p_row["channel"],
        "comparison_status": "COMPARED",
        "na_reason": None,
        "stage_p_event_status": p_row.get("status"),
        "stage_t_event_status": t_row.get("status"),
        "d_lin_sigma": d_lin,
        "d_quad_sigma": d_quad,
        "d_ray_sigma": d_ray,
        "g0_gev": p_row.get("g0_gev"),
        "b_h": p_row.get("b_h_gev_per_sigma2"),
        "b_h_over_2": p_row.get("b_h_over_2_gev_per_sigma2"),
        "delta_b": p_row.get("delta_b_gev_per_sigma2"),
        "b_richardson": p_row.get("b_richardson_gev_per_sigma2"),
        "curvature_stability": p_row.get("curvature_stability"),
        "h_sigma": 0.25,
        "h_over_2_sigma": 0.125,
        "final_bracket_low_scale": t_row.get("final_bracket_low_scale"),
        "final_bracket_high_scale": t_row.get("final_bracket_high_scale"),
        "final_bracket_width_scale": t_row.get("final_bracket_width_scale"),
        "endpoint_g_gev": t_row.get("endpoint_g_gev"),
        "stage_t_event_score_evaluations": t_row.get("event_score_evaluations"),
        "origin_active_pairs": t_row.get("origin_active_pairs"),
        "endpoint_active_pairs": t_row.get("endpoint_active_pairs"),
        "origin_internal_gaps_gev": t_row.get("origin_internal_gaps_gev"),
        "endpoint_internal_gaps_gev": t_row.get("endpoint_internal_gaps_gev"),
        "origin_selected_mass_minus_mz_signs": t_row.get(
            "origin_selected_mass_minus_mz_signs"
        ),
        "endpoint_selected_mass_minus_mz_signs": t_row.get(
            "endpoint_selected_mass_minus_mz_signs"
        ),
        "target_branch_cusp_smoothness_status": "PASS",
        "linear_signed_error_sigma": None,
        "linear_absolute_error_sigma": None,
        "linear_relative_error": None,
        "quadratic_signed_error_sigma": None,
        "quadratic_absolute_error_sigma": None,
        "epsilon_quad": None,
        "epsilon_quad_percent": None,
        "improvement_class": None,
        "absolute_error_ratio": None,
        "predicted_nonlinear_correction_sigma": None,
        "observed_ray_correction_sigma": None,
        "correction_ratio": None,
        "correction_residual_sigma": None,
        "quadratic_bias_direction": None,
    }
    required = [
        d_lin,
        d_quad,
        d_ray,
        base["b_h"],
        base["b_h_over_2"],
        base["delta_b"],
        base["b_richardson"],
        base["curvature_stability"],
        base["final_bracket_low_scale"],
        base["final_bracket_high_scale"],
        base["final_bracket_width_scale"],
        base["endpoint_g_gev"],
    ]
    if not finite_values(required) or float(d_ray) <= 0.0:
        base["comparison_status"] = "NA"
        base["na_reason"] = "non-finite required value or non-positive d_ray"
        return base

    e_lin = d_lin - d_ray
    e_quad = d_quad - d_ray
    abs_lin = abs(e_lin)
    abs_quad = abs(e_quad)
    delta_pred = d_quad - d_lin
    delta_obs = d_ray - d_lin
    base.update(
        {
            "linear_signed_error_sigma": e_lin,
            "linear_absolute_error_sigma": abs_lin,
            "linear_relative_error": e_lin / d_ray,
            "quadratic_signed_error_sigma": e_quad,
            "quadratic_absolute_error_sigma": abs_quad,
            "epsilon_quad": e_quad / d_ray,
            "epsilon_quad_percent": 100.0 * e_quad / d_ray,
            "improvement_class": (
                "IMPROVED"
                if abs_quad < abs_lin
                else "NOT_IMPROVED"
                if abs_quad > abs_lin
                else "TIE"
            ),
            "absolute_error_ratio": None if abs_lin == 0.0 else abs_quad / abs_lin,
            "predicted_nonlinear_correction_sigma": delta_pred,
            "observed_ray_correction_sigma": delta_obs,
            "correction_ratio": None if delta_obs == 0.0 else delta_pred / delta_obs,
            "correction_residual_sigma": delta_pred - delta_obs,
            "quadratic_bias_direction": (
                "OVERPREDICTION"
                if e_quad > 0.0
                else "UNDERPREDICTION"
                if e_quad < 0.0
                else "EXACT"
            ),
        }
    )
    return base


def compute_comparison(predicted: list[dict], targeted: list[dict]):
    rows = [compute_event(predicted[index], targeted[index]) for index in range(len(EVENTS))]
    improved = sum(row["improvement_class"] == "IMPROVED" for row in rows)
    over = sum(row["quadratic_bias_direction"] == "OVERPREDICTION" for row in rows)
    under = sum(row["quadratic_bias_direction"] == "UNDERPREDICTION" for row in rows)
    return {
        "event_order": list(EVENTS),
        "rows": rows,
        "quadratic_improved_count": improved,
        "fixed_event_count": 2,
        "quadratic_overprediction_count": over,
        "quadratic_underprediction_count": under,
    }


def csv_ready(row: dict) -> dict:
    return {
        key: json.dumps(value, separators=(",", ":")) if isinstance(value, (list, dict)) else value
        for key, value in row.items()
    }


def write_report(path: Path, comparison: dict, integrity: dict) -> None:
    rows = comparison["rows"]
    lines = [
        "# Stage C two-event comparison",
        "",
        "## 1. Computational integrity",
        "",
        f"- Execution integrity: **{integrity['status']}**",
        "- Exact-score evaluations: **0**",
        "- Pairing-score calls: **0**",
        "- Prediction semantic reads: **1**",
        "- Target semantic reads: **1**",
        "- Deterministic comparison repeat: **exact match**",
        "",
        "Computational PASS indicates that the fixed SHA, isolation, cross-stage, and deterministic-calculation rules were satisfied. It is not a scientific accuracy verdict.",
        "",
        "## 2. Fixed two-event results",
        "",
        "| event | channel | epsilon_quad | epsilon_quad_percent | linear_abs_error | quadratic_abs_error | improvement |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        def fmt(value):
            return "NA" if value is None else f"{value:.12g}"

        lines.append(
            "| {event_id} | {channel} | {epsilon} | {percent} | {linear} | {quad} | {improve} |".format(
                event_id=row["event_id"],
                channel=row["channel"],
                epsilon=fmt(row["epsilon_quad"]),
                percent=fmt(row["epsilon_quad_percent"]),
                linear=fmt(row["linear_absolute_error_sigma"]),
                quad=fmt(row["quadratic_absolute_error_sigma"]),
                improve=row["improvement_class"] or "NA",
            )
        )
    lines.extend(
        [
            "",
            "## 3. Measured facts",
            "",
            "The primary results are the two event-level signed relative errors shown above.",
            f"Quadratic absolute error was smaller than linear absolute error in {comparison['quadratic_improved_count']} of 2 fixed events.",
            f"Quadratic overpredictions: {comparison['quadratic_overprediction_count']}; underpredictions: {comparison['quadratic_underprediction_count']}.",
            "",
            "## 4. Limited interpretation",
            "",
            "In these two preregistered events, the quadratic prediction showed the recorded signed relative error against the exact-ray target.",
            "This is a descriptive prospective pilot restricted to the two fixed events.",
            "",
            "## 5. Excluded claims",
            "",
            "No population accuracy, generalization performance, universal curvature law, discovery, external validation, correlation, trend, or success-probability estimate is claimed.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def write_artifact_manifest() -> None:
    fixed = [
        "PLAN_STAGE_C.md",
        "run_stage_c_comparison.py",
        "stage_c_execution_contract.json",
        "stage_c_input_sha256_manifest.csv",
        "stage_c_runtime_isolation_audit.json",
        "stage_c_forbidden_reference_audit.csv",
        "stage_c_static_preparation_audit.json",
        "stage_c_preparation_sha256.txt",
        "STAGE_C_EXECUTION_APPROVAL.json",
    ]
    names = fixed + [name for name in RESULT_FILES if (HERE / name).is_file()]
    (HERE / "stage_c_artifact_sha256.txt").write_text(
        "\n".join(
            f"{sha256(HERE / name)}  {name}"
            for name in names
            if name != "stage_c_artifact_sha256.txt"
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    start = time.perf_counter()
    parse_counts = {"prediction": 0, "target": 0}
    try:
        manifest_sha = verify_preflight(start)
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    failure_reason = None
    repeat_match = False
    comparison_sealed = False
    comparison = None
    try:
        prediction, target = parse_numeric_inputs_once(parse_counts)
        predicted, targeted = validate_cross_stage(prediction, target)
        check_wall(start, "comparison calculation")
        first = compute_comparison(predicted, targeted)
        second = compute_comparison(predicted, targeted)
        repeat_match = first == second
        if not repeat_match:
            raise JobWideStop("deterministic comparison repeat mismatch")
        comparison = first
        check_wall(start, "comparison artifact sealing")
        payload = {
            "status": "PASS",
            "stage": "C_zero_score_comparison",
            "prediction_sha256": PREDICTION_SHA256,
            "target_sha256": TARGET_SHA256,
            "prediction_semantic_reads": parse_counts["prediction"],
            "target_semantic_reads": parse_counts["target"],
            "exact_score_evaluations": 0,
            "pairing_score_calls": 0,
            "deterministic_repeat_match": True,
            **comparison,
        }
        (HERE / "stage_c_comparison.json").write_text(
            json.dumps(json_ready(payload), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        with (HERE / "stage_c_comparison.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(comparison["rows"][0]))
            writer.writeheader()
            writer.writerows(csv_ready(row) for row in comparison["rows"])
        comparison_sealed = True
    except Exception as exc:
        failure_reason = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            check_wall(start, "integrity and artifact manifest sealing")
        except Exception as exc:
            if failure_reason is None:
                failure_reason = f"{type(exc).__name__}: {exc}"
        integrity_ok = (
            failure_reason is None
            and repeat_match
            and comparison_sealed
            and parse_counts == {"prediction": 1, "target": 1}
        )
        integrity = {
            "status": "PASS" if integrity_ok else "FAIL",
            "failure_reason": failure_reason,
            "stage": "C_zero_score_comparison",
            "prediction_semantic_reads": parse_counts["prediction"],
            "target_semantic_reads": parse_counts["target"],
            "exact_score_evaluations": 0,
            "pairing_score_calls": 0,
            "root_reads": 0,
            "truth_csv_reads": 0,
            "scoring_kernel_imports": 0,
            "deterministic_repeat_match": repeat_match,
            "comparison_artifact_sealed": comparison_sealed,
            "wall_clock_seconds": time.perf_counter() - start,
            "wall_clock_hard_cap_seconds": WALL_CAP_SECONDS,
            "input_manifest_sha256": manifest_sha,
        }
        (HERE / "stage_c_deterministic_repeat.json").write_text(
            json.dumps(
                {
                    "status": "PASS" if repeat_match else "FAIL",
                    "deterministic_repeat_match": repeat_match,
                    "comparison_rows": 0 if comparison is None else len(comparison["rows"]),
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        (HERE / "stage_c_execution_integrity.json").write_text(
            json.dumps(integrity, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        if comparison is not None:
            write_report(HERE / "stage_c_report.md", comparison, integrity)
        write_artifact_manifest()
    if failure_reason:
        print(failure_reason, file=sys.stderr)
    return 0 if integrity_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
