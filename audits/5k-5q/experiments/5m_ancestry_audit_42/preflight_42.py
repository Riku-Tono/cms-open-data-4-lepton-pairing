from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path


EXPECTED_FILE = "029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--failures-csv", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    text = args.config.read_text(encoding="utf-8")
    tree = ast.parse(text)
    fixed_events = None
    fixed_aodsim = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "FIXED_EVENTS":
                fixed_events = set(ast.literal_eval(node.value))
            elif name == "FIXED_AODSIM":
                fixed_aodsim = ast.literal_eval(node.value)
    with args.failures_csv.open(newline="", encoding="utf-8-sig") as handle:
        failure_rows = list(csv.DictReader(handle))
    expected_events = {row["event_id"] for row in failure_rows}
    checks = {
        "failure_csv_row_count": len(failure_rows),
        "failure_csv_unique_event_count": len(expected_events),
        "fixed_events_exact": fixed_events == expected_events,
        "fixed_event_count": 0 if fixed_events is None else len(fixed_events),
        "fixed_file_exact": fixed_aodsim is not None and fixed_aodsim.endswith(EXPECTED_FILE),
        "fixed_file_url_count": text.count(EXPECTED_FILE),
        "max_events_42": "int32(42)" in text,
        "events_to_process_enabled": "eventsToProcess" in text,
        "no_skip_to_larger_run": "int32(1000)" not in text,
    }
    numeric_keys = {"failure_csv_row_count", "failure_csv_unique_event_count", "fixed_event_count", "fixed_file_url_count"}
    booleans_pass = all(value is True for key, value in checks.items() if key not in numeric_keys)
    counts_pass = all(checks[key] == 42 for key in ("failure_csv_row_count", "failure_csv_unique_event_count", "fixed_event_count")) and checks["fixed_file_url_count"] == 1
    status = "pass" if booleans_pass and counts_pass else "fail"
    result = {
        "status": status,
        "checks": checks,
        "config_sha256": sha256(args.config),
        "failures_csv_sha256": sha256(args.failures_csv),
    }
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if status != "pass":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
