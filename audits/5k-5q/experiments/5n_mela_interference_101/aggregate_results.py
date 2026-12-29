#!/usr/bin/env python3
"""Validate and summarize the fixed 101-event MELA interference results."""

from __future__ import annotations

import argparse
import csv
import math
import random
import statistics
from collections import Counter
from pathlib import Path


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return math.nan
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def summarize(label: str, rows: list[dict[str, str]]) -> dict[str, object]:
    relative = [float(row["relative_interference"]) for row in rows]
    log_ratio = [float(row["log_full_over_no_interference"]) for row in rows]
    return {
        "group": label,
        "n": len(rows),
        "relative_mean": statistics.fmean(relative),
        "relative_median": statistics.median(relative),
        "relative_q25": percentile(relative, 0.25),
        "relative_q75": percentile(relative, 0.75),
        "relative_min": min(relative),
        "relative_max": max(relative),
        "positive_fraction": sum(value > 0 for value in relative) / len(relative),
        "negative_fraction": sum(value < 0 for value in relative) / len(relative),
        "log_ratio_mean": statistics.fmean(log_ratio),
        "log_ratio_median": statistics.median(log_ratio),
    }


def bootstrap_median_difference(
    mismatched: list[float], matched: list[float], *, seed: int = 20260808, draws: int = 20000
) -> tuple[float, float, float]:
    rng = random.Random(seed)
    observed = statistics.median(mismatched) - statistics.median(matched)
    differences = []
    for _ in range(draws):
        left = [rng.choice(mismatched) for _ in mismatched]
        right = [rng.choice(matched) for _ in matched]
        differences.append(statistics.median(left) - statistics.median(right))
    return observed, percentile(differences, 0.025), percentile(differences, 0.975)


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    rows = read_csv(args.results)
    inputs = read_csv(args.input)
    if len(rows) != 101:
        raise RuntimeError(f"Expected 101 result rows, found {len(rows)}")
    if len(inputs) != 404:
        raise RuntimeError(f"Expected 404 input rows, found {len(inputs)}")
    if len({row["event_id"] for row in rows}) != 101:
        raise RuntimeError("Result event identifiers are not unique")
    input_ids = {row["event_id"] for row in inputs}
    result_ids = {row["event_id"] for row in rows}
    if input_ids != result_ids:
        raise RuntimeError("Input and result event identifiers differ")

    expected = Counter({("mismatched", "4e"): 16, ("mismatched", "4mu"): 26,
                        ("matched", "4e"): 26, ("matched", "4mu"): 33})
    observed = Counter((row["classification"], row["channel"]) for row in rows)
    if observed != expected:
        raise RuntimeError(f"Unexpected group counts: {observed}")
    numeric_fields = [
        "p_full", "p_4l_interf_off", "p_a_control", "p_b_control",
        "p_no_interference", "p_interference", "relative_interference",
        "log_full_over_no_interference", "max_full_structured_order_abs_diff",
    ]
    for row in rows:
        for field in numeric_fields:
            if not math.isfinite(float(row[field])):
                raise RuntimeError(f"Non-finite {field} for {row['event_id']}")
        if min(float(row[name]) for name in ("p_full", "p_a_control", "p_b_control", "p_no_interference")) <= 0:
            raise RuntimeError(f"Non-positive matrix element for {row['event_id']}")
        if row["structured_order_validation_pass"] != "1" or row["structured_order_count"] != "16":
            raise RuntimeError(f"Structured-order validation failed for {row['event_id']}")

    # Reproduce the corrected one-event benchmark within float-output precision.
    benchmark = next(row for row in rows if row["event_id"] == "1:604:181002")
    expected_benchmark = {
        "p_full": 7.191286567831412e-05,
        "p_no_interference": 5.7497203670209274e-05,
        "relative_interference": 0.25071935829766201,
    }
    for field, expected_value in expected_benchmark.items():
        value = float(benchmark[field])
        if not math.isclose(value, expected_value, rel_tol=2e-6, abs_tol=1e-12):
            raise RuntimeError(f"Benchmark mismatch in {field}: {value} vs {expected_value}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    group_rows = []
    for classification in ("mismatched", "matched"):
        group_rows.append(summarize(classification, [row for row in rows if row["classification"] == classification]))
        for channel in ("4e", "4mu"):
            subset = [row for row in rows if row["classification"] == classification and row["channel"] == channel]
            group_rows.append(summarize(f"{classification}_{channel}", subset))
    write_csv(args.output_dir / "group_summary.csv", group_rows)

    comparisons = []
    for offset, channel in enumerate(("all", "4e", "4mu")):
        subset = rows if channel == "all" else [row for row in rows if row["channel"] == channel]
        mismatched = [float(row["relative_interference"]) for row in subset if row["classification"] == "mismatched"]
        matched = [float(row["relative_interference"]) for row in subset if row["classification"] == "matched"]
        estimate, low, high = bootstrap_median_difference(mismatched, matched, seed=20260808 + offset)
        comparisons.append({
            "channel": channel,
            "n_mismatched": len(mismatched),
            "n_matched": len(matched),
            "median_difference_mismatched_minus_matched": estimate,
            "bootstrap_95_low": low,
            "bootstrap_95_high": high,
            "bootstrap_draws": 20000,
            "bootstrap_seed": 20260808 + offset,
        })
    write_csv(args.output_dir / "group_comparison.csv", comparisons)

    validation = [
        ("result_rows", len(rows)),
        ("input_rows", len(inputs)),
        ("unique_events", len(result_ids)),
        ("structured_order_pass_events", sum(row["structured_order_validation_pass"] == "1" for row in rows)),
        ("max_structured_order_abs_diff", max(float(row["max_full_structured_order_abs_diff"]) for row in rows)),
        ("interf_on_equals_interf_off_events", sum(float(row["p_full"]) == float(row["p_4l_interf_off"]) for row in rows)),
        ("benchmark_event", benchmark["event_id"]),
        ("benchmark_relative_interference", benchmark["relative_interference"]),
        ("validation_status", "PASS"),
    ]
    with (args.output_dir / "validation.txt").open("w", encoding="utf-8", newline="\n") as handle:
        for key, value in validation:
            handle.write(f"{key}={value}\n")
    print("validation_status=PASS")


if __name__ == "__main__":
    main()
