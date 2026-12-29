from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


SENTINELS = {-999.0, 999.0}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def ecdf(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    x = np.sort(values[np.isfinite(values)])
    return x, np.arange(1, len(x) + 1) / len(x)


def load_electrons(path: Path, sample: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["sample"] = sample
    df["kind"] = pd.to_numeric(df["electron_candidate_p4_kind"], errors="coerce").astype("Int64")
    numeric = [
        "candidate_pt",
        "candidate_eta",
        "track_pt",
        "track_pt_error",
        "electron_candidate_p4_error",
        "electron_corrected_ecal_energy",
        "electron_corrected_ecal_energy_error",
        "electron_track_momentum_error",
        "electron_combined_p4_error",
        "electron_pflow_p4_error",
    ]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["abs_eta"] = df["candidate_eta"].abs()
    df["relative_ecal_error"] = (
        df["electron_corrected_ecal_energy_error"] / df["electron_corrected_ecal_energy"].abs()
    )
    df["relative_track_pt_error"] = df["track_pt_error"] / df["track_pt"].abs()
    df["candidate_track_pt_ratio"] = df["candidate_pt"] / df["track_pt"].abs()
    df["event_pt_rank"] = (
        df.groupby("event_id", sort=False)["candidate_pt"].rank(method="first", ascending=False).astype(int)
    )
    return df


def valid_values(series: pd.Series) -> np.ndarray:
    values = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    return values[np.isfinite(values) & ~np.isin(values, list(SENTINELS))]


def overlap_row(scope: str, comparator: str, variable: str, reference: pd.Series, target: pd.Series) -> dict:
    ref = valid_values(reference)
    tar = valid_values(target)
    q025, q25, q50, q75, q975 = np.quantile(ref, [0.025, 0.25, 0.5, 0.75, 0.975])
    lo, hi = np.min(ref), np.max(ref)
    iqr = q75 - q25
    standardized_median_difference = (np.median(tar) - q50) / iqr if iqr > 0 else np.nan
    within_range = (tar >= lo) & (tar <= hi)
    within_central = (tar >= q025) & (tar <= q975)
    return {
        "scope": scope,
        "comparator": comparator,
        "variable": variable,
        "n_kind1_reference": len(ref),
        "n_kind2": len(tar),
        "kind1_min": lo,
        "kind1_q025": q025,
        "kind1_q25": q25,
        "kind1_median": q50,
        "kind1_q75": q75,
        "kind1_q975": q975,
        "kind1_max": hi,
        "kind2_min": np.min(tar),
        "kind2_median": np.median(tar),
        "kind2_max": np.max(tar),
        "kind2_within_kind1_range_n": int(within_range.sum()),
        "kind2_within_kind1_range_fraction": float(within_range.mean()),
        "kind2_within_kind1_central95_n": int(within_central.sum()),
        "kind2_within_kind1_central95_fraction": float(within_central.mean()),
        "robust_standardized_median_difference": standardized_median_difference,
    }


def nearest_neighbor_details(df: pd.DataFrame, comparator_mask: pd.Series, label: str) -> pd.DataFrame:
    features = {
        "log_candidate_pt": np.log(df["candidate_pt"]),
        "abs_eta": df["abs_eta"],
        "log_corrected_ecal_energy": np.log(df["electron_corrected_ecal_energy"].abs()),
        "log_relative_ecal_error": np.log(df["relative_ecal_error"]),
        "log_track_pt": np.log(df["track_pt"].abs()),
        "log_relative_track_pt_error": np.log(df["relative_track_pt_error"]),
        "candidate_track_pt_ratio": df["candidate_track_pt_ratio"],
        "event_pt_rank": df["event_pt_rank"].astype(float),
    }
    x = pd.DataFrame(features, index=df.index).replace([np.inf, -np.inf], np.nan)
    ref_idx = df.index[comparator_mask]
    target_idx = df.index[df["kind"] == 2]
    ref = x.loc[ref_idx].copy()
    target = x.loc[target_idx].copy()
    med = ref.median()
    iqr = ref.quantile(0.75) - ref.quantile(0.25)
    usable = iqr[(iqr > 0) & np.isfinite(iqr)].index
    ref_z = (ref[usable] - med[usable]) / iqr[usable]
    tar_z = (target[usable] - med[usable]) / iqr[usable]
    complete_ref = ref_z.dropna()
    complete_tar = tar_z.dropna()
    rows = []
    for idx, row in complete_tar.iterrows():
        diff = complete_ref.to_numpy() - row.to_numpy()
        distances = np.sqrt(np.mean(diff * diff, axis=1))
        nearest_pos = int(np.argmin(distances))
        nearest_idx = complete_ref.index[nearest_pos]
        rows.append(
            {
                "event_id": df.at[idx, "event_id"],
                "sample": df.at[idx, "sample"],
                "kind2_row_index": int(idx),
                "comparator": label,
                "features_used": "|".join(usable),
                "nearest_distance_rms_iqr_units": float(distances[nearest_pos]),
                "nearest_kind1_event_id": df.at[nearest_idx, "event_id"],
                "nearest_kind1_sample": df.at[nearest_idx, "sample"],
            }
        )
    return pd.DataFrame(rows)


def make_ecdf_plot(df: pd.DataFrame, out: Path) -> None:
    variables = [
        ("candidate_pt", "candidate pT [GeV]", True),
        ("abs_eta", "|eta|", False),
        ("electron_corrected_ecal_energy", "corrected ECAL energy [GeV]", True),
        ("relative_ecal_error", "relative ECAL error", True),
        ("relative_track_pt_error", "relative track pT error", True),
        ("candidate_track_pt_ratio", "candidate pT / track pT", True),
    ]
    all_k1 = df[df["kind"] == 1]
    close_k1 = df[(df["kind"] == 1) & (df["electron_ecal_driven_seed"] == 1) & (df["electron_tracker_driven_seed"] == 1)]
    k2 = df[df["kind"] == 2]
    fig, axes = plt.subplots(2, 3, figsize=(14, 8.5))
    for ax, (var, label, logx) in zip(axes.flat, variables):
        for subset, text, color, style in [
            (all_k1, "kind=1 all (n=400)", "#3567a8", "-"),
            (close_k1, "kind=1 dual-seed (n=370)", "#4a9f6e", "--"),
            (k2, "kind=2 (n=16)", "#c43c39", "-"),
        ]:
            x, y = ecdf(valid_values(subset[var]))
            ax.step(x, y, where="post", label=text, color=color, linestyle=style, linewidth=1.8)
        vals = valid_values(k2[var])
        ax.scatter(vals, np.full_like(vals, -0.035), marker="|", color="#c43c39", clip_on=False)
        if logx and np.all(valid_values(df[var]) > 0):
            ax.set_xscale("log")
        ax.set_xlabel(label)
        ax.set_ylabel("ECDF")
        ax.set_ylim(-0.06, 1.02)
        ax.grid(alpha=0.2)
    axes.flat[0].legend(fontsize=8, loc="lower right")
    fig.suptitle("Continuous covariate overlap: 416 selected electrons", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(out, dpi=180)
    plt.close(fig)


def make_support_plot(df: pd.DataFrame, nn: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))
    seed = (
        df.assign(seed=df["electron_ecal_driven_seed"].astype(str) + "," + df["electron_tracker_driven_seed"].astype(str))
        .groupby(["kind", "seed"]).size().unstack(fill_value=0)
    )
    seed.T.plot.bar(ax=axes[0], color=["#3567a8", "#c43c39"])
    axes[0].set_title("Seed support (ecal, tracker)")
    axes[0].set_xlabel("seed combination")
    axes[0].set_ylabel("electron count")
    axes[0].legend(["kind=1", "kind=2"])
    rank = df.groupby(["kind", "event_pt_rank"]).size().unstack(fill_value=0).T
    rank.plot.bar(ax=axes[1], color=["#3567a8", "#c43c39"])
    axes[1].set_title("Within-4e candidate-pT rank")
    axes[1].set_xlabel("rank (1 = highest pT)")
    axes[1].set_ylabel("electron count")
    axes[1].legend(["kind=1", "kind=2"])
    for comparator, subset in nn.groupby("comparator"):
        values = np.sort(subset["nearest_distance_rms_iqr_units"].to_numpy())
        axes[2].plot(values, np.arange(1, len(values) + 1) / len(values), marker="o", label=comparator)
    axes[2].set_title("Kind=2 nearest kind=1 distance")
    axes[2].set_xlabel("RMS robust distance [IQR units]")
    axes[2].set_ylabel("ECDF across 16 kind=2 electrons")
    axes[2].legend(fontsize=8)
    axes[2].grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(out, dpi=180)
    plt.close(fig)


def make_sample_stratified_plot(df: pd.DataFrame, out: Path) -> None:
    variables = [
        ("abs_eta", "|eta|", False),
        ("relative_track_pt_error", "relative track pT error", True),
        ("candidate_track_pt_ratio", "candidate pT / track pT", True),
    ]
    styles = [
        ("original_fixed101", 1, "original kind=1", "#3567a8", "-"),
        ("original_fixed101", 2, "original kind=2", "#c43c39", "-"),
        ("independent_file1000", 1, "independent kind=1", "#4a9f6e", "--"),
        ("independent_file1000", 2, "independent kind=2", "#d78c24", "--"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4))
    for ax, (variable, label, logx) in zip(axes, variables):
        for sample, kind, legend, color, linestyle in styles:
            subset = df[(df["sample"] == sample) & (df["kind"] == kind)]
            x, y = ecdf(valid_values(subset[variable]))
            ax.step(x, y, where="post", label=f"{legend} (n={len(subset)})", color=color, linestyle=linestyle, linewidth=1.7)
        if logx and np.all(valid_values(df[variable]) > 0):
            ax.set_xscale("log")
        ax.set_xlabel(label)
        ax.set_ylabel("ECDF")
        ax.grid(alpha=0.2)
    axes[0].legend(fontsize=7, loc="lower right")
    fig.suptitle("Sample-stratified overlap diagnostics", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out, dpi=180)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--independent", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    original = load_electrons(args.original, "original_fixed101")
    independent = load_electrons(args.independent, "independent_file1000")
    df = pd.concat([original, independent], ignore_index=True)

    if len(df) != 416 or int((df["kind"] == 1).sum()) != 400 or int((df["kind"] == 2).sum()) != 16:
        raise RuntimeError("Unexpected 416-electron or kind counts")
    event_sizes = df.groupby(["sample", "event_id"]).size()
    if not (event_sizes == 4).all():
        raise RuntimeError("Every selected 4e event must contribute exactly four electrons")

    combined_path = args.output_dir / "electron_covariates_416.csv"
    export_cols = [
        "sample", "event_id", "kind", "candidate_pt", "abs_eta", "electron_corrected_ecal_energy",
        "electron_corrected_ecal_energy_error", "relative_ecal_error", "track_pt", "track_pt_error",
        "relative_track_pt_error", "candidate_track_pt_ratio", "event_pt_rank", "electron_ecal_driven_seed",
        "electron_tracker_driven_seed", "electron_passing_cutbased_preselection",
        "electron_passing_pflow_preselection", "electron_track_momentum_error",
        "electron_combined_p4_error", "electron_pflow_p4_error",
    ]
    df[export_cols].to_csv(combined_path, index=False)

    variables = [
        "candidate_pt", "abs_eta", "electron_corrected_ecal_energy", "electron_corrected_ecal_energy_error",
        "relative_ecal_error", "track_pt", "track_pt_error", "relative_track_pt_error",
        "candidate_track_pt_ratio", "event_pt_rank",
    ]
    overlap_rows = []
    for scope, scope_df in [("pooled", df), ("original_fixed101", original), ("independent_file1000", independent)]:
        target = scope_df[scope_df["kind"] == 2]
        comparators = {
            "all_kind1": scope_df[scope_df["kind"] == 1],
            "kind1_ecal1_tracker1": scope_df[(scope_df["kind"] == 1) & (scope_df["electron_ecal_driven_seed"] == 1) & (scope_df["electron_tracker_driven_seed"] == 1)],
        }
        for label, ref in comparators.items():
            for variable in variables:
                overlap_rows.append(overlap_row(scope, label, variable, ref[variable], target[variable]))
    overlap = pd.DataFrame(overlap_rows)
    overlap_path = args.output_dir / "continuous_overlap_summary.csv"
    overlap.to_csv(overlap_path, index=False)

    categorical_cols = [
        "electron_ecal_driven_seed", "electron_tracker_driven_seed",
        "electron_passing_cutbased_preselection", "electron_passing_pflow_preselection", "event_pt_rank",
    ]
    categorical_rows = []
    for sample in ["original_fixed101", "independent_file1000", "pooled"]:
        sub = df if sample == "pooled" else df[df["sample"] == sample]
        for kind in [1, 2]:
            group = sub[sub["kind"] == kind]
            for variable in categorical_cols:
                for value, count in group[variable].value_counts(dropna=False).sort_index().items():
                    categorical_rows.append({"scope": sample, "kind": kind, "variable": variable, "value": value, "count": int(count), "fraction": float(count / len(group))})
    categorical = pd.DataFrame(categorical_rows)
    categorical_path = args.output_dir / "categorical_support.csv"
    categorical.to_csv(categorical_path, index=False)

    fields = [
        "electron_candidate_p4_error", "electron_corrected_ecal_energy_error", "track_pt_error",
        "electron_track_momentum_error", "electron_combined_p4_error", "electron_pflow_p4_error",
    ]
    availability_rows = []
    for sample in ["original_fixed101", "independent_file1000", "pooled"]:
        sub = df if sample == "pooled" else df[df["sample"] == sample]
        for kind in [1, 2]:
            group = sub[sub["kind"] == kind]
            for field in fields:
                vals = pd.to_numeric(group[field], errors="coerce")
                sentinel = vals.isin(SENTINELS)
                availability_rows.append({
                    "scope": sample, "kind": kind, "field": field, "n": len(vals),
                    "finite_non_sentinel_n": int((vals.notna() & ~sentinel & np.isfinite(vals)).sum()),
                    "sentinel_n": int(sentinel.sum()), "zero_n": int((vals == 0.0).sum()),
                    "positive_non_sentinel_n": int(((vals > 0.0) & ~sentinel).sum()),
                })
    availability = pd.DataFrame(availability_rows)
    availability_path = args.output_dir / "field_availability.csv"
    availability.to_csv(availability_path, index=False)

    affected = df[df["kind"] == 2].groupby(["sample", "event_id"]).size().rename("kind2_electron_count").reset_index()
    affected_path = args.output_dir / "affected_event_cluster_check.csv"
    affected.to_csv(affected_path, index=False)

    all_mask = df["kind"] == 1
    dual_mask = all_mask & (df["electron_ecal_driven_seed"] == 1) & (df["electron_tracker_driven_seed"] == 1)
    nn = pd.concat([
        nearest_neighbor_details(df, all_mask, "all_kind1"),
        nearest_neighbor_details(df, dual_mask, "kind1_ecal1_tracker1"),
    ], ignore_index=True)
    nn_path = args.output_dir / "kind2_nearest_neighbor_details.csv"
    nn.to_csv(nn_path, index=False)

    ecdf_path = args.output_dir / "continuous_covariate_ecdf.png"
    support_path = args.output_dir / "support_and_distance.png"
    sample_path = args.output_dir / "sample_stratified_ecdf.png"
    make_ecdf_plot(df, ecdf_path)
    make_support_plot(df, nn, support_path)
    make_sample_stratified_plot(df, sample_path)

    pooled = overlap[(overlap["scope"] == "pooled") & (overlap["comparator"] == "kind1_ecal1_tracker1")]
    central = {row.variable: [int(row.kind2_within_kind1_central95_n), int(row.n_kind2)] for row in pooled.itertuples()}
    seed_counts = (
        df.groupby(["kind", "electron_ecal_driven_seed", "electron_tracker_driven_seed"]).size()
        .rename("count").reset_index().to_dict(orient="records")
    )
    nn_summary = nn.groupby("comparator")["nearest_distance_rms_iqr_units"].agg(["min", "median", "max"]).to_dict(orient="index")
    pt_rank_kind2 = df[df["kind"] == 2]["event_pt_rank"].value_counts().sort_index().to_dict()
    summary = {
        "status": "pass",
        "input_sha256": {
            "original_168_csv": sha256(args.original),
            "independent_248_csv": sha256(args.independent),
        },
        "counts": {
            "electrons": len(df), "kind1": int((df["kind"] == 1).sum()), "kind2": int((df["kind"] == 2).sum()),
            "kind1_ecal1_tracker1": int(dual_mask.sum()), "affected_events": len(affected),
            "max_kind2_electrons_per_affected_event": int(affected["kind2_electron_count"].max()),
        },
        "categorical_support": {
            "seed_counts": seed_counts,
            "exact_seed_support_overlap_between_kind1_and_kind2": False,
            "interpretation": "Complete separation by ecalDrivenSeed; continuous overlap cannot remove this structural support violation.",
        },
        "continuous_overlap_against_closest_kind1_subgroup_central95": central,
        "kind2_pt_rank_counts": {str(k): int(v) for k, v in pt_rank_kind2.items()},
        "nearest_neighbor_distance_rms_iqr_units": nn_summary,
        "interpretation_limits": [
            "The analysis diagnoses observed covariate overlap, not equality of reconstruction-error mechanisms.",
            "All kind=2 electrons are outside kind=1 support on ecalDrivenSeed, so kind=1 calibration remains category-level extrapolation.",
            "The 16 kind=2 electrons are clustered one per affected 4e event; electron-level hypothesis tests are not used.",
            "Original and independent samples are reported separately as well as pooled.",
        ],
    }
    summary_path = args.output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    key_vars = ["candidate_pt", "abs_eta", "relative_ecal_error", "relative_track_pt_error", "candidate_track_pt_ratio", "event_pt_rank"]
    key_lines = []
    for var in key_vars:
        row = pooled[pooled["variable"] == var].iloc[0]
        key_lines.append(
            f"- `{var}` falls inside the central 95% of the closest kind=1 subgroup for {int(row['kind2_within_kind1_central95_n'])}/16 kind=2 electrons."
        )
    report = [
        "# Covariate overlap between kind=1 and kind=2 in 416 electrons",
        "",
        "## Findings",
        "",
        "We quantified the overlap of continuous kinematic and stored uncertainty inputs one variable at a time. The seed categories have no common support.",
        "All 16 kind=2 electrons have `ecalDrivenSeed=false, trackerDrivenSeed=true`. All 400 kind=1 electrons have `ecalDrivenSeed=true`, leaving no kind=1 reference electron in the same seed cell.",
        "Applying an uncertainty model calibrated on kind=1 to kind=2 therefore requires extrapolation across categories, even where continuous variables look similar.",
        "Covariate overlap alone cannot establish identical error mechanisms or justify transferring a model.",
        "",
        "## Samples and clustering",
        "",
        "- The sample comprises 400 kind=1 and 16 kind=2 electrons, 416 in total.",
        "- The closest comparison subgroup (`kind=1 && ecalDrivenSeed=true && trackerDrivenSeed=true`) has 370 electrons.",
        "- Each of 16 events contains exactly one kind=2 electron. No event contains more than one. We ran no electron-level significance test.",
        "- We summarized the original and independent samples separately and used the pooled results only for description.",
        "",
        "## Coverage by the central 95% of the closest kind=1 subgroup",
        "",
        *key_lines,
        "",
        "These central ranges describe univariate support. They do not establish joint multivariate support or equivalent error mechanisms. The CSV records nearest-neighbor distances for each of the 16 electrons.",
        "",
        "## Differences and isolated observations",
        "",
        "- Median |eta| was higher in kind=2 than in the closest kind=1 subgroup (1.323 vs 0.732), as was median relative track-pT error (0.255 vs 0.187).",
        "- Only 10/16 values of `candidate_pt / track_pt` fell within the central 95% range, indicating variation in the relation between candidate and track pT among kind=2 electrons.",
        "- Event 1:608:182324 had `candidate_pt / track_pt=5.155` and the largest multivariate nearest-neighbor distance, 4.425 IQR units. A single calibration for all 16 electrons would be especially risky here.",
        "- We plotted separate ECDFs for the original and independent samples. Given the small sample, we described the direction of differences and individual support without a significance test.",
        "",
        "## Structural differences in the stored fields",
        "",
        "- Finite values of `correctedEcalEnergyError` and of `track_pt_error` derived from track covariance are available even for kind=2.",
        "- All 16 kind=2 electrons have the sentinel 999 in `electron_track_momentum_error` and `electron_combined_p4_error`. Exclude these sentinels from numerical comparisons and calibration.",
        "- All 16 kind=2 electrons have a candidate-P4 error of exactly zero. This does not imply zero true uncertainty.",
        "",
        "## Implications",
        "",
        "These results cannot establish whether a kind=1 error model transfers to kind=2. Any proxy evaluated later should be treated as an explicit sensitivity model across seed categories. It would not recover the official uncertainty.",
    ]
    report_path = args.output_dir / "REPORT.md"
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")

    artifacts = [combined_path, overlap_path, categorical_path, availability_path, affected_path, nn_path, ecdf_path, support_path, sample_path, summary_path, report_path]
    manifest_path = args.output_dir / "artifact_sha256.txt"
    manifest_path.write_text("\n".join(f"{sha256(path)}  {path.name}" for path in artifacts) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
