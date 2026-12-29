from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import sys
import time
from pathlib import Path

import pandas as pd


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "5o_detector_aware_3event_benchmark"
PREVIOUS_SCRIPT = PREVIOUS / "run_benchmark.py"
BASE_SNAPSHOT = HERE / "base_run_benchmark_snapshot.py"
LEDGER = HERE / "score_ledger.jsonl"
COMPUTE_SUMMARY = HERE / "compute_summary.json"
TARGET = "1:608:182137"
PHASE_CAP = 502
CUMULATIVE_CAP = 1004
WALL_CAP_SECONDS = 60.0
SLSQP_SCORE_CAP = 400
EXPECTED_PREVIOUS = {
    "artifact_sha256.txt": "DF59F0D37092C9AC1C34D19DC4F1EC190FD739890B79FC28883C4DFB6183A8EF",
    "run_benchmark.py": "5911E653BFBCA1FC55377D6F196CFA806D7B523051DAE149F3A4EFC79DCEC7D4",
    "summary.json": "5EA5427F4A96625664406CB6EFF0025FD0E8E16ED4AECFA9A8B533DAF1A37028",
    "REPORT.md": "A21635D9BD07DAC879491F47841856C4523E3600E5B2972E73BEC77511F4B912",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def snapshot_previous() -> dict:
    result = {}
    for name, expected in EXPECTED_PREVIOUS.items():
        actual = sha256(PREVIOUS / name)
        if actual != expected:
            raise RuntimeError(f"predecessor hash mismatch: {name}")
        result[name] = actual
    result["directory"] = str(PREVIOUS)
    (HERE / "previous_artifact_snapshot.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


def load_base():
    shutil.copy2(PREVIOUS_SCRIPT, BASE_SNAPSHOT)
    spec = importlib.util.spec_from_file_location("cap400_base", BASE_SNAPSHOT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.MAX_OPT_SCORE = SLSQP_SCORE_CAP
    return module


def json_ready(value):
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_ready(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def write_phase(phase: str, gate, comparison, trace, displacements, status: str, reason: str):
    phase_dir = HERE / phase
    phase_dir.mkdir(exist_ok=False)
    payload = {
        "phase": phase,
        "status": status,
        "reason": reason,
        "gate": json_ready(gate),
        "comparison": json_ready(comparison),
    }
    (phase_dir / "raw_result.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    pd.DataFrame(trace).to_csv(phase_dir / "iterative_trace.csv", index=False)
    pd.DataFrame(displacements).to_csv(phase_dir / "coordinate_displacements.csv", index=False)
    return payload


def canonical(payload):
    comparison = dict(payload["comparison"])
    comparison.pop("message", None)
    return {"gate": payload["gate"], "comparison": comparison, "status": payload["status"]}


def main():
    if LEDGER.exists() or COMPUTE_SUMMARY.exists() or (HERE / "formal").exists():
        raise RuntimeError("write-once guard: computation artifacts already exist")
    process_start = time.perf_counter()
    previous_hashes = snapshot_previous()
    base = load_base()
    rows, input_hashes = base.load_inputs()
    audit, covariances, statuses = base.audit_and_covariances(rows)
    target_rows = rows[rows.event_id == TARGET].sort_values("lepton_slot").reset_index(drop=True)
    if len(target_rows) != 4 or not statuses[TARGET]["usable"]:
        raise RuntimeError(f"target input is not usable: {statuses[TARGET]}")

    state = {"phase": "preformal", "phase_calls": 0, "total_calls": 0}
    original_evaluate = base.ScoreModel.evaluate

    def metered_evaluate(self, delta, counted=True):
        if counted:
            elapsed = time.perf_counter() - process_start
            if elapsed >= WALL_CAP_SECONDS:
                raise base.ScoreLimit("shared wall-clock cap reached before score evaluation")
            if state["total_calls"] >= CUMULATIVE_CAP:
                raise base.ScoreLimit("shared cumulative exact-score cap reached")
            if state["phase_calls"] >= PHASE_CAP:
                raise base.ScoreLimit(f"{state['phase']} phase exact-score cap reached")
            state["total_calls"] += 1
            state["phase_calls"] += 1
            record = {
                "global_call": state["total_calls"],
                "phase": state["phase"],
                "phase_call": state["phase_calls"],
                "elapsed_seconds_before_call": elapsed,
            }
            with LEDGER.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, separators=(",", ":")) + "\n")
        return original_evaluate(self, delta, counted=counted)

    base.ScoreModel.evaluate = metered_evaluate

    def run_phase(name: str):
        state["phase"] = name
        state["phase_calls"] = 0
        gate = base.pt_only_gate(target_rows, TARGET)
        if not gate["pass"]:
            return write_phase(name, gate, {}, [], [], "NA", "mandatory pT-only reproduction gate failed")
        try:
            comparison, trace, displacements = base.solve_event(target_rows, covariances[TARGET], TARGET)
            return write_phase(name, gate, comparison, trace, displacements, "success", "accepted")
        except base.SolveFailure as exc:
            comparison = {"event_id": TARGET, "status": "NA", "reason": exc.reason,
                          "total_score_evaluations": exc.score_evaluations, **exc.partial}
            return write_phase(name, gate, comparison, exc.trace, [], "NA", exc.reason)
        except Exception as exc:
            return write_phase(name, gate, {}, [], [], "NA", f"unhandled formal computation failure: {type(exc).__name__}: {exc}")

    formal = run_phase("formal")
    reproduction = None
    repeat_match = None
    if formal["status"] == "success":
        reproduction = run_phase("reproduction")
        repeat_match = reproduction["status"] == "success" and canonical(formal) == canonical(reproduction)

    elapsed = time.perf_counter() - process_start
    status = "formal_failed_NA"
    if formal["status"] == "success":
        status = "success" if repeat_match else "reproduction_failed_or_mismatched"
    summary = {
        "status": status,
        "positioning": "numerical-completion test after the preceding failure; not an independently prespecified confirmation from the beginning",
        "event_id": TARGET,
        "formal": formal,
        "reproduction": reproduction,
        "repeat_match": repeat_match,
        "score_evaluations": {
            "formal": sum(1 for line in LEDGER.read_text(encoding="utf-8").splitlines() if json.loads(line)["phase"] == "formal"),
            "reproduction": sum(1 for line in LEDGER.read_text(encoding="utf-8").splitlines() if json.loads(line)["phase"] == "reproduction"),
            "cumulative": state["total_calls"],
            "phase_cap": PHASE_CAP,
            "cumulative_cap": CUMULATIVE_CAP,
        },
        "wall_seconds": elapsed,
        "wall_cap_seconds": WALL_CAP_SECONDS,
        "slsqp_score_cap": SLSQP_SCORE_CAP,
        "input_sha256": input_hashes,
        "previous_artifact_sha256": previous_hashes,
        "previous_artifacts_modified": False,
        "forbidden_actions": {"analytic_gradient_option": False, "alternate_start": False, "fallback": False,
                              "additional_event": False, "101_event_extension": False, "cmsRun": False,
                              "exact_score_debugging": False},
    }
    COMPUTE_SUMMARY.write_text(json.dumps(json_ready(summary), indent=2), encoding="utf-8")
    print(json.dumps({"status": status, "repeat_match": repeat_match, "score_evaluations": summary["score_evaluations"], "wall_seconds": elapsed}, indent=2))


if __name__ == "__main__":
    main()

