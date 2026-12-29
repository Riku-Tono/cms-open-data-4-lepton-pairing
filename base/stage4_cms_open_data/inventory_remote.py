"""Stage C: inventory remote ROOT metadata without reading event arrays."""

from __future__ import annotations

import csv
import json
import platform
import time
from pathlib import Path

import awkward
import uproot


QUICK_FILES = (
    "SMHiggsToZZTo4L.root",
    "ZZTo2e2mu.root",
    "Run2012B_DoubleMuParked.root",
    "Run2012B_DoubleElectron.root",
)
EOS_BASE = (
    "root://eospublic.cern.ch//eos/opendata/cms/derived-data/"
    "AOD2NanoAODOutreachTool/ForHiggsTo4Leptons/"
)


def source_counters(source: object) -> dict[str, int | None]:
    """Return uproot application-level counters; these exclude protocol overhead."""
    names = (
        "num_requested_bytes",
        "num_requests",
        "num_requested_chunks",
    )
    return {name: getattr(source, name, None) for name in names}


def inventory_one(file_name: str) -> dict[str, object]:
    url = EOS_BASE + file_name
    started = time.perf_counter()
    with uproot.open(url, object_cache=None, array_cache=None) as root_file:
        file_keys = list(root_file.keys(cycle=False))
        if "Events" not in file_keys:
            raise RuntimeError(f"Events tree absent in {file_name}: {file_keys}")
        tree = root_file["Events"]
        typenames = tree.typenames()
        branches = [
            {"name": name, "typename": typename}
            for name, typename in sorted(typenames.items())
        ]
        source = root_file.file.source
        counters = source_counters(source)
        result = {
            "file_name": file_name,
            "url": url,
            "file_keys": file_keys,
            "tree_name": "Events",
            "num_entries": int(tree.num_entries),
            "branch_count": len(branches),
            "branches": branches,
            "genpart_branches": [
                item["name"] for item in branches if item["name"].startswith("GenPart_")
            ],
            "has_saved_m4l": any(
                item["name"] in {"Higgs_mass", "m4l", "Mass4l"}
                for item in branches
            ),
            "application_io": counters,
            "application_io_note": (
                "uproot/XRootD requested payload counters; protocol overhead is not measured"
            ),
        }
    result["elapsed_seconds"] = round(time.perf_counter() - started, 6)
    return result


def main() -> None:
    output_dir = Path(__file__).resolve().parent / "outputs" / "quick"
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    files = [inventory_one(name) for name in QUICK_FILES]
    report = {
        "stage": "C_remote_branch_inventory",
        "status": "success",
        "python": platform.python_version(),
        "uproot": uproot.__version__,
        "awkward": awkward.__version__,
        "event_arrays_read": False,
        "files": files,
        "total_entries": sum(item["num_entries"] for item in files),
        "total_uproot_requested_bytes": sum(
            (item["application_io"]["num_requested_bytes"] or 0) for item in files
        ),
        "elapsed_seconds": round(time.perf_counter() - started, 6),
    }
    json_path = output_dir / "stage_c_branch_inventory.json"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    csv_path = output_dir / "stage_c_branches.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=("file_name", "branch_name", "typename")
        )
        writer.writeheader()
        for item in files:
            for branch in item["branches"]:
                writer.writerow(
                    {
                        "file_name": item["file_name"],
                        "branch_name": branch["name"],
                        "typename": branch["typename"],
                    }
                )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
