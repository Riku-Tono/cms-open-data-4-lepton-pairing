"""Run the fixed 400,000-event CMS Stage 4 quick analysis via XRootD."""

from __future__ import annotations

import gc
import hashlib
import json
import math
import os
import platform
import signal
import time
from collections import defaultdict
from pathlib import Path

import awkward as ak

_MPL_CACHE = Path(__file__).resolve().parent / "cache" / "matplotlib"
_MPL_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_MPL_CACHE))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import uproot

from config import INTEGRATED_LUMINOSITY_PB, deterministic_strata
from quick_physics import independent_m4l_from_matching, reconstruct_channel


BASE_URL = (
    "root://eospublic.cern.ch//eos/opendata/cms/derived-data/"
    "AOD2NanoAODOutreachTool/ForHiggsTo4Leptons/"
)
SAMPLES = (
    {
        "name": "SMHiggsToZZTo4L",
        "file": "SMHiggsToZZTo4L.root",
        "role": "higgs_mc",
        "entries": 299_973,
        "cross_section_pb": 0.0065,
        "scale_factor": 1.0,
    },
    {
        "name": "ZZTo2e2mu",
        "file": "ZZTo2e2mu.root",
        "role": "zz_mc",
        "entries": 1_497_445,
        "cross_section_pb": 0.18,
        "scale_factor": 1.386,
    },
    {
        "name": "Run2012B_DoubleMuParked",
        "file": "Run2012B_DoubleMuParked.root",
        "role": "data",
        "entries": 26_084_708,
        "cross_section_pb": None,
        "scale_factor": 1.0,
    },
    {
        "name": "Run2012B_DoubleElectron",
        "file": "Run2012B_DoubleElectron.root",
        "role": "data",
        "entries": 21_474_287,
        "cross_section_pb": None,
        "scale_factor": 1.0,
    },
)
BRANCHES = (
    "Electron_charge", "Electron_dxy", "Electron_dxyErr", "Electron_dz",
    "Electron_dzErr", "Electron_eta", "Electron_mass",
    "Electron_pfRelIso03_all", "Electron_phi", "Electron_pt", "event",
    "luminosityBlock", "MET_phi", "MET_pt", "Muon_charge", "Muon_dxy",
    "Muon_dxyErr", "Muon_dz", "Muon_dzErr", "Muon_eta", "Muon_mass",
    "Muon_pfRelIso03_all", "Muon_pfRelIso04_all", "Muon_phi", "Muon_pt",
    "nElectron", "nMuon", "PV_npvs", "PV_x", "PV_y", "PV_z", "run",
)
CHANNELS = ("4mu", "4e", "2e2mu")
STAGES = ("input", "composition", "leading_pt", "delta_r", "ossf_matching", "z_windows")
EXPECTED_INPUT_EVENTS = 400_000
MAX_TOTAL_REQUESTED_PAYLOAD_BYTES = 4 * 1024**3
TIME_LIMIT_SECONDS = 90 * 60
ORDER_TESTS_PER_SAMPLE_CHANNEL = 100
OUTPUT_DIR = Path(__file__).resolve().parent / "outputs" / "quick"
FIGURE_DIR = OUTPUT_DIR / "figures"
PROGRESS_PATH = OUTPUT_DIR / "quick_progress.json"


def source_counters(source: object) -> dict[str, int | None]:
    return {
        name: getattr(source, name, None)
        for name in ("num_requested_bytes", "num_requests", "num_requested_chunks")
    }


def requested_bytes(source: object) -> int:
    value = getattr(source, "num_requested_bytes", None)
    if value is None:
        raise RuntimeError("uproot source does not expose num_requested_bytes")
    return int(value)


def sample_weight(sample: dict[str, object]) -> float:
    if sample["role"] == "data":
        return 1.0
    return (
        INTEGRATED_LUMINOSITY_PB
        * float(sample["cross_section_pb"])
        * float(sample["scale_factor"])
        / int(sample["entries"])
    )


