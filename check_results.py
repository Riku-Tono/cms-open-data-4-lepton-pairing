"""Recount selected results from archived tables using only Python 3.10+.

No event generation, detector simulation, matrix-element runs or fitting.
For the separate fixed-ray numerical replay see audits/5r/README.md.
"""

import csv
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent
EXPERIMENTS = ROOT / "audits/5k-5q/experiments"


def table(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_toy():
    models = table("toy/outputs/tables/model_metrics.csv")
    (auc,) = [float(r["test_auc"]) for r in models if r["model"] == "random_forest"]
    scan = table("toy/outputs_stage2/tables/scan_seed_results.csv")
    stage2 = [r for r in scan if r["condition"] == "width|m=0.3|w=0.6|r=0"
              and r["mode"] == "conditional"]
    metrics = table("toy/outputs/stage3/tables/seed_mechanism_metrics.csv")
    stage3 = [r for r in metrics if r["model"] == "fixed_width_toy" and float(r["width_ratio"]) == 0.6]
    for rows, n in ((stage2, 5), (stage3, 10)):
        check(len(rows) == len({r["seed"] for r in rows}) == n, f"Expected {n} toy seeds")
    conditional = mean(float(r["auc"]) for r in stage2)
    accuracy = mean(float(r["pairing_accuracy_chi2"]) for r in stage3)
    check(round(auc, 4) == 0.9992, "Stage 1 recorded random-forest AUC changed")
    check(round(conditional, 4) == 0.5189, "Stage 2 mean conditional AUC changed")
    check(round(accuracy, 4) == 0.6831, "Stage 3 mean pairing accuracy changed")
    print(f"Toy: Stage 1 saved AUC {auc:.4f}. At width ratio 0.6, Stage 2 conditional "
          f"AUC {conditional:.4f}, Stage 3 pairing accuracy {accuracy:.4f}.")


def check_pairing():
    rows = table("base/failure_atlas_101/events_101.csv")
    atlas = {r["event_id"]: r for r in rows}
    check(len(rows) == len(atlas) == 101, "Expected 101 distinct atlas events")
    mismatches = {eid for eid, r in atlas.items() if r["chosen_pairing"] != r["truth_pairing"]}
    for eid, row in atlas.items():
        check(row["correct"] == ("0" if eid in mismatches else "1"), f"Inconsistent atlas label for {eid}")
    totals = Counter(r["channel"] for r in rows)
    matches = Counter(r["channel"] for eid, r in atlas.items() if eid not in mismatches)
    check(totals == {"4e": 42, "4mu": 59}, f"Unexpected channel totals {totals}")
    check(matches == {"4e": 26, "4mu": 33}, f"Unexpected agreement counts {matches}")
    print(f"Generator-label agreement: {matches.total()}/{len(rows)} "
          f"(4e {matches['4e']}/{totals['4e']}, 4mu {matches['4mu']}/{totals['4mu']}). "
          f"{len(mismatches)} mismatches.")
    return atlas, mismatches


def check_ancestry(atlas, mismatches):
    rows = table(EXPERIMENTS / "5m_ancestry_audit_42/event_label_comparison.csv")
    events = {f"{r['run']}:{r['luminosityBlock']}:{r['event']}": r for r in rows}
    check(len(events) == len(rows) and events.keys() == mismatches, "5m mismatch cohort changed")
    for eid, row in events.items():
        legacy = atlas[eid]["truth_pairing"]
        check(legacy == row["legacy_pairing"], f"5m legacy label changed for {eid}")
        check(row["mass_rule_pairing"] == atlas[eid]["chosen_pairing"], f"5m rule changed for {eid}")
        check(legacy == row["allmother_raw_pairing"], f"5m all-mother change for {eid}")
        check(legacy == row["zcopy_collapsed_pairing"], f"5m Z-copy change for {eid}")
        check(row["all_four_raw_labels_unique"] == row["all_four_canonical_labels_unique"] == "1",
              f"5m ambiguous ancestry for {eid}")
    print(f"5m: all {len(rows)} mismatches retained their labels after all-mother traversal "
          "and Z-copy collapse. No ambiguous labels.")


def check_interference(atlas, mismatches):
    rows = table(EXPERIMENTS / "5n_mela_interference_101/results_101.csv")
    check(len(rows) == len(atlas) and {r["event_id"] for r in rows} == atlas.keys(),
          "5n event set differs from the atlas")
    groups = {"matched": [], "mismatched": []}
    for row in rows:
        eid = row["event_id"]
        group = "mismatched" if eid in mismatches else "matched"
        check(row["classification"] == group and row["channel"] == atlas[eid]["channel"],
              f"5n group or channel differs for {eid}")
        control = (float(row["p_a_control"]) + float(row["p_b_control"])) / 2
        check(control > 0, f"5n invalid control for {eid}")
        relative = (float(row["p_full"]) - control) / control
        check(math.isclose(relative, float(row["relative_interference"]), abs_tol=1e-12),
              f"5n relative interference differs for {eid}")
        groups[group].append(relative)
    mismatch = median(groups["mismatched"])
    match = median(groups["matched"])
    difference = 100 * (mismatch - match)
    displayed = round(100 * mismatch, 2), round(100 * match, 2), round(difference, 2)
    check(displayed == (4.54, 10.03, -5.49), "5n interference medians changed")
    print(f"5n: median relative interference {mismatch:+.2%} for mismatches, "
          f"{match:+.2%} for matches. Difference {difference:+.2f} percentage points.")


def check_rays():
    rows = table("audits/5r/results/stage_c_comparison.csv")
    check(len(rows) == len({r["event_id"] for r in rows}) == 16, "5r fixed cohort changed")
    predicted = {r["event_id"] for r in rows if r["stage_p_status"] == "PREDICTED"}
    targeted = {r["event_id"] for r in rows if r["stage_t_status"] == "TARGETED"}
    paired = [r for r in rows if r["comparison_status"] == "PAIRED"]
    check({r["event_id"] for r in paired} == predicted & targeted, "5r paired set changed")
    check((len(predicted), len(targeted), len(paired)) == (15, 14, 14), "5r counts changed")
    check(Counter(r["channel"] for r in paired) == {"4e": 8, "4mu": 6}, "5r channels changed")
    gains = []
    for row in paired:
        linear = float(row["d_lin_sigma"])
        quadratic = float(row["d_quad_sigma"])
        target = float(row["d_ray_sigma"])
        check(quadratic > target > 0, f"5r residual sign changed for {row['event_id']}")
        gain = (abs(linear - target) - abs(quadratic - target)) / target
        check(math.isclose(gain, float(row["DeltaE"]), abs_tol=1e-12), f"5r DeltaE differs for {row['event_id']}")
        gains.append(gain)
    check(min(gains) > 0 and round(median(gains), 10) == 0.0794076141, "5r error reduction changed")
    print(f"5r: {len(predicted)} predictions, {len(targeted)} targets, {len(paired)} paired "
          f"of {len(rows)}. All improved. Median DeltaE {median(gains):.10f}.")


if __name__ == "__main__":
    check_toy()
    atlas, mismatches = check_pairing()
    check_ancestry(atlas, mismatches)
    check_interference(atlas, mismatches)
    check_rays()
    print("SAVED TABLE CHECKS: PASS")
