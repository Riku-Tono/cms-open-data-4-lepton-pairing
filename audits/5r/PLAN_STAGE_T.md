# Fixed-16 prospective quadratic ray audit — Stage T v2

English translation of the original target-generation plan. Directory names are
relative here. The instructions, constraints and hashes refer to the historical
experiment and its files in the [original release](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v3.0_5r).

## 1. Purpose

For the 16 events fixed and sealed in Stage P v2, independently generate only
the exact boundary targets on the same frozen linear rays, without reading the
numerical quadratic predictions. Stage T does not assess errors, compare the
predictions, evaluate improvements or interpret the physics. The separately
approved Stage C is the first stage allowed to read both sets of values together.

## 2. Directory separation

Use a dedicated output directory named
`fixed16-quadratic-ray-audit-stage-t-v2`. Treat the corresponding
`fixed16-quadratic-ray-audit-stage-p-v2` directory as read-only. No additions,
changes or resealing of Stage P files are allowed.

## 3. Fixed cohort

Keep all events in the original order regardless of Stage P status or numerical
prediction.

| order | EventID | channel | fixed `d_lin` (sigma) |
|---:|---|---|---:|
| 1 | `1:120:35708` | 4e | 7.166033170570912 |
| 2 | `1:122:36379` | 4e | 9.577179110476070 |
| 3 | `1:120:35957` | 4e | 10.760494262679120 |
| 4 | `1:120:35803` | 4e | 10.936547528872817 |
| 5 | `1:119:35470` | 4e | 12.457759724446623 |
| 6 | `1:120:35808` | 4e | 13.140720027271726 |
| 7 | `1:119:35590` | 4e | 13.234040414517981 |
| 8 | `1:120:35878` | 4e | 13.645839146817398 |
| 9 | `1:120:35766` | 4mu | 11.030525360763640 |
| 10 | `1:122:36334` | 4mu | 11.654358628122420 |
| 11 | `1:121:36153` | 4mu | 13.916481347837024 |
| 12 | `1:120:35872` | 4mu | 14.571247872601147 |
| 13 | `1:122:36357` | 4mu | 16.813486281173870 |
| 14 | `1:121:36234` | 4mu | 17.347301718820596 |
| 15 | `1:121:36059` | 4mu | 19.676060997260650 |
| 16 | `1:120:35793` | 4mu | 20.078860661151072 |

The fixed ranges are 7.1660–13.6458 σ for eight 4e events and 11.0305–20.0789 σ
for eight 4mu events. Never add, replace or supplement an event. An event-level
NA retains its EventID.

Reconstruct all 16 events from the candidate manifest without parsing the
prediction JSON. One Stage P prediction was unavailable. Neither that information
nor any Stage P status may affect event selection, bracket searches or target
generation.

The primary comparison in Stage C includes an event only when Stage P returns
`PREDICTED` and Stage T returns `TARGETED`. Retain all NA rows in the formal
output in their original order. Do not change the denominator after seeing
the targets or include linear-only events in the primary comparison. Even if
Stage T finds a target for `1:121:36059`, retain it only as a Stage T result.
The missing quadratic prediction excludes it from `E_quad`, `DeltaE` and the
improvement count.

Run two passes in order, `fixed_run_1` followed by `deterministic_rerun_2`.

## 4. Verify the Stage P files

Fix the following Stage P artifacts as read-only inputs by SHA-256 during
preparation.

| artifact | SHA-256 |
|---|---|
| `quadratic_predictions_pretarget.json` | `C70EBE2D8C8F091592CDE19F3CC00CE7D4C67174BE76A1BB31DF8952A658BD1E` |
| prediction SHA sidecar | `A3D3E53DD97451667B7D46116163E23115A7D8957A9AAE5E32BD0BCD940E02AE` |
| Stage P execution integrity | `CBECFE4F09F74C663696B7EB0155CFC7A06BAA9793397C05BC66432CDCA4492B` |
| Stage P deterministic repeat | `EB8AE3E5CCE50521AB63C46A6F2F60D3D1547DD40607C229D719ADCC50E08727` |
| candidate manifest | `01EC57EC9C6A5C8A994059F735023C35EFA4E4576F3188F9ECA91533FEA8C429` |
| Stage P input manifest | `074C16D067588F9A7C28355ECD389CA8E135AE910B0DA73816A969679A9F5B62` |
| Stage P artifact manifest | `D871856085FAE84ECA494D79442FB2AB410E926F5D97937CE738595FC96E7F82` |
| Stage P contract | `A3147E3A8AA2390CB4C7BF40C09D3E4FE6F111263DE4C5C96FBC771C847FED06` |
| target-free scoring kernel | `857B32BC743A8638692FB01690C33B86C0B52A8D95FBC58172C7EE934B1C2005` |

