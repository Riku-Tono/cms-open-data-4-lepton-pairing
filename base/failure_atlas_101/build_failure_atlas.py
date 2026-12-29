from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import shutil
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import beta, binomtest, mannwhitneyu

matplotlib.use("Agg")
import matplotlib.pyplot as plt


Z_MASS_GEV = 91.2
BOOTSTRAP_REPS = 5000
BOOTSTRAP_SEED = 20260803


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def event_key(row: pd.Series | dict[str, object]) -> tuple[int, int, int]:
    return (int(row["run"]), int(row["luminosityBlock"]), int(row["event"]))


def four_vector(row: pd.Series | dict[str, object]) -> np.ndarray:
    pt = float(row["reco_pt"])
    eta = float(row["reco_eta"])
    phi = float(row["reco_phi"])
    mass = abs(float(row["reco_mass"]))
    px = pt * math.cos(phi)
    py = pt * math.sin(phi)
    pz = pt * math.sinh(eta)
    energy = math.sqrt(max(0.0, px * px + py * py + pz * pz + mass * mass))
    return np.array([energy, px, py, pz], dtype=float)


def invariant_mass(vector: np.ndarray) -> float:
    mass2 = vector[0] ** 2 - float(np.dot(vector[1:], vector[1:]))
    return math.sqrt(max(0.0, mass2))


def delta_phi(a: float, b: float) -> float:
    return (a - b + math.pi) % (2.0 * math.pi) - math.pi


def delta_r(a: pd.Series | dict[str, object], b: pd.Series | dict[str, object]) -> float:
    return math.hypot(
        float(a["reco_eta"]) - float(b["reco_eta"]),
        delta_phi(float(a["reco_phi"]), float(b["reco_phi"])),
    )


def parse_pairing(text: str) -> list[tuple[int, int]]:
    pairs: list[tuple[int, int]] = []
    for token in text.split("|"):
        i, j = token.split("-")
        pairs.append((int(i), int(j)))
    return pairs


