# Fixed-16 prospective quadratic ray audit — Stage C PLAN v1

## 1. Purpose and stopping boundary

Stage C performs the preregistered comparison of the sealed Stage P v2 predictions
with the sealed Stage T v2 exact-ray targets. It does not generate or re-evaluate
scores, predictions, targets, directions, brackets, or candidates. Preparation and
execution approvals are separate. This preparation creates no comparison result.

## 2. Immutable inputs

- Stage P prediction: `quadratic_predictions_pretarget.json`
  - required SHA-256: `C70EBE2D8C8F091592CDE19F3CC00CE7D4C67174BE76A1BB31DF8952A658BD1E`
- Stage T target: `exact_ray_targets_precomparison.json`
  - required SHA-256: `827D97C0F90555BC7479B514A11C00A9A269BDCBAAD206EF054D4BEDE4289E98`
- Stage T artifact manifest:
  - required SHA-256: `14AD1BA3859BE08C883AD1C53A7119FE3126EECDB11934FA02867FF7AE9CB9B9`
- Candidate order: the original fixed-16 Stage P candidate manifest, unchanged.

During preparation, the prediction and target JSON files are never semantically
parsed. Only binary SHA-256, their SHA sidecars, and artifact-manifest closure may
be inspected. The Stage C runner may parse each JSON exactly once, and only after
an approval artifact bound to the sealed contract and input manifest is present.

## 3. Fixed 16 events and order

| order | EventID | channel |
|---:|---|---|
| 1 | `1:120:35708` | 4e |
| 2 | `1:122:36379` | 4e |
| 3 | `1:120:35957` | 4e |
| 4 | `1:120:35803` | 4e |
| 5 | `1:119:35470` | 4e |
| 6 | `1:120:35808` | 4e |
| 7 | `1:119:35590` | 4e |
| 8 | `1:120:35878` | 4e |
| 9 | `1:120:35766` | 4mu |
| 10 | `1:122:36334` | 4mu |
| 11 | `1:121:36153` | 4mu |
| 12 | `1:120:35872` | 4mu |
| 13 | `1:122:36357` | 4mu |
| 14 | `1:121:36234` | 4mu |
| 15 | `1:121:36059` | 4mu |
| 16 | `1:120:35793` | 4mu |

All 16 events remain in every formal output in this order. NA events are not
deleted, replaced, supplemented, or moved.

## 4. Primary paired comparison set

The primary paired comparison set is generated mechanically at Stage C execution:

```text
Stage-P status == PREDICTED AND Stage-T status == TARGETED
```

The paired count is not inspected or calculated during preparation. A Stage P NA
or Stage T NA row remains in the formal 16-row output with comparison status NA.
The denominator is not redefined after reading either sealed input. A linear-only
event never enters the primary quadratic comparison.

## 5. Fixed metrics and exact decision rule

For paired events only:

```text
E_lin  = abs(d_lin - d_ray) / d_ray
E_quad = abs(d_quad - d_ray) / d_ray
DeltaE = E_lin - E_quad
signed_quadratic_residual = (d_quad - d_ray) / d_ray
```

The improvement label uses direct floating-point comparisons with no tolerance:

- `IMPROVED` if `E_quad < E_lin`
- `TIED` if `E_quad == E_lin`
- `WORSE` if `E_quad > E_lin`

No post-hoc tolerance or metric change is allowed.

## 6. Runtime validation and deterministic repeat

After approval, the runner verifies every manifest size/SHA, both SHA sidecars,
Stage P/T artifact closure, the fixed candidate order, runtime/static audit SHA,
and approval scope before semantic parsing. It then parses each JSON once and
validates top-level fixed-event order and every row's EventID, channel, order, and
status. Any mismatch is a job-wide failure.

The comparison is calculated twice from the same two in-memory parsed objects.
The two full 16-row results and summaries must match exactly.

## 7. Fixed zero budgets and prohibitions

- exact-score evaluations: `0`
- pairing-score calls: `0`
- target generation: `0`
- prediction generation: `0`
- ROOT and scoring kernel use: prohibited
- dynamic loader, subprocess, and network use: prohibited
- Stage P/T rerun, SLSQP, optimizer, alternate direction, added doubling,
  scale extension, candidate substitution, and additional analysis: prohibited

No regression, correlation coefficient, p-value, confidence interval, success
probability, generalization-performance claim, or bias conclusion is produced.

## 8. Permitted reporting

Auxiliary reporting is limited to:

- improvement counts
- median `DeltaE`
- NA count and both Stage P/T NA reasons
- a descriptive table containing `d_lin` and `E_quad`

The fixed methodology, computational integrity, paired denominator, and artifact
hashes may also be recorded. No further analysis or interpretation is allowed.

## 9. Time budget and hard closure

- design ETA: less than 1 second
- wall-clock hard cap: `10.0` seconds

Wall checks occur before semantic reads, before comparison passes, before each
result sealing boundary, before integrity creation, before artifact-manifest
creation, and after manifest closure. `integrity_ok` requires final elapsed time
below 10 seconds. If the cap is exceeded after manifest creation, integrity is
rewritten to FAIL for wall-cap violation and the artifact manifest is regenerated.
No over-cap PASS may remain.

## 10. Preparation and execution artifacts

Prepared and sealed now:

```text
PLAN_STAGE_C.md
run_stage_c_comparison.py
stage_c_execution_contract.json
stage_c_input_sha256_manifest.csv
stage_c_runtime_isolation_audit.json
stage_c_static_preparation_audit.json
stage_c_preparation_sha256.txt
```

Created only after explicit execution approval:

```text
STAGE_C_EXECUTION_APPROVAL.json
stage_c_comparison.json
stage_c_comparison.csv
stage_c_deterministic_repeat.json
stage_c_execution_integrity.json
stage_c_report.md
stage_c_artifact_sha256.txt
```

At the preparation stop: runner not imported or executed; prediction semantic
parses 0; target semantic parses 0; paired count not calculated; comparison result
artifacts absent; approval absent; all score/call/generation budgets remain zero.