Require Stage P status `PASS`, 160 event-score evaluations, 320 pairing-score
calls, an exact deterministic repeat, zero semantic prediction parses, a sealed
prediction and elapsed time of 0.8545256000070367 s below the 20 s limit.

The only permitted operation on the prediction JSON is a binary SHA-256
calculation. Never use `json.load()`, `json.loads()`, `read_text()` or pandas
on that file. Do not parse prediction status, `d_quad`, curvature or reasons at
runtime. Do not read predictions and targets together. Use the sidecar only to
check the binary digest.

## 5. Reconstruct the frozen ray

Copy the target-free kernel into the Stage T directory with the same SHA-256
as Stage P. For each event and pass, reconstruct the ray independently from
the ROOT and truth inputs and the candidate manifest. With the initial score
difference `g0`, gradient `J`, covariance `Sigma` and scale `s`, use

```text
V         = J^T Sigma J
d_lin     = abs(g0) / sqrt(V)
delta_lin = -g0 Sigma J / V
delta(s)  = s delta_lin
t(s)      = s d_lin
```

Require exact IEEE-754 agreement with the recorded `g0` and agreement within
5 × 10⁻¹² σ for `d_lin`. Check the covariance, analytic Jacobian, branch and
electron-direction gates. Fix the baseline and other matching at the origin
and keep them in that order. Save the active pairs and the signs of the
selected masses relative to MZ. A mismatch fails the entire job as soon as
it is detected.

## 6. Search for the first bracket

Start at the origin. Evaluate only scales 1, 2, 4, 8, 16, 32, 64, 128 and
256, in that order. Use the first adjacent pair with a sign reversal, comparing
signs directly to avoid multiplying the values. Stop the scale search as soon
as a bracket exists.

At each scale, check the score and smoothness first. If `g(s) == 0.0`, set
`hi` to the current scale and `lo` to the preceding point, which may be the
origin. Otherwise compare signs with the preceding point. An exact zero at
the high endpoint still requires all 40 bisections and the final midpoint
audit. Never shorten the evaluation sequence, use a zero endpoint immediately
as the target or substitute additional endpoint evaluations.

Do not extend the scale beyond 256, add doublings, explore other rays or the
opposite direction, scan step sizes, use an optimizer such as SLSQP or optimize
the bracket selection.

## 7. Fixed bisection

Once a bracket exists, perform exactly 40 bisection evaluations on a smooth
branch. At each step compute `mid = (lo + hi) / 2` and evaluate `g(mid)` once.
Replace `lo` if the value has the same sign as the low endpoint. Otherwise
replace `hi`. Assign an exact zero to `hi` and continue the remaining steps.

After 40 steps take `s_target = (lo + hi) / 2` and
`d_ray = s_target * d_lin`. Evaluate the final midpoint once for the endpoint
audit. Save at least the following fields per event.

- `ray_boundary_scale_vs_linear` and `d_ray_sigma`
- Final low and high endpoints and bracket width
- Endpoint `g`
- Active pairs at the origin and endpoint
- Internal gaps and selected mass-minus-MZ signs
- Event status, reason for an NA and number of score evaluations

## 8. Smoothness, missing values and failure

At every evaluation, require a finite scalar score, the same active pairs as
at the origin, finite internal gaps greater than 10⁻⁸ GeV, selected mass
distances from MZ greater than 10⁻⁸ GeV and unchanged signs relative to MZ.

Return event-level NA if there is no sign reversal through scale 256, an
active-pair switch, a cusp or tie, a sign change relative to MZ or another
smoothness failure. Stop the current event and pass at the first such failure
and continue with the next fixed event. Require matching status, reason, call
sequence and evaluation count in both passes.

Fail the whole job on an evaluator exception, a non-finite scalar score, an
input, contract, manifest or digest mismatch, a failure to reproduce the
frozen origin, a score, call or time overrun, a deterministic mismatch,
a numerical prediction parse or entry into Stage C or comparison code.

## 9. Evaluation budget

The maximum per event and pass is 51 evaluations, consisting of the origin,
nine scales, 40 bisections and one endpoint. The hard maximum is
16 × 2 × 51 = 1,632 event scores. Evaluation 1,633 is prohibited. Each
displacement gives one scalar `g` using one call for each of the two fixed
matchings. The hard maximum is therefore 3,264 pairing calls. An earlier
bracket or NA may reduce the actual count. Do not reuse unused calls for
another event, ray or analysis.

