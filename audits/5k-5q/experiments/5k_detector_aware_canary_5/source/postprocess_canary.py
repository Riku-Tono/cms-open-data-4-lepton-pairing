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


TARGET_ROLES = {
    "1:608:182137": "4mu_nearest_selection_boundary",
    "1:604:180905": "4mu_massless_correction_stress",
    "1:608:182396": "4mu_straddling",
    "1:604:181079": "4e_selection_boundary_rank_1",
    "1:604:181002": "4e_selection_boundary_rank_2",
}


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


def normal_flip_probability(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def parse_runtime(log: Path | None) -> dict[str, object] | None:
    if log is None or not log.exists():
        return None
    text = log.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\):\s*([^\r\n]+)", text)
    rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", text)
    return {
        "elapsed_wall_clock": None if match is None else match.group(1).strip(),
        "maximum_resident_set_kbytes": None if rss is None else int(rss.group(1)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--truth-leptons", required=True, type=Path)
    parser.add_argument("--gradients", required=True, type=Path)
    parser.add_argument("--preflight", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--source", action="append", default=[], type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    preflight = json.loads(args.preflight.read_text(encoding="utf-8"))
    if preflight.get("status") != "pass":
        raise RuntimeError("preflight did not pass")

    with uproot.open(args.input_root) as root:
        objects, covariance = tree_frame(root, "audit/objects")
        events, _ = tree_frame(root, "audit/events")
    if covariance is None or covariance.shape[1:] != (25,):
        raise RuntimeError(f"unexpected covariance shape: {None if covariance is None else covariance.shape}")
    objects["_cov_row"] = np.arange(len(objects))
    objects["event_id"] = event_id(objects)
    events["event_id"] = event_id(events)

    processed = set(events["event_id"])
    if processed != set(TARGET_ROLES):
        raise RuntimeError(f"processed EventIDs differ: {sorted(processed)}")

    truth = pd.read_csv(args.truth_leptons)
    truth["event_id"] = event_id(truth)
    truth = truth[truth["event_id"].isin(TARGET_ROLES)].copy()
    if len(truth) != 20:
        raise RuntimeError(f"expected 20 fixed truth-selected leptons, got {len(truth)}")

    keys = ["event_id", "reco_type", "reco_index"]
    selected = truth.merge(
        objects,
        left_on=keys,
        right_on=["event_id", "object_type", "reco_index"],
        how="left",
        validate="one_to_one",
        suffixes=("_saved", "_canary"),
    )
    if selected["_cov_row"].isna().any():
        raise RuntimeError("one or more fixed leptons were not extracted")
    selected = selected.sort_values(["event_id", "reco_type", "reco_index"]).reset_index(drop=True)
    selected["lepton_slot"] = selected.groupby("event_id").cumcount()
    selected["candidate_pt_abs_diff_from_saved"] = (
        selected["candidate_pt"] - selected["reco_pt"]
    ).abs()
    selected["candidate_eta_abs_diff_from_saved"] = (
        selected["candidate_eta"] - selected["reco_eta"]
    ).abs()
    selected["candidate_phi_abs_diff_from_saved"] = (
        selected["candidate_phi"] - selected["reco_phi"]
    ).abs()

    transformed_rows: list[dict[str, object]] = []
    for _, row in selected.iterrows():
        cov = np.asarray(covariance[int(row["_cov_row"])], dtype=float).reshape(5, 5)
        finite = bool(np.isfinite(cov).all()) and int(row["track_available"]) == 1
        symmetry_error = float(np.max(np.abs(cov - cov.T))) if finite else math.nan
        eigmin = float(np.linalg.eigvalsh((cov + cov.T) / 2.0).min()) if finite else math.nan
        qoverp = float(row["track_qoverp"])
        lam = float(row["track_lambda"])
        transform_ok = finite and qoverp != 0.0 and abs(math.cos(lam)) > 1e-12
        sigma_lnpt_track = math.nan
        sigma_eta_track = math.nan
        sigma_phi_track = math.nan
        pt_error_rel_difference = math.nan
        if transform_ok:
            jac = np.array(
                [
                    [-1.0 / qoverp, -math.tan(lam), 0.0],
                    [0.0, 1.0 / math.cos(lam), 0.0],
                    [0.0, 0.0, 1.0],
                ]
            )
            transformed = jac @ cov[:3, :3] @ jac.T
            diagonal = np.diag(transformed)
            if np.all(diagonal >= -1e-14):
                sigma_lnpt_track = math.sqrt(max(0.0, float(diagonal[0])))
                sigma_eta_track = math.sqrt(max(0.0, float(diagonal[1])))
                sigma_phi_track = math.sqrt(max(0.0, float(diagonal[2])))
                direct = float(row["track_pt_error"]) / float(row["track_pt"])
                pt_error_rel_difference = abs(sigma_lnpt_track - direct) / max(abs(direct), 1e-30)

        object_type = int(row["reco_type"])
        if object_type == 13:
            sigma_u = sigma_lnpt_track
            source = "muon_best_track_covariance"
            candidate_track_pt_rel_diff = abs(float(row["candidate_pt"]) - float(row["track_pt"])) / float(row["candidate_pt"])
            usable = bool(
                transform_ok
                and math.isfinite(sigma_u)
                and sigma_u > 0.0
                and candidate_track_pt_rel_diff < 1e-5
            )
        else:
            p4_error = float(row["electron_candidate_p4_error"])
            candidate_p = float(row["candidate_p"])
            sigma_u = p4_error / candidate_p if p4_error > 0.0 and candidate_p > 0.0 else math.nan
            source = "electron_candidate_p4_error_fixed_direction"
            candidate_track_pt_rel_diff = abs(float(row["candidate_pt"]) - float(row["track_pt"])) / float(row["candidate_pt"])
            usable = bool(
                int(row["electron_candidate_p4_kind"]) >= 0
                and math.isfinite(sigma_u)
                and 0.0 < sigma_u < 1.0
            )
        transformed_rows.append(
            {
                "event_id": row["event_id"],
                "lepton_slot": int(row["lepton_slot"]),
                "covariance_finite": finite,
                "covariance_symmetry_max_abs": symmetry_error,
                "covariance_min_eigenvalue": eigmin,
                "sigma_lnpt_track": sigma_lnpt_track,
                "sigma_eta_track": sigma_eta_track,
                "sigma_phi_track": sigma_phi_track,
                "pt_error_transform_relative_difference": pt_error_rel_difference,
                "candidate_track_pt_relative_difference": candidate_track_pt_rel_diff,
                "sigma_u_for_projection": sigma_u,
                "projection_uncertainty_source": source,
                "projection_usable": usable,
            }
        )
    diagnostics = pd.DataFrame(transformed_rows)
    selected = selected.merge(diagnostics, on=["event_id", "lepton_slot"], validate="one_to_one")

    gradients = pd.read_csv(args.gradients)
    gradients = gradients[gradients["event_id"].isin(TARGET_ROLES)].copy()
    if len(gradients) != 5:
        raise RuntimeError(f"expected five gradient rows, got {len(gradients)}")

    event_rows: list[dict[str, object]] = []
    for event_name, group in selected.groupby("event_id", sort=True):
        gradient = gradients.loc[gradients["event_id"] == event_name].iloc[0]
        group = group.sort_values("lepton_slot")
        grad = np.array([float(gradient[f"analytic_exact_mass_u{i}"]) for i in range(4)])
        sigma_u = group["sigma_u_for_projection"].to_numpy(dtype=float)
        usable = bool(group["projection_usable"].all())
        sigma_g = float(np.sqrt(np.sum((grad * sigma_u) ** 2))) if usable else math.nan
        margin = float(gradient["score_margin_gev"])
        z = margin / sigma_g if usable and sigma_g > 0.0 else math.nan
        event_rows.append(
            {
                "event_id": event_name,
                "role": TARGET_ROLES[event_name],
                "channel": gradient["channel"],
                "side_class": gradient["side_class"],
                "score_margin_gev": margin,
                "projected_sigma_g_gev": sigma_g,
                "pt_projected_z": z,
                "linear_gaussian_flip_probability": normal_flip_probability(z) if math.isfinite(z) else math.nan,
                "all_four_uncertainties_usable": usable,
                "metric_scope": "eta_phi_fixed_independent_leptons_linear_gaussian",
            }
        )
    event_metrics = pd.DataFrame(event_rows)

    object_path = args.output_dir / "selected_lepton_uncertainty_diagnostics.csv"
    event_path = args.output_dir / "pt_projected_event_metrics.csv"
    selected.drop(columns=["_cov_row"]).to_csv(object_path, index=False)
    event_metrics.to_csv(event_path, index=False)

    runtime = parse_runtime(args.log)
    unusable = selected.loc[~selected["projection_usable"]]
    unusable_rows = [
        {
            "event_id": str(row.event_id),
            "lepton_slot": int(row.lepton_slot),
            "reco_type": int(row.reco_type),
            "reco_index": int(row.reco_index),
            "candidate_p4_kind": int(row.electron_candidate_p4_kind),
            "candidate_p4_error": float(row.electron_candidate_p4_error),
            "corrected_ecal_energy_error": float(row.electron_corrected_ecal_energy_error),
            "track_momentum_error": float(row.electron_track_momentum_error),
            "reason": "stored candidate p4 error is not positive",
        }
        for row in unusable.itertuples(index=False)
    ]
    summary = {
        "status": "pass" if bool(event_metrics["all_four_uncertainties_usable"].all()) else "partial",
        "scope": {
            "fixed_events": list(TARGET_ROLES),
            "processed_events": sorted(processed),
            "selected_leptons": int(len(selected)),
            "metric": "pT-projected only; eta and phi fixed",
            "cross_lepton_covariance": "assumed zero",
        },
        "audits": {
            "max_candidate_pt_abs_diff_from_saved": float(selected["candidate_pt_abs_diff_from_saved"].max()),
            "max_candidate_eta_abs_diff_from_saved": float(selected["candidate_eta_abs_diff_from_saved"].max()),
            "max_candidate_phi_abs_diff_from_saved": float(selected["candidate_phi_abs_diff_from_saved"].max()),
            "track_available_count": int(selected["track_available"].sum()),
            "finite_covariance_count": int(selected["covariance_finite"].sum()),
            "usable_projection_count": int(selected["projection_usable"].sum()),
            "electron_candidate_p4_kinds": sorted({int(v) for v in selected.loc[selected["reco_type"] == 11, "electron_candidate_p4_kind"]}),
            "max_pt_error_transform_relative_difference": float(selected["pt_error_transform_relative_difference"].max()),
            "unusable_projection_rows": unusable_rows,
        },
        "runtime": runtime,
        "input_sha256": {
            "root": sha256(args.input_root),
            "truth_leptons": sha256(args.truth_leptons),
            "gradients": sha256(args.gradients),
            "preflight": sha256(args.preflight),
        },
        "source_sha256": {str(path): sha256(path) for path in args.source},
    }
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    lines = [
        "# Detector-aware uncertainty content canary — fixed 5 events",
        "",
        "## Findings",
        "",
        f"- We processed the five fixed EventIDs and audited the 20 leptons that matched the saved selection.",
        f"- The pT projection was available for {int(event_metrics['all_four_uncertainties_usable'].sum())}/5 events.",
        "- This distance uses a local linear Gaussian approximation with fixed eta and phi and independent leptons. It covers only part of the detector response.",
        "",
        "## Event-level pT projections",
        "",
        "| event | channel | role | side | z | linear flip probability | usable |",
        "|---|---|---|---|---:|---:|---|",
    ]
    for row in event_metrics.itertuples(index=False):
        z_text = "NA" if not math.isfinite(row.pt_projected_z) else f"{row.pt_projected_z:.6g}"
        p_text = "NA" if not math.isfinite(row.linear_gaussian_flip_probability) else f"{row.linear_gaussian_flip_probability:.6g}"
        lines.append(f"| `{row.event_id}` | {row.channel} | {row.role} | {row.side_class} | {z_text} | {p_text} | {row.all_four_uncertainties_usable} |")
    lines.extend(
        [
            "",
            "## Missing uncertainty",
            "",
            "- Lepton slot 3 (`reco_index=3`) in `1:604:181079` had candidateP4Kind=2 (PF combination) and a stored p4Error of zero.",
            "- This electron has a stored correctedEcalEnergyError of 0.567356646 GeV. We did not substitute it in the denominator because its equivalence to the candidate-P4 error is unestablished.",
            "",
            "## Limitations",
            "",
            "- We used muons only if the candidate pT and muonBestTrack pT agreed to within 1e-5.",
            "- For electrons we projected p4Error for the stored candidateP4Kind onto the relative pT error at fixed direction. This omits the full electron covariance.",
            "- This step excludes a common systematic scale, correlations between leptons, eta and phi variations, and switches of the internal Z1 branch.",
            "- The flip probability is a local linear Gaussian approximation. It cannot determine whether a physical pairing is correct.",
        ]
    )
    (args.output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    artifacts = [
        args.input_root,
        args.preflight,
        object_path,
        event_path,
        args.output_dir / "summary.json",
        args.output_dir / "REPORT.md",
    ]
    for name in ("compile.log", "cmsrun.log", "cmsrun_complete.txt", "runtime_environment.txt"):
        path = args.output_dir / name
        if path.exists():
            artifacts.append(path)
    (args.output_dir / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(path)}  {path.name}" for path in artifacts) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
