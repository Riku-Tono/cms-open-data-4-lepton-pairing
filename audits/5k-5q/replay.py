"""Rerun the offline postprocessors for sections 5k through 5n in temporary folders."""

from __future__ import annotations

import csv
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
EXPERIMENTS = ROOT / "experiments"


def check_csv(expected: Path, actual: Path) -> None:
    with expected.open(encoding="utf-8-sig", newline="") as ref, actual.open(encoding="utf-8-sig", newline="") as out:
        for index, (left, right) in enumerate(zip(csv.reader(ref), csv.reader(out), strict=True), 1):
            if left == right:
                continue
            for column, (a, b) in enumerate(zip(left, right, strict=True), 1):
                if a == b:
                    continue
                if index == 1 or not math.isclose(float(a), float(b), abs_tol=1e-12, rel_tol=1e-10):
                    raise ValueError(f"{expected.name}, row {index}, column {column}: {a} != {b}")


def main() -> None:
    shared = ROOT / "shared_inputs"
    fixed = shared / "fixed_1000_truth"
    gradients = shared / "analytic_gradient_101" / "analytic_vs_finite_difference_101.csv"
    five = EXPERIMENTS / "5k_detector_aware_canary_5"
    avail = EXPERIMENTS / "5l_uncertainty_availability_101"
    pt = EXPERIMENTS / "5l_pt_projection_sensitivity_101"
    independent = EXPERIMENTS / "5l_independent_availability_replication"
    overlap = EXPERIMENTS / "5l_overlap_diagnostic_416"
    ancestry = EXPERIMENTS / "5m_ancestry_audit_42"
    mela = EXPERIMENTS / "5n_mela_interference_101"

    with tempfile.TemporaryDirectory(prefix="pairing-") as temp:
        scratch = Path(temp)
        environment = dict(os.environ, MPLBACKEND="Agg", MPLCONFIGDIR=str(scratch / "mpl"), PYTHONUTF8="1")

        def run(script: Path, reference: Path, **inputs: Path) -> None:
            output = scratch / script.stem
            command = [sys.executable, "-B", str(script), "--output-dir", str(output)]
            for name, path in inputs.items():
                command.extend(["--" + name.replace("_", "-"), str(path)])
            process = subprocess.run(
                command, env=environment, cwd=scratch, capture_output=True, text=True,
                encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            if process.returncode:
                raise RuntimeError(f"{script.name} failed\n{process.stdout}\n{process.stderr}")
            tables = sorted(output.glob("*.csv"))
            if not tables:
                raise RuntimeError(f"No tables returned by {script.name}")
            for path in tables:
                check_csv(reference / path.name, path)
            print(f"PASS {script.name} ({len(tables)} CSV tables)", flush=True)

        run(five / "source/postprocess_canary.py", five,
            input_root=five / "detector_canary_5.root", truth_leptons=fixed / "truth_leptons.csv",
            gradients=gradients, preflight=five / "preflight_audit.json", log=five / "cmsrun.log")
        run(avail / "source/postprocess_audit.py", avail,
            input_root=avail / "uncertainty_availability_audit_101.root", truth_events=fixed / "truth_events.csv",
            truth_leptons=fixed / "truth_leptons.csv", preflight=avail / "preflight_audit.json",
            log=avail / "cmsrun_full_101.log")
        run(pt / "source/run_projection_sensitivity.py", pt,
            leptons=avail / "selected_lepton_availability_404.csv", gradients=gradients)
        run(independent / "source/postprocess_replication.py", independent / "replication",
            input_root=independent / "independent_replication_1000.root",
            truth_events=independent / "truth/truth_events.csv", truth_leptons=independent / "truth/truth_leptons.csv",
            original_events=avail / "event_availability_101.csv", log=independent / "cmsrun_full_1000.log")
        run(overlap / "source/overlap_diagnostic_416.py", overlap,
            original=avail / "selected_electron_p4_audit_168.csv",
            independent=independent / "replication/independent_selected_electrons.csv")
        run(ancestry / "postprocess_42.py", ancestry, root=ancestry / "ancestry_audit_42.root",
            log=ancestry / "cmsrun.log", source_dir=ancestry, failures_csv=ancestry / "failures_42.csv")
        run(mela / "aggregate_results.py", mela, results=mela / "results_101.csv", input=mela / "input_101x4.csv")
    print("OVERALL: PASS")


if __name__ == "__main__":
    main()

