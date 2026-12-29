"""Event-level pairing stability from fixed 101-event MC and 22 real-data records.

The rule-derived stability quantities are computed exactly.  A separate fixed
logistic model uses only kinematics that are not algebraic inputs to the rule
label; its performance is evaluated with repeated out-of-fold prediction.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / "outputs" / "pairing-stability-observables-101"
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "work" / "mpl-cache-stability-observables"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


RULE_DIR = Path(__file__).resolve().parent.parent / "pairing-rule-strength-101"
ATLAS_DIR = Path(__file__).resolve().parent.parent / "failure_atlas_101"
QUICK_DIR = Path(__file__).resolve().parent.parent / "stage4_cms_open_data/outputs/quick"
INPUTS = {
    RULE_DIR / "event_classification_101.csv": "5032164C27187A346E0E92C2A2564D874AF59445C8A93628FD7A99537A57360C",
    RULE_DIR / "pairings_202.csv": "04F826BF184982150B5B6AB3E0A72F4FBA10611DF40047CF2BF4B88BDBC97AE6",
    ATLAS_DIR / "events_101.csv": "FE2D1AAB28FD1310B3B9C45918B23F4E537A863E6A6C3518CE51A764F13F7FE5",
    QUICK_DIR / "quick_candidates.csv": "D9F9830F8CBC45AC8A4A60A19D6164070303A4F90EC93A570D568D680C96462D",
    QUICK_DIR / "quick_matchings.csv": "15F0AA74972C78A11AC974C3A983D320744828A17FBC15AAF407BE108C9495BA",
}
MZ = 91.2
LOW_W = 0.5
HIGH_W = 1.0
NEAR_TIE_GEV = 1.0
RANDOM_SEED = 20260803
REPEATS = 20
KINEMATIC_NUMERIC = [
    "m4l_gev",
    "pt4l_gev",
    "min_lepton_pt_gev",
    "max_abs_eta",
    "min_all_pair_delta_r",
]
KINEMATIC_LABELS = {
    "m4l_gev": "m(4l)",
    "pt4l_gev": "pT(4l)",
    "min_lepton_pt_gev": "minimum lepton pT",
    "max_abs_eta": "maximum |eta|",
    "min_all_pair_delta_r": "minimum all-pair DeltaR",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def verify_inputs(mc_only: bool = False) -> dict[str, str]:
    observed = {}
    for path, expected in INPUTS.items():
        if mc_only and path.parent == QUICK_DIR:
            continue
        actual = sha256(path)
        if actual != expected:
            raise RuntimeError(f"Input hash mismatch for {path}: {actual}")
        observed[str(path)] = actual
    return observed


def analytic_crossing(a: pd.Series, b: pd.Series) -> float | None:
    delta_d1 = float(a.d1_gev) ** 2 - float(b.d1_gev) ** 2
    delta_d2 = float(a.d2_gev) ** 2 - float(b.d2_gev) ** 2
    denominator = delta_d1 - delta_d2
    if abs(denominator) < 1e-12:
        return None
    return -delta_d2 / denominator


def selection_entropy_from_crossing(crossing: float | None) -> float:
    """Entropy of the selected pairing for uniform w in [0.5, 1]."""
    if crossing is None or not LOW_W < crossing < HIGH_W:
        return 0.0
    p = (crossing - LOW_W) / (HIGH_W - LOW_W)
    p = min(p, 1.0 - p)
    if p <= 0.0:
        return 0.0
    return float(-(p * math.log(p) + (1.0 - p) * math.log(1.0 - p)) / math.log(2.0))


def enrich_mc() -> tuple[pd.DataFrame, pd.DataFrame]:
    classes = pd.read_csv(RULE_DIR / "event_classification_101.csv")
    pairs = pd.read_csv(RULE_DIR / "pairings_202.csv")
    atlas = pd.read_csv(ATLAS_DIR / "events_101.csv")
    if len(classes) != 101 or len(pairs) != 202 or len(atlas) != 101:
        raise RuntimeError("Expected fixed 101-event inputs")

    pair_rows = []
    for event_id, group in pairs.groupby("event_id", sort=True):
        group = group.sort_values("matching_id").reset_index(drop=True)
        if len(group) != 2:
            raise RuntimeError(f"Expected two pairings for {event_id}")
        a, b = group.iloc[0], group.iloc[1]
        crossing = analytic_crossing(a, b)
        cost_a_ref = 0.75 * a.d1_gev**2 + 0.25 * a.d2_gev**2
        cost_b_ref = 0.75 * b.d1_gev**2 + 0.25 * b.d2_gev**2
        normalized_ref_margin = abs(cost_a_ref - cost_b_ref) / (abs(cost_a_ref) + abs(cost_b_ref) + 1e-12)
        pair_rows.append({
            "event_id": event_id,
            "analytic_crossing_all": crossing,
            "selection_entropy": selection_entropy_from_crossing(crossing),
            "normalized_cost_margin_w0p75": normalized_ref_margin,
            "z1_distance_gap_gev_recomputed": abs(float(a.d1_gev) - float(b.d1_gev)),
            "z2_distance_gap_gev": abs(float(a.d2_gev) - float(b.d2_gev)),
            "pair_mass_structure_distance": math.hypot(
                float(a.d1_gev) - float(b.d1_gev),
                float(a.d2_gev) - float(b.d2_gev),
            ),
        })
    derived = pd.DataFrame(pair_rows)
    merged = classes.merge(derived, on="event_id", validate="one_to_one").merge(
        atlas[["event_id", "m4l_gev", "pt4l_gev", "min_lepton_pt_gev", "max_abs_eta", "min_all_pair_delta_r"]],
        on="event_id",
        validate="one_to_one",
    )
    merged["nonstable"] = (merged.classification != "stable").astype(int)
    if merged.nonstable.sum() != 36:
        raise RuntimeError("Expected 36 nonstable events")
    return merged.sort_values(["run", "luminosityBlock", "event"]).reset_index(drop=True), pairs


def oriented_auc(values: np.ndarray, labels: np.ndarray) -> tuple[float, str]:
    raw = roc_auc_score(labels, values)
    return (float(raw), "higher") if raw >= 0.5 else (float(1.0 - raw), "lower")


def bh_adjust(pvalues: list[float]) -> list[float]:
    values = np.asarray(pvalues, dtype=float)
    order = np.argsort(values)
    adjusted = np.empty_like(values)
    running = 1.0
    for rank_index in range(len(values) - 1, -1, -1):
        original_index = order[rank_index]
        rank = rank_index + 1
        running = min(running, values[original_index] * len(values) / rank)
        adjusted[original_index] = running
    return adjusted.tolist()


def feature_associations(events: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(RANDOM_SEED)
    labels = events.nonstable.to_numpy(int)
    rows = []
    for feature in KINEMATIC_NUMERIC:
        values = events[feature].to_numpy(float)
        auc, direction = oriented_auc(values, labels)
        boot = []
        for _ in range(2000):
            indices = rng.integers(0, len(events), len(events))
            sampled_labels = labels[indices]
            if len(np.unique(sampled_labels)) < 2:
                continue
            sampled_auc = roc_auc_score(sampled_labels, values[indices])
            boot.append(sampled_auc if direction == "higher" else 1.0 - sampled_auc)
        stable = values[labels == 0]
        nonstable = values[labels == 1]
        pvalue = float(mannwhitneyu(nonstable, stable, alternative="two-sided").pvalue)
        rows.append({
            "feature": feature,
            "label": KINEMATIC_LABELS[feature],
            "nonstable_median": float(np.median(nonstable)),
            "stable_median": float(np.median(stable)),
            "nonstable_direction": direction,
            "oriented_auc": auc,
            "bootstrap_95ci_low": float(np.quantile(boot, 0.025)),
            "bootstrap_95ci_high": float(np.quantile(boot, 0.975)),
            "mann_whitney_p": pvalue,
        })
    qvalues = bh_adjust([row["mann_whitney_p"] for row in rows])
    for row, qvalue in zip(rows, qvalues):
        row["bh_fdr_q"] = qvalue
    return pd.DataFrame(rows).sort_values("oriented_auc", ascending=False).reset_index(drop=True)


def repeated_oof_logistic(events: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    x = events[KINEMATIC_NUMERIC + ["channel"]].copy()
    y = events.nonstable.to_numpy(int)
    preprocessor = ColumnTransformer([
        ("numeric", StandardScaler(), KINEMATIC_NUMERIC),
        ("channel", OneHotEncoder(drop="if_binary", handle_unknown="ignore"), ["channel"]),
    ])
    model = Pipeline([
        ("preprocess", preprocessor),
        ("model", LogisticRegression(C=1.0, class_weight="balanced", solver="liblinear", random_state=RANDOM_SEED)),
    ])
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=REPEATS, random_state=RANDOM_SEED)
    probability_sum = np.zeros(len(events), dtype=float)
    prediction_count = np.zeros(len(events), dtype=int)
    fold_aucs = []
    for train, test in cv.split(x, y):
        model.fit(x.iloc[train], y[train])
        probabilities = model.predict_proba(x.iloc[test])[:, 1]
        probability_sum[test] += probabilities
        prediction_count[test] += 1
        if len(np.unique(y[test])) == 2:
            fold_aucs.append(roc_auc_score(y[test], probabilities))
    if not np.all(prediction_count == REPEATS):
        raise RuntimeError("Unexpected repeated-CV prediction count")
    probabilities = probability_sum / prediction_count
    predictions = (probabilities >= 0.5).astype(int)
    metrics = {
        "roc_auc_pooled_repeated_oof": float(roc_auc_score(y, probabilities)),
        "balanced_accuracy_threshold_0p5": float(balanced_accuracy_score(y, predictions)),
        "brier_score": float(brier_score_loss(y, probabilities)),
        "mean_fold_roc_auc": float(np.mean(fold_aucs)),
        "sd_fold_roc_auc": float(np.std(fold_aucs, ddof=1)),
        "n_splits": 5,
        "n_repeats": REPEATS,
    }
    out = events[["event_id", "channel", "classification", "nonstable"]].copy()
    out["oof_nonstable_probability"] = probabilities
    out["oof_prediction_at_0p5"] = predictions
    out["oof_prediction_count"] = prediction_count
    return out, metrics


def parse_leptons(row: pd.Series) -> list[dict[str, float | int | str]]:
    combined = json.loads(row.z1_pair) + json.loads(row.z2_pair)
    leptons = []
    for item in combined:
        leptons.append({
            "flavor": str(item[0]),
            "charge": int(item[1]),
            "pt": abs(float(item[2])),
            "eta": float(item[3]),
            "phi": float(item[4]),
            "source_index": int(item[5]),
        })
    unique = {(item["flavor"], item["source_index"]): item for item in leptons}
    if len(unique) != 4:
        raise RuntimeError("Expected four unique leptons")
    return list(unique.values())


def delta_r(a: dict, b: dict) -> float:
    dphi = (float(a["phi"]) - float(b["phi"]) + math.pi) % (2.0 * math.pi) - math.pi
    return math.hypot(float(a["eta"]) - float(b["eta"]), dphi)


def real_reference_table() -> pd.DataFrame:
    candidates = pd.read_csv(QUICK_DIR / "quick_candidates.csv")
    matchings = pd.read_csv(QUICK_DIR / "quick_matchings.csv")
    selected = candidates[
        (candidates.role == "data") & (candidates.primary_route == True) & (candidates.channel == "4e")
    ].copy()
    keys = ["sample", "run", "luminosityBlock", "event", "channel"]
    joined = matchings.merge(selected[keys + ["m4l"]], on=keys, validate="many_to_one")
    if len(selected) != 22 or len(joined) != 44:
        raise RuntimeError("Expected 22 fixed real-data 4e records and 44 pairings")
    joined["d1_gev"] = (joined.mZ1 - MZ).abs()
    joined["d2_gev"] = (joined.mZ2 - MZ).abs()
    rows = []
    for key, group in joined.groupby(keys, sort=True):
        group = group.sort_values("matching_index").reset_index(drop=True)
        a, b = group.iloc[0], group.iloc[1]
        crossing = analytic_crossing(a, b)
        z1_gap = abs(float(a.d1_gev) - float(b.d1_gev))
        flips = crossing is not None and LOW_W <= crossing <= HIGH_W
        classification = "near_tie" if z1_gap <= NEAR_TIE_GEV else ("rule_dependent" if flips else "stable")
        official = group.sort_values("official_score_rank").iloc[0]
        leptons = parse_leptons(official)
        rows.append({
            "sample": key[0], "run": key[1], "luminosityBlock": key[2], "event": key[3],
            "event_id": f"{key[1]}:{key[2]}:{key[3]}", "channel": key[4],
            "m4l_gev": float(official.m4l), "reference_classification": classification,
            "z1_distance_gap_gev": z1_gap,
            "analytic_crossing_all": crossing,
            "selection_entropy": selection_entropy_from_crossing(crossing),
            "min_lepton_pt_gev": min(float(item["pt"]) for item in leptons),
            "max_abs_eta": max(abs(float(item["eta"])) for item in leptons),
            "min_all_pair_delta_r": min(
                delta_r(leptons[i], leptons[j]) for i in range(4) for j in range(i + 1, 4)
            ),
            "electron_quality_status": "unvalidated_missing_isolation_or_formal_id",
            "physics_candidate_interpretation_allowed": False,
        })
    return pd.DataFrame(rows).sort_values(["run", "luminosityBlock", "event"]).reset_index(drop=True)


def plot_results(events: pd.DataFrame, associations: pd.DataFrame, predictions: pd.DataFrame, real: pd.DataFrame) -> None:
    colors = {"stable": "#367a5b", "rule_dependent": "#b45b35", "near_tie": "#6e5aa8"}
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.2))
    counts = events.classification.value_counts().reindex(["stable", "rule_dependent", "near_tie"])
    axes[0].bar(["Stable", "Rule-dependent", "Near tie"], counts, color=[colors[x] for x in counts.index])
    axes[0].set_ylabel("Events / 101")
    axes[0].set_title("Exact rule-sensitivity class")
    axes[0].tick_params(axis="x", rotation=18)
    for index, value in enumerate(counts):
        axes[0].text(index, value + 1, str(int(value)), ha="center")
    for classification, group in events.groupby("classification"):
        axes[1].scatter(
            group.z1_distance_gap_gev_recomputed,
            group.selection_entropy,
            s=35,
            alpha=0.8,
            label=classification.replace("_", " "),
            color=colors[classification],
        )
    axes[1].set_xlabel("Z1-distance gap [GeV]")
    axes[1].set_ylabel("Selection entropy across rules")
    axes[1].set_title("Direct event-level stability")
    axes[1].legend(frameon=False, fontsize=8)
    merged = predictions.merge(events[["event_id", "nonstable"]], on="event_id", suffixes=("", "_check"))
    axes[2].hist(
        merged.loc[merged.nonstable == 0, "oof_nonstable_probability"], bins=np.linspace(0, 1, 11),
        alpha=0.65, label="stable", color=colors["stable"],
    )
    axes[2].hist(
        merged.loc[merged.nonstable == 1, "oof_nonstable_probability"], bins=np.linspace(0, 1, 11),
        alpha=0.65, label="nonstable", color=colors["rule_dependent"],
    )
    axes[2].set_xlabel("Repeated-OOF nonstable probability")
    axes[2].set_ylabel("Events")
    axes[2].set_title("Independent-kinematics model")
    axes[2].legend(frameon=False)
    for ax in axes:
        ax.grid(alpha=0.18)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUTPUT / "stability_and_prediction.png", dpi=190, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.2))
    ordered = associations.sort_values("oriented_auc")
    y = np.arange(len(ordered))
    axes[0].errorbar(
        ordered.oriented_auc,
        y,
        xerr=[ordered.oriented_auc - ordered.bootstrap_95ci_low, ordered.bootstrap_95ci_high - ordered.oriented_auc],
        fmt="o",
        color="#245f8f",
        ecolor="#7ba1bd",
        capsize=3,
    )
    axes[0].axvline(0.5, color="#777777", ls="--", lw=1)
    axes[0].set_yticks(y, ordered.label)
    axes[0].set_xlim(0.35, 1.0)
    axes[0].set_xlabel("Oriented AUC with bootstrap 95% interval")
    axes[0].set_title("Single independent observables")
    real_counts = real.reference_classification.value_counts().reindex(["stable", "rule_dependent", "near_tie"], fill_value=0)
    axes[1].bar(["Stable", "Rule-dependent", "Near tie"], real_counts, color=[colors[x] for x in real_counts.index])
    axes[1].set_ylabel("Unvalidated 4e records / 22")
    axes[1].set_title("Real-data reference application\n(not a physics-candidate count)")
    axes[1].tick_params(axis="x", rotation=18)
    for index, value in enumerate(real_counts):
        axes[1].text(index, value + 0.2, str(int(value)), ha="center")
    for ax in axes:
        ax.grid(alpha=0.18)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUTPUT / "observable_associations_and_real_reference.png", dpi=190, bbox_inches="tight")
    plt.close(fig)


def write_report(events: pd.DataFrame, associations: pd.DataFrame, metrics: dict, real: pd.DataFrame) -> None:
    counts = events.classification.value_counts()
    real_counts = real.reference_classification.value_counts()
    strongest = associations.iloc[0]
    report = f"""# Sensitivity to the pairing rule and event-level stability in four-lepton events

