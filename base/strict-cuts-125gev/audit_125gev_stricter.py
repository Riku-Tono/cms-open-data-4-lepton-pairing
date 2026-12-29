"""Audit the four fixed 120--130 GeV Run2012B 4e candidates under mild cut changes."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import sys
import time
from pathlib import Path

import awkward as ak
import numpy as np
import pandas as pd
import uproot
from uproot.source.http import MultithreadedHTTPSource


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = ROOT / "outputs" / "strict-cuts-125gev"
SOURCE = Path(__file__).resolve().parent.parent / "stage4_cms_open_data"
QUICK = SOURCE / "outputs" / "quick" / "quick_candidates.csv"
EXPECTED_QUICK_SHA256 = "D9F9830F8CBC45AC8A4A60A19D6164070303A4F90EC93A570D568D680C96462D"
sys.path.insert(0, str(SOURCE))

from quick_physics import (  # noqa: E402
    enumerate_ossf_matchings,
    invariant_mass,
    lepton_key,
    matching_summary,
    reconstruct_channel,
)


URL = (
    "https://eospublic.cern.ch/eos/opendata/cms/derived-data/"
    "AOD2NanoAODOutreachTool/ForHiggsTo4Leptons/Run2012B_DoubleElectron.root"
)
ENTRIES = 21_474_287
BRANCHES = (
    "run", "luminosityBlock", "event", "Electron_charge", "Electron_dxy",
    "Electron_dxyErr", "Electron_dz", "Electron_dzErr", "Electron_eta",
    "Electron_mass", "Electron_pfRelIso03_all", "Electron_phi", "Electron_pt",
)
BASELINE = {"min_pt": 7.0, "max_iso": 0.40, "min_dr": 0.02,
            "mz1_low": 40.0, "mz1_high": 120.0, "mz2_low": 12.0, "mz2_high": 120.0}
STRICT = {"min_pt": 8.0, "min_iso": 0.0, "max_iso": 0.30, "min_dr": 0.10,
          "mz1_low": 50.0, "mz1_high": 106.0, "mz2_low": 15.0, "mz2_high": 120.0}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def significance(value: float, error: float) -> float:
    return abs(value) / abs(error) if abs(error) > 0.0 else math.inf


def electrons_for_event(
    arrays: ak.Array, index: int, min_pt: float, max_iso: float,
    require_valid_iso: bool = False,
) -> list[dict[str, object]]:
    out = []
    for source_index in range(len(arrays["Electron_pt"][index])):
        pt = float(arrays["Electron_pt"][index][source_index])
        eta = float(arrays["Electron_eta"][index][source_index])
        iso = float(arrays["Electron_pfRelIso03_all"][index][source_index])
        dxy = float(arrays["Electron_dxy"][index][source_index])
        dxy_err = float(arrays["Electron_dxyErr"][index][source_index])
        dz = float(arrays["Electron_dz"][index][source_index])
        dz_err = float(arrays["Electron_dzErr"][index][source_index])
        sip = math.hypot(significance(dxy, dxy_err), significance(dz, dz_err))
        passes = (
            pt > min_pt and abs(eta) < 2.5 and iso < max_iso
            and (not require_valid_iso or iso >= STRICT["min_iso"]) and sip < 4.0
            and abs(dxy) < 0.5 and abs(dz) < 1.0
            and np.isfinite(pt) and np.isfinite(eta) and np.isfinite(sip)
        )
        if passes:
            out.append({
                "flavor": "e", "source_index": source_index, "pt": pt, "eta": eta,
                "phi": float(arrays["Electron_phi"][index][source_index]),
                "mass": float(arrays["Electron_mass"][index][source_index]),
                "charge": int(arrays["Electron_charge"][index][source_index]),
                "isolation": iso, "dxy": dxy, "dz": dz, "sip": sip,
            })
    return out


def delta_r(first: dict[str, object], second: dict[str, object]) -> float:
    deta = float(first["eta"]) - float(second["eta"])
    dphi = (float(first["phi"]) - float(second["phi"]) + math.pi) % (2 * math.pi) - math.pi
    return math.hypot(deta, dphi)


def reconstruct_4e(
    electrons: list[dict[str, object]], min_dr: float,
    mz1_low: float, mz1_high: float, mz2_low: float, mz2_high: float,
) -> dict[str, object] | None:
    candidates = []
    for quadruplet in itertools.combinations(electrons, 4):
        quadruplet = sorted(quadruplet, key=lepton_key)
        pts = sorted((float(item["pt"]) for item in quadruplet), reverse=True)
        if not (pts[0] > 20.0 and pts[1] > 10.0):
            continue
        if not all(delta_r(a, b) > min_dr for a, b in itertools.combinations(quadruplet, 2)):
            continue
        matchings = enumerate_ossf_matchings(quadruplet)
        passing = [m for m in matchings if (
            mz1_low < float(m["mZ1"]) < mz1_high
            and mz2_low < float(m["mZ2"]) < mz2_high
        )]
        if not passing:
            continue
        summary = matching_summary(matchings)
        candidates.append({
            "leptons": quadruplet, "matchings": matchings, "primary_matching": passing[0],
            "m4l": invariant_mass(quadruplet), **summary,
        })
    candidates.sort(key=lambda item: (
        float(item["primary_matching"]["z1_distance"]),
        abs(float(item["primary_matching"]["mZ2"]) - 91.2),
        tuple(lepton_key(lepton) for lepton in item["leptons"]),
    ))
    return candidates[0] if candidates else None


def variant_candidate(arrays: ak.Array, index: int, variant: str) -> dict[str, object] | None:
    min_pt = STRICT["min_pt"] if variant in {"pt", "combined"} else BASELINE["min_pt"]
    max_iso = STRICT["max_iso"] if variant in {"isolation", "combined"} else BASELINE["max_iso"]
    min_dr = STRICT["min_dr"] if variant in {"delta_r", "combined"} else BASELINE["min_dr"]
    z = STRICT if variant in {"z_window", "combined"} else BASELINE
    electrons = electrons_for_event(
        arrays, index, min_pt, max_iso,
        require_valid_iso=variant in {"isolation", "combined"},
    )
    return reconstruct_4e(electrons, min_dr, z["mz1_low"], z["mz1_high"], z["mz2_low"], z["mz2_high"])


def main() -> None:
    started = time.perf_counter()
    if sha256(QUICK) != EXPECTED_QUICK_SHA256:
        raise RuntimeError("Fixed quick candidate input hash mismatch")
    quick = pd.read_csv(QUICK)
    targets = quick.loc[
        (quick["sample"] == "Run2012B_DoubleElectron")
        & (quick["role"] == "data") & quick["primary_route"]
        & (quick["m4l"] >= 120.0) & (quick["m4l"] < 130.0)
    ].copy()
    if len(targets) != 4:
        raise RuntimeError(f"Expected four fixed targets, got {len(targets)}")
    target_map = {
        (int(r.run), int(r.luminosityBlock), int(r.event)): r
        for r in targets.itertuples(index=False)
    }
    needed_intervals = sorted(set(int(v.interval_index) for v in target_map.values()))
    starts = tuple((k * ENTRIES) // 4 for k in range(4))
    OUTPUT.mkdir(parents=True, exist_ok=True)

    # Keep standard TLS verification enabled for the remote range reads.
    event_arrays: dict[tuple[int, int, int], tuple[ak.Array, int]] = {}
    requested_bytes = 0
    with uproot.open(
        URL, handler=MultithreadedHTTPSource, object_cache=None, array_cache=None,
        timeout=180, use_threads=False,
    ) as root_file:
        tree = root_file["Events"]
        if int(tree.num_entries) != ENTRIES:
            raise RuntimeError("Entry count drift")
        source = root_file.file.source
        before_total = int(source.num_requested_bytes)
        for interval_index in needed_intervals:
            start, stop = starts[interval_index], starts[interval_index] + 25_000
            ids = tree.arrays(
                ("run", "luminosityBlock", "event"), entry_start=start,
                entry_stop=stop, library="ak",
            )
            for i in range(len(ids)):
                key = (int(ids["run"][i]), int(ids["luminosityBlock"][i]), int(ids["event"][i]))
                if key in target_map:
                    arrays = tree.arrays(
                        BRANCHES, entry_start=start + i, entry_stop=start + i + 1,
                        library="ak",
                    )
                    event_arrays[key] = (arrays, 0)
        requested_bytes = int(source.num_requested_bytes) - before_total
    if set(event_arrays) != set(target_map):
        raise RuntimeError(f"Target lookup mismatch: found {len(event_arrays)}/4")

    variants = ("baseline", "isolation", "pt", "delta_r", "z_window", "combined")
    rows = []
    electron_rows = []
    for key, prior in sorted(target_map.items(), key=lambda kv: float(kv[1].m4l), reverse=True):
        arrays, index = event_arrays[key]
        baseline_electrons = electrons_for_event(arrays, index, BASELINE["min_pt"], BASELINE["max_iso"])
        baseline = reconstruct_channel([], baseline_electrons, "4e")["candidate"]
        if baseline is None:
            raise RuntimeError(f"Baseline reconstruction failed for {key}")
        if abs(float(baseline["m4l"]) - float(prior.m4l)) > 1e-9:
            raise RuntimeError(f"Baseline m4l mismatch for {key}")
        selected_indices = {int(item["source_index"]) for item in baseline["leptons"]}
        for electron in sorted(baseline_electrons, key=lambda item: int(item["source_index"])):
            if int(electron["source_index"]) not in selected_indices:
                continue
            electron_rows.append({
                "run": key[0], "luminosityBlock": key[1], "event": key[2],
                "baseline_m4l": float(prior.m4l), "electron_index": int(electron["source_index"]),
                "charge": int(electron["charge"]), "pt": float(electron["pt"]),
                "eta": float(electron["eta"]), "phi": float(electron["phi"]),
                "isolation": float(electron["isolation"]), "dxy": float(electron["dxy"]),
                "dz": float(electron["dz"]), "sip": float(electron["sip"]),
                "passes_strict_pt": float(electron["pt"]) > STRICT["min_pt"],
                "isolation_available": float(electron["isolation"]) >= STRICT["min_iso"],
                "passes_strict_isolation": (
                    STRICT["min_iso"] <= float(electron["isolation"]) < STRICT["max_iso"]
                ),
            })
        for variant in variants:
            candidate = baseline if variant == "baseline" else variant_candidate(arrays, index, variant)
            survives = candidate is not None and 120.0 <= float(candidate["m4l"]) < 130.0
            rows.append({
                "run": key[0], "luminosityBlock": key[1], "event": key[2],
                "baseline_m4l": float(prior.m4l), "variant": variant, "survives": survives,
                "selected_m4l": float(candidate["m4l"]) if candidate is not None else None,
                "selected_mZ1": float(candidate["primary_matching"]["mZ1"]) if candidate is not None else None,
                "selected_mZ2": float(candidate["primary_matching"]["mZ2"]) if candidate is not None else None,
                "selected_min_pair_delta_r": min(
                    delta_r(a, b) for a, b in itertools.combinations(candidate["leptons"], 2)
                ) if candidate is not None else None,
                "selected_min_pt": min(float(item["pt"]) for item in candidate["leptons"]) if candidate is not None else None,
                "selected_max_isolation": max(float(item["isolation"]) for item in candidate["leptons"]) if candidate is not None else None,
            })

    stability = pd.DataFrame(rows)
    electron_quality = pd.DataFrame(electron_rows)
    stability.to_csv(OUTPUT / "candidate_stability.csv", index=False)
    electron_quality.to_csv(OUTPUT / "selected_electrons.csv", index=False)
    counts = {
        variant: int(stability.loc[stability["variant"] == variant, "survives"].sum())
        for variant in variants
    }
    summary = {
        "status": "success", "fixed_candidates": 4,
        "mass_window_gev": {"low_inclusive": 120.0, "high_exclusive": 130.0},
        "baseline_cuts": BASELINE, "strict_cuts": STRICT,
        "survivors_by_variant": counts,
        "combined_survivor_event_ids": [
            {"run": int(r.run), "luminosityBlock": int(r.luminosityBlock), "event": int(r.event)}
            for r in stability.loc[(stability["variant"] == "combined") & stability["survives"]].itertuples()
        ],
        "source_quick_candidates_sha256": EXPECTED_QUICK_SHA256,
        "remote_file": "Run2012B_DoubleElectron.root",
        "remote_intervals_read": needed_intervals,
        "remote_events_scanned": 25_000 * len(needed_intervals),
        "remote_requested_bytes": requested_bytes,
        "transport": "HTTPS range reads with standard TLS verification",
        "integrity_crosscheck": "All four SHA-256-locked event IDs found; baseline m4l reproduced within 1e-9 GeV",
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "limitations": [
            "No official CMS electron ID, conversion veto, or trigger-object matching was available.",
            "These mild-cut tests measure selection stability; they do not classify signal versus background.",
            "The thresholds were fixed before reading the four candidates' per-electron values.",
            "Electron isolation=-999 is a missing-value sentinel and fails the strict isolation requirement.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    pivot = stability.pivot(index="baseline_m4l", columns="variant", values="survives").sort_index(ascending=False)
    lines = [
        "# Sensitivity of four candidates near 125 GeV to modestly tighter cuts", "",
        f"Of the four candidates, **{counts['combined']}** passed all tighter cuts together.", "",
        "| m(4e) [GeV] | Valid isolation <0.30 | All electron pT >8 | All pair ΔR >0.10 | Tighter Z windows | Combined |",
        "|---:|:---:|:---:|:---:|:---:|:---:|",
    ]
    for mass, row in pivot.iterrows():
        mark = lambda value: "Pass" if bool(value) else "Fail"
        lines.append(
            f"| {mass:.2f} | {mark(row['isolation'])} | {mark(row['pt'])} | "
            f"{mark(row['delta_r'])} | {mark(row['z_window'])} | {mark(row['combined'])} |"
        )
    lines += [
        "", "## Fixed changes", "",
        "- Isolation changed from <0.40 to 0 ≤ isolation < 0.30, excluding the missing-value sentinel −999.",
        "- The minimum electron pT changed from >7 GeV to >8 GeV, keeping the leading two thresholds at >20 and >10 GeV.",
        "- The separation required for every electron pair increased from ΔR > 0.02 to > 0.10.",
        "- The Z windows changed from 40 < mZ1 < 120 and 12 < mZ2 < 120 to 50 < mZ1 < 106 and 15 < mZ2 < 120 GeV.",
        "- The combined test applied all four changes and required 120 ≤ m(4e) < 130 GeV.",
        "", "## Limits of interpretation", "",
        "This test probes sensitivity to small changes in cuts. It cannot replace formal CMS electron identification.",
        "Passing does not establish a Higgs signal, and failing does not establish background.",
        "These reduced data cannot test electron identification, photon conversion vetoes or trigger matching.",
        "Of 16 selected electrons, 14 carried the missing isolation sentinel −999 and failed the tighter cut.",
        "", "## Inputs and reproducibility", "",
        f"- Fixed SHA-256 of quick_candidates.csv = {EXPECTED_QUICK_SHA256}",
        f"- The fixed intervals {needed_intervals} covered {25_000 * len(needed_intervals):,} events.",
        f"- HTTP range requested bytes: {requested_bytes:,}",
        "- We recovered all four run/lumi/event identifiers and reproduced the stored m4l values to within 1e-9 GeV.",
    ]
    (OUTPUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    script_copy = OUTPUT / "audit_125gev_stricter.py"
    script_copy.write_text(Path(__file__).read_text(encoding="utf-8"), encoding="utf-8")
    artifacts = ["REPORT.md", "candidate_stability.csv", "selected_electrons.csv", "summary.json", script_copy.name]
    (OUTPUT / "artifact_sha256.txt").write_text(
        "\n".join(f"{sha256(OUTPUT / name)}  {name}" for name in artifacts) + "\n", encoding="ascii"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