## 10. Deterministic repeat

Compare the two passes exactly on all of the following.

- Event order, status and NA reasons
- All scores, call kinds, scales and bisection iterations
- Active pairs, internal gaps and selected masses and signs
- Bracket updates, zero tests at search points, brackets formed by a zero
  and assignment of zero endpoints
- Final targets and endpoint audits
- Per-event evaluation counts and the complete call sequence

Any discrepancy fails the job and invalidates a passing target JSON.

## 11. Timing and final checks

The pilot measured 174 event-score evaluations for two events in
0.7386208999996597 s, about 0.004245 s per evaluation. Scaling to 1,632
evaluations gives about 6.93 s. Including ROOT I/O, event differences and
final file checks, the estimate is 7–12 s with a hard limit of 30 s.

Check time before every score, before sealing the target JSON and SHA sidecar,
before the score CSV and repeat record, before writing the integrity record,
before the manifest and after closing it. A pass requires a final elapsed
time within 30 s. If the limit is exceeded after closing the manifest, record
the violation as a failure and regenerate the manifest.

## 12. Runtime isolation

Inspect the runner and kernel as abstract syntax trees. Record evidence that
only these two modules are in the local runtime graph. Allow standard-library,
NumPy, pandas and uproot imports only. Exclude `importlib`, `exec_module`,
`eval`, `exec`, reads of numerical predictions, Stage C, comparisons, reporting,
SLSQP, other optimizers, alternative directions and scale extensions.
`ScoreModel.__init__` must not call `matching_score`. During preparation,
the runner must remain unexecuted with zero score evaluations and zero targets.
Record sizes and digests of all inputs and audits in the contract and input
manifest and verify the underlying files before the run.

## 13. Outputs

Write the following files only under the Stage T output directory.

```text
stage_t_score_ledger.jsonl
stage_t_ray_scores.csv
exact_ray_targets_precomparison.json
exact_ray_targets_precomparison.sha256
stage_t_deterministic_repeat.json
stage_t_execution_integrity.json
stage_t_artifact_sha256.txt
```

Use pass 1 for the official JSON and pass 2 as evidence of repeatability.
Keep NA events in their original order.

## 14. Separation from Stage C and completion report

Do not calculate or display quadratic predictions, linear or quadratic errors,
prediction residuals, improvement counts or rates, or interpretations during
Stage T. Report only computational integrity, actual event-score and pairing
calls, deterministic repeat results, elapsed time, each event's `TARGETED`
or `NA` status and reasons, and hashes of the target JSON and artifact
manifest. Withhold the Stage C paired denominator and all comparison counts,
including improvements. Omit the target values from the report text.

## 15. Preparation records

Create and inspect these files before execution approval.

```text
PLAN_STAGE_T.md
run_stage_t_targets.py
stage_p_scoring_kernel.py
stage_t_execution_contract.json
stage_t_input_sha256_manifest.csv
stage_t_runtime_isolation_audit.json
stage_t_forbidden_reference_audit.csv
stage_t_static_preparation_audit.json
stage_t_preparation_sha256.txt
```

The original plan required at least these contract fields.

```json
{
  "stage": "T_exact_target_generation_precomparison",
  "events": 16,
  "prediction_semantic_parse_allowed": false,
  "prediction_opaque_sha_verification_required": true,
  "prediction_and_target_joint_read_allowed": false,
  "comparison_allowed": false,
  "stage_c_allowed": false,
  "stage_c_primary_pairing_rule": "stage_p_predicted_intersection_stage_t_targeted",
  "stage_c_denominator_redefinition_allowed": false,
  "stage_p_na_target_generation_allowed": true,
  "stage_p_status_target_selection_allowed": false,
  "scale_point_exact_zero_action": "use_as_hi_with_previous_point_as_lo_then_run_40_bisections",
  "exact_zero_bisection_shortcut_allowed": false,
  "event_score_hard_cap": 1632,
  "pairing_score_call_hard_cap": 3264,
  "first_forbidden_event_score_evaluation": 1633,
  "wall_clock_hard_cap_seconds": 30.0
}
```

## 16. Separate preparation and execution approvals

After plan approval, prepare the runner, contract, manifest and static audits.
Keep all evaluation and target counts at zero. Leave the result files and
`STAGE_T_EXECUTION_APPROVAL.json` absent. Do not change Stage P v2 or the
README. Report the hashes, fixed budgets, timing estimate and audit findings.
Stop for separate, explicit execution approval.

## 17. Original stopping point

The initial artifact contained only this plan. At that point the Stage T runner,
contract, manifest, approval and targets had yet to be created or executed.
