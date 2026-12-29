# Prospective two-event quadratic ray-boundary audit v2

*Historical plan before execution. Its references to unchanged files and sealed scan results describe the original preparation. In this English edition, the scan index omits local paths and any text excerpts. See the subsequent amendments and the Stage C report for the completed run.*

## Status and amendment boundary

This is a derived, pre-execution preparation directory. The prior prospective directory and every earlier artifact remain unchanged as audit evidence. `PREPARATION_AMENDMENT_01.md` records the implementation-isolation correction that produced this v2 directory.

Stage P has not been run. Prepared exact-score evaluations are **0**. No approval artifact, target, comparison, result, or report is created by this preparation.

The scientific question and fixed numerical design are unchanged: for two fixed independent-file events, can local directional curvature at the origin prospectively predict the boundary on the already frozen linear ray? No accuracy threshold, population law, global shortest-distance claim, or solver-optimality claim is made.

## Fixed candidates and gates

The source population is the independent file's 115 complete cases. The completed hybrid linear audit contains 96 events that are QC PASS in both deterministic passes. The previously target-bearing events `1:604:181002`, `1:608:182137`, and `1:119:35599` remain excluded.

After the fixed exclusions, the saved minimum `hybrid_d_lin` within each channel remains:

| order | EventID | channel | frozen `hybrid_d_lin` |
|---:|---|---|---:|
| 1 | `1:120:35923` | 4e | 4.4556550982574485 |
| 2 | `1:120:35961` | 4mu | 4.509850534297044 |

The candidate set and order in `candidate_selection_manifest.csv` are unchanged. Automatic or post-result substitution is forbidden. Covariance, analytic Jacobian, branch, and direction gates are unchanged.

## Sealed exposure inventory inheritance

The v1 sealed inventory is inherited byte-for-byte and reverified by SHA-256. It contains 31 candidate-hit rows, zero candidate-specific numerical exact-ray exposure rows, and zero scan-error rows. This inheritance consumes zero score evaluations.

No exposure rescan is performed for this amendment. If any later rescan is authorized, both of the following preparation directories must be explicitly excluded to prevent self-reference:

- `historical/prospective-two-event-quadratic-ray-audit`
- `historical/prospective-two-event-quadratic-ray-audit-v2`

Any candidate-specific numerical exposure or scan error remains a STOP. Candidate replacement remains forbidden.

## Isolated runtime design

`run_stage_p_predictions.py` imports only the Python standard library, NumPy, pandas, and `stage_p_scoring_kernel.py`. The kernel imports only the Python standard library, NumPy, pandas, and uproot. It contains only the required geometry, two-OSSF-matching score, analytic gradient/state, hybrid covariance, and ROOT/truth join helpers.

The Stage P runtime must not import, load, compile, execute, or semantically parse an earlier runner. The old runner is retained only as the SHA-256 provenance value recorded in the amendment. Runtime reads of ray target/result artifacts are forbidden. Search, comparison, optimizer, and report-generation functionality are not runtime dependencies.

The static basis for `target_semantic_parse_counts: 0` is recorded in `stage_p_runtime_import_audit.json` and `stage_p_forbidden_reference_audit.csv`; it is not justified by a bare fixed value.

## Score-count definition and matching fixation

> An exact score evaluates the event-level scalar score `g` at one displacement and uses both fixed OSSF matching scores.

Equivalently, one event-level score evaluation makes exactly two pairing-score calls. The fixed Stage P totals are:

- `event_score_evaluations_expected: 20`
- `pairing_score_calls_expected: 40`
- first forbidden event-level score evaluation: 21

`ScoreModel.__init__` performs no `matching_score()` call. For each event and pass, the ledger authorizes and records the origin event-score evaluation before either pairing score is computed. The two matching scores inside that origin evaluation determine baseline and other matching. That order is then frozen for the remaining four points. Baseline is never reselected away from the origin.

## Common frozen geometry

Coordinates are four repetitions of `(log pT, eta, phi)`. For event score `g`, analytic gradient `J`, and hybrid block-diagonal covariance `Sigma`, define

`V = J^T Sigma J`,

`d_lin = |g0| / sqrt(V)`,

`delta_lin = -g0 Sigma J / V`.

The ray parameterization is `delta(t) = (t / d_lin) delta_lin`. Origin `g0` must reproduce its saved IEEE-754 value exactly. `d_lin` must reproduce its saved value within an absolute tolerance of `5e-12 sigma`.

The origin and all four curvature points must retain both matching active-pair choices. Both internal gaps must be finite and greater than `1e-8 GeV`; each selected pair must satisfy `abs(pair_mass-MZ)>1e-8 GeV`; and both signed `pair_mass-MZ` signs must match the origin. A curvature-point violation makes that event prediction `NA`; non-finite evaluator values or evaluator exceptions are job-wide failures.

## Fixed Stage P sequence

Stage P uses `h=0.25 sigma` and `h/2=0.125 sigma`. Per event and pass, the fixed call order is:

1. origin;
2. `+h`;
3. `-h`;
4. `+h/2`;
5. `-h/2`.

With two events and two deterministic passes, this is exactly `2 x 5 x 2 = 20` event-score evaluations and `40` pairing-score calls. Evaluation 21 is rejected before ledger append and before the score call. The wall-clock hard cap remains 15 seconds and is checked before every event-score evaluation and before prediction sealing.

Directional curvature is fixed as

`b_h = [g(+h)-2g0+g(-h)]/h^2`,

`b_{h/2} = [g(+h/2)-2g0+g(-h/2)]/(h/2)^2`,

`delta_b = b_{h/2} - b_h`,

`b_R = (4 b_{h/2} - b_h)/3`.

With `a=-g0/d_lin`, solve `g0 + a t + 0.5 b_R t^2 = 0` using the fixed cancellation-resistant quadratic formula and choose the smallest finite positive root. No step-size scan is allowed. Canonical prediction and score/state fields must match exactly between the two passes.

## Authorization and stopping rules

This preparation does not create `STAGE_P_EXECUTION_APPROVAL.json` and does not invoke the Stage P runner. Stage P can run only after a separately supplied approval artifact matches the fixed contract and input-manifest SHA values.

The following remain forbidden: replacement events, extra candidates, step-size changes or scans, target generation during Stage P, runtime target/result reads, prior-runner runtime loading, extra ray searches, optimization, comparison, report generation, and README changes.

After this static preparation audit, stop and wait. Prepared exact-score evaluations: **0**.