## Conclusion

- We recovered the classifications for 101 simulated events, with {counts.get('stable', 0)} stable, {counts.get('rule_dependent', 0)} rule-dependent and {counts.get('near_tie', 0)} near ties.
- For each event, `selection_entropy` measures changes across the rule family (0 for a constant selection and 1 for a flip at the midpoint).
- A fixed logistic regression used separate kinematic variables to identify the 36 non-stable events, excluding pair masses, flip points and score differences used in defining the labels. Repeated out-of-fold ROC AUC was {metrics['roc_auc_pooled_repeated_oof']:.3f}, balanced accuracy was {metrics['balanced_accuracy_threshold_0p5']:.3f} and the Brier score was {metrics['brier_score']:.3f}.
- The strongest exploratory single-variable separation came from `{strongest['label']}` with AUC {strongest['oriented_auc']:.3f} (bootstrap 95% interval [{strongest['bootstrap_95ci_low']:.3f}, {strongest['bootstrap_95ci_high']:.3f}], BH q={strongest['bh_fdr_q']:.3g}). This search used the same 101 events and lacks independent validation.

## Avoiding circular prediction

`analytic_flip_weight`, Z1/Z2 mass differences, C(w) and the best–second gap enter the stability labels directly. We excluded them to prevent recalculating the target from model inputs.

