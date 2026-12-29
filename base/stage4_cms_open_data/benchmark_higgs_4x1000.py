"""Stage D canary: benchmark fixed event-array reads from one Higgs MC file.

This script does not perform selections, construct candidates, make histograms,
or retain event arrays. It must be run explicitly in the validated WSL venv.
"""

from __future__ import annotations

import gc
import json
import platform
import signal
import time
from pathlib import Path

import awkward as ak
import uproot


FILE_NAME = "SMHiggsToZZTo4L.root"
URL = (
    "root://eospublic.cern.ch//eos/opendata/cms/derived-data/"
    "AOD2NanoAODOutreachTool/ForHiggsTo4Leptons/"
    + FILE_NAME
)
EXPECTED_NUM_ENTRIES = 299_973
INTERVALS = (
    (0, 1_000),
    (74_993, 75_993),
    (149_986, 150_986),
    (224_979, 225_979),
)
TOTAL_EVENTS = 4_000
TIME_LIMIT_SECONDS = 180
POST_READ_APPLICATION_PAYLOAD_LIMIT_BYTES = 64 * 1024 * 1024

BRANCHES = (
    "Electron_charge",
    "Electron_dxy",
    "Electron_dxyErr",
    "Electron_dz",
    "Electron_dzErr",
    "Electron_eta",
    "Electron_mass",
    "Electron_pfRelIso03_all",
    "Electron_phi",
    "Electron_pt",
    "event",
    "luminosityBlock",
    "MET_phi",
    "MET_pt",
    "Muon_charge",
    "Muon_dxy",
    "Muon_dxyErr",
    "Muon_dz",
    "Muon_dzErr",
    "Muon_eta",
    "Muon_mass",
    "Muon_pfRelIso03_all",
    "Muon_pfRelIso04_all",
    "Muon_phi",
    "Muon_pt",
    "nElectron",
    "nMuon",
    "PV_npvs",
    "PV_x",
    "PV_y",
    "PV_z",
    "run",
)

OUTPUT_PATH = (
    Path(__file__).resolve().parent
    / "outputs"
    / "quick"
    / "higgs_4x1000_benchmark_result.json"
)


def requested_bytes(source: object) -> int:
    value = getattr(source, "num_requested_bytes", None)
    if value is None:
        raise RuntimeError("uproot source does not expose num_requested_bytes")
    return int(value)


def source_counters(source: object) -> dict[str, int | None]:
    return {
        name: getattr(source, name, None)
        for name in ("num_requested_bytes", "num_requests", "num_requested_chunks")
    }


def write_report(report: dict[str, object]) -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")


def timeout_handler(_signum: int, _frame: object) -> None:
    raise TimeoutError(f"Benchmark exceeded {TIME_LIMIT_SECONDS} seconds")


def main() -> None:
    started = time.perf_counter()
    report: dict[str, object] = {
        "stage": "D_higgs_mc_4x1000_transfer_benchmark",
        "status": "started",
        "python": platform.python_version(),
        "uproot": uproot.__version__,
        "awkward": ak.__version__,
        "file_name": FILE_NAME,
        "url": URL,
        "fixed_scope_file_count": 1,
        "expected_num_entries": EXPECTED_NUM_ENTRIES,
        "branches": list(BRANCHES),
        "branch_count": len(BRANCHES),
        "intervals": [list(interval) for interval in INTERVALS],
        "total_events": TOTAL_EVENTS,
        "time_limit_seconds": TIME_LIMIT_SECONDS,
        "application_payload_limit_bytes": POST_READ_APPLICATION_PAYLOAD_LIMIT_BYTES,
        "payload_limit_note": (
            "Checked after every completed interval before the next interval; "
            "it cannot interrupt a read within an interval, and protocol overhead "
            "is not measured"
        ),
        "selection_executed": False,
        "candidates_built": False,
        "histograms_created": False,
        "event_arrays_saved": False,
        "other_files_opened": False,
        "completed_intervals": [],
    }
    write_report(report)

    previous_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(TIME_LIMIT_SECONDS)
    try:
        with uproot.open(URL, object_cache=None, array_cache=None) as root_file:
            tree = root_file["Events"]
            if int(tree.num_entries) != EXPECTED_NUM_ENTRIES:
                raise RuntimeError(
                    f"Entry-count drift: {tree.num_entries} != {EXPECTED_NUM_ENTRIES}"
                )
            actual_branches = set(tree.keys())
            if actual_branches != set(BRANCHES):
                raise RuntimeError(
                    "Branch schema drift: "
                    f"missing={sorted(set(BRANCHES) - actual_branches)}, "
                    f"unexpected={sorted(actual_branches - set(BRANCHES))}"
                )

            source = root_file.file.source
            metadata_counters = source_counters(source)
            event_payload_start = requested_bytes(source)

            completed: list[dict[str, object]] = []
            for entry_start, entry_stop in INTERVALS:
                interval_started = time.perf_counter()
                bytes_before = requested_bytes(source)
                arrays = tree.arrays(
                    list(BRANCHES),
                    entry_start=entry_start,
                    entry_stop=entry_stop,
                    library="ak",
                )
                returned_events = len(arrays)
                if returned_events != entry_stop - entry_start:
                    raise RuntimeError(
                        f"Short interval read: {returned_events} events for "
                        f"[{entry_start}, {entry_stop})"
                    )
                diagnostic_nmuon = int(ak.sum(arrays["nMuon"]))
                diagnostic_nelectron = int(ak.sum(arrays["nElectron"]))
                bytes_after = requested_bytes(source)
                cumulative_event_payload = bytes_after - event_payload_start
                elapsed = time.perf_counter() - interval_started
                completed.append(
                    {
                        "entry_start": entry_start,
                        "entry_stop": entry_stop,
                        "events": returned_events,
                        "requested_payload_bytes": bytes_after - bytes_before,
                        "cumulative_event_requested_payload_bytes": (
                            cumulative_event_payload
                        ),
                        "elapsed_seconds": round(elapsed, 6),
                        "events_per_second": round(returned_events / elapsed, 6),
                        "diagnostic_total_muons": diagnostic_nmuon,
                        "diagnostic_total_electrons": diagnostic_nelectron,
                    }
                )
                report["completed_intervals"] = completed
                write_report(report)
                del arrays
                gc.collect()
                if (
                    cumulative_event_payload
                    > POST_READ_APPLICATION_PAYLOAD_LIMIT_BYTES
                ):
                    raise RuntimeError(
                        "Cumulative event-array payload exceeded the fixed limit "
                        "after an interval; no subsequent interval will be read: "
                        f"{cumulative_event_payload} > "
                        f"{POST_READ_APPLICATION_PAYLOAD_LIMIT_BYTES}"
                    )

            event_payload_bytes = requested_bytes(source) - event_payload_start
            final_counters = source_counters(source)

        elapsed_total = time.perf_counter() - started
        report.update(
            {
                "status": "success",
                "metadata_application_io": metadata_counters,
                "final_application_io": final_counters,
                "event_array_requested_payload_bytes": event_payload_bytes,
                "elapsed_seconds": round(elapsed_total, 6),
                "events_per_second": round(TOTAL_EVENTS / elapsed_total, 6),
            }
        )
        write_report(report)
        print(json.dumps(report, indent=2))
    except Exception as exc:
        report.update(
            {
                "status": "failed",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "elapsed_seconds": round(time.perf_counter() - started, 6),
            }
        )
        write_report(report)
        print(json.dumps(report, indent=2))
        raise
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous_handler)


if __name__ == "__main__":
    main()
