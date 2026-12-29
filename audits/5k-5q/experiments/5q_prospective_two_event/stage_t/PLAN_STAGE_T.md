# Stage T plan for the exact-ray targets

*Historical design before execution. This stage used its own derived directory, `stage_t/`, and left Stage P v3 read-only. Preparation covered code and static checks only.*

## 1. Target isolation

Independently generate only the exact boundary on each frozen linear ray without reading either sealed quadratic prediction as a number. Permit opaque binary SHA-256 verification of the Stage P prediction file only. Exclude prediction parsing, prediction/target comparisons, errors or improvement measures, Stage C work, SLSQP, other directions, added or substituted candidates, a larger scale limit and README edits.

## 2. Fixed order

Process `1:120:35923` (4e) then `1:120:35961` (4mu) in each of `fixed_run_1` and `deterministic_rerun_2`.

## 3. Stage P preflight

Require execution integrity PASS, 20 event-score evaluations, 40 pairing-score calls, exact deterministic agreement, zero target parses and a sealed prediction. Verify the binary digest against the sidecar and the fixed value below. Do not decode prediction contents using a JSON, text or table reader.

```text
EFF53FB41D60537E75670413DE9DEE25035FB12A20AEE0223ED446AA2AD5A19E
```

## 4. Frozen ray

Use the same target-free kernel as Stage P, with SHA-256

```text
857B32BC743A8638692FB01690C33B86C0B52A8D95FBC58172C7EE934B1C2005
```

Reconstruct the following independently for each event and pass.

$$V=J^T\Sigma J,\quad d_{\rm lin}=|g_0|/\sqrt{V},\quad \delta_{\rm lin}=-g_0\Sigma J/V.$$

At ray scale $s$, use $\delta(s)=s\delta_{\rm lin}$ and $t(s)=s d_{\rm lin}$. Require exact IEEE-754 agreement with the stored `g0`, absolute difference in `d_lin` at most `5e-12 sigma`, and passing covariance, Jacobian, branch and direction checks. Fix the baseline and other matchings at the origin without reordering them on the ray.

## 5. Search and bisection

Evaluate the origin followed by scales `1, 2, 4, 8, 16, 32, 64, 128, 256`. Compare signs directly to avoid overflow from multiplication. Stop at the first sign change between adjacent points, including the interval from the origin to 1. No further doubling, other ray, step-size scan, optimizer or substitute candidate is allowed.

Bisect the bracket exactly **40** times. Evaluate `g(mid)` once at `mid=(lo+hi)/2`. Replace `lo` for the same sign as the lower endpoint and `hi` otherwise. Put exact zero on the upper side and continue through 40 iterations. Use

$$s_{\rm target}=(lo+hi)/2,\quad d_{\rm ray}=s_{\rm target}d_{\rm lin}.$$

Audit the final midpoint once. Save `ray_boundary_scale_vs_linear`, `d_ray_sigma`, final bracket endpoints and width, endpoint score, origin and endpoint active pairs, branch/cusp/mass-sign status and score count.

## 6. Smoothness and failure handling

At every evaluation require a finite score, unchanged active pairs, finite internal gaps above `1e-8 GeV`, selected `abs(pair_mass-MZ)>1e-8 GeV` and the original signs of both selected mass offsets.

No sign change through scale 256, a branch switch, cusp, tie, mass-sign change or smoothness failure gives event-level NA. Stop evaluating that event and continue the remaining fixed events and passes. Evaluator exceptions, nonfinite scores, input or digest mismatches, failure to reproduce the ray, exceeded score/time caps, different deterministic repeats or detected prediction parsing fail the entire job.

## 7. Budgets

Each scalar event score at one displacement costs two matching-score calls. Two events and two passes cost at most `2 × 2 × (1 + 9 + 40 + 1) = 204` event scores and 408 pairing calls. Reject the 205th score. An earlier bracket or NA can lower the count. Require identical call sequences and counts per event across passes.

Stage P took 0.2458 seconds for 20 evaluations, roughly 0.0123 seconds each. The estimate is 2.5 seconds for 204 scores and 3–5 seconds including imports, ROOT I/O and sealing. Enforce **30 seconds** before each score, target sealing and integrity/manifest sealing.

## 8. Repeat and output

Require exact agreement on scores, call types, scales, active pairs, gaps, selected masses and signs, bracket updates, final target, status and per-event counts. Disagreement fails the job. Store only pass 1 in the target JSON and keep pass 2 as separate repeat evidence.

```text
stage_t_score_ledger.jsonl
stage_t_ray_scores.csv
exact_ray_targets_precomparison.json
exact_ray_targets_precomparison.sha256
stage_t_deterministic_repeat.json
stage_t_execution_integrity.json
stage_t_artifact_sha256.txt
```

## 9. Separation from comparison

Exclude quadratic predictions, linear and quadratic errors, `epsilon_ray`, improvement decisions, correction ratios and evaluative descriptions. Report only integrity, scores used, repeat agreement, duration, per-event TARGETED or NA status, target digest and manifest digest. Withhold numerical targets in the completion report. Only the separately authorized Stage C can read both sets of numbers.

## 10. Preparation

```text
PLAN_STAGE_T.md
run_stage_t_targets.py
stage_t_execution_contract.json
stage_t_input_sha256_manifest.csv
stage_t_runtime_isolation_audit.json
stage_t_forbidden_reference_audit.csv
stage_t_static_preparation_audit.json
stage_t_preparation_sha256.txt
```

```json
{
  "stage": "T_exact_target_generation_precomparison",
  "prediction_semantic_parse_allowed": false,
  "prediction_opaque_sha_verification_required": true,
  "comparison_allowed": false,
  "stage_c_allowed": false,
  "event_score_hard_cap": 204,
  "pairing_score_call_hard_cap": 408,
  "first_forbidden_event_score_evaluation": 205,
  "wall_clock_hard_cap_seconds": 30.0
}
```

At the end of preparation the runner had not started, zero scores, targets and results existed for Stage T, the approval file was absent and Stage P and the README were unchanged. The planned stopping point was after the static audit, digest list and time estimate, pending execution approval.
