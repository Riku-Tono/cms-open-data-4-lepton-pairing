from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


EXPECTED_TRUTH_EVENTS_SHA256 = "431CD1DABBE8485F6A53EA37E8FE64C122AEABF6498CC497125B3894F3C30D1D"
EXPECTED_TRUTH_LEPTONS_SHA256 = "22E43C7E1B4C4CB697665804F1275EAA9D3DB9A02C5D21E0C3954DA1BCD18E6E"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def event_id(row: dict[str, str]) -> str:
    return f"{int(row['run'])}:{int(row['luminosityBlock'])}:{int(row['event'])}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--truth-events", required=True, type=Path)
    parser.add_argument("--truth-leptons", required=True, type=Path)
    parser.add_argument("--event-manifest", required=True, type=Path)
    parser.add_argument("--preflight", required=True, type=Path)
    args = parser.parse_args()

    events_hash = sha256(args.truth_events)
    leptons_hash = sha256(args.truth_leptons)
    events = read_csv(args.truth_events)
    leptons = read_csv(args.truth_leptons)

    fixed_rows = [row for row in events if row["channel"] in {"4e", "4mu"}]
    fixed_ids = [event_id(row) for row in fixed_rows]
    fixed_set = set(fixed_ids)
    selected = [row for row in leptons if event_id(row) in fixed_set]

    event_counts = Counter(event_id(row) for row in selected)
    channel_counts = Counter(row["channel"] for row in fixed_rows)
    type_counts = Counter(int(row["reco_type"]) for row in selected)
    selected_keys = [
        (event_id(row), int(row["reco_type"]), int(row["reco_index"]))
        for row in selected
    ]

    checks = {
        "truth_events_sha256_exact": events_hash == EXPECTED_TRUTH_EVENTS_SHA256,
        "truth_leptons_sha256_exact": leptons_hash == EXPECTED_TRUTH_LEPTONS_SHA256,
        "fixed_event_count_101": len(fixed_ids) == 101,
        "fixed_event_ids_unique": len(fixed_ids) == len(fixed_set),
        "channel_counts_exact": dict(channel_counts) == {"4mu": 59, "4e": 42},
        "selected_lepton_count_404": len(selected) == 404,
        "selected_type_counts_exact": dict(type_counts) == {13: 236, 11: 168},
        "four_selected_per_event": len(event_counts) == 101 and set(event_counts.values()) == {4},
        "selected_keys_unique": len(selected_keys) == len(set(selected_keys)),
    }
    status = "pass" if all(checks.values()) else "fail"

    args.event_manifest.parent.mkdir(parents=True, exist_ok=True)
    args.event_manifest.write_text("\n".join(fixed_ids) + "\n", encoding="ascii")
    result = {
        "status": status,
        "checks": checks,
        "counts": {
            "fixed_events": len(fixed_ids),
            "channels": dict(sorted(channel_counts.items())),
            "selected_leptons": len(selected),
            "selected_electrons": type_counts[11],
            "selected_muons": type_counts[13],
        },
        "input_sha256": {
            "truth_events.csv": events_hash,
            "truth_leptons.csv": leptons_hash,
        },
        "event_manifest_sha256": sha256(args.event_manifest),
    }
    args.preflight.parent.mkdir(parents=True, exist_ok=True)
    args.preflight.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if status != "pass":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