def pairing_delta_rs(rows: list[dict[str, object]], text: str) -> list[float]:
    return [delta_r(rows[i], rows[j]) for i, j in parse_pairing(text)]


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    low = 0.0 if k == 0 else float(beta.ppf(alpha / 2.0, k, n - k + 1))
    high = 1.0 if k == n else float(beta.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    return low, high


def bh_adjust(p_values: list[float]) -> list[float]:
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    running = 1.0
    m = len(p)
    for reverse_rank in range(m - 1, -1, -1):
        index = order[reverse_rank]
        rank = reverse_rank + 1
        running = min(running, p[index] * m / rank)
        adjusted[index] = min(1.0, running)
    return adjusted.tolist()


def bootstrap_auc(
    failures: np.ndarray, correct: np.ndarray, direction_high: bool, rng: np.random.Generator
) -> tuple[float, float]:
    values: list[float] = []
    for _ in range(BOOTSTRAP_REPS):
        f = rng.choice(failures, size=len(failures), replace=True)
        c = rng.choice(correct, size=len(correct), replace=True)
        comparisons = f[:, None] - c[None, :]
        auc = float(np.mean(comparisons > 0.0) + 0.5 * np.mean(comparisons == 0.0))
        values.append(auc if direction_high else 1.0 - auc)
    return tuple(float(x) for x in np.quantile(values, [0.025, 0.975]))


def build_event_table(
    events: pd.DataFrame, leptons: pd.DataFrame, matchings: pd.DataFrame
) -> pd.DataFrame:
    lepton_groups = {
        key: group.sort_values(["reco_type", "reco_index"]).to_dict("records")
        for key, group in leptons.groupby(["run", "luminosityBlock", "event"], sort=False)
    }
    matching_groups = {
        key: group.sort_values("matching_id")
        for key, group in matchings.groupby(["run", "luminosityBlock", "event"], sort=False)
    }
    rows_out: list[dict[str, object]] = []
    for _, event in events.iterrows():
        if event["channel"] not in ("4e", "4mu"):
            continue
        key = event_key(event)
        event_leptons = lepton_groups[key]
        event_matchings = matching_groups[key]
        assert len(event_leptons) == 4
        assert len(event_matchings) == 2
        assert int(event_matchings["is_truth"].sum()) == 1

        vectors = [four_vector(row) for row in event_leptons]
        total = np.sum(vectors, axis=0)
        pairwise_dr = [
            delta_r(event_leptons[i], event_leptons[j])
            for i in range(4)
            for j in range(i + 1, 4)
        ]
        best_id = int(event["best_matching_id"])
        best = event_matchings[event_matchings["matching_id"] == best_id].iloc[0]
        truth = event_matchings[event_matchings["is_truth"] == 1].iloc[0]
        nontruth = event_matchings[event_matchings["is_truth"] == 0].iloc[0]
        chosen_dr = pairing_delta_rs(event_leptons, str(best["pairing"]))
        truth_dr = pairing_delta_rs(event_leptons, str(truth["pairing"]))
        cross_dr = pairing_delta_rs(event_leptons, str(nontruth["pairing"]))

        lepton_pts = [float(row["reco_pt"]) for row in event_leptons]
        abs_etas = [abs(float(row["reco_eta"])) for row in event_leptons]
        reco_gen_dr = [float(row["match_delta_r"]) for row in event_leptons]
        rows_out.append(
            {
                "run": key[0],
                "luminosityBlock": key[1],
                "event": key[2],
                "event_id": f"{key[0]}:{key[1]}:{key[2]}",
                "channel": str(event["channel"]),
                "correct": int(event["best_is_truth"]),
                "outcome": "correct" if int(event["best_is_truth"]) else "failure",
                "valid_matching_count": int(event["valid_matching_count"]),
                "chosen_pairing": str(best["pairing"]),
                "truth_pairing": str(truth["pairing"]),
                "m4l_gev": invariant_mass(total),
                "pt4l_gev": math.hypot(total[1], total[2]),
                "min_lepton_pt_gev": min(lepton_pts),
                "max_lepton_pt_gev": max(lepton_pts),
                "scalar_lepton_pt_gev": sum(lepton_pts),
                "max_abs_eta": max(abs_etas),
                "min_all_pair_delta_r": min(pairwise_dr),
                "chosen_mz1_gev": float(best["m_z1_gev"]),
                "chosen_mz2_gev": float(best["m_z2_gev"]),
                "chosen_z1_distance_gev": float(best["z1_distance_gev"]),
                "chosen_pair_dr_mean": float(np.mean(chosen_dr)),
                "chosen_pair_dr_max": max(chosen_dr),
                "alternative_z1_distance_gev": float(
                    event_matchings[event_matchings["matching_id"] != best_id]["z1_distance_gev"].iloc[0]
                ),
                "score_gap": float(event["score_gap"]),
                "z1_distance_gap_gev": float(event["best_second_z1_distance_gap_gev"]),
                "matching_entropy": float(event["matching_entropy"]),
                "truth_mz1_gev": float(truth["m_z1_gev"]),
                "truth_mz2_gev": float(truth["m_z2_gev"]),
                "truth_z1_distance_gev": float(truth["z1_distance_gev"]),
                "truth_pair_dr_mean": float(np.mean(truth_dr)),
                "truth_pair_dr_max": max(truth_dr),
                "cross_pair_dr_mean": float(np.mean(cross_dr)),
                "cross_pair_dr_max": max(cross_dr),
                "mean_reco_gen_delta_r": float(np.mean(reco_gen_dr)),
                "max_reco_gen_delta_r": max(reco_gen_dr),
            }
        )
    frame = pd.DataFrame(rows_out)
    assert len(frame) == 101
    assert int(frame["correct"].sum()) == 59
    assert set(frame["valid_matching_count"]) == {2}
    return frame


def accuracy_table(events: pd.DataFrame) -> pd.DataFrame:
    groups = [("4e+4mu", events), ("4e", events[events.channel == "4e"]), ("4mu", events[events.channel == "4mu"])]
    rows: list[dict[str, object]] = []
    for name, group in groups:
        n = len(group)
        k = int(group.correct.sum())
        low, high = clopper_pearson(k, n)
        test = binomtest(k, n, 0.5, alternative="two-sided")
        rows.append(
            {
                "group": name,
                "n": n,
                "correct": k,
                "failures": n - k,
                "accuracy": k / n,
                "exact_95ci_low": low,
                "exact_95ci_high": high,
                "exact_two_sided_p_vs_0p5": float(test.pvalue),
            }
        )
    return pd.DataFrame(rows)


FEATURES = [
    ("m4l_gev", "observable", "m(4l) [GeV]"),
    ("pt4l_gev", "observable", "pT(4l) [GeV]"),
    ("min_lepton_pt_gev", "observable", "minimum lepton pT [GeV]"),
    ("max_abs_eta", "observable", "maximum |eta|"),
    ("min_all_pair_delta_r", "observable", "minimum all-pair DeltaR"),
    ("chosen_mz2_gev", "observable_rule", "chosen m(Z2) [GeV]"),
    ("chosen_pair_dr_mean", "observable_rule", "chosen-pair mean DeltaR"),
    ("z1_distance_gap_gev", "rule_geometry", "best-second Z1 distance gap [GeV]"),
    ("score_gap", "rule_geometry", "best-second score gap"),
    ("matching_entropy", "rule_geometry", "score-softmax entropy"),
    ("truth_mz1_gev", "truth_assisted", "truth-pair m(Z1) [GeV]"),
    ("truth_mz2_gev", "truth_assisted", "truth-pair m(Z2) [GeV]"),
    ("truth_z1_distance_gev", "truth_assisted", "truth-pair |m(Z1)-91.2| [GeV]"),
    ("truth_pair_dr_mean", "truth_assisted", "truth-pair mean DeltaR"),
    ("cross_pair_dr_mean", "truth_assisted", "cross-pair mean DeltaR"),
    ("max_reco_gen_delta_r", "truth_assisted", "maximum reco-gen DeltaR"),
]


def feature_table(events: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    rows: list[dict[str, object]] = []
    p_values: list[float] = []
    for name, tier, label in FEATURES:
        failures = events.loc[events.correct == 0, name].to_numpy(dtype=float)
        correct = events.loc[events.correct == 1, name].to_numpy(dtype=float)
        test = mannwhitneyu(failures, correct, alternative="two-sided")
        raw_auc = float(test.statistic) / (len(failures) * len(correct))
        direction_high = raw_auc >= 0.5
        oriented_auc = raw_auc if direction_high else 1.0 - raw_auc
        ci_low, ci_high = bootstrap_auc(failures, correct, direction_high, rng)
        rows.append(
            {
                "feature": name,
                "tier": tier,
                "label": label,
                "failure_median": float(np.median(failures)),
                "failure_q25": float(np.quantile(failures, 0.25)),
                "failure_q75": float(np.quantile(failures, 0.75)),
                "correct_median": float(np.median(correct)),
                "correct_q25": float(np.quantile(correct, 0.25)),
                "correct_q75": float(np.quantile(correct, 0.75)),
                "failure_direction": "higher" if direction_high else "lower",
                "oriented_auc": oriented_auc,
                "bootstrap_95ci_low": ci_low,
                "bootstrap_95ci_high": ci_high,
                "mann_whitney_two_sided_p": float(test.pvalue),
            }
        )
        p_values.append(float(test.pvalue))
    adjusted = bh_adjust(p_values)
    for row, q in zip(rows, adjusted):
        row["bh_fdr_q"] = q
    return pd.DataFrame(rows).sort_values(["tier", "oriented_auc"], ascending=[True, False])


def set_plot_style() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 140,
            "savefig.dpi": 180,
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.alpha": 0.18,
        }
    )


