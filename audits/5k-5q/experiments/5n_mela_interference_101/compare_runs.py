#!/usr/bin/env python3
"""Require exact reproducibility of all non-timing fields across two runs."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run1", type=Path, required=True)
    parser.add_argument("--run2", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    run1 = read(args.run1)
    run2 = read(args.run2)
    if len(run1) != 101 or len(run2) != 101:
        raise RuntimeError(f"Expected 101 rows in each run, found {len(run1)} and {len(run2)}")
    fields = [field for field in run1[0] if field != "elapsed_seconds"]
    mismatches: list[str] = []
    for index, (left, right) in enumerate(zip(run1, run2)):
        for field in fields:
            if left[field] != right[field]:
                mismatches.append(
                    f"row={index} event={left['event_id']} field={field} run1={left[field]} run2={right[field]}"
                )
    args.output.write_text(
        "run1_rows=101\n"
        "run2_rows=101\n"
        f"compared_fields={len(fields)}\n"
        f"mismatched_values={len(mismatches)}\n"
        f"reproducibility_status={'PASS' if not mismatches else 'FAIL'}\n"
        + ("\n".join(mismatches) + "\n" if mismatches else ""),
        encoding="utf-8",
    )
    if mismatches:
        raise RuntimeError(f"Found {len(mismatches)} non-timing mismatches")
    print("reproducibility_status=PASS")


if __name__ == "__main__":
    main()
