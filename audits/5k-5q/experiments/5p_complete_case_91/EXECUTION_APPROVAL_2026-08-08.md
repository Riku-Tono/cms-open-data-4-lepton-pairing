# Execution approval — 91 complete-case hybrid linear audit

Approved scope: the fixed 91-event manifest only (4e 32, 4mu 59), two passes, exactly 4,550 exact-score evaluations, and a 120-second wall-clock hard cap.

- Evaluation 4,551 must be rejected before ledger append and before score evaluation.
- No reserve, retry, fallback, adaptive step, extra direction, condition change, or outside-manifest event.
- Event-level QC failure remains NA/FAIL; remaining fixed events continue at exactly 25 evaluations each unless a job hard-stop condition occurs.
- Pass 2 is a deterministic rerun under the identical fixed condition, not independent validation.
- Authorized outputs end at channel-separated summaries and fixed-rule candidate extraction.
- Not authorized: nonlinear SLSQP, nonlinear candidate execution, additional `cmsRun`, or missing-electron imputation.
- Existing planning files, fixed-six artifacts, and inputs are immutable.

Approved pre-execution SHA-256:

- `PLAN.md`: `8D55DD60FFB71EE10A3EF9C2B58F123322E047AC33E30B1E51C5668D1DE1349A`
- `complete_case_91_manifest.csv`: `C11EFDCB47DC60B777771D6670C0B2650BE3E14D3EA145BEDEFD0C63F1E6C20C`
- `execution_contract.json`: `AE2D2E5A644843575687E067FC9470609574221FF09101666AD4889418963546`

The runner must enumerate and hash every pre-existing file in the fixed-six benchmark directory before the first exact-score call and compare the same file set and hashes after execution. The four input hashes and all fixed-six artifact-manifest entries must also pass before evaluation begins.