def plot_accuracy(table: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    y = np.arange(len(table))[::-1]
    values = table.accuracy.to_numpy()
    lows = values - table.exact_95ci_low.to_numpy()
    highs = table.exact_95ci_high.to_numpy() - values
    ax.errorbar(values, y, xerr=np.vstack([lows, highs]), fmt="o", color="#2b6f9f", capsize=4, lw=1.5)
    ax.axvline(0.5, color="#9b3c38", linestyle="--", lw=1.2, label="chance = 0.50")
    for yi, (_, row) in zip(y, table.iterrows()):
        ax.text(min(0.77, row.accuracy + 0.018), yi, f"{int(row.correct)}/{int(row.n)} = {row.accuracy:.3f}", va="center")
    ax.set_yticks(y, table.group)
    ax.set_xlim(0.35, 0.78)
    ax.set_xlabel("Truth-pairing accuracy (exact 95% CI)")
    ax.set_title("CMS MC same-flavour pairing: current fixed 1,000-event run")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)


def plot_feature_atlas(events: pd.DataFrame, output: Path) -> None:
    selected = [
        ("m4l_gev", "m(4l) [GeV]"),
        ("pt4l_gev", "pT(4l) [GeV]"),
        ("min_lepton_pt_gev", "min lepton pT [GeV]"),
        ("max_abs_eta", "max |eta|"),
        ("truth_mz2_gev", "truth-pair m(Z2) [GeV]"),
        ("truth_z1_distance_gev", "truth |m(Z1)-91.2| [GeV]"),
        ("truth_pair_dr_mean", "truth-pair mean DeltaR"),
        ("max_reco_gen_delta_r", "max reco-gen DeltaR"),
    ]
    fig, axes = plt.subplots(2, 4, figsize=(12.5, 6.2))
    rng = np.random.default_rng(20260804)
    for ax, (feature, label) in zip(axes.flat, selected):
        groups = [
            events.loc[events.correct == 1, feature].to_numpy(),
            events.loc[events.correct == 0, feature].to_numpy(),
        ]
        box = ax.boxplot(groups, positions=[0, 1], widths=0.5, patch_artist=True, showfliers=False)
        box["boxes"][0].set_facecolor("#83b4d3")
        box["boxes"][1].set_facecolor("#d9968f")
        for i, values in enumerate(groups):
            jitter = rng.normal(0.0, 0.045, size=len(values))
            ax.scatter(i + jitter, values, s=9, alpha=0.55, color="#263746", edgecolors="none")
        ax.set_xticks([0, 1], ["correct\n(n=59)", "failure\n(n=42)"])
        ax.set_ylabel(label)
    fig.suptitle("Failure atlas: event context and truth-assisted diagnostics", y=1.01, fontsize=12)
    fig.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)