def _safe_significance(value: ak.Array, error: ak.Array) -> ak.Array:
    denominator = ak.where(abs(error) > 0.0, abs(error), np.nan)
    return abs(value) / denominator


def object_masks(arrays: ak.Array) -> tuple[ak.Array, ak.Array]:
    mu_sip = np.hypot(
        _safe_significance(arrays["Muon_dxy"], arrays["Muon_dxyErr"]),
        _safe_significance(arrays["Muon_dz"], arrays["Muon_dzErr"]),
    )
    electron_sip = np.hypot(
        _safe_significance(arrays["Electron_dxy"], arrays["Electron_dxyErr"]),
        _safe_significance(arrays["Electron_dz"], arrays["Electron_dzErr"]),
    )
    muon_mask = (
        (arrays["Muon_pt"] > 5.0)
        & (abs(arrays["Muon_eta"]) < 2.4)
        & (arrays["Muon_pfRelIso04_all"] < 0.40)
        & (mu_sip < 4.0)
        & (abs(arrays["Muon_dxy"]) < 0.5)
        & (abs(arrays["Muon_dz"]) < 1.0)
        & np.isfinite(arrays["Muon_pt"])
        & np.isfinite(arrays["Muon_eta"])
        & np.isfinite(mu_sip)
    )
    electron_mask = (
        (arrays["Electron_pt"] > 7.0)
        & (abs(arrays["Electron_eta"]) < 2.5)
        & (arrays["Electron_pfRelIso03_all"] < 0.40)
        & (electron_sip < 4.0)
        & (abs(arrays["Electron_dxy"]) < 0.5)
        & (abs(arrays["Electron_dz"]) < 1.0)
        & np.isfinite(arrays["Electron_pt"])
        & np.isfinite(arrays["Electron_eta"])
        & np.isfinite(electron_sip)
    )
    return muon_mask, electron_mask


