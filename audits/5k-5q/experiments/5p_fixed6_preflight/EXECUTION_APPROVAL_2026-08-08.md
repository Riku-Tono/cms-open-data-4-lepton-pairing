# Conditional execution approval — 2026-08-08

Status: approved for one fixed benchmark job only.

- Fixed six events from `selected_events.csv`.
- Two passes; pass 2 is a **deterministic rerun under the identical fixed condition**, not independent validation.
- Exactly 300 authorized exact-score evaluations: 25 per event per pass.
- Effective exact-score hard cap: 300. The superseded provisional 400 ceiling is not authorized for consumption.
- Before every exact-score call, the runner must verify that the next index is at most 300, append and flush its pre-call ledger record, and only then evaluate. Evaluation 301 must not begin.
- Wall-clock hard cap: 120 seconds.
- Forbidden: nonlinear SLSQP, additional `cmsRun`, missing-electron imputation, adaptive steps, extra directions, alternate starts, hidden retries, events outside the fixed six, and the 91-event calculation.
- QC failure is saved as NA/FAIL with no condition change or fallback.
- Existing `PLAN.md`, `selected_events.csv`, `execution_contract.json`, and all predecessor artifacts must remain unchanged.
- After this benchmark, report only the actual evaluation count, wall time, six-event QC, electron analytic-Jacobian validation, deterministic-pass match, SHA audit, and benchmark-derived ETA for a proposed 91-event linear audit. Do not start that audit.

Pre-execution immutable-file SHA-256:

- `PLAN.md`: `3DE78F64CA1D8DE63151762993FC91DCCA7B1642B6B523CBCCA8E9D88975C065`
- `selected_events.csv`: `58F1D0B179AA17F18403031157D23FDA8B9F9D694719066EFCBE1A85D151924D`
- `execution_contract.json`: `4F199A4C44AE3CE628D79EFE322C8EFCB4E7422E7FA74745F9A84D609A33EB30`