def plot_confidence_failures(events: pd.DataFrame, output: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
    colors = np.where(events.correct.to_numpy() == 1, "#2b6f9f", "#b34b45")
    axes[0].scatter(events.z1_distance_gap_gev, events.truth_z1_distance_gev, c=colors, s=28, alpha=0.72)
    axes[0].set_xlabel("Best-second Z1-distance gap [GeV]")
    axes[0].set_ylabel("Truth-pair |m(Z1)-91.2| [GeV]")
    axes[0].set_title("Confident failures exist")
    failure = events[events.correct == 0].sort_values("z1_distance_gap_gev", ascending=False).head(3)
    offsets = [(5, 7), (5, -11), (-48, 5)]
    for (_, row), offset in zip(failure.iterrows(), offsets):
        axes[0].annotate(
            str(int(row.event)),
            (row.z1_distance_gap_gev, row.truth_z1_distance_gev),
            xytext=offset,
            textcoords="offset points",
            fontsize=7,
        )

    log_entropy = np.log10(events.matching_entropy.to_numpy() + 1e-18)
    bins = np.linspace(float(log_entropy.min()), float(log_entropy.max()) + 1e-9, 18)
    axes[1].hist(log_entropy[events.correct.to_numpy() == 1], bins=bins, alpha=0.62, label="correct", color="#2b6f9f")
    axes[1].hist(log_entropy[events.correct.to_numpy() == 0], bins=bins, alpha=0.62, label="failure", color="#b34b45")
    axes[1].set_xlabel("log10(score-softmax entropy + 1e-18)")
    axes[1].set_ylabel("Events")
    axes[1].set_title("Low entropy does not imply correctness")
    axes[1].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(output, bbox_inches="tight")
    plt.close(fig)


def write_report(
    output: Path,
    accuracy: pd.DataFrame,
    feature_stats: pd.DataFrame,
    events: pd.DataFrame,
    input_hashes: dict[str, str],
) -> None:
    overall = accuracy.iloc[0]
    failures = events[events.correct == 0]
    top = failures.sort_values("z1_distance_gap_gev", ascending=False).head(10)
    observable = feature_stats[feature_stats.tier == "observable"].sort_values("oriented_auc", ascending=False)
    truth_assisted = feature_stats[feature_stats.tier == "truth_assisted"].sort_values("oriented_auc", ascending=False)
    entropy_correct = events.loc[events.correct == 1, "matching_entropy"].mean()
    entropy_failure = events.loc[events.correct == 0, "matching_entropy"].mean()
    failure_gt20 = int((failures.truth_z1_distance_gev > 20.0).sum())
    failure_gt30 = int((failures.truth_z1_distance_gev > 30.0).sum())
    correct_gt20 = int(((events.correct == 1) & (events.truth_z1_distance_gev > 20.0)).sum())

    lines = [
        "# Mismatches in 101 simulated CMS events",
        "",
        "## Scope",
        "",
        "- The audit used only the saved Stage 4T outputs for 1,000 fixed events. It required no further CMS processing or data acquisition.",
        "- The primary analysis used 101 4e/4mu events. Each 2e2mu event has just one opposite-sign same-flavour (OSSF) matching and was excluded.",
        "- All 101 events had two valid complete OSSF matchings and one generator matching. A uniform random choice has probability 0.5 of matching the record.",
        "- The original CSVs were unchanged. See manifest.json for input SHA-256 values.",
        "",
        "## Results",
        "",
        f"- Overall agreement {int(overall.correct)}/{int(overall.n)} = {overall.accuracy:.4f}, Clopper–Pearson 95% CI [{overall.exact_95ci_low:.4f}, {overall.exact_95ci_high:.4f}].",
        f"- Two-sided exact binomial test against 0.5, p={overall.exact_two_sided_p_vs_0p5:.4f}. The 101 events alone cannot establish above-chance agreement.",
        f"- {len(failures)}/101 mismatches. Mean score-softmax entropy was {entropy_correct:.4f} for matches and {entropy_failure:.4f} for mismatches. Low entropy does not guarantee agreement.",
        "",
        "### By channel",
        "",
        "| channel | correct/n | accuracy | exact 95% CI | p vs 0.5 |",
        "|---|---:|---:|---:|---:|",
    ]
    for _, row in accuracy.iloc[1:].iterrows():
        lines.append(
            f"| {row.group} | {int(row.correct)}/{int(row.n)} | {row.accuracy:.4f} | [{row.exact_95ci_low:.4f}, {row.exact_95ci_high:.4f}] | {row.exact_two_sided_p_vs_0p5:.4f} |"
        )

    lines += [
        "",
        "## Exploratory associations with mismatches",
        "",
        "Single-variable AUCs measure separation between mismatches and matches, with the direction chosen to give AUC ≥ 0.5. Intervals use 5,000 group-stratified bootstrap samples. Mann–Whitney tests give p values, and the Benjamini–Hochberg adjustment across 16 quantities gives q values. These associations were explored within the same 101 events and lack independent validation.",
        "",
        "### Observables only, excluding rule scores",
        "",
        "| feature | failure median | correct median | failure direction | AUC [95% CI] | BH q |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for _, row in observable.head(5).iterrows():
        lines.append(
            f"| {row.label} | {row.failure_median:.4g} | {row.correct_median:.4g} | {row.failure_direction} | {row.oriented_auc:.3f} [{row.bootstrap_95ci_low:.3f}, {row.bootstrap_95ci_high:.3f}] | {row.bh_fdr_q:.3g} |"
        )

    lines += [
        "",
        "### Generator-assisted diagnostics unavailable to a reconstruction algorithm",
        "",
        "| feature | failure median | correct median | failure direction | AUC [95% CI] | BH q |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for _, row in truth_assisted.head(6).iterrows():
        lines.append(
            f"| {row.label} | {row.failure_median:.4g} | {row.correct_median:.4g} | {row.failure_direction} | {row.oriented_auc:.3f} [{row.bootstrap_95ci_low:.3f}, {row.bootstrap_95ci_high:.3f}] | {row.bh_fdr_q:.3g} |"
        )

    lines += [
        "",
        "### Main pattern distinguishing mismatches",
        "",
        f"- In all 42 mismatches, even the closer of the two pairs defined by the generator Z indices lay over 20 GeV from 91.2 GeV. The distance exceeded 30 GeV in {failure_gt30}/42.",
        f"- Among the 59 matches, {correct_gt20}/59 exceeded 20 GeV. The median generator-paired m(Z1) was 43.40 GeV for mismatches and 84.75 GeV for matches.",
        "- The fixed rule chooses a crossed pair if its mass lies closer to 91.2 GeV. Many mismatches therefore reflect a large disagreement between the ancestry label and the closest-to-Z choice, even when the rule has a clear preference.",
        "- This does not establish a generator error. The CSVs alone cannot distinguish identical-flavour history conventions, Z status-copy handling, mother(0)-only traversal or physical pairing ambiguity.",
    ]

    lines += [
        "",
        "## Mismatches with large score gaps",
        "",
        "Here confidence refers to the gap between the best and second-best Z1 distances. It has no probability calibration. The table shows the ten largest gaps among mismatches.",
        "",
        "| event | channel | gap [GeV] | truth mZ1 | truth mZ2 | chosen mZ1 | chosen mZ2 | m4l | pT4l |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, row in top.iterrows():
        lines.append(
            f"| {int(row.event)} | {row.channel} | {row.z1_distance_gap_gev:.2f} | {row.truth_mz1_gev:.2f} | {row.truth_mz2_gev:.2f} | {row.chosen_mz1_gev:.2f} | {row.chosen_mz2_gev:.2f} | {row.m4l_gev:.2f} | {row.pt4l_gev:.2f} |"
        )

    lines += [
        "",
        "## Interpretation",
        "",
        "1. The 58.4% point estimate has a 95% interval that includes 0.5. This fixed sample does not establish above-chance agreement.",
        "2. Some mismatches occur when the mass rule strongly favours its chosen pairing. Ambiguity alone cannot describe the pattern.",
        "3. No clear separation emerged for pT(4l), minimum lepton pT, eta, m(4l) or reco–gen DeltaR in these 101 events. The data do not establish boost, low pT or poor matching as a primary explanation.",
        "4. The softmax entropy depends on a fixed width and temperature. It differs from H(truth|observables) and was lower for mismatches than for matches here.",
        "5. Generator-paired quantities and reco–gen DeltaR are diagnostics unavailable as reconstruction features in collision data.",
        "6. Exploring 16 quantities on the same 101 events generates hypotheses. The proposed next step was to audit the ancestry label before expanding the sample.",
        "",
        "## Files",
        "",
        "- events_101.csv contains derived quantities and outcomes for all 101 events.",
        "- failures_42.csv lists the 42 mismatches.",
        "- high_confidence_failures_top10.csv ranks the ten largest gaps.",
        "- accuracy_summary.csv contains exact intervals and tests against chance.",
        "- feature_associations.csv: medians, AUC bootstrap, p/q",
        "- truth_distance_threshold_counts.csv gives descriptive counts at post hoc distance thresholds.",
        "- accuracy_exact_ci.png / feature_atlas.png / confidence_failures.png",
        "- build_failure_atlas.py regenerates the analysis.",
        "- manifest.json and artifact_sha256.txt document the inputs and outputs.",
    ]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    input_paths = {
        name: args.input_dir / name
        for name in ("truth_events.csv", "truth_leptons.csv", "truth_matchings.csv", "truth_summary.json")
    }
    for path in input_paths.values():
        if not path.exists():
            raise FileNotFoundError(path)
    input_hashes = {name: sha256(path) for name, path in input_paths.items()}

    raw_events = pd.read_csv(input_paths["truth_events.csv"])
    raw_leptons = pd.read_csv(input_paths["truth_leptons.csv"])
    raw_matchings = pd.read_csv(input_paths["truth_matchings.csv"])
    events = build_event_table(raw_events, raw_leptons, raw_matchings)
    accuracy = accuracy_table(events)
    feature_stats = feature_table(events)
    failures = events[events.correct == 0].sort_values("z1_distance_gap_gev", ascending=False)
    top10 = failures.head(10)

    events.to_csv(args.output_dir / "events_101.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    failures.to_csv(args.output_dir / "failures_42.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    top10.to_csv(args.output_dir / "high_confidence_failures_top10.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    accuracy.to_csv(args.output_dir / "accuracy_summary.csv", index=False)
    feature_stats.to_csv(args.output_dir / "feature_associations.csv", index=False)
    threshold_rows: list[dict[str, object]] = []
    for outcome, group in (("correct", events[events.correct == 1]), ("failure", events[events.correct == 0])):
        for threshold in (10.0, 20.0, 30.0):
            threshold_rows.append(
                {
                    "outcome": outcome,
                    "n": len(group),
                    "truth_z1_distance_threshold_gev": threshold,
                    "count_above": int((group.truth_z1_distance_gev > threshold).sum()),
                    "fraction_above": float((group.truth_z1_distance_gev > threshold).mean()),
                    "note": "Post-hoc descriptive threshold; not a preregistered decision rule",
                }
            )
    pd.DataFrame(threshold_rows).to_csv(args.output_dir / "truth_distance_threshold_counts.csv", index=False)

    set_plot_style()
    plot_accuracy(accuracy, args.output_dir / "accuracy_exact_ci.png")
    plot_feature_atlas(events, args.output_dir / "feature_atlas.png")
    plot_confidence_failures(events, args.output_dir / "confidence_failures.png")
    write_report(args.output_dir / "FAILURE_ATLAS_REPORT.md", accuracy, feature_stats, events, input_hashes)
    shutil.copy2(Path(__file__).resolve(), args.output_dir / "build_failure_atlas.py")

    output_files = sorted(path for path in args.output_dir.iterdir() if path.is_file() and path.name not in {"manifest.json", "artifact_sha256.txt"})
    output_hashes = {path.name: sha256(path) for path in output_files}
    manifest = {
        "status": "success",
        "scope": "Existing Stage 4T fixed-1000 outputs; same-flavour 4e/4mu primary sample only",
        "input_dir": str(args.input_dir.resolve()),
        "output_dir": str(args.output_dir.resolve()),
        "input_sha256": input_hashes,
        "counts": {
            "events": len(events),
            "correct": int(events.correct.sum()),
            "failures": int((events.correct == 0).sum()),
            "four_e": int((events.channel == "4e").sum()),
            "four_mu": int((events.channel == "4mu").sum()),
            "all_have_two_valid_matchings": bool((events.valid_matching_count == 2).all()),
        },
        "statistics": {
            "chance_accuracy": 0.5,
            "bootstrap_repetitions": BOOTSTRAP_REPS,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "multiple_testing": "Benjamini-Hochberg across 16 prelisted atlas features",
        },
        "output_sha256": output_hashes,
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    all_output_files = sorted(path for path in args.output_dir.iterdir() if path.is_file() and path.name != "artifact_sha256.txt")
    with (args.output_dir / "artifact_sha256.txt").open("w", encoding="utf-8", newline="\n") as handle:
        for path in all_output_files:
            handle.write(f"{sha256(path)}  {path.name}\n")

    print(json.dumps(manifest["counts"], indent=2))


if __name__ == "__main__":
    main()
