#!/usr/bin/env python3
"""Freeze the fixed 101-event, four-lepton MELA input table."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path


FIELDS = [
    "run", "luminosityBlock", "event", "event_id", "classification",
    "correct", "channel", "row_position", "reco_type", "reco_index",
    "reco_charge", "pdg_id", "reco_pt", "reco_eta", "reco_phi", "reco_mass",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--leptons", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    events = read_csv(args.events)
    leptons = read_csv(args.leptons)
    if len(events) != 101:
        raise RuntimeError(f"Expected 101 event rows, found {len(events)}")

    event_by_id = {row["event_id"]: row for row in events}
    if len(event_by_id) != 101:
        raise RuntimeError("Event identifiers are not unique")

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in leptons:
        event_id = f'{row["run"]}:{row["luminosityBlock"]}:{row["event"]}'
        if event_id in event_by_id:
            grouped[event_id].append(row)

    if set(grouped) != set(event_by_id):
        missing = sorted(set(event_by_id) - set(grouped))
        raise RuntimeError(f"Missing lepton rows for: {missing}")
    wrong_counts = {event_id: len(rows) for event_id, rows in grouped.items() if len(rows) != 4}
    if wrong_counts:
        raise RuntimeError(f"Expected four rows per event: {wrong_counts}")

    output_rows: list[dict[str, object]] = []
    for event in events:
        event_id = event["event_id"]
        rows = sorted(grouped[event_id], key=lambda row: int(row["reco_index"]))
        types = {abs(int(row["reco_type"])) for row in rows}
        charges = Counter(int(row["reco_charge"]) for row in rows)
        expected_type = 11 if event["channel"] == "4e" else 13
        if types != {expected_type}:
            raise RuntimeError(f"Unexpected reconstructed types for {event_id}: {types}")
        if charges != Counter({-1: 2, 1: 2}):
            raise RuntimeError(f"Unexpected charges for {event_id}: {charges}")

        classification = "matched" if event["correct"] == "1" else "mismatched"
        for position, row in enumerate(rows):
            charge = int(row["reco_charge"])
            reco_type = abs(int(row["reco_type"]))
            output_rows.append({
                "run": row["run"],
                "luminosityBlock": row["luminosityBlock"],
                "event": row["event"],
                "event_id": event_id,
                "classification": classification,
                "correct": event["correct"],
                "channel": event["channel"],
                "row_position": position,
                "reco_type": reco_type,
                "reco_index": row["reco_index"],
                "reco_charge": charge,
                "pdg_id": -charge * reco_type,
                "reco_pt": row["reco_pt"],
                "reco_eta": row["reco_eta"],
                "reco_phi": row["reco_phi"],
                "reco_mass": row["reco_mass"],
            })

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(output_rows)

    counts = Counter((row["classification"], row["channel"]) for row in output_rows[::4])
    print(f"output={args.output}")
    print(f"events={len(output_rows) // 4}")
    print(f"lepton_rows={len(output_rows)}")
    for key in sorted(counts):
        print(f"{key[0]}_{key[1]}={counts[key]}")


if __name__ == "__main__":
    main()
