from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import uproot
from scipy.stats import fisher_exact


ORIGINAL_ELECTRON_NUMERATOR = 10
ORIGINAL_ELECTRON_DENOMINATOR = 168
ORIGINAL_EVENT_NUMERATOR = 10
ORIGINAL_EVENT_DENOMINATOR = 42


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def event_id(frame: pd.DataFrame) -> pd.Series:
    return (
        frame["run"].astype(int).astype(str)
        + ":"
        + frame["luminosityBlock"].astype(int).astype(str)
        + ":"
        + frame["event"].astype("int64").astype(str)
    )


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if total == 0:
        return math.nan, math.nan
    p = successes / total
    denominator = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denominator
    half = z * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total)) / denominator
    return center - half, center + half


def parse_runtime(log: Path | None) -> dict[str, object] | None:
    if log is None or not log.exists():
        return None
    text = log.read_text(encoding="utf-8", errors="replace")
    elapsed = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\):\s*([^\r\n]+)", text)
    rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", text)
    return {
        "elapsed_wall_clock": None if elapsed is None else elapsed.group(1).strip(),
        "maximum_resident_set_kbytes": None if rss is None else int(rss.group(1)),
    }


def error_status(value: float) -> str:
    if not math.isfinite(value):
        return "nonfinite"
    if value == 0.0:
        return "zero"
    if value < 0.0:
        return "negative"
    if abs(value) == 999.0:
        return "sentinel_999"
    return "positive"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--truth-events", required=True, type=Path)
    parser.add_argument("--truth-leptons", required=True, type=Path)
    parser.add_argument("--original-events", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    truth_events = pd.read_csv(args.truth_events)
    truth_events["event_id"] = event_id(truth_events)
    same = truth_events[truth_events["channel"].isin(["4e", "4mu"])].copy()
    target_ids = set(same["event_id"])

    truth_leptons = pd.read_csv(args.truth_leptons)
    truth_leptons["event_id"] = event_id(truth_leptons)
    selected = truth_leptons[truth_leptons["event_id"].isin(target_ids)].copy()
    counts_per_event = selected.groupby("event_id").size()
    if len(counts_per_event) != len(same) or (counts_per_event != 4).any():
        raise RuntimeError("independent same-flavour events do not have exactly four selected leptons")

    with uproot.open(args.input_root) as root:
        arrays = root["audit/objects"].arrays(library="np")
        arrays.pop("track_covariance", None)
        objects = pd.DataFrame(arrays)
        processed = pd.DataFrame(root["audit/events"].arrays(library="np"))
    objects["event_id"] = event_id(objects)
    processed["event_id"] = event_id(processed)

    keys = ["event_id", "reco_type", "reco_index"]
    selected = selected.merge(
        objects,
        left_on=keys,
        right_on=["event_id", "object_type", "reco_index"],
        how="left",
        validate="one_to_one",
        suffixes=("_truth", "_audit"),
    )
    if selected["object_type"].isna().any():
        raise RuntimeError("one or more independent selected leptons were not found in audit objects")
    selected = selected.merge(same[["event_id", "channel"]], on="event_id", validate="many_to_one")
    selected = selected.sort_values(keys).reset_index(drop=True)

    electrons = selected[selected["reco_type"] == 11].copy()
    electrons["active_error_status"] = electrons["electron_candidate_p4_error"].map(error_status)
    kind2_zero = electrons[
        (electrons["electron_candidate_p4_kind"] == 2)
        & (electrons["electron_candidate_p4_error"] == 0.0)
    ].copy()
    four_e = same[same["channel"] == "4e"]
    four_mu = same[same["channel"] == "4mu"]
    independent_electron_n = int(len(electrons))
    independent_electron_x = int(len(kind2_zero))
    independent_event_n = int(len(four_e))
    independent_event_x = int(kind2_zero["event_id"].nunique())
    if independent_electron_n != 4 * independent_event_n:
        raise RuntimeError("independent 4e electron denominator is not 4 per event")

    original_events = pd.read_csv(args.original_events)
    original_ids = set(original_events["event_id"].astype(str))
    overlap = sorted(target_ids & original_ids)
    if overlap:
        raise RuntimeError(f"independent and original selected EventIDs overlap: {overlap}")

    electron_ci = wilson_interval(independent_electron_x, independent_electron_n)
    event_ci = wilson_interval(independent_event_x, independent_event_n)
    original_electron_ci = wilson_interval(ORIGINAL_ELECTRON_NUMERATOR, ORIGINAL_ELECTRON_DENOMINATOR)
    original_event_ci = wilson_interval(ORIGINAL_EVENT_NUMERATOR, ORIGINAL_EVENT_DENOMINATOR)
    electron_table = [
        [ORIGINAL_ELECTRON_NUMERATOR, ORIGINAL_ELECTRON_DENOMINATOR - ORIGINAL_ELECTRON_NUMERATOR],
        [independent_electron_x, independent_electron_n - independent_electron_x],
    ]
    event_table = [
        [ORIGINAL_EVENT_NUMERATOR, ORIGINAL_EVENT_DENOMINATOR - ORIGINAL_EVENT_NUMERATOR],
        [independent_event_x, independent_event_n - independent_event_x],
    ]
    electron_fisher = fisher_exact(electron_table, alternative="two-sided")
    event_fisher = fisher_exact(event_table, alternative="two-sided")

    kind_cross = (
        electrons.groupby(["electron_candidate_p4_kind", "active_error_status"])
        .size()
        .rename("electron_count")
        .reset_index()
        .sort_values(["electron_candidate_p4_kind", "active_error_status"])
    )
    seed_cross = (
        electrons.groupby(
            [
                "electron_ecal_driven_seed",
                "electron_tracker_driven_seed",
                "electron_candidate_p4_kind",
                "active_error_status",
            ]
        )
        .size()
        .rename("electron_count")
        .reset_index()
        .sort_values(
            [
                "electron_ecal_driven_seed",
                "electron_tracker_driven_seed",
                "electron_candidate_p4_kind",
                "active_error_status",
            ]
        )
    )

    selected_path = args.output_dir / "independent_selected_leptons.csv"
    electron_path = args.output_dir / "independent_selected_electrons.csv"
    affected_path = args.output_dir / "independent_kind2_error0_electrons.csv"
    kind_path = args.output_dir / "independent_kind_error_crosstab.csv"
    seed_path = args.output_dir / "independent_seed_kind_crosstab.csv"
    selected.to_csv(selected_path, index=False)
    electrons.to_csv(electron_path, index=False)
    kind2_zero.to_csv(affected_path, index=False)
    kind_cross.to_csv(kind_path, index=False)
    seed_cross.to_csv(seed_path, index=False)

    summary = {
        "status": "pass",
        "scope": {
            "raw_events_processed": int(len(processed)),
            "eligible_same_flavour_events": int(len(same)),
            "channels": {"4e": independent_event_n, "4mu": int(len(four_mu))},
            "selected_electrons": independent_electron_n,
            "selected_event_id_overlap_with_original": 0,
            "same_dataset_different_file": True,
            "different_process_or_real_data": False,
        },
        "original": {
            "electron_rate": ORIGINAL_ELECTRON_NUMERATOR / ORIGINAL_ELECTRON_DENOMINATOR,
            "electron_wilson_95": list(original_electron_ci),
            "affected_4e_event_rate": ORIGINAL_EVENT_NUMERATOR / ORIGINAL_EVENT_DENOMINATOR,
            "affected_4e_event_wilson_95": list(original_event_ci),
        },
        "independent": {
            "kind2_error0_electrons": independent_electron_x,
            "selected_electrons": independent_electron_n,
            "electron_rate": independent_electron_x / independent_electron_n if independent_electron_n else None,
            "electron_wilson_95": list(electron_ci),
            "affected_4e_events": independent_event_x,
            "four_e_events": independent_event_n,
            "affected_4e_event_rate": independent_event_x / independent_event_n if independent_event_n else None,
            "affected_4e_event_wilson_95": list(event_ci),
            "kind2_nonzero_electrons": int(
                ((electrons["electron_candidate_p4_kind"] == 2) & (electrons["active_error_status"] != "zero")).sum()
            ),
            "kind2_with_ecal_driven_seed_true": int(
                ((electrons["electron_candidate_p4_kind"] == 2) & (electrons["electron_ecal_driven_seed"] == 1)).sum()
            ),
        },
        "comparison": {
            "electron_rate_difference_independent_minus_original": (
                independent_electron_x / independent_electron_n
                - ORIGINAL_ELECTRON_NUMERATOR / ORIGINAL_ELECTRON_DENOMINATOR
                if independent_electron_n
                else None
            ),
            "electron_fisher_exact_odds_ratio": float(electron_fisher.statistic),
            "electron_fisher_exact_two_sided_p": float(electron_fisher.pvalue),
            "event_rate_difference_independent_minus_original": (
                independent_event_x / independent_event_n
                - ORIGINAL_EVENT_NUMERATOR / ORIGINAL_EVENT_DENOMINATOR
                if independent_event_n
                else None
            ),
            "event_fisher_exact_odds_ratio": float(event_fisher.statistic),
            "event_fisher_exact_two_sided_p": float(event_fisher.pvalue),
            "interpretation_rule": "Failure to reject is not evidence of equal rates; report intervals and scope.",
        },
        "runtime": parse_runtime(args.log),
        "input_sha256": {
            "root": sha256(args.input_root),
            "truth_events": sha256(args.truth_events),
            "truth_leptons": sha256(args.truth_leptons),
            "original_events": sha256(args.original_events),
        },
        "limitations": [
            "The replication uses a different file from the same H-to-ZZ signal MC dataset and the same reconstruction/selection.",
            "It does not establish generality across other physics processes, detector conditions, datasets, or real collision data.",
            "Electron rows are clustered within 4e events; the event-level rate is therefore reported alongside the electron-level rate.",
        ],
    }
    summary_path = args.output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    report = [
        "# Independent-file replication of kind-2 / error-0 availability",
        "",
        "## Scope",
        "",
        f"- Raw events processed: {len(processed)} from the pre-fixed second AODSIM file.",
        "- Input file: 02A8CA7F-52D9-E211-9260-1CC1DE1D1F80.root (same CERN Open Data H-to-ZZ dataset, different file).",
        f"- Same-flavour eligible events: {len(same)} (4e {independent_event_n}, 4mu {len(four_mu)}).",
        "- No selected EventID overlaps with the original fixed 101.",
        "",
        "## Result",
        "",
        f"- Original electron rate: 10/168 = {ORIGINAL_ELECTRON_NUMERATOR / ORIGINAL_ELECTRON_DENOMINATOR:.4%}; Wilson 95% [{original_electron_ci[0]:.4%}, {original_electron_ci[1]:.4%}].",
        f"- Independent electron rate: {independent_electron_x}/{independent_electron_n} = {independent_electron_x / independent_electron_n:.4%}; Wilson 95% [{electron_ci[0]:.4%}, {electron_ci[1]:.4%}].",
        f"- Original affected-4e-event rate: 10/42 = {ORIGINAL_EVENT_NUMERATOR / ORIGINAL_EVENT_DENOMINATOR:.4%}; Wilson 95% [{original_event_ci[0]:.4%}, {original_event_ci[1]:.4%}].",
        f"- Independent affected-4e-event rate: {independent_event_x}/{independent_event_n} = {independent_event_x / independent_event_n:.4%}; Wilson 95% [{event_ci[0]:.4%}, {event_ci[1]:.4%}].",
        f"- Independent kind=2 with nonzero candidate-P4 error: {int(((electrons['electron_candidate_p4_kind'] == 2) & (electrons['electron_candidate_p4_error'] != 0.0)).sum())} electrons.",
        f"- Independent kind=2 with ecalDrivenSeed=true: {int(((electrons['electron_candidate_p4_kind'] == 2) & (electrons['electron_ecal_driven_seed'] == 1)).sum())} electrons.",
        "",
        "## Comparison and limitations",
        "",
        f"- The two-sided Fisher exact tests gave p={electron_fisher.pvalue:.6g} per electron and p={event_fisher.pvalue:.6g} per event. Failure to reject equality does not establish equal rates.",
        "- A different file from the same H→ZZ signal simulation tests replication on separate events.",
        "- Generalization to other processes, detector conditions or real data remains untested.",
        "- We report both rates because electrons cluster within 4e events.",
    ]
    report_path = args.output_dir / "REPORT.md"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")

    artifacts = [selected_path, electron_path, affected_path, kind_path, seed_path, summary_path, report_path]
    (args.output_dir / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(path)}  {path.name}" for path in artifacts) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
