# Fixed-six-event analytic-Jacobian and hybrid-linear benchmark

## Outcome

- Status: **PASS**
- Exact-score evaluations: **300 / 300**
- Wall time: **1.931111 s / 120 s**
- Pass 2 is a deterministic rerun under the identical fixed condition, not independent validation.
- Deterministic rerun match: **True**

## Six-event QC (fixed run 1)

| channel | event | status | hybrid d_lin | max abs Jacobian diff | relative L2 diff | stencil switch |
|---|---|---|---:|---:|---:|---|
| 4e | `1:604:181002` | PASS | 0.77226603 | 2.71e-09 | 6.49e-11 | False |
| 4e | `1:608:182255` | PASS | 17.3343175 | 9.63e-10 | 1.72e-11 | False |
| 4e | `1:616:184538` | PASS | 74.4790357 | 1.95e-09 | 3.85e-11 | False |
| 4mu | `1:608:182137` | PASS | 1.60740641 | 1.74e-09 | 4.43e-11 | False |
| 4mu | `1:604:181053` | PASS | 35.4308675 | 1.98e-09 | 3.37e-11 | False |
| 4mu | `1:611:183149` | PASS | 111.063959 | 1.99e-09 | 3.54e-11 | False |

## Scope

No nonlinear SLSQP, cmsRun, missing-electron imputation, adaptive step, extra direction, fallback, outside event, or 91-event calculation was performed.
QC failures, if any, are retained as FAIL without changing the condition.

## Proposed 91-event linear-audit timing only

- Benchmark-scaled ETA for the same two-pass 25-score/event structure: **29.288509 s**.
- Proposed score count would be 4,550, but no 91-event calculation was started.