The model used only the following fixed inputs.

- m(4l)
- pT(4l)
- Minimum lepton pT
- Maximum |eta|
- Minimum DeltaR over all lepton pairs
- Channel (4e/4mu)

We repeated stratified five-fold cross-validation {REPEATS} times, predicting each event {REPEATS} times on folds excluded from training. We fixed the 0.5 threshold and model settings before viewing results and performed no model selection or hyperparameter search.

## Application to collision data for reference

We applied the same formula to the 22 existing Run2012B 4e records with two OSSF pairings.

- Stable, {real_counts.get('stable', 0)}
- Rule-dependent, {real_counts.get('rule_dependent', 0)}
- Near ties, {real_counts.get('near_tie', 0)}

The 22 records contain missing electron isolation values and lack formal electron identification. These counts describe the sensitivity of the saved kinematic records to the rule. They cannot estimate a fraction of validated physics candidates. Four 2e2mu records were excluded because only one complete OSSF matching is available.

## Interpretation

`selection_entropy` measures changes in selection over w in [0.5,1]. It has no probability-of-correctness interpretation. Stability cannot establish physical correctness, and instability cannot identify background. The primary evaluation used no generator ancestry.

## Scope

- No new downloads
- No new CMS event processing
- 101 existing simulated events with two pairings each
- 22 existing 4e records from data for reference
- Source artifacts unchanged and input SHA-256 values verified
"""
    (OUTPUT / "REPORT.md").write_text(report, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mc-only", action="store_true",
                        help="Recompute the MC tables without the remote quick-run matching file.")
    args = parser.parse_args()
    input_hashes = verify_inputs(mc_only=args.mc_only)
    destination = OUTPUT / "mc_only" if args.mc_only else OUTPUT
    destination.mkdir(parents=True, exist_ok=True)
    events, pairs = enrich_mc()
    associations = feature_associations(events)
    predictions, metrics = repeated_oof_logistic(events)

    events.to_csv(destination / "mc_event_stability_101.csv", index=False)
    associations.to_csv(destination / "independent_feature_associations.csv", index=False)
    predictions.to_csv(destination / "cross_validated_predictions_101.csv", index=False)
    if args.mc_only:
        summary = {
            "scope": "MC only. No real-data reprocessing.",
            "mc_events": len(events), "mc_pairings": len(pairs),
            "mc_classification_counts": {str(k): int(v) for k, v in events.classification.value_counts().items()},
            "independent_kinematics_model": metrics,
            "input_sha256": input_hashes,
        }
        (destination / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return

    real = real_reference_table()
    real.to_csv(OUTPUT / "real_data_reference_4e_22.csv", index=False)
    plot_results(events, associations, predictions, real)
    write_report(events, associations, metrics, real)
    shutil.copy2(__file__, OUTPUT / Path(__file__).name)

    summary = {
        "status": "success",
        "fixed_scope": {
            "mc_events": len(events),
            "mc_pairings": len(pairs),
            "real_4e_reference_records": len(real),
            "new_downloads": 0,
            "new_cms_event_processing": 0,
        },
        "mc_classification_counts": {str(k): int(v) for k, v in events.classification.value_counts().items()},
        "direct_stability": {
            "selection_entropy_min": float(events.selection_entropy.min()),
            "selection_entropy_median": float(events.selection_entropy.median()),
            "selection_entropy_max": float(events.selection_entropy.max()),
            "events_with_positive_selection_entropy": int((events.selection_entropy > 0).sum()),
        },
        "independent_kinematics_model": metrics,
        "real_reference_classification_counts": {
            str(k): int(v) for k, v in real.reference_classification.value_counts().items()
        },
        "interpretation_limits": [
            "selection_entropy measures sensitivity to the fixed rule family, not probability of correctness",
            "the kinematics model excludes algebraic label inputs but is evaluated on only 101 events",
            "the 22 real-data 4e records have unvalidated electron quality and are not physics-candidate counts",
        ],
        "input_sha256": input_hashes,
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    artifact_names = [
        "REPORT.md",
        "mc_event_stability_101.csv",
        "independent_feature_associations.csv",
        "cross_validated_predictions_101.csv",
        "real_data_reference_4e_22.csv",
        "stability_and_prediction.png",
        "observable_associations_and_real_reference.png",
        "summary.json",
        Path(__file__).name,
    ]
    hash_lines = [f"{sha256(OUTPUT / name)}  {name}" for name in artifact_names]
    (OUTPUT / "artifact_sha256.txt").write_text("\n".join(hash_lines) + "\n", encoding="ascii")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
