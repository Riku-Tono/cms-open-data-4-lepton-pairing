# Stage C plan for the sealed comparison

*Historical plan before execution. Use the new `stage_c/` directory and keep Stages P and T read-only.*

## 1. Purpose

Compare the two predictions with their exact-ray targets for the first time after verifying both seals. This descriptive prospective pilot cannot establish population accuracy, generalization or a universal law.

## 2. Fixed inputs

```text
quadratic_predictions_pretarget.json
EFF53FB41D60537E75670413DE9DEE25035FB12A20AEE0223ED446AA2AD5A19E

exact_ray_targets_precomparison.json
D96432E5EA11F26E1A4120D359989A6FD8C675DDEA0BB2A675A6916390AD4FA8
```

Use `1:120:35923` (4e) then `1:120:35961` (4mu). Neither add nor replace candidates.

## 3. Verification before parsing

Verify binary SHA-256 values for both primary files and sidecars, each stage's execution integrity, deterministic repeat and artifact manifest, and the Stage C input manifest. A digest mismatch fails the job before reading numerical values. Once all checks and statuses pass, parse each numerical JSON exactly once.

Require exact agreement of event IDs, order and channels, job PASS in both stages, PREDICTED in P and TARGETED in T, exact deterministic repeats, zero target parses in P and zero prediction parses in T. Compare `g0`, `d_lin`, all 12 `delta_lin` components and the origin active pairs exactly. A cross-stage inconsistency fails the job and prevents sealing an official comparison.

## 4. Prespecified outcomes

Use `d_lin` for the linear prediction, `d_quad` for the Stage P prediction and `d_ray` for the Stage T target. All signed errors follow prediction minus target. The primary outcome and its percentage are

$$\epsilon_{\rm quad}=\frac{d_{\rm quad}-d_{\rm ray}}{d_{\rm ray}},\qquad 100\epsilon_{\rm quad}.$$

There is no scientific pass threshold. Save the following secondary quantities.

- Linear signed error `e_lin=d_lin-d_ray`, absolute error and relative error `e_lin/d_ray`.
- Quadratic signed error `e_quad=d_quad-d_ray` and absolute error.
- Improvement only when `abs(e_quad)<abs(e_lin)`. Record equality as TIE.
- Absolute-error ratio `abs(e_quad)/abs(e_lin)`, with NA for a zero denominator.
- Predicted correction `Delta_pred=d_quad-d_lin` and observed correction `Delta_obs=d_ray-d_lin`.
- Correction ratio `Delta_pred/Delta_obs`, with NA for zero observed correction.
- Residual `Delta_pred-Delta_obs=d_quad-d_ray`.

## 5. Quality information

Copy `b_h`, `b_h_over_2`, `delta_b`, `b_richardson`, `curvature_stability`, `h=0.25` and `h/2=0.125` from Stage P without new curvature evaluations or step-size scans.

Copy the bracket endpoints and width, endpoint `g`, event-score count, origin/endpoint active pairs, internal gaps, selected mass-offset signs and branch, cusp and smoothness status from Stage T. Do not reevaluate the score.

## 6. Missing values and integrity

Use NA for an event lacking PREDICTED or TARGETED status, required finite values or a positive `d_ray`. For a zero denominator mark only the affected ratio NA. Continue with the remaining fixed event after an event-level NA. Hash or cross-stage integrity failures stop the whole job.

Static and runtime guards must refuse the first score or evaluator call. Require zero exact scores, pairing calls, ROOT reads, truth CSV reads, scoring-kernel imports, ray reconstructions, bisections, optimizers, regenerated targets or predictions, and README changes.

Verify hashes and parse each input once. Compute twice in memory. Require identical order, all input and derived values, NA indicators, statuses and comparison rows. Differences fail the job.

## 7. Time limit and outputs

The estimate is below one second for two small JSON files and arithmetic. Check the **10-second** cap before parsing, comparison, comparison sealing and integrity/manifest sealing.

```text
stage_c_comparison.json
stage_c_comparison.csv
stage_c_report.md
stage_c_deterministic_repeat.json
stage_c_execution_integrity.json
stage_c_artifact_sha256.txt
```

Record every fixed quantity by event in JSON and CSV. Report computational integrity first, then the two-event results table, measured facts, limited interpretation and excluded claims.

## 8. Interpretation

The individual events are primary. The only permitted aggregates are the number improved out of two and the counts of quadratic overpredictions and underpredictions. Omit mean accuracy, intervals, p-values, correlations, regression and success probabilities.

Report the two signed relative errors and how many quadratic predictions had smaller absolute errors than the linear predictions. This cannot validate a high-accuracy model, a universal curvature law, a discovery, external validity, population reliability, a two-point trend or a success rate. Computational PASS concerns execution integrity alone.

## 9. Preparation

```text
PLAN_STAGE_C.md
run_stage_c_comparison.py
stage_c_execution_contract.json
stage_c_input_sha256_manifest.csv
stage_c_runtime_isolation_audit.json
stage_c_forbidden_reference_audit.csv
stage_c_static_preparation_audit.json
stage_c_preparation_sha256.txt
```

```json
{
  "stage": "C_zero_score_comparison",
  "exact_score_evaluations_allowed": 0,
  "pairing_score_calls_allowed": 0,
  "prediction_semantic_reads": 1,
  "target_semantic_reads": 1,
  "root_reads_allowed": 0,
  "scoring_kernel_import_allowed": false,
  "target_generation_allowed": false,
  "prediction_generation_allowed": false,
  "additional_metrics_allowed": false,
  "scientific_accuracy_threshold": null,
  "wall_clock_hard_cap_seconds": 10.0
}
```

At preparation, there had been no joint semantic read, comparison or output. No approval file existed and the Stage P/T files and README remained unchanged. The plan called for stopping after static checks and hash reporting pending a separate execution decision.
