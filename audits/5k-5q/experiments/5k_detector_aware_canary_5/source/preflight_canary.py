from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path


EXPECTED_FILE = "029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
EXPECTED_EVENTS = {
    "1:608:182137",
    "1:604:180905",
    "1:608:182396",
    "1:604:181079",
    "1:604:181002",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    text = args.config.read_text(encoding="utf-8")
    tree = ast.parse(text)
    fixed_events = None
    fixed_aodsim = None
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)):
            continue
        name = node.targets[0].id
        if name == "FIXED_EVENTS":
            fixed_events = set(ast.literal_eval(node.value))
        elif name == "FIXED_AODSIM":
            fixed_aodsim = ast.literal_eval(node.value)
    checks = {
        "fixed_events_exact": fixed_events == EXPECTED_EVENTS,
        "fixed_event_count": 0 if fixed_events is None else len(fixed_events),
        "fixed_file_exact": fixed_aodsim is not None and fixed_aodsim.endswith(EXPECTED_FILE),
        "fixed_file_url_count": text.count(EXPECTED_FILE),
        "max_events_5": "int32(5)" in text,
        "events_to_process_enabled": "eventsToProcess" in text,
        "no_larger_run": "int32(10)" not in text and "int32(1000)" not in text,
    }
    status = "pass" if (
        checks["fixed_events_exact"]
        and checks["fixed_event_count"] == 5
        and checks["fixed_file_exact"]
        and checks["fixed_file_url_count"] == 1
        and checks["max_events_5"]
        and checks["events_to_process_enabled"]
        and checks["no_larger_run"]
    ) else "fail"
    result = {"status": status, "checks": checks, "config_sha256": sha256(args.config)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if status != "pass":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
