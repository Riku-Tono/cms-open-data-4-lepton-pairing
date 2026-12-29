from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd


MODELS = {
    "ecal_relative": "sigma_u = correctedEcalEnergyError / correctedEcalEnergy",
    "gsf_relative": "sigma_u = GSF-track covariance projected to fractional pT",
    "inverse_variance_independent": "sigma_u = 1/sqrt(1/sigma_ecal^2 + 1/sigma_gsf^2); independence proxy",
    "quadrature_conservative": "sigma_u = sqrt(sigma_ecal^2 + sigma_gsf^2); conservative proxy",
}
CANARY_EXPECTED_Z = {
    "1:604:180905": 31.6785,
    "1:604:181002": 0.772356,
    "1:608:182137": 1.60784,
    "1:608:182396": 24.4876,
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def flip_probability(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def quantile_summary(group: pd.DataFrame) -> dict[str, object]:
    z = group["pt_projected_z"].to_numpy(dtype=float)
    p = group["linear_gaussian_flip_probability"].to_numpy(dtype=float)
    return {
        "events": int(len(group)),
        "z_min": float(np.min(z)),
        "z_q25": float(np.quantile(z, 0.25)),
        "z_median": float(np.median(z)),
        "z_q75": float(np.quantile(z, 0.75)),
        "z_max": float(np.max(z)),
        "events_z_lt_1": int(np.sum(z < 1.0)),
        "events_z_lt_2": int(np.sum(z < 2.0)),
        "flip_probability_median": float(np.median(p)),
        "flip_probability_max": float(np.max(p)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--leptons", required=True, type=Path)
    parser.add_argument("--gradients", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    leptons = pd.read_csv(args.leptons)
    gradients = pd.read_csv(args.gradients)
    if len(leptons) != 404 or leptons["event_id"].nunique() != 101:
        raise RuntimeError("lepton input is not the fixed 404 rows / 101 events")
    if len(gradients) != 101 or gradients["event_id"].nunique() != 101:
        raise RuntimeError("gradient input is not the fixed 101 events")

    leptons = leptons.sort_values(["event_id", "reco_type", "reco_index"]).reset_index(drop=True)
    expected_slots = leptons.groupby("event_id")["lepton_slot"].apply(lambda x: sorted(x.astype(int).tolist()))
    if not all(value == [0, 1, 2, 3] for value in expected_slots):
        raise RuntimeError("lepton slots are not 0..3 for every event")

    leptons["official_sigma_u"] = np.where(
        leptons["reco_type"] == 13,
        leptons["sigma_lnpt_track_from_covariance"],
        leptons["electron_candidate_p4_error"] / leptons["candidate_p"],
    )
    leptons.loc[~leptons["uncertainty_available"].astype(bool), "official_sigma_u"] = np.nan

    missing = leptons[
        (leptons["reco_type"] == 11)
        & (leptons["electron_candidate_p4_kind"] == 2)
        & (leptons["electron_candidate_p4_error"] == 0.0)
    ].copy()
    if len(missing) != 10 or missing["event_id"].nunique() != 10:
        raise RuntimeError("expected exactly 10 kind-2/error-0 electrons in 10 events")
    missing["sigma_ecal_relative"] = (
        missing["electron_corrected_ecal_energy_error"]
        / missing["electron_corrected_ecal_energy"]
    )
    missing["sigma_gsf_relative"] = missing["sigma_lnpt_track_from_covariance"]
    if not (
        np.isfinite(missing[["sigma_ecal_relative", "sigma_gsf_relative"]]).all().all()
        and (missing[["sigma_ecal_relative", "sigma_gsf_relative"]] > 0.0).all().all()
    ):
        raise RuntimeError("one or more alternative-model inputs are unavailable")
    missing["sigma_inverse_variance_independent"] = 1.0 / np.sqrt(
        1.0 / missing["sigma_ecal_relative"] ** 2
        + 1.0 / missing["sigma_gsf_relative"] ** 2
    )
    missing["sigma_quadrature_conservative"] = np.sqrt(
        missing["sigma_ecal_relative"] ** 2 + missing["sigma_gsf_relative"] ** 2
    )

    model_column = {
        "ecal_relative": "sigma_ecal_relative",
        "gsf_relative": "sigma_gsf_relative",
        "inverse_variance_independent": "sigma_inverse_variance_independent",
        "quadrature_conservative": "sigma_quadrature_conservative",
    }
    replacement = missing.set_index(["event_id", "reco_type", "reco_index"])
    base = leptons.set_index(["event_id", "reco_type", "reco_index"])

    event_rows: list[dict[str, object]] = []
    model_names = ["official_complete_case", *MODELS]
    for model in model_names:
        sigma = base["official_sigma_u"].copy()
        if model != "official_complete_case":
            sigma.loc[replacement.index] = replacement[model_column[model]]
        frame = base.copy()
        frame["sigma_u"] = sigma
        for event_name, group in frame.groupby(level="event_id", sort=True):
            group = group.reset_index().sort_values("lepton_slot")
            if group["sigma_u"].isna().any():
                if model == "official_complete_case":
                    continue
                raise RuntimeError(f"model {model} left missing sigma in {event_name}")
            grad_row = gradients.loc[gradients["event_id"] == event_name]
            if len(grad_row) != 1:
                raise RuntimeError(f"missing or duplicate gradient for {event_name}")
            grad_row = grad_row.iloc[0]
            grad = np.array([float(grad_row[f"analytic_exact_mass_u{i}"]) for i in range(4)])
            sigma_u = group["sigma_u"].to_numpy(dtype=float)
            projected_sigma = float(np.sqrt(np.sum((grad * sigma_u) ** 2)))
            margin = float(grad_row["score_margin_gev"])
            z = margin / projected_sigma
            event_rows.append(
                {
                    "model": model,
                    "event_id": event_name,
                    "channel": str(grad_row["channel"]),
                    "side_class": str(grad_row["side_class"]),
                    "affected_kind2_error0": event_name in set(missing["event_id"]),
                    "score_margin_gev": margin,
                    "projected_sigma_g_gev": projected_sigma,
                    "pt_projected_z": z,
                    "linear_gaussian_flip_probability": flip_probability(z),
                }
            )
    metrics = pd.DataFrame(event_rows)

    complete = metrics[metrics["model"] == "official_complete_case"].copy()
    counts = complete.groupby("channel").size().to_dict()
    if counts != {"4e": 32, "4mu": 59}:
        raise RuntimeError(f"complete-case channel counts differ: {counts}")

    for event_name, expected in CANARY_EXPECTED_Z.items():
        actual = complete.loc[complete["event_id"] == event_name, "pt_projected_z"]
        if len(actual) != 1 or not math.isclose(float(actual.iloc[0]), expected, rel_tol=1.0e-5):
            raise RuntimeError(f"canary z reproduction failed for {event_name}: {actual.tolist()}")
    if "1:604:181079" in set(complete["event_id"]):
        raise RuntimeError("known unavailable 181079 unexpectedly entered complete-case results")

    channel_rows: list[dict[str, object]] = []
    for (model, channel), group in metrics.groupby(["model", "channel"], sort=True):
        channel_rows.append({"model": model, "channel": channel, **quantile_summary(group)})
    channel_summary = pd.DataFrame(channel_rows)

    affected = metrics[
        (metrics["model"] != "official_complete_case") & metrics["affected_kind2_error0"]
    ].copy()
    affected_wide = affected.pivot(
        index=["event_id", "channel", "side_class"],
        columns="model",
        values=["projected_sigma_g_gev", "pt_projected_z", "linear_gaussian_flip_probability"],
    )
    affected_wide.columns = [f"{metric}__{model}" for metric, model in affected_wide.columns]
    affected_wide = affected_wide.reset_index()
    z_columns = [column for column in affected_wide if column.startswith("pt_projected_z__")]
    p_columns = [column for column in affected_wide if column.startswith("linear_gaussian_flip_probability__")]
    affected_wide["z_model_min"] = affected_wide[z_columns].min(axis=1)
    affected_wide["z_model_max"] = affected_wide[z_columns].max(axis=1)
    affected_wide["flip_probability_model_min"] = affected_wide[p_columns].min(axis=1)
    affected_wide["flip_probability_model_max"] = affected_wide[p_columns].max(axis=1)

    missing_columns = [
        "event_id",
        "reco_index",
        "candidate_pt",
        "electron_corrected_ecal_energy",
        "electron_corrected_ecal_energy_error",
        "track_pt",
        "track_pt_error",
        "sigma_ecal_relative",
        "sigma_gsf_relative",
        "sigma_inverse_variance_independent",
        "sigma_quadrature_conservative",
    ]
    missing_models = missing[missing_columns].sort_values("event_id")

    metrics_path = args.output_dir / "event_pt_projection_by_model.csv"
    complete_path = args.output_dir / "official_complete_case_91.csv"
    channel_path = args.output_dir / "channel_summary_by_model.csv"
    affected_path = args.output_dir / "affected_10_model_sensitivity.csv"
    missing_path = args.output_dir / "missing_10_model_inputs.csv"
    metrics.to_csv(metrics_path, index=False)
    complete.to_csv(complete_path, index=False)
    channel_summary.to_csv(channel_path, index=False)
    affected_wide.to_csv(affected_path, index=False)
    missing_models.to_csv(missing_path, index=False)

    summary = {
        "status": "pass",
        "scope": {
            "fixed_events": 101,
            "official_complete_case_events": 91,
            "official_complete_case_channels": {"4e": 32, "4mu": 59},
            "affected_events": 10,
            "affected_electrons": 10,
            "eta_phi_fixed": True,
            "cross_lepton_covariance_assumed_zero": True,
            "local_linear_gaussian": True,
        },
        "model_definitions": {
            "official_complete_case": "stored active electron candidate-P4 error or muon best-track covariance; no replacement",
            **MODELS,
        },
        "official_channel_summary": {
            channel: quantile_summary(group)
            for channel, group in complete.groupby("channel", sort=True)
        },
        "affected_10_sensitivity": {
            "z_global_min": float(affected_wide["z_model_min"].min()),
            "z_global_max": float(affected_wide["z_model_max"].max()),
            "flip_probability_global_min": float(affected_wide["flip_probability_model_min"].min()),
            "flip_probability_global_max": float(affected_wide["flip_probability_model_max"].max()),
            "events_with_z_class_crossing_1": int(
                ((affected_wide["z_model_min"] < 1.0) & (affected_wide["z_model_max"] >= 1.0)).sum()
            ),
            "events_with_z_class_crossing_2": int(
                ((affected_wide["z_model_min"] < 2.0) & (affected_wide["z_model_max"] >= 2.0)).sum()
            ),
        },
        "canary_reproduction": {
            "expected_z": CANARY_EXPECTED_Z,
            "relative_tolerance": 1.0e-5,
            "passed": True,
        },
        "limitations": [
            "Alternative models replace only the 10 missing PF-combination electron errors and are not official-error recovery.",
            "The inverse-variance model assumes independence; the quadrature model is a conservative proxy, not a reconstruction algorithm.",
            "All distances are pT-projected with eta/phi fixed, zero cross-lepton covariance, and a local linear Gaussian approximation.",
            "Flip probabilities are model numbers, not measured physical mispairing probabilities.",
        ],
        "input_sha256": {
            "selected_lepton_availability_404.csv": sha256(args.leptons),
            "analytic_vs_finite_difference_101.csv": sha256(args.gradients),
        },
    }
    summary_path = args.output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    report = [
        "# Channel-separated pT projection and missing-electron sensitivity",
        "",
        "## Findings",
        "",
        "- Using only official stored values gave 91 complete cases. We summarized the 59 4μ and 32 4e events separately.",
        "- We substituted values for the 10 missing electron errors only under four explicit alternative models. These substitutions do not recover official uncertainties.",
        "- We reproduced all four usable events from the five-event check within the prescribed tolerance. Event 181079 remained outside the official complete cases.",
        "",
        "## Official complete cases by channel",
        "",
        "| channel | n | z min | z median | z max | z<1 | z<2 | max linear-Gaussian flip |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for channel, group in complete.groupby("channel", sort=True):
        values = quantile_summary(group)
        report.append(
            f"| {channel} | {values['events']} | {values['z_min']:.6g} | {values['z_median']:.6g} | "
            f"{values['z_max']:.6g} | {values['events_z_lt_1']} | {values['events_z_lt_2']} | "
            f"{values['flip_probability_max']:.6g} |"
        )
    report.extend(
        [
            "",
            "## Alternative models",
            "",
            *[f"- `{name}`: {definition}" for name, definition in MODELS.items()],
            "",
            "All four sensitivity models replace only the 10 missing electron errors. Inputs for the other 394 leptons remain unchanged.",
            "",
            "## Limitations",
            "",
            "- The local linear Gaussian model projects pT alone, fixes eta and phi, and sets covariance between leptons to zero.",
            "- The alternative models cannot recover the official PF-combination error.",
            "- The model flip probability does not measure the physical rate of incorrect pairing.",
            "- A separate audit covers independent-sample validation.",
        ]
    )
    report_path = args.output_dir / "REPORT.md"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")

    artifacts = [
        metrics_path,
        complete_path,
        channel_path,
        affected_path,
        missing_path,
        summary_path,
        report_path,
    ]
    (args.output_dir / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(path)}  {path.name}" for path in artifacts) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
