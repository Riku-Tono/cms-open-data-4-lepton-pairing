"""Check the recorded fixed-16 comparison or replay it from the ROOT extract."""

import argparse
import csv
import hashlib
import json
import math
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
MANIFEST_SHA256 = "d759f7480acb64915b3465f08308e6bedc72422226bab1483329351cbfd22b96"


def require(test, message):
    if not test:
        raise ValueError(message)


def verify_files():
    manifest = (ROOT / "SHA256SUMS").read_bytes()
    require(hashlib.sha256(manifest).hexdigest() == MANIFEST_SHA256, "SHA256SUMS changed")
    entries = manifest.decode("utf-8").splitlines()
    for line in entries:
        digest, name = line.split("  ", 1)
        actual = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        require(actual == digest, f"SHA-256 mismatch for {name}")
    print(f"Verified {len(entries)} files against the original release digests.")


def compare(actual, expected, where):
    """Use the v3.0_5r replay tolerances only when comparing floating-point values."""
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), f"{where} field names differ")
        for key in expected:
            compare(actual[key], expected[key], f"{where}.{key}")
    elif isinstance(expected, list):
        require(len(actual) == len(expected), f"{where} lengths differ")
        for i, (left, right) in enumerate(zip(actual, expected)):
            compare(left, right, f"{where}[{i}]")
    elif isinstance(expected, float):
        require(math.isclose(actual, expected, rel_tol=2e-12, abs_tol=2e-12),
                f"{where} differs ({actual!r} vs {expected!r})")
    else:
        require(actual == expected, f"{where} differs ({actual!r} vs {expected!r})")


def check_csv(rows, filename):
    with (RESULTS / filename).open(encoding="utf-8-sig", newline="") as source:
        saved = list(csv.DictReader(source))
    require(len(rows) == len(saved), f"{filename} row count changed")
    for i, (row, reference) in enumerate(zip(rows, saved), 1):
        require(row.keys() == reference.keys(), f"{filename} fields changed")
        for key, value in row.items():
            if isinstance(value, float):
                compare(value, float(reference[key]), f"{filename} row {i}.{key}")
            else:
                compare("" if value is None else str(value), reference[key], f"{filename} row {i}.{key}")


def replay(stage, name, evaluations, score_csv, directory):
    stage.validate_fixed_selection()
    rows, matrices = stage.load_fixed_events()
    ledger_path = directory / f"stage_{name}_score_ledger.jsonl"
    ledger = stage.Ledger(ledger_path, time.perf_counter())
    scores = []
    first, second = [
        [stage.run_event(rows, matrices[event], run, event, ledger, scores)
         for event in stage.EVENTS]
        for run in stage.PASSES
    ]
    require(ledger.event_score_evaluations == evaluations, f"Stage {name} score count changed")
    require(ledger.pairing_score_calls == 2 * evaluations, f"Stage {name} pairing count changed")
    require([stage.canonical_result(r) for r in first] == [stage.canonical_result(r) for r in second],
            f"Stage {name} event results differ between passes")
    pass_a, pass_b = (stage.canonical_scores(scores, run) for run in stage.PASSES)
    require(pass_a == pass_b, f"Stage {name} scores differ between passes")
    require(ledger_path.read_bytes() == (RESULTS / ledger_path.name).read_bytes(),
            f"Stage {name} score ledger differs from the recorded sequence")
    check_csv(scores, score_csv)
    print(f"Stage {name.upper()} reproduced {evaluations} event scores and {2 * evaluations} pairing calls.")
    return first


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records-only", action="store_true",
                        help="Verify original files and recompute Stage C from saved JSON using only Python.")
    args = parser.parse_args()
    verify_files()

    if not args.records_only:
        import stage_p
        import stage_t

        with tempfile.TemporaryDirectory(prefix="fixed16_") as tmp:
            predictions = replay(stage_p, "p", 160, "stage_p_curvature_scores.csv", Path(tmp))
            targets = replay(stage_t, "t", 1228, "stage_t_ray_scores.csv", Path(tmp))

    import stage_c

    def read_record(name):
        return json.loads((RESULTS / name).read_text(encoding="utf-8"))

    saved_p, saved_t = stage_c.validate_payloads(
        read_record("quadratic_predictions_pretarget.json"),
        read_record("exact_ray_targets_precomparison.json"),
    )
    if args.records_only:
        print("Using recorded predictions and targets. Stages P and T were skipped.")
        predictions, targets = saved_p, saved_t
    else:
        compare(predictions, saved_p, "Stage P")
        compare(targets, saved_t, "Stage T")

    comparison = stage_c.comparison_pass(predictions, targets)
    require(comparison == stage_c.comparison_pass(predictions, targets), "Stage C repeat differs")
    saved_c = read_record("stage_c_comparison.json")
    for key in ("rows", "summary"):
        compare(comparison[key], saved_c[key], f"Stage C {key}")
    check_csv(comparison["rows"], "stage_c_comparison.csv")
    summary = comparison["summary"]
    paired = [r for r in comparison["rows"] if r["primary_paired"]]
    require(len(paired) == 14 and sum(r["channel"] == "4e" for r in paired) == 8,
            "Paired cohort changed")
    require(all(r["signed_quadratic_residual"] > 0 for r in paired), "Residual sign changed")
    counts = summary["improvement_counts"]
    require(counts == {"IMPROVED": 14, "TIED": 0, "WORSE": 0}, "Improvement counts changed")
    print(f"Stage C compared {len(paired)} of {summary['fixed_event_count']} events "
          f"({summary['na_event_count']} NA), {counts['IMPROVED']} improved, "
          f"median DeltaE = {summary['median_DeltaE']:.10f}.")
    print("RECORD VERIFICATION: PASS" if args.records_only else "PACKAGE VERIFICATION: PASS")


if __name__ == "__main__":
    main()
