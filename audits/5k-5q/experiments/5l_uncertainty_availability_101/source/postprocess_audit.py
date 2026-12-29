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


EXPECTED_EVENTS = 101
EXPECTED_ELECTRONS = 168
EXPECTED_MUONS = 236
EXPECTED_LEPTONS = 404
SYMMETRY_TOLERANCE = 1.0e-12
MUON_PT_MATCH_TOLERANCE = 1.0e-5
PT_ERROR_TRANSFORM_TOLERANCE = 1.0e-9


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


def tree_frame(root: uproot.ReadOnlyDirectory, key: str) -> tuple[pd.DataFrame, np.ndarray | None]:
    arrays = root[key].arrays(library="np")
    covariance = arrays.pop("track_covariance", None)
    return pd.DataFrame(arrays), covariance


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
    if value == 999.0 or value == -999.0:
        return "sentinel_999"
    return "positive"


def bool_count(frame: pd.DataFrame, column: str) -> int:
    return int(frame[column].astype(bool).sum())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--truth-events", required=True, type=Path)
    parser.add_argument("--truth-leptons", required=True, type=Path)
    parser.add_argument("--preflight", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--source", action="append", default=[], type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    preflight = json.loads(args.preflight.read_text(encoding="utf-8"))
    if preflight.get("status") != "pass":
        raise RuntimeError("preflight did not pass")

    truth_events = pd.read_csv(args.truth_events)
    truth_events["event_id"] = event_id(truth_events)
    truth_events = truth_events[truth_events["channel"].isin(["4e", "4mu"])].copy()
    if len(truth_events) != EXPECTED_EVENTS or truth_events["event_id"].nunique() != EXPECTED_EVENTS:
        raise RuntimeError("truth event scope is not the fixed 101")
    target_ids = set(truth_events["event_id"])

    truth = pd.read_csv(args.truth_leptons)
    truth["event_id"] = event_id(truth)
    truth = truth[truth["event_id"].isin(target_ids)].copy()
    if len(truth) != EXPECTED_LEPTONS:
        raise RuntimeError(f"expected {EXPECTED_LEPTONS} selected leptons, got {len(truth)}")

    with uproot.open(args.input_root) as root:
        objects, covariance = tree_frame(root, "audit/objects")
        events, _ = tree_frame(root, "audit/events")
    if covariance is None or covariance.shape != (len(objects), 25):
        raise RuntimeError(f"unexpected covariance shape: {None if covariance is None else covariance.shape}")
    objects["cov_row"] = np.arange(len(objects))
    objects["event_id"] = event_id(objects)
    events["event_id"] = event_id(events)
    processed_ids = set(events["event_id"])
    if len(events) != EXPECTED_EVENTS or processed_ids != target_ids:
        raise RuntimeError("processed EventIDs differ from the fixed 101")

    keys = ["event_id", "reco_type", "reco_index"]
    selected = truth.merge(
        objects,
        left_on=keys,
        right_on=["event_id", "object_type", "reco_index"],
        how="left",
        validate="one_to_one",
        suffixes=("_saved", "_audit"),
    )
    if selected["cov_row"].isna().any():
        missing = selected.loc[selected["cov_row"].isna(), keys]
        raise RuntimeError(f"selected leptons missing from extraction:\n{missing.to_string(index=False)}")
    selected = selected.sort_values(keys).reset_index(drop=True)
    selected["lepton_slot"] = selected.groupby("event_id").cumcount()
    selected["candidate_pt_abs_diff_from_saved"] = (selected["candidate_pt"] - selected["reco_pt"]).abs()
    selected["candidate_eta_abs_diff_from_saved"] = (selected["candidate_eta"] - selected["reco_eta"]).abs()
    selected["candidate_phi_abs_diff_from_saved"] = (selected["candidate_phi"] - selected["reco_phi"]).abs()

    diagnostic_rows: list[dict[str, object]] = []
    for row in selected.itertuples(index=False):
        cov = np.asarray(covariance[int(row.cov_row)], dtype=float).reshape(5, 5)
        track_available = int(row.track_available) == 1
        covariance_finite = track_available and bool(np.isfinite(cov).all())
        symmetry_error = float(np.max(np.abs(cov - cov.T))) if covariance_finite else math.nan
        covariance_symmetric = covariance_finite and symmetry_error <= SYMMETRY_TOLERANCE
        eigmin = (
            float(np.linalg.eigvalsh((cov + cov.T) / 2.0).min())
            if covariance_finite
            else math.nan
        )
        covariance_positive_definite = covariance_finite and eigmin > 0.0

        direct_errors_positive = all(
            math.isfinite(float(value)) and float(value) > 0.0
            for value in (row.track_pt_error, row.track_eta_error, row.track_phi_error)
        )
        qoverp = float(row.track_qoverp)
        lam = float(row.track_lambda)
        transform_defined = (
            covariance_finite
            and math.isfinite(qoverp)
            and qoverp != 0.0
            and math.isfinite(lam)
            and abs(math.cos(lam)) > 1.0e-12
        )
        sigma_lnpt_track = math.nan
        pt_error_transform_relative_difference = math.nan
        if transform_defined:
            jac = np.array(
                [
                    [-1.0 / qoverp, -math.tan(lam), 0.0],
                    [0.0, 1.0 / math.cos(lam), 0.0],
                    [0.0, 0.0, 1.0],
                ]
            )
            transformed = jac @ cov[:3, :3] @ jac.T
            if np.isfinite(transformed).all() and transformed[0, 0] >= 0.0:
                sigma_lnpt_track = math.sqrt(float(transformed[0, 0]))
                direct = float(row.track_pt_error) / float(row.track_pt)
                if math.isfinite(direct) and direct > 0.0:
                    pt_error_transform_relative_difference = abs(sigma_lnpt_track - direct) / direct

        candidate_track_pt_relative_difference = (
            abs(float(row.candidate_pt) - float(row.track_pt)) / float(row.candidate_pt)
            if track_available and float(row.candidate_pt) > 0.0
            else math.nan
        )

        if int(row.reco_type) == 11:
            active_error = float(row.electron_candidate_p4_error)
            active_error_status = error_status(active_error)
            uncertainty_available = (
                int(row.electron_candidate_p4_kind) in {0, 1, 2}
                and active_error_status == "positive"
            )
            availability_reason = (
                "active_candidate_p4_error_positive"
                if uncertainty_available
                else f"active_candidate_p4_error_{active_error_status}"
            )
        else:
            active_error_status = "not_applicable"
            uncertainty_available = bool(
                track_available
                and covariance_finite
                and covariance_symmetric
                and covariance_positive_definite
                and direct_errors_positive
                and math.isfinite(candidate_track_pt_relative_difference)
                and candidate_track_pt_relative_difference < MUON_PT_MATCH_TOLERANCE
                and math.isfinite(pt_error_transform_relative_difference)
                and pt_error_transform_relative_difference < PT_ERROR_TRANSFORM_TOLERANCE
            )
            availability_reason = (
                "muon_best_track_covariance_usable"
                if uncertainty_available
                else "muon_best_track_covariance_failed_one_or_more_checks"
            )

        diagnostic_rows.append(
            {
                "event_id": row.event_id,
                "reco_type": int(row.reco_type),
                "reco_index": int(row.reco_index),
                "track_covariance_finite": covariance_finite,
                "track_covariance_symmetry_max_abs": symmetry_error,
                "track_covariance_symmetric": covariance_symmetric,
                "track_covariance_min_eigenvalue": eigmin,
                "track_covariance_positive_definite": covariance_positive_definite,
                "track_direct_errors_positive": direct_errors_positive,
                "sigma_lnpt_track_from_covariance": sigma_lnpt_track,
                "pt_error_transform_relative_difference": pt_error_transform_relative_difference,
                "candidate_track_pt_relative_difference": candidate_track_pt_relative_difference,
                "active_error_status": active_error_status,
                "uncertainty_available": uncertainty_available,
                "availability_reason": availability_reason,
            }
        )

    diagnostics = pd.DataFrame(diagnostic_rows)
    selected = selected.merge(diagnostics, on=keys, validate="one_to_one")
    selected = selected.merge(
        truth_events[["event_id", "channel"]], on="event_id", validate="many_to_one"
    )
    selected = selected.sort_values(["event_id", "reco_type", "reco_index"]).reset_index(drop=True)

    electrons = selected[selected["reco_type"] == 11].copy()
    muons = selected[selected["reco_type"] == 13].copy()
    if len(electrons) != EXPECTED_ELECTRONS or len(muons) != EXPECTED_MUONS:
        raise RuntimeError("selected electron/muon counts differ from 168/236")

    kind_error = (
        electrons.groupby(["electron_candidate_p4_kind", "active_error_status"], dropna=False)
        .size()
        .rename("electron_count")
        .reset_index()
        .sort_values(["electron_candidate_p4_kind", "active_error_status"])
    )
    seed_kind = (
        electrons.groupby(
            [
                "electron_ecal_driven_seed",
                "electron_tracker_driven_seed",
                "electron_candidate_p4_kind",
                "active_error_status",
            ],
            dropna=False,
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

    event_rows: list[dict[str, object]] = []
    for event_name, group in selected.groupby("event_id", sort=True):
        channel = str(group["channel"].iloc[0])
        event_rows.append(
            {
                "event_id": event_name,
                "channel": channel,
                "selected_lepton_count": len(group),
                "selected_electron_count": int((group["reco_type"] == 11).sum()),
                "selected_muon_count": int((group["reco_type"] == 13).sum()),
                "kind2_error0_electron_count": int(
                    (
                        (group["electron_candidate_p4_kind"] == 2)
                        & (group["electron_candidate_p4_error"] == 0.0)
                    ).sum()
                ),
                "usable_uncertainty_count": bool_count(group, "uncertainty_available"),
                "all_four_uncertainties_available": bool(group["uncertainty_available"].all()),
            }
        )
    event_summary = pd.DataFrame(event_rows)

    kind2_zero = electrons[
        (electrons["electron_candidate_p4_kind"] == 2)
        & (electrons["electron_candidate_p4_error"] == 0.0)
    ]
    affected_4e_events = int(kind2_zero["event_id"].nunique())
    kind2_with_ecal_seed = electrons[
        (electrons["electron_candidate_p4_kind"] == 2)
        & (electrons["electron_ecal_driven_seed"] == 1)
    ]
    kind2_nonzero = electrons[
        (electrons["electron_candidate_p4_kind"] == 2)
        & (electrons["active_error_status"] != "zero")
    ]

    canary = electrons[
        (electrons["event_id"] == "1:604:181079") & (electrons["reco_index"] == 3)
    ]
    canary_reproduced = bool(
        len(canary) == 1
        and int(canary.iloc[0]["electron_candidate_p4_kind"]) == 2
        and float(canary.iloc[0]["electron_candidate_p4_error"]) == 0.0
    )

    selected_output = selected.drop(columns=["cov_row"])
    selected_path = args.output_dir / "selected_lepton_availability_404.csv"
    electron_path = args.output_dir / "selected_electron_p4_audit_168.csv"
    muon_path = args.output_dir / "selected_muon_track_audit_236.csv"
    event_path = args.output_dir / "event_availability_101.csv"
    kind_path = args.output_dir / "electron_kind_error_crosstab.csv"
    seed_path = args.output_dir / "electron_seed_kind_crosstab.csv"
    selected_output.to_csv(selected_path, index=False)
    electrons.drop(columns=["cov_row"]).to_csv(electron_path, index=False)
    muons.drop(columns=["cov_row"]).to_csv(muon_path, index=False)
    event_summary.to_csv(event_path, index=False)
    kind_error.to_csv(kind_path, index=False)
    seed_kind.to_csv(seed_path, index=False)

    summary = {
        "status": "pass",
        "scope": {
            "fixed_events": EXPECTED_EVENTS,
            "channels": {"4e": 42, "4mu": 59},
            "selected_leptons": EXPECTED_LEPTONS,
            "selected_electrons": EXPECTED_ELECTRONS,
            "selected_muons": EXPECTED_MUONS,
            "z_or_flip_probability_calculated": False,
            "stand_in_uncertainty_used": False,
        },
        "electron_results": {
            "kind2_error0_electrons": int(len(kind2_zero)),
            "kind2_error0_affected_4e_events": affected_4e_events,
            "kind2_error0_affected_event_ids": sorted(kind2_zero["event_id"].unique().tolist()),
            "kind2_nonzero_electrons": int(len(kind2_nonzero)),
            "kind2_with_ecal_driven_seed_true": int(len(kind2_with_ecal_seed)),
            "candidate_p4_kind_counts": {
                str(int(k)): int(v)
                for k, v in electrons["electron_candidate_p4_kind"].value_counts().sort_index().items()
            },
            "active_candidate_p4_error_available_electrons": bool_count(electrons, "uncertainty_available"),
            "fully_available_4e_events": int(
                event_summary.loc[event_summary["channel"] == "4e", "all_four_uncertainties_available"].sum()
            ),
            "known_181079_slot3_reproduced": canary_reproduced,
        },
        "muon_results": {
            "best_track_available": int(muons["track_available"].sum()),
            "finite_covariance": bool_count(muons, "track_covariance_finite"),
            "symmetric_covariance": bool_count(muons, "track_covariance_symmetric"),
            "positive_definite_covariance": bool_count(muons, "track_covariance_positive_definite"),
            "direct_errors_positive": bool_count(muons, "track_direct_errors_positive"),
            "usable_muons": bool_count(muons, "uncertainty_available"),
            "best_track_type_counts": {
                str(int(k)): int(v)
                for k, v in muons["muon_best_track_type"].value_counts().sort_index().items()
            },
            "max_covariance_symmetry_error": float(muons["track_covariance_symmetry_max_abs"].max()),
            "min_covariance_eigenvalue": float(muons["track_covariance_min_eigenvalue"].min()),
            "max_candidate_best_track_pt_relative_difference": float(
                muons["candidate_track_pt_relative_difference"].max()
            ),
            "max_pt_error_transform_relative_difference": float(
                muons["pt_error_transform_relative_difference"].max()
            ),
            "fully_available_4mu_events": int(
                event_summary.loc[event_summary["channel"] == "4mu", "all_four_uncertainties_available"].sum()
            ),
        },
        "overall_results": {
            "usable_selected_leptons": bool_count(selected, "uncertainty_available"),
            "fully_available_events": int(event_summary["all_four_uncertainties_available"].sum()),
        },
        "thresholds": {
            "covariance_symmetry_max_abs": SYMMETRY_TOLERANCE,
            "muon_candidate_best_track_pt_relative_difference": MUON_PT_MATCH_TOLERANCE,
            "pt_error_transform_relative_difference": PT_ERROR_TRANSFORM_TOLERANCE,
            "zero_error_test": "exact IEEE value == 0.0",
        },
        "runtime": parse_runtime(args.log),
        "input_sha256": {
            "root": sha256(args.input_root),
            "truth_events": sha256(args.truth_events),
            "truth_leptons": sha256(args.truth_leptons),
            "preflight": sha256(args.preflight),
        },
        "source_sha256": {str(path): sha256(path) for path in args.source},
    }
    if not canary_reproduced:
        raise RuntimeError("known 181079 slot-3 canary did not reproduce")
    summary_path = args.output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    distribution = (
        event_summary[event_summary["channel"] == "4e"]["kind2_error0_electron_count"]
        .value_counts()
        .sort_index()
        .to_dict()
    )
    report_lines = [
        "# Fixed 101-event uncertainty-availability audit",
        "",
        "## Findings",
        "",
        f"- We audited all 404 selected leptons (168 electrons and 236 muons) in the fixed 101 events.",
        f"- `candidateP4Kind=2 && p4Error==0.0` held for {len(kind2_zero)}/168 electrons in {affected_4e_events}/42 4e events.",
        f"- An active candidate-P4 error was available for {bool_count(electrons, 'uncertainty_available')}/168 electrons.",
        f"- All prescribed best-track checks passed for {bool_count(muons, 'uncertainty_available')}/236 muons.",
        f"- All four uncertainties were available in {int(event_summary['all_four_uncertainties_available'].sum())}/101 events.",
        "",
        "## Electron audit",
        "",
        f"- {len(kind2_nonzero)} kind=2 electrons had a nonzero error.",
        f"- {len(kind2_with_ecal_seed)} kind=2 electrons had ecalDrivenSeed=true.",
        f"- Reproduction of kind=2/error=0 in check event `1:604:181079`, reco_index=3 was {canary_reproduced}.",
        "- Distribution of affected electrons per 4e event (kind=2/error=0) — "
        + ", ".join(f"{int(k)} in {int(v)} events" for k, v in distribution.items())
        + ".",
        "- Affected EventIDs — "
        + ", ".join(f"`{value}`" for value in sorted(kind2_zero["event_id"].unique()))
        + ".",
        "- Seed and preselection flags document the processing path. We draw no inference about a physical cause or a dependence on low pT.",
        "",
        "## Muon audit",
        "",
        f"- A best track was available for {int(muons['track_available'].sum())}/236 muons.",
        f"- The counts with finite, symmetric and positive-definite covariance were {bool_count(muons, 'track_covariance_finite')}, {bool_count(muons, 'track_covariance_symmetric')} and {bool_count(muons, 'track_covariance_positive_definite')}, respectively.",
        f"- ptError, etaError and phiError were all finite and positive for {bool_count(muons, 'track_direct_errors_positive')}/236 muons.",
        f"- The maximum covariance asymmetry was {float(muons['track_covariance_symmetry_max_abs'].max()):.6g}. The minimum eigenvalue across all tracks was {float(muons['track_covariance_min_eigenvalue'].min()):.6g}.",
        f"- The maximum relative pT difference between candidate and best track was {float(muons['candidate_track_pt_relative_difference'].max()):.6g}. The maximum relative discrepancy between the covariance transformation and ptError was {float(muons['pt_error_transform_relative_difference'].max()):.6g}.",
        "",
        "## Criteria and limitations",
        "",
        "- We tested the stored electron value with an exact `== 0.0` comparison and used no ECAL or GSF substitute.",
        f"- For muons we required maximum covariance asymmetry <= {SYMMETRY_TOLERANCE:g}, minimum eigenvalue > 0, relative candidate/best-track pT difference < {MUON_PT_MATCH_TOLERANCE:g}, and relative difference between the covariance transformation and ptError < {PT_ERROR_TRANSFORM_TOLERANCE:g}.",
        "- The audit covers availability of stored uncertainties. It does not calculate a complete detector-aware distance.",
        "- We computed no z values, flip probabilities or custom PF electron error model.",
    ]
    report_path = args.output_dir / "REPORT.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    artifacts = [
        args.input_root,
        args.preflight,
        selected_path,
        electron_path,
        muon_path,
        event_path,
        kind_path,
        seed_path,
        summary_path,
        report_path,
    ]
    for path in args.source:
        artifacts.append(path)
    artifact_path = args.output_dir / "artifact_sha256.txt"
    artifact_path.write_text(
        "\n".join(f"{sha256(path)}  {path.name}" for path in artifacts) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
