# 91 complete-case hybrid linear audit

## Job integrity

- Status: **PASS**
- Exact-score evaluations: **4550 / 4550**
- Wall time: **18.394806 s / 120 s**
- Deterministic rerun match: **True**

## Channel-separated event QC

| channel | n | PASS | FAIL | NA | candidates | d_lin min | median | max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 4e | 32 | 24 | 8 | 0 | 1 | 0.77226603 | 19.4118243 | 74.4790357 |
| 4mu | 59 | 59 | 0 | 0 | 1 | 1.60740641 | 35.4308675 | 111.063959 |

## Fixed-rule nonlinear candidates (selection only)

- `1:604:181002` (4e), hybrid d_lin=0.77226603
- `1:608:182137` (4mu), hybrid d_lin=1.60740641

Candidate-count review trigger (0 or >=10): **False**

No nonlinear optimizer, nonlinear candidate execution, cmsRun, missing-electron imputation, adaptive step, extra direction, fallback, retry, condition change, or outside-manifest event was run.
