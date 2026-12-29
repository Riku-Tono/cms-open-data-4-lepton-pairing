#!/usr/bin/env python3
"""Non-destructive SHA-256 and README-claim verifier for the bundled artifacts."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "manifest" / "files_sha256.csv"
failures: list[str] = []
passes: list[str] = []


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def load_json(relative: str):
    return json.loads((ROOT / relative).read_text(encoding="utf-8-sig"))


def rows(relative: str):
    with (ROOT / relative).open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check(name: str, actual, expected) -> None:
    if actual == expected:
        passes.append(f"PASS {name}: {actual!r}")
    else:
        failures.append(f"FAIL {name}: actual={actual!r}, expected={expected!r}")


def close(name: str, actual: float, expected: float, tolerance: float = 1e-9) -> None:
    if math.isclose(float(actual), float(expected), rel_tol=tolerance, abs_tol=tolerance):
        passes.append(f"PASS {name}: {float(actual):.12g}")
    else:
        failures.append(
            f"FAIL {name}: actual={float(actual):.17g}, expected={float(expected):.17g}, tol={tolerance}"
        )


def verify_manifest() -> None:
    if not MANIFEST.exists():
        failures.append(f"FAIL manifest missing: {MANIFEST}")
        return
    manifest_rows = rows("manifest/files_sha256.csv")
    check("manifest has unique paths", len({r["path"] for r in manifest_rows}), len(manifest_rows))
    checked = 0
    for row in manifest_rows:
        path = ROOT / row["path"]
        if not path.resolve().is_relative_to(ROOT):
            failures.append(f"FAIL path outside package: {row['path']}")
            continue
        if not path.is_file():
            failures.append(f"FAIL missing file: {row['path']}")
            continue
        size = path.stat().st_size
        digest = sha256(path)
        if size != int(row["size_bytes"]) or digest != row["sha256"].upper():
            failures.append(
                f"FAIL hash/size {row['path']}: size={size}, sha256={digest}"
            )
        else:
            checked += 1
    check("manifest files verified", checked, len(manifest_rows))


def verify_claims() -> None:
    s5k = load_json("experiments/5k_detector_aware_canary_5/summary.json")
    check("5k selected leptons", s5k["scope"]["selected_leptons"], 20)
    check("5k usable projections", s5k["audits"]["usable_projection_count"], 19)
    metrics5k = rows("experiments/5k_detector_aware_canary_5/pt_projected_event_metrics.csv")
    check("5k event rows", len(metrics5k), 5)
    check(
        "5k usable event rows",
        sum(r.get("all_four_uncertainties_usable", "").lower() == "true" for r in metrics5k),
        4,
    )

    avail = load_json("experiments/5l_uncertainty_availability_101/summary.json")
    check("5l fixed events", avail["scope"]["fixed_events"], 101)
    check("5l selected leptons", avail["scope"]["selected_leptons"], 404)
    check("5l kind2/error0 electrons", avail["electron_results"]["kind2_error0_electrons"], 10)
    check("5l affected 4e events", avail["electron_results"]["kind2_error0_affected_4e_events"], 10)
    check("5l fully available events", avail["overall_results"]["fully_available_events"], 91)

    proj = load_json("experiments/5l_pt_projection_sensitivity_101/summary.json")
    check("5l complete-case 4e", proj["scope"]["official_complete_case_channels"]["4e"], 32)
    check("5l complete-case 4mu", proj["scope"]["official_complete_case_channels"]["4mu"], 59)
    close("5l 4e median z", proj["official_channel_summary"]["4e"]["z_median"], 18.189044516661994)
    close("5l 4mu median z", proj["official_channel_summary"]["4mu"]["z_median"], 35.45523814641541)
    close("5l sensitivity z min", proj["affected_10_sensitivity"]["z_global_min"], 0.1356412644458118)
    close("5l sensitivity z max", proj["affected_10_sensitivity"]["z_global_max"], 36.83755276586016)

    indep = load_json(
        "experiments/5l_independent_availability_replication/replication/summary.json"
    )
    check("5l independent raw events", indep["scope"]["raw_events_processed"], 1000)
    check("5l independent selected electrons", indep["independent"]["selected_electrons"], 248)
    check("5l independent kind2/error0", indep["independent"]["kind2_error0_electrons"], 6)
    check("5l independent affected 4e", indep["independent"]["affected_4e_events"], 6)
    close("5l event Fisher p", indep["comparison"]["event_fisher_exact_two_sided_p"], 0.05826088422376302)

    overlap = load_json("experiments/5l_overlap_diagnostic_416/summary.json")
    check("5l pooled electrons", overlap["counts"]["electrons"], 416)
    check("5l kind1 electrons", overlap["counts"]["kind1"], 400)
    check("5l kind2 electrons", overlap["counts"]["kind2"], 16)
    check("5l exact seed support overlap", overlap["categorical_support"]["exact_seed_support_overlap_between_kind1_and_kind2"], False)
    check("5l pT-ratio central95 inclusion", overlap["continuous_overlap_against_closest_kind1_subgroup_central95"]["candidate_track_pt_ratio"], [10, 16])

    ancestry = load_json("experiments/5m_ancestry_audit_42/summary_42.json")
    check("5m events", ancestry["events"], 42)
    check("5m gen particle rows", ancestry["graph_audit"]["gen_particle_rows"], 28143)
    check("5m relation rows", ancestry["graph_audit"]["relation_rows"], 64840)
    check("5m classification", ancestry["primary_classification"], {"A": 0, "B": 0, "C": 42, "D": 0})
    check("5m revised agreements", ancestry["revised_agreements_all_101"], 59)

    mela = rows("experiments/5n_mela_interference_101/results_101.csv")
    check("5n result rows", len(mela), 101)
    mismatch = [float(r["relative_interference"]) for r in mela if r["classification"] == "mismatched"]
    match = [float(r["relative_interference"]) for r in mela if r["classification"] == "matched"]
    check("5n mismatch count", len(mismatch), 42)
    check("5n match count", len(match), 59)
    close("5n mismatch median", statistics.median(mismatch), 0.04538046074900947)
    close("5n match median", statistics.median(match), 0.10025219946299979)
    comparison = {r["channel"]: r for r in rows("experiments/5n_mela_interference_101/group_comparison.csv")}
    close("5n pooled median difference", comparison["all"]["median_difference_mismatched_minus_matched"], -0.05487173871399032)
    close("5n pooled bootstrap low", comparison["all"]["bootstrap_95_low"], -0.15803577444469988)
    close("5n pooled bootstrap high", comparison["all"]["bootstrap_95_high"], 0.061614810361797764)

    first = load_json("experiments/5o_detector_aware_3event_benchmark/summary.json")
    check("5o initial status", first["status"], "partial_score_cap_violation")
    check("5o initial cap compliance", first["score_cap_compliance"], False)
    result_by_event = {r["event_id"]: r for r in first["results"]}
    close("5o 181002 iterative distance", result_by_event["1:604:181002"]["iterative_distance_sigma"], 0.775346554770587)
    check("5o 181079 remains NA", result_by_event["1:604:181079"]["status"].startswith("NA"), True)

    completion = load_json("experiments/5o_muon_182137_analytic_completion/compute_summary.json")
    check("5o completion status", completion["status"], "success")
    close("5o 182137 iterative distance", completion["formal"]["iterative_distance_sigma"], 1.6133668410056803)
    check("5o completion repeat", completion["repeat_match"], True)
    check("5o completion evaluations", completion["score_evaluations"]["cumulative"], 341)
    check("5o completion evaluation cap", completion["score_evaluations"]["caps"]["cumulative"], 528)

    complete91 = load_json("experiments/5p_complete_case_91/summary.json")
    check("5p PASS", complete91["event_status_counts"]["PASS"], 83)
    check("5p FAIL", complete91["event_status_counts"]["FAIL"], 8)
    check("5p candidate count", complete91["candidate_count"], 2)
    check("5p candidate events", complete91["candidate_event_ids"], ["1:604:181002", "1:608:182137"])
    check("5p nonlinear not run", complete91["nonlinear_execution_performed"], False)

    stage_p = load_json("experiments/5q_prospective_two_event/stage_p/quadratic_predictions_pretarget.json")
    stage_t = load_json("experiments/5q_prospective_two_event/stage_t/exact_ray_targets_precomparison.json")
    stage_c = load_json("experiments/5q_prospective_two_event/stage_c/stage_c_comparison.json")
    exposure = load_json("experiments/5q_prospective_two_event/stage_p/target_exposure_summary.json")
    check("5q target exposure numerical hits", exposure["exact_target_exposure_rows"], 0)
    check("5q candidate-related artifact hits audited", exposure["plain_and_archive_candidate_hit_rows"], 31)
    check("5q fixed event order", stage_c["event_order"], ["1:120:35923", "1:120:35961"])
    check("5q Stage P evaluations", stage_p["event_score_evaluations"], 20)
    check("5q Stage T evaluations", stage_t["event_score_evaluations"], 174)
    check("5q Stage C evaluations", stage_c["exact_score_evaluations"], 0)
    check("5q improved count", stage_c["quadratic_improved_count"], 2)
    check("5q overprediction count", stage_c["quadratic_overprediction_count"], 2)
    check("5q prediction seal", sha256(ROOT / "experiments/5q_prospective_two_event/stage_p/quadratic_predictions_pretarget.json"), "EFF53FB41D60537E75670413DE9DEE25035FB12A20AEE0223ED446AA2AD5A19E")
    check("5q target seal", sha256(ROOT / "experiments/5q_prospective_two_event/stage_t/exact_ray_targets_precomparison.json"), "D96432E5EA11F26E1A4120D359989A6FD8C675DDEA0BB2A675A6916390AD4FA8")
    check("5q comparison seal", sha256(ROOT / "experiments/5q_prospective_two_event/stage_c/stage_c_comparison.json"), "91BF6A0781033AFF2B9BCFD567DFDF48D21242A309B2F4CBF38DF95968C1D17F")


def verify_tables() -> None:
    """Recount saved observations and check the sealed predictions against targets."""
    for table, total, expected in (
        ("5l_uncertainty_availability_101/selected_electron_p4_audit_168.csv", 168, 10),
        ("5l_independent_availability_replication/replication/independent_selected_electrons.csv", 248, 6),
    ):
        electrons = rows("experiments/" + table)
        missing = [
            row for row in electrons
            if float(row["electron_candidate_p4_kind"]) == 2
            and float(row["electron_candidate_p4_error"]) == 0
        ]
        check(f"5l electron rows in {table}", len(electrons), total)
        check(f"5l missing errors in {table}", len(missing), expected)
        check(f"5l affected event count in {table}", len({r["event_id"] for r in missing}), expected)

    ancestry = rows("experiments/5m_ancestry_audit_42/event_label_comparison.csv")
    check("5m event count", len(ancestry), 42)
    check("5m fixed mismatches", sum(r["legacy_pairing"] != r["mass_rule_pairing"] for r in ancestry), 42)
    check("5m unchanged labels", sum(
        r["allmother_raw_pairing"] == r["legacy_pairing"] == r["zcopy_collapsed_pairing"]
        for r in ancestry
    ), 42)
    # Follow compare_runs.py: elapsed wall times differ between the two executions.
    runs = []
    for filename in ("results_101.csv", "results_101_run2.csv"):
        data = rows("experiments/5n_mela_interference_101/" + filename)
        runs.append([{k: v for k, v in row.items() if k != "elapsed_seconds"} for row in data])
    check("5n repeat, all 23 fields excluding time", runs[0] == runs[1], True)

    for directory, size, accepted, screened in (
        ("5p_complete_case_91", 91, 83, ["1:604:181002", "1:608:182137"]),
        ("5q_independent_file_candidate_source", 115, 96, ["1:119:35599"]),
    ):
        table = rows(f"experiments/{directory}/event_results_{size}.csv")
        passed = [r for r in table if r["status"] == "PASS"]
        check(f"{directory} unique events", len({r["event_id"] for r in table}), size)
        check(f"{directory} event rows", len(table), size)
        check(f"{directory} repeat", all(r["deterministic_rerun_match"] == "True" for r in table), True)
        check(f"{directory} QC passes", len(passed), accepted)
        check(f"{directory} candidates", [r["event_id"] for r in passed if float(r["hybrid_d_lin"]) <= 3], screened)

    for directory, filename, index, expected in (
        ("5o_muon_182137_analytic_completion", "score_ledger", "global_call", 341),
        ("5p_fixed6_preflight", "score_ledger", "evaluation_index", 300),
        ("5p_complete_case_91", "score_ledger", "evaluation_index", 4550),
        ("5q_independent_file_candidate_source", "score_ledger", "evaluation_index", 5750),
        ("5q_prospective_two_event/stage_p", "stage_p_score_ledger", "event_score_evaluation_index", 20),
        ("5q_prospective_two_event/stage_t", "stage_t_score_ledger", "event_score_evaluation_index", 174),
    ):
        path = ROOT / "experiments" / directory / (filename + ".jsonl")
        with path.open(encoding="utf-8-sig") as stream:
            indices = [json.loads(line)[index] for line in stream]
        check(f"{directory} ledger count", len(indices), expected)
        check(f"{directory} sequential ledger", indices == list(range(1, expected + 1)), True)

    pilot = "experiments/5q_prospective_two_event/"
    exposure = rows(pilot + "stage_p/target_exposure_inventory.csv")
    check("5q candidate-related rows", len(exposure), 31)
    check("5q no prior target hits", all(r["exact_target_exposure"] == "false" for r in exposure), True)
    predicted = load_json(pilot + "stage_p/quadratic_predictions_pretarget.json")["predictions"]
    targeted = load_json(pilot + "stage_t/exact_ray_targets_precomparison.json")["targets"]
    comparison = load_json(pilot + "stage_c/stage_c_comparison.json")["rows"]
    check("5q input and comparison lengths", (len(predicted), len(targeted), len(comparison)), (2, 2, 2))
    for pre, target, combined in zip(predicted, targeted, comparison):
        name = "5q " + combined["event_id"]
        for key in ("event_id", "channel", "d_lin_sigma", "g0_gev", "origin_active_pairs"):
            check(f"{name} common {key}", pre[key] == target[key] == combined[key], True)
        check(f"{name} frozen ray", pre["delta_lin"] == target["delta_lin"], True)
        dlin = pre["d_lin_sigma"]
        dquad = pre["d_ray_quadratic_sigma"]
        dray = target["d_ray_sigma"]
        check(f"{name} predicted and target values", (dquad, dray),
              (combined["d_quad_sigma"], combined["d_ray_sigma"]))
        close(f"{name} linear absolute error", abs(dlin - dray), combined["linear_absolute_error_sigma"])
        close(f"{name} quadratic absolute error", abs(dquad - dray), combined["quadratic_absolute_error_sigma"])
        close(f"{name} signed relative error", (dquad - dray) / dray, combined["epsilon_quad"])
        check(f"{name} smaller quadratic error", abs(dquad - dray) < abs(dlin - dray), True)
        check(f"{name} overprediction", dquad > dray, True)


def main() -> int:
    verify_manifest()
    if not failures:
        verify_claims()
        verify_tables()
    lines = [
        "CMS four-lepton pairing: saved evidence for sections 5k-5q",
        f"checks passed: {len(passes)}",
        f"checks failed: {len(failures)}",
        "",
        *passes,
    ]
    if failures:
        lines.extend(["", *failures, "", "OVERALL: FAIL"])
    else:
        lines.extend(["", "OVERALL: PASS"])
    text = "\n".join(lines) + "\n"
    print(text, end="")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
