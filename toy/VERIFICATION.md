# Archive verification

Verification date: 2026-08-04

Environment:

- Python 3.14.5
- Exact packages listed in `requirements-verified.txt`

Checks:

- Unit tests: 20 passed, 0 failed
- Benchmark command: `python benchmark_stage3.py`
- Benchmark fixed-width-toy condition: 3.798 seconds
- Benchmark phase-space-amplitude condition: 3.647 seconds
- Estimated full total: 1,162.35 seconds (19.37 minutes)
- Estimated full event storage: 252,836,360 bytes

The tests and benchmark were run from a separate code-only copy. The benchmark executed two
full-size conditions only; it did not launch the 280-run grid and did not modify the included Stage 3
artifacts. The preserved original full run reports 805.81 seconds and 252,507,560 event-file bytes in
`outputs/stage3/logs/stage3_report.json`.
