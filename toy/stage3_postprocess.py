"""Derive compact Stage 3 audit tables from immutable full-run artifacts."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
STAGE3 = ROOT / "outputs" / "stage3"
TABLES = STAGE3 / "tables"
EVENTS = STAGE3 / "events"


def truth_rank_summary() -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []
    manifest = pd.read_csv(TABLES / "event_manifest.csv")
    grouped: dict[tuple[str, float], list[Path]] = {}
    for filename in manifest["file"]:
        path = EVENTS / filename
        with np.load(path) as event:
            key = (str(event["model"].item()), float(event["width_ratio"].item()))
        grouped.setdefault(key, []).append(path)
    for (model, width), paths in sorted(grouped.items()):
        counts = np.zeros(3, dtype=np.int64)
        valid = 0
        for path in paths:
            with np.load(path) as event:
                rank = event["truth_rank_chi2"]
                selection = (
                    (event["label"] == 1)
                    & event["valid_four"].astype(bool)
                    & (event["truth_matching"] >= 0)
                )
                rank = rank[selection]
                valid += rank.size
                counts += np.array([(rank == value).sum() for value in (1, 2, 3)])
        rows.append(
            {
                "model": model,
                "width_ratio": width,
                "n_truth_events": valid,
                "rank1_fraction": counts[0] / valid,
                "rank2_fraction": counts[1] / valid,
                "rank3_fraction": counts[2] / valid,
            }
        )
    return pd.DataFrame(rows)


def information_loss_summary(js_floor: float = 0.02) -> pd.DataFrame:
    distance = pd.read_csv(TABLES / "distance_summary.csv")
    js = distance[distance["metric"] == "js_divergence"].copy()
    rows: list[dict[str, float | str]] = []
    for (model, observable), group in js.groupby(["model", "observable"], sort=True):
        group = group.sort_values("width_ratio")
        baseline = float(group.iloc[0]["mean"])
        final = float(group.iloc[-1]["mean"])
        below_floor = group[group["mean"] <= js_floor]
        below_quarter = group[group["mean"] <= 0.25 * baseline]
        below_tenth = group[group["mean"] <= 0.10 * baseline]
        rows.append(
            {
                "model": model,
                "observable": observable,
                "baseline_js": baseline,
                "final_js": final,
                "final_fraction_of_baseline": final / baseline,
                "first_width_js_le_0p02": (
                    float(below_floor.iloc[0]["width_ratio"]) if len(below_floor) else np.nan
                ),
                "first_width_le_25pct_baseline": (
                    float(below_quarter.iloc[0]["width_ratio"]) if len(below_quarter) else np.nan
                ),
                "first_width_le_10pct_baseline": (
                    float(below_tenth.iloc[0]["width_ratio"]) if len(below_tenth) else np.nan
                ),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    rank = truth_rank_summary()
    loss = information_loss_summary()
    rank.to_csv(TABLES / "truth_rank_summary.csv", index=False)
    loss.to_csv(TABLES / "information_loss_summary.csv", index=False)
    print(f"truth_rank_summary rows={len(rank)}")
    print(f"information_loss_summary rows={len(loss)}")


if __name__ == "__main__":
    main()