def leptons_for_event(
    arrays: ak.Array, muon_mask: ak.Array, electron_mask: ak.Array, index: int
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    muon_indices = np.flatnonzero(np.asarray(muon_mask[index], dtype=bool))
    electron_indices = np.flatnonzero(np.asarray(electron_mask[index], dtype=bool))
    muons = [
        {
            "flavor": "mu",
            "source_index": int(item),
            "pt": float(arrays["Muon_pt"][index][item]),
            "eta": float(arrays["Muon_eta"][index][item]),
            "phi": float(arrays["Muon_phi"][index][item]),
            "mass": float(arrays["Muon_mass"][index][item]),
            "charge": int(arrays["Muon_charge"][index][item]),
        }
        for item in muon_indices
    ]
    electrons = [
        {
            "flavor": "e",
            "source_index": int(item),
            "pt": float(arrays["Electron_pt"][index][item]),
            "eta": float(arrays["Electron_eta"][index][item]),
            "phi": float(arrays["Electron_phi"][index][item]),
            "mass": float(arrays["Electron_mass"][index][item]),
            "charge": int(arrays["Electron_charge"][index][item]),
        }
        for item in electron_indices
    ]
    return muons, electrons


def primary_route(sample_name: str, role: str, channel: str) -> bool:
    if role != "data":
        return True
    if sample_name == "Run2012B_DoubleMuParked":
        return channel in {"4mu", "2e2mu"}
    if sample_name == "Run2012B_DoubleElectron":
        return channel == "4e"
    raise ValueError(f"Unknown data stream: {sample_name}")


def candidate_rows(
    sample: dict[str, object], event_id: tuple[int, int, int], interval_index: int,
    candidate: dict[str, object], weight: float,
) -> tuple[dict[str, object], list[dict[str, object]]]:
    run, lumi, event = event_id
    channel = str(candidate["channel"])
    primary = candidate["primary_matching"]
    crosscheck = independent_m4l_from_matching(candidate)
    row = {
        "sample": sample["name"], "role": sample["role"], "channel": channel,
        "run": run, "luminosityBlock": lumi, "event": event,
        "interval_index": interval_index,
        "primary_route": primary_route(str(sample["name"]), str(sample["role"]), channel),
        "weight": weight, "m4l": float(candidate["m4l"]),
        "m4l_pair_sum_crosscheck": crosscheck,
        "m4l_crosscheck_abs_diff": abs(float(candidate["m4l"]) - crosscheck),
        "mZ1": float(primary["mZ1"]), "mZ2": float(primary["mZ2"]),
        "matching_count": len(candidate["matchings"]),
        "best_score": candidate["best_score"], "second_score": candidate["second_score"],
        "best_second_z1_distance_gap": candidate["best_second_z1_distance_gap"],
        "score_gap": candidate["score_gap"],
        "matching_entropy": candidate["matching_entropy"],
    }
    matching_rows: list[dict[str, object]] = []
    for matching_index, matching in enumerate(candidate["matchings"]):
        matching_rows.append(
            {
                "sample": sample["name"], "role": sample["role"], "channel": channel,
                "run": run, "luminosityBlock": lumi, "event": event,
                "interval_index": interval_index, "matching_index": matching_index,
                "official_score_rank": matching["official_score_rank"],
                "mZ1": matching["mZ1"], "mZ2": matching["mZ2"],
                "z1_distance": matching["z1_distance"],
                "official_z1_score": matching["official_z1_score"],
                "softmax_probability": matching["softmax_probability"],
                "passes_z_windows": matching["passes_z_windows"],
                "z1_delta_r": matching["z1_delta_r"], "z2_delta_r": matching["z2_delta_r"],
                "z1_pair": json.dumps(matching["z1_pair"]),
                "z2_pair": json.dumps(matching["z2_pair"]),
            }
        )
    return row, matching_rows


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")


def _hist_values(frame: pd.DataFrame, role: str, column: str) -> np.ndarray:
    return frame.loc[(frame["role"] == role) & frame["primary_route"], column].dropna().to_numpy(float)


def make_figures(candidates: pd.DataFrame) -> list[Path]:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    bins_m4l = np.arange(70.0, 182.0, 2.0)
    routed = candidates[candidates["primary_route"]]

    fig, axis = plt.subplots(figsize=(8, 5))
    data = routed[routed["role"] == "data"]
    higgs = routed[routed["role"] == "higgs_mc"]
    zz = routed[routed["role"] == "zz_mc"]
    zz_hist, edges = np.histogram(zz["m4l"], bins=bins_m4l, weights=zz["weight"])
    higgs_hist, _ = np.histogram(higgs["m4l"], bins=bins_m4l, weights=higgs["weight"])
    centers = (edges[:-1] + edges[1:]) / 2.0
    axis.bar(centers, zz_hist, width=np.diff(edges), label="ZZ MC (2e2mu quick only)", color="#4C78A8")
    axis.bar(centers, higgs_hist, width=np.diff(edges), bottom=zz_hist, label="Higgs MC", color="#F58518")
    data_hist, _ = np.histogram(data["m4l"], bins=bins_m4l)
    axis.errorbar(centers, data_hist, yerr=np.sqrt(data_hist), fmt="o", color="black", label="Run2012B data")
    axis.set(xlabel="m4l [GeV]", ylabel="Quick yield / 2 GeV", title="CMS reduced NanoAOD quick: fixed selection, L=11.58 fb$^{-1}$")
    axis.legend(fontsize=8)
    fig.tight_layout()
    path = FIGURE_DIR / "m4l_data_vs_mc.png"; fig.savefig(path, dpi=160); plt.close(fig); paths.append(path)

    fig, axes = plt.subplots(1, 3, figsize=(14, 4), sharey=False)
    for axis, channel in zip(axes, CHANNELS, strict=True):
        subset = routed[routed["channel"] == channel]
        for role, label, color in (("data", "data", "black"), ("higgs_mc", "Higgs MC", "#F58518"), ("zz_mc", "ZZ MC", "#4C78A8")):
            values = subset.loc[subset["role"] == role, "m4l"].to_numpy(float)
            weights = None if role == "data" else subset.loc[subset["role"] == role, "weight"].to_numpy(float)
            axis.hist(values, bins=bins_m4l, weights=weights, histtype="step", label=label, color=color)
        axis.set(title=channel, xlabel="m4l [GeV]")
    axes[0].set_ylabel("Quick yield / 2 GeV"); axes[-1].legend(fontsize=8)
    fig.suptitle("Channel-separated quick diagnostic; fixed selection")
    fig.tight_layout(); path = FIGURE_DIR / "m4l_by_channel.png"; fig.savefig(path, dpi=160); plt.close(fig); paths.append(path)

    for column, limits, step in (("mZ1", (40.0, 120.0), 4.0), ("mZ2", (12.0, 120.0), 4.0)):
        bins = np.arange(limits[0], limits[1] + step, step)
        fig, axis = plt.subplots(figsize=(7, 5))
        for role, label, color in (("data", "data", "black"), ("higgs_mc", "Higgs MC", "#F58518"), ("zz_mc", "ZZ MC", "#4C78A8")):
            values = _hist_values(candidates, role, column)
            if len(values):
                axis.hist(values, bins=bins, density=True, histtype="step", label=label, color=color)
        axis.set(xlabel=f"{column} [GeV]", ylabel="Normalized density", title="Primary-route normalized quick shapes")
        axis.legend(); fig.tight_layout(); path = FIGURE_DIR / f"{column}.png"; fig.savefig(path, dpi=160); plt.close(fig); paths.append(path)

    same_flavor = routed[routed["channel"].isin(["4e", "4mu"])]
    for column, bins, xlabel in (
        ("best_second_z1_distance_gap", np.arange(0.0, 26.0, 1.0), "best-second Z1 distance gap [GeV]"),
        ("matching_entropy", np.arange(0.0, math.log(2.0) + 0.05, 0.05), "matching entropy"),
    ):
        fig, axis = plt.subplots(figsize=(7, 5))
        for role, label, color in (("data", "data", "black"), ("higgs_mc", "Higgs MC", "#F58518"), ("zz_mc", "ZZ MC", "#4C78A8")):
            values = same_flavor.loc[same_flavor["role"] == role, column].dropna().to_numpy(float)
            if len(values):
                axis.hist(values, bins=bins, density=True, histtype="step", label=label, color=color)
        axis.set(xlabel=xlabel, ylabel="Normalized density", title="4e/4mu only; 2e2mu excluded")
        axis.legend(); fig.tight_layout(); path = FIGURE_DIR / f"{column}.png"; fig.savefig(path, dpi=160); plt.close(fig); paths.append(path)
    return paths


def timeout_handler(_signum: int, _frame: object) -> None:
    raise TimeoutError(f"Quick analysis exceeded {TIME_LIMIT_SECONDS} seconds")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    progress: dict[str, object] = {
        "stage": "E_fixed_400k_quick", "status": "started",
        "python": platform.python_version(), "uproot": uproot.__version__, "awkward": ak.__version__,
        "expected_input_events": EXPECTED_INPUT_EVENTS,
        "max_total_requested_payload_bytes": MAX_TOTAL_REQUESTED_PAYLOAD_BYTES,
        "time_limit_seconds": TIME_LIMIT_SECONDS, "samples": [],
        "full_files_downloaded": False, "truth_pairing_available": False,
    }
    write_json(PROGRESS_PATH, progress)
    candidate_records: list[dict[str, object]] = []
    matching_records: list[dict[str, object]] = []
    cutflow: defaultdict[tuple[str, str, str], int] = defaultdict(int)
    input_ids: defaultdict[str, set[tuple[int, int, int]]] = defaultdict(set)
    selected_ids: defaultdict[str, set[tuple[int, int, int]]] = defaultdict(set)
    final_candidate_ids: defaultdict[str, set[tuple[int, int, int]]] = defaultdict(set)
    final_candidate_channel_ids: defaultdict[str, set[tuple[int, int, int, str]]] = defaultdict(set)
    within_sample_input_duplicates: defaultdict[str, int] = defaultdict(int)
    order_test_counts: defaultdict[tuple[str, str], int] = defaultdict(int)
    order_test_max_diff = 0.0
    global_payload = 0

    previous_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(TIME_LIMIT_SECONDS)
    try:
        for sample in SAMPLES:
            sample_started = time.perf_counter()
            sample_report: dict[str, object] = {
                "name": sample["name"], "file": sample["file"], "role": sample["role"],
                "requested_branches": list(BRANCHES),
                "requested_intervals": [list(item) for item in deterministic_strata(int(sample["entries"]))],
                "intervals": [], "weight": sample_weight(sample),
            }
            url = BASE_URL + str(sample["file"])
            with uproot.open(url, object_cache=None, array_cache=None) as root_file:
                tree = root_file["Events"]
                if int(tree.num_entries) != int(sample["entries"]):
                    raise RuntimeError(f"Entry-count drift for {sample['name']}: {tree.num_entries}")
                if set(tree.keys()) != set(BRANCHES):
                    raise RuntimeError(f"Branch schema drift for {sample['name']}")
                source = root_file.file.source
                file_payload_start = requested_bytes(source)
                sample_report["metadata_application_io"] = source_counters(source)
                for interval_index, (entry_start, entry_stop) in enumerate(deterministic_strata(int(sample["entries"]))):
                    interval_started = time.perf_counter(); before = requested_bytes(source)
                    arrays = tree.arrays(list(BRANCHES), entry_start=entry_start, entry_stop=entry_stop, library="ak")
                    if len(arrays) != 25_000:
                        raise RuntimeError(f"Short read for {sample['name']} interval {interval_index}: {len(arrays)}")
                    muon_mask, electron_mask = object_masks(arrays)
                    for local_index in range(len(arrays)):
                        event_id = (
                            int(arrays["run"][local_index]),
                            int(arrays["luminosityBlock"][local_index]),
                            int(arrays["event"][local_index]),
                        )
                        if event_id in input_ids[str(sample["name"])]:
                            within_sample_input_duplicates[str(sample["name"])] += 1
                        input_ids[str(sample["name"])].add(event_id)
                        muons, electrons = leptons_for_event(arrays, muon_mask, electron_mask, local_index)
                        event_selected = False; event_candidate = False
                        for channel in CHANNELS:
                            cutflow[(str(sample["name"]), channel, "input")] += 1
                            result = reconstruct_channel(muons, electrons, channel)
                            for stage in STAGES[1:]:
                                if bool(result["stages"][stage]):
                                    cutflow[(str(sample["name"]), channel, stage)] += 1
                            if bool(result["stages"]["ossf_matching"]):
                                event_selected = True
                            candidate = result["candidate"]
                            if candidate is None:
                                continue
                            event_candidate = True
                            row, rows = candidate_rows(sample, event_id, interval_index, candidate, float(sample_report["weight"]))
                            candidate_records.append(row); matching_records.extend(rows)
                            final_candidate_channel_ids[str(sample["name"])].add((*event_id, channel))
                            test_key = (str(sample["name"]), channel)
                            if order_test_counts[test_key] < ORDER_TESTS_PER_SAMPLE_CHANNEL:
                                reversed_result = reconstruct_channel(list(reversed(muons)), list(reversed(electrons)), channel)
                                reversed_candidate = reversed_result["candidate"]
                                if reversed_candidate is None:
                                    raise RuntimeError("Lepton-order test changed candidate existence")
                                differences = (
                                    abs(float(candidate["m4l"]) - float(reversed_candidate["m4l"])),
                                    abs(float(candidate["primary_matching"]["mZ1"]) - float(reversed_candidate["primary_matching"]["mZ1"])),
                                    abs(float(candidate["primary_matching"]["mZ2"]) - float(reversed_candidate["primary_matching"]["mZ2"])),
                                )
                                order_test_max_diff = max(order_test_max_diff, *differences)
                                order_test_counts[test_key] += 1
                        if event_selected:
                            selected_ids[str(sample["name"])].add(event_id)
                        if event_candidate:
                            final_candidate_ids[str(sample["name"])].add(event_id)
                    after = requested_bytes(source); interval_payload = after - before
                    global_payload += interval_payload
                    interval_report = {
                        "interval_index": interval_index, "entry_start": entry_start, "entry_stop": entry_stop,
                        "events": len(arrays), "requested_payload_bytes": interval_payload,
                        "elapsed_seconds": round(time.perf_counter() - interval_started, 6),
                        "global_cumulative_event_payload_bytes": global_payload,
                    }
                    sample_report["intervals"].append(interval_report)
                    del arrays, muon_mask, electron_mask; gc.collect()
                    progress["samples"] = [item for item in progress["samples"] if item["name"] != sample["name"]] + [sample_report]
                    write_json(PROGRESS_PATH, progress)
                    if global_payload > MAX_TOTAL_REQUESTED_PAYLOAD_BYTES:
                        raise RuntimeError(
                            f"Quick requested payload exceeded 4 GiB after an interval: {global_payload}"
                        )
                sample_report["event_array_requested_payload_bytes"] = requested_bytes(source) - file_payload_start
                sample_report["final_application_io"] = source_counters(source)
            sample_report["elapsed_seconds"] = round(time.perf_counter() - sample_started, 6)
            progress["samples"] = [item for item in progress["samples"] if item["name"] != sample["name"]] + [sample_report]
            write_json(PROGRESS_PATH, progress)

        if sum(len(ids) + within_sample_input_duplicates[name] for name, ids in input_ids.items()) != EXPECTED_INPUT_EVENTS:
            raise RuntimeError("Input-event accounting does not sum to 400,000")

        candidates = pd.DataFrame(candidate_records)
        matchings = pd.DataFrame(matching_records)
        if candidates.empty:
            raise RuntimeError("No final candidates in fixed quick sample")
        if not np.isfinite(candidates["weight"]).all() or not (candidates["weight"] > 0.0).all():
            raise RuntimeError("Candidate weights contain non-positive or non-finite values")
        if candidates.duplicated(["sample", "run", "luminosityBlock", "event", "channel"]).any():
            raise RuntimeError("Duplicate event-channel candidate rows")
        if matchings[["mZ1", "mZ2", "official_z1_score", "softmax_probability"]].isna().any().any():
            raise RuntimeError("NaN in required matching values")
        probability_sums = matchings.groupby(["sample", "run", "luminosityBlock", "event", "channel"])["softmax_probability"].sum()
        if not np.allclose(probability_sums.to_numpy(), 1.0, rtol=0.0, atol=1e-12):
            raise RuntimeError("Matching softmax probabilities do not sum to one")

        candidate_path = OUTPUT_DIR / "quick_candidates.csv"
        matching_path = OUTPUT_DIR / "quick_matchings.csv"
        cutflow_path = OUTPUT_DIR / "quick_cutflow.csv"
        candidates.to_csv(candidate_path, index=False)
        matchings.to_csv(matching_path, index=False)
        pd.DataFrame(
            [
                {"sample": sample, "channel": channel, "stage": stage, "events": count}
                for (sample, channel, stage), count in sorted(cutflow.items())
            ]
        ).to_csv(cutflow_path, index=False)

        mu_name = "Run2012B_DoubleMuParked"; e_name = "Run2012B_DoubleElectron"
        overlap = {
            "definition": {
                "input": "raw sampled (run, luminosityBlock, event)",
                "selected": "event with any channel passing object, leading-pT, DeltaR and OSSF stages",
                "candidate": "event with any channel passing Z windows",
                "candidate_channel": "candidate event plus reconstructed channel",
            },
            "doublemu_doubleelectron": {
                "input_event_overlap": len(input_ids[mu_name] & input_ids[e_name]),
                "selected_event_overlap": len(selected_ids[mu_name] & selected_ids[e_name]),
                "candidate_event_overlap": len(final_candidate_ids[mu_name] & final_candidate_ids[e_name]),
                "candidate_channel_overlap": len(final_candidate_channel_ids[mu_name] & final_candidate_channel_ids[e_name]),
            },
            "within_sample_input_duplicates": dict(within_sample_input_duplicates),
        }
        data_input = input_ids[mu_name] | input_ids[e_name]
        mc_input = input_ids["SMHiggsToZZTo4L"] | input_ids["ZZTo2e2mu"]
        overlap["data_mc_raw_id_collisions"] = len(data_input & mc_input)
        overlap_path = OUTPUT_DIR / "quick_overlap.json"; write_json(overlap_path, overlap)

        figures = make_figures(candidates)
        output_paths = [candidate_path, matching_path, cutflow_path, overlap_path, *figures]
        hashes = {str(path.relative_to(OUTPUT_DIR)): sha256(path) for path in output_paths}
        same_flavor = candidates[candidates["channel"].isin(["4e", "4mu"])]
        summary = {
            "status": "success", "scope": "fixed 4 files x 4 strata x 25,000 events",
            "input_events": EXPECTED_INPUT_EVENTS, "candidate_rows": len(candidates),
            "matching_rows": len(matchings), "requested_event_payload_bytes": global_payload,
            "elapsed_seconds": round(time.perf_counter() - started, 6),
            "truth_pairing_available": False,
            "truth_pairing_reason": "No GenPart_* or mother-index branches in any quick input",
            "stored_m4l_available": False,
            "max_m4l_internal_crosscheck_abs_diff": float(candidates["m4l_crosscheck_abs_diff"].max()),
            "order_invariance_tests": int(sum(order_test_counts.values())),
            "order_invariance_max_mass_diff": order_test_max_diff,
            "weight_min": float(candidates["weight"].min()), "weight_max": float(candidates["weight"].max()),
            "same_flavor_mean_gap": None if same_flavor.empty else float(same_flavor["best_second_z1_distance_gap"].mean()),
            "same_flavor_mean_entropy": None if same_flavor.empty else float(same_flavor["matching_entropy"].mean()),
            "two_e_two_mu_entropy_excluded_from_primary_mean": True,
            "overlap": overlap, "output_sha256": hashes,
            "limitations": [
                "Run2012B only; no Run2012C data in quick",
                "ZZ MC quick contains only ZZTo2e2mu, not ZZTo4e or ZZTo4mu",
                "No generator truth in the reduced schema",
                "This is a plumbing and reconstruction validation, not a Higgs rediscovery or physics conclusion",
            ],
        }
        summary_path = OUTPUT_DIR / "quick_summary.json"; write_json(summary_path, summary)
        progress.update({"status": "success", "summary": str(summary_path), "elapsed_seconds": summary["elapsed_seconds"]})
        write_json(PROGRESS_PATH, progress)
        print(json.dumps(summary, indent=2))
    except Exception as exc:
        progress.update(
            {"status": "failed", "error_type": type(exc).__name__, "error": str(exc),
             "elapsed_seconds": round(time.perf_counter() - started, 6),
             "quick_analysis_complete": False}
        )
        write_json(PROGRESS_PATH, progress)
        print(json.dumps(progress, indent=2))
        raise
    finally:
        signal.alarm(0); signal.signal(signal.SIGALRM, previous_handler)


if __name__ == "__main__":
    main()
