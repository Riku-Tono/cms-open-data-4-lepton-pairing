from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import time
from pathlib import Path



import awkward as ak
import matplotlib
import numpy as np
import pandas as pd
import uproot
from scipy.optimize import curve_fit

matplotlib.use("Agg")
import matplotlib.pyplot as plt


BASE_URL = (
    "root://eospublic.cern.ch//eos/opendata/cms/derived-data/"
    "AOD2NanoAODOutreachTool/ForHiggsTo4Leptons/"
)
SAMPLES = (
    {
        "name": "Run2012B_DoubleElectron",
        "file": "Run2012B_DoubleElectron.root",
        "entries": 21_474_287,
        "flavor": "ee",
    },
    {
        "name": "Run2012B_DoubleMuParked",
        "file": "Run2012B_DoubleMuParked.root",
        "entries": 26_084_708,
        "flavor": "mumu",
    },
)
EVENTS_PER_STRATUM = 5_000
STRATA = 4
MZ = 91.2
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs" / "z-peak-canary"


def fixed_intervals(entries: int) -> tuple[tuple[int, int], ...]:
    starts = tuple((index * entries) // STRATA for index in range(STRATA))
    return tuple((start, start + EVENTS_PER_STRATUM) for start in starts)


def safe_significance(value: ak.Array, error: ak.Array) -> ak.Array:
    denominator = ak.where(abs(error) > 0.0, abs(error), np.nan)
    return abs(value) / denominator


def object_mask(arrays: ak.Array, flavor: str) -> ak.Array:
    if flavor == "ee":
        sip = np.hypot(
            safe_significance(arrays["Electron_dxy"], arrays["Electron_dxyErr"]),
            safe_significance(arrays["Electron_dz"], arrays["Electron_dzErr"]),
        )
        return (
            (arrays["Electron_pt"] > 7.0)
            & (abs(arrays["Electron_eta"]) < 2.5)
            & (arrays["Electron_pfRelIso03_all"] < 0.40)
            & (sip < 4.0)
            & (abs(arrays["Electron_dxy"]) < 0.5)
            & (abs(arrays["Electron_dz"]) < 1.0)
            & np.isfinite(arrays["Electron_pt"])
            & np.isfinite(arrays["Electron_eta"])
            & np.isfinite(sip)
        )
    sip = np.hypot(
        safe_significance(arrays["Muon_dxy"], arrays["Muon_dxyErr"]),
        safe_significance(arrays["Muon_dz"], arrays["Muon_dzErr"]),
    )
    return (
        (arrays["Muon_pt"] > 5.0)
        & (abs(arrays["Muon_eta"]) < 2.4)
        & (arrays["Muon_pfRelIso04_all"] < 0.40)
        & (sip < 4.0)
        & (abs(arrays["Muon_dxy"]) < 0.5)
        & (abs(arrays["Muon_dz"]) < 1.0)
        & np.isfinite(arrays["Muon_pt"])
        & np.isfinite(arrays["Muon_eta"])
        & np.isfinite(sip)
    )


def branch_names(flavor: str) -> tuple[str, ...]:
    prefix = "Electron" if flavor == "ee" else "Muon"
    isolation = "Electron_pfRelIso03_all" if flavor == "ee" else "Muon_pfRelIso04_all"
    return (
        "run",
        "luminosityBlock",
        "event",
        f"{prefix}_charge",
        f"{prefix}_dxy",
        f"{prefix}_dxyErr",
        f"{prefix}_dz",
        f"{prefix}_dzErr",
        f"{prefix}_eta",
        f"{prefix}_mass",
        f"{prefix}_phi",
        f"{prefix}_pt",
        isolation,
    )


def delta_r(first: dict[str, float], second: dict[str, float]) -> float:
    delta_phi = (first["phi"] - second["phi"] + math.pi) % (2.0 * math.pi) - math.pi
    return math.hypot(first["eta"] - second["eta"], delta_phi)


def invariant_mass(first: dict[str, float], second: dict[str, float]) -> float:
    total = np.zeros(4, dtype=float)
    for lepton in (first, second):
        pt = lepton["pt"]
        eta = lepton["eta"]
        phi = lepton["phi"]
        mass = lepton["mass"]
        px = pt * math.cos(phi)
        py = pt * math.sin(phi)
        pz = pt * math.sinh(eta)
        energy = math.sqrt(max(px * px + py * py + pz * pz + mass * mass, 0.0))
        total += np.array([energy, px, py, pz])
    mass_squared = total[0] ** 2 - np.dot(total[1:], total[1:])
    return math.sqrt(max(mass_squared, 0.0))


def fit_model(x: np.ndarray, amplitude: float, center: float, width: float, background: float, slope: float) -> np.ndarray:
    return amplitude * np.exp(-0.5 * ((x - center) / width) ** 2) + background + slope * (x - MZ)


def fit_peak(masses: np.ndarray) -> dict[str, float | str]:
    edges = np.arange(60.0, 121.0, 1.0)
    counts, _ = np.histogram(masses, bins=edges)
    centers = 0.5 * (edges[:-1] + edges[1:])
    fit_mask = (centers >= 75.0) & (centers <= 105.0)
    x = centers[fit_mask]
    y = counts[fit_mask].astype(float)
    initial_center = float(x[np.argmax(y)])
    initial = [max(float(y.max()), 1.0), initial_center, 3.0, max(float(np.median(y)), 0.1), 0.0]
    try:
        parameters, covariance = curve_fit(
            fit_model,
            x,
            y,
            p0=initial,
            sigma=np.sqrt(y + 1.0),
            absolute_sigma=True,
            bounds=([0.0, 85.0, 0.5, 0.0, -np.inf], [np.inf, 97.0, 10.0, np.inf, np.inf]),
            maxfev=50_000,
        )
        errors = np.sqrt(np.diag(covariance))
        return {
            "status": "success",
            "center_gev": float(parameters[1]),
            "center_error_gev": float(errors[1]),
            "width_gev": float(parameters[2]),
            "amplitude": float(parameters[0]),
            "background": float(parameters[3]),
            "slope": float(parameters[4]),
        }
    except Exception as error:
        core = masses[(masses >= 80.0) & (masses <= 100.0)]
        return {
            "status": f"fallback:{type(error).__name__}",
            "center_gev": float(np.median(core)),
            "center_error_gev": float("nan"),
            "width_gev": float(np.std(core)),
            "amplitude": float("nan"),
            "background": float("nan"),
            "slope": float("nan"),
        }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    candidate_rows: list[dict[str, object]] = []
    cutflow_rows: list[dict[str, object]] = []
    sample_summaries: list[dict[str, object]] = []
    all_input_ids: dict[str, set[tuple[int, int, int]]] = {}

    for sample in SAMPLES:
        flavor = str(sample["flavor"])
        prefix = "Electron" if flavor == "ee" else "Muon"
        isolation_name = "Electron_pfRelIso03_all" if flavor == "ee" else "Muon_pfRelIso04_all"
        counters = {"input": 0, "exactly_two": 0, "opposite_charge": 0, "leading_pt": 0, "delta_r": 0}
        input_ids: set[tuple[int, int, int]] = set()
        duplicate_inputs = 0
        requested_bytes = 0
        intervals = fixed_intervals(int(sample["entries"]))
        url = BASE_URL + str(sample["file"])
        with uproot.open(url, object_cache=None, array_cache=None) as root_file:
            tree = root_file["Events"]
            if int(tree.num_entries) != int(sample["entries"]):
                raise RuntimeError(f"Entry count drift for {sample['name']}")
            source = root_file.file.source
            before_file = int(source.num_requested_bytes)
            for interval_index, (entry_start, entry_stop) in enumerate(intervals):
                arrays = tree.arrays(
                    list(branch_names(flavor)),
                    entry_start=entry_start,
                    entry_stop=entry_stop,
                    library="ak",
                )
                if len(arrays) != EVENTS_PER_STRATUM:
                    raise RuntimeError(f"Short interval for {sample['name']}")
                mask = object_mask(arrays, flavor)
                sip = np.hypot(
                    safe_significance(arrays[f"{prefix}_dxy"], arrays[f"{prefix}_dxyErr"]),
                    safe_significance(arrays[f"{prefix}_dz"], arrays[f"{prefix}_dzErr"]),
                )
                for local_index in range(len(arrays)):
                    counters["input"] += 1
                    event_id = (
                        int(arrays["run"][local_index]),
                        int(arrays["luminosityBlock"][local_index]),
                        int(arrays["event"][local_index]),
                    )
                    if event_id in input_ids:
                        duplicate_inputs += 1
                    input_ids.add(event_id)
                    selected_indices = np.flatnonzero(np.asarray(mask[local_index], dtype=bool))
                    if len(selected_indices) != 2:
                        continue
                    counters["exactly_two"] += 1
                    leptons: list[dict[str, float | int]] = []
                    for source_index in selected_indices:
                        leptons.append(
                            {
                                "source_index": int(source_index),
                                "charge": int(arrays[f"{prefix}_charge"][local_index][source_index]),
                                "pt": float(arrays[f"{prefix}_pt"][local_index][source_index]),
                                "eta": float(arrays[f"{prefix}_eta"][local_index][source_index]),
                                "phi": float(arrays[f"{prefix}_phi"][local_index][source_index]),
                                "mass": float(arrays[f"{prefix}_mass"][local_index][source_index]),
                                "isolation": float(arrays[isolation_name][local_index][source_index]),
                                "dxy": float(arrays[f"{prefix}_dxy"][local_index][source_index]),
                                "dz": float(arrays[f"{prefix}_dz"][local_index][source_index]),
                                "sip": float(sip[local_index][source_index]),
                            }
                        )
                    leptons.sort(key=lambda item: float(item["pt"]), reverse=True)
                    if int(leptons[0]["charge"]) + int(leptons[1]["charge"]) != 0:
                        continue
                    counters["opposite_charge"] += 1
                    if float(leptons[0]["pt"]) <= 20.0 or float(leptons[1]["pt"]) <= 10.0:
                        continue
                    counters["leading_pt"] += 1
                    pair_delta_r = delta_r(leptons[0], leptons[1])
                    if pair_delta_r <= 0.02:
                        continue
                    counters["delta_r"] += 1
                    mass = invariant_mass(leptons[0], leptons[1])
                    candidate_rows.append(
                        {
                            "sample": sample["name"],
                            "flavor": flavor,
                            "run": event_id[0],
                            "luminosityBlock": event_id[1],
                            "event": event_id[2],
                            "interval_index": interval_index,
                            "mass_gev": mass,
                            "delta_r": pair_delta_r,
                            "leading_pt_gev": leptons[0]["pt"],
                            "subleading_pt_gev": leptons[1]["pt"],
                            "leading_eta": leptons[0]["eta"],
                            "subleading_eta": leptons[1]["eta"],
                            "leading_charge": leptons[0]["charge"],
                            "subleading_charge": leptons[1]["charge"],
                            "leading_isolation": leptons[0]["isolation"],
                            "subleading_isolation": leptons[1]["isolation"],
                            "leading_dxy": leptons[0]["dxy"],
                            "subleading_dxy": leptons[1]["dxy"],
                            "leading_dz": leptons[0]["dz"],
                            "subleading_dz": leptons[1]["dz"],
                            "leading_sip": leptons[0]["sip"],
                            "subleading_sip": leptons[1]["sip"],
                        }
                    )
            requested_bytes = int(source.num_requested_bytes) - before_file
        for stage, count in counters.items():
            cutflow_rows.append({"sample": sample["name"], "flavor": flavor, "stage": stage, "events": count})
        sample_summaries.append(
            {
                "name": sample["name"],
                "flavor": flavor,
                "input_events": counters["input"],
                "candidate_events": counters["delta_r"],
                "duplicate_input_ids": duplicate_inputs,
                "requested_bytes": requested_bytes,
                "intervals": [list(interval) for interval in intervals],
            }
        )
        all_input_ids[str(sample["name"])] = input_ids

    candidates = pd.DataFrame(candidate_rows)
    if candidates.empty:
        raise RuntimeError("No dilepton candidates")
    if candidates.duplicated(["sample", "run", "luminosityBlock", "event", "flavor"]).any():
        raise RuntimeError("Duplicate candidate rows")
    candidates = candidates.sort_values(["flavor", "run", "luminosityBlock", "event"]).reset_index(drop=True)
    candidates.to_csv(OUTPUT_DIR / "z_dilepton_candidates.csv", index=False)
    pd.DataFrame(cutflow_rows).to_csv(OUTPUT_DIR / "cutflow.csv", index=False)

    fits: dict[str, dict[str, float | str]] = {}
    mass_window_counts: dict[str, int] = {}
    for flavor in ("ee", "mumu"):
        masses = candidates.loc[candidates["flavor"] == flavor, "mass_gev"].to_numpy(float)
        fits[flavor] = fit_peak(masses)
        mass_window_counts[flavor] = int(np.sum((masses >= 80.0) & (masses <= 100.0)))

    figure, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    bins = np.arange(50.0, 131.0, 1.0)
    colors = {"ee": "#4C78A8", "mumu": "#F58518"}
    labels = {"ee": "Z candidate from e+e-", "mumu": "Z candidate from mu+mu-"}
    x_fit = np.linspace(60.0, 120.0, 600)
    for axis, flavor in zip(axes, ("ee", "mumu"), strict=True):
        masses = candidates.loc[candidates["flavor"] == flavor, "mass_gev"].to_numpy(float)
        axis.hist(masses, bins=bins, histtype="stepfilled", alpha=0.55, color=colors[flavor], label=labels[flavor])
        fit = fits[flavor]
        if fit["status"] == "success":
            curve = fit_model(
                x_fit,
                float(fit["amplitude"]),
                float(fit["center_gev"]),
                float(fit["width_gev"]),
                float(fit["background"]),
                float(fit["slope"]),
            )
            axis.plot(x_fit, curve, color=colors[flavor], linewidth=1.5, label=f"simple fit: {float(fit['center_gev']):.2f} GeV")
        axis.axvline(MZ, color="black", linestyle="--", linewidth=1.2, label="known Z mass: 91.2 GeV")
        axis.set_ylabel("Events / 1 GeV")
        axis.legend(loc="upper right")
        axis.grid(alpha=0.2)
    axes[-1].set_xlabel("Dilepton invariant mass [GeV]")
    figure.suptitle("CMS Run2012B data: a known Z peak with the same lepton kinematics")
    figure.tight_layout()
    figure.savefig(OUTPUT_DIR / "z_peak_ee_mumu.png", dpi=180)
    plt.close(figure)

    stream_overlap = len(
        all_input_ids["Run2012B_DoubleElectron"]
        & all_input_ids["Run2012B_DoubleMuParked"]
    )
    elapsed = time.perf_counter() - started
    summary = {
        "status": "success",
        "scope": "Run2012B real data only; 2 files x 4 fixed strata x 5000 events",
        "input_events": int(sum(item["input_events"] for item in sample_summaries)),
        "candidate_events": int(len(candidates)),
        "mass_window_80_to_100_gev": mass_window_counts,
        "fits": fits,
        "known_z_mass_gev": MZ,
        "sample_summaries": sample_summaries,
        "cross_stream_input_overlap": stream_overlap,
        "elapsed_seconds": elapsed,
        "total_requested_bytes": int(sum(item["requested_bytes"] for item in sample_summaries)),
        "full_files_downloaded": False,
        "existing_four_lepton_outputs_modified": False,
    }
    (OUTPUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    report = [
        "# CMS Run2012B Z-peak canary",
        "",
        "The existing four-lepton analysis and simulations were unchanged.",
        "",
        f"- Fixed input of {summary['input_events']:,} collision events",
        f"- {summary['candidate_events']:,} two-lepton candidates",
        f"- ee peak center: {float(fits['ee']['center_gev']):.3f} GeV",
        f"- mumu peak center: {float(fits['mumu']['center_gev']):.3f} GeV",
        f"- Nominal Z mass of {MZ:.1f} GeV",
        f"- 80--100 GeV: ee={mass_window_counts['ee']:,}, mumu={mass_window_counts['mumu']:,}",
        f"- Elapsed time of {elapsed:.2f} seconds",
        f"- XRootD requested bytes: {int(summary['total_requested_bytes']):,}",
        f"- Duplicate input identifiers, {sum(int(item['duplicate_input_ids']) for item in sample_summaries)}",
        f"- Overlap between streams, {stream_overlap}",
        "",
        "The simple fit checks recovery of the known Z mass. It lacks the requirements for a precision measurement.",
    ]
    (OUTPUT_DIR / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    shutil.copy2(Path(__file__), OUTPUT_DIR / "run_z_peak_canary.py")

    artifact_names = (
        "z_dilepton_candidates.csv",
        "cutflow.csv",
        "z_peak_ee_mumu.png",
        "summary.json",
        "REPORT.md",
        "run_z_peak_canary.py",
    )
    hash_lines = [f"{sha256(OUTPUT_DIR / name)}  {name}" for name in artifact_names]
    (OUTPUT_DIR / "artifact_sha256.txt").write_text("\n".join(hash_lines) + "\n", encoding="ascii")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
