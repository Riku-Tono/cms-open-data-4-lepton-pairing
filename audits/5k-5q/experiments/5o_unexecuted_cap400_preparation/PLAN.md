# 1:608:182137 SLSQP cap-400 completion-test plan

## Positioning and immutable predecessor

This is only a numerical-completion test after the preceding fixed-three-event benchmark failed to
accept the 12-dimensional result for `1:608:182137`. It is not an independently prespecified
confirmation from the beginning. The predecessor directory
`outputs/detector-aware-3event-benchmark/` is read-only and must not be modified.

## Fixed scope

- Event: `1:608:182137` only.
- Channel: 4mu only.
- Keep the existing whitening, covariance, ray-boundary warm start, single-start SLSQP, finite-
  difference gradient, bounds, tolerances, and failure rules.
- The only numerical-method change is the SLSQP exact-score cap: `300 -> 400`.
- Do not run the analytic-gradient option, another start, a fallback, another event, a 101-event
  extension, or `cmsRun`.

## Gates and acceptance

- Input hashes must match the predecessor inputs.
- Reproduce the pT-only reference `1.607839727414928` within
  `max(5e-6, 1e-5*abs(reference))` before SLSQP.
- Covariance must remain finite and positive definite.
- SLSQP: one ray-boundary start, `maxiter=20`, `ftol=1e-12`, whitened bounds `[-8,8]`.
- Accept only if optimizer success is true, `abs(g)<=1e-8 GeV`, relative KKT residual `<=1e-5`,
  and the distance is finite and positive.
- Formal-run failure produces NA and stops; no reproduction run follows.
- Formal-run success permits exactly one independent deterministic reproduction run.

## Exact-score budgets

Each phase has a hard maximum of 502 exact-score calls:

- pT-only gate: 9
- central score plus 12-dimensional finite difference: 25
- ray bracket and 40 bisection steps: 43
- SLSQP: at most 400
- final score plus finite-difference KKT audit: 25

Formal plus reproduction has a shared persistent cap of `1004`. Every counted score call is appended
to `score_ledger.jsonl` before evaluation. A phase or cumulative cap is checked before every call.
The process also has a shared 60-second wall-clock cap.

There is no event-score debugging allowance. Only parsing, compilation, and static checks may occur
before the formal run. If a code change after an exact-score call would be required, stop without
rerunning.

## Output architecture

`compute_retry.py` is the only program allowed to evaluate the event score. It writes formal raw
results first and, only after formal acceptance, the reproduction raw results. `render_report.py`
uses only stored JSON/CSV/ledger files and cannot import the physics calculation. REPORT wording
changes therefore do not rerun the calculation.

