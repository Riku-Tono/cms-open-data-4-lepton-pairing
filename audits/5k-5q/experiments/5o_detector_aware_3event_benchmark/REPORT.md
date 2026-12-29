# Fixed-three-event local hybrid-covariance sensitivity benchmark

## Outcome

- Overall status: **partial with score-cap violation**.
- The mandatory saved pT-only values were reproduced before iteration; otherwise this run would have stopped.
- Candidate-P4 versus GSF-track centre directions were audited for every selected electron. A direction failure would be NA.
- Missing electron candidate-P4 uncertainty was not imputed. `1:604:181079` remains NA.

| EventID | channel | status | linear distance | ray distance | iterative distance | relative difference |
|---|---|---|---:|---:|---:|---:|
| `1:604:181002` | 4e | success | 0.77226603 | 0.775368015 | 0.775346555 | 0.399% |
| `1:604:181079` | 4e | NA: slot 3 active candidate-P4 error missing; slot 3 hybrid covariance not positive definite | NA | NA | NA | NA |
| `1:608:182137` | 4mu | NA: score evaluation limit 368 exceeded | 1.60740641 | 1.61352456 | NA | NA |

The 4mu ray-bisection value is a completed one-dimensional exact-score diagnostic, not an accepted 12-dimensional constrained result.
Its last unaccepted SLSQP iterate was distance 1.61336684 with |g|=3.297e-12 GeV at iteration 16; the next numerical-derivative evaluation crossed the fixed 300-evaluation optimizer cap, so it remains NA.

## Fixed algorithm and stopping rules

The algorithm, sole initial value, tolerances, termination criteria, and failure rules were fixed before execution in `PLAN.md`.
It used a 12-coordinate central finite-difference linear projection, at most eight doublings, exactly 40 bisection steps, then one SLSQP run initialized only at that ray boundary.
SLSQP was capped at 20 iterations and 300 exact-score evaluations per usable event, with `ftol=1e-12`, final `|g|<=1e-8 GeV`, and relative KKT residual `<=1e-5`.
No alternate start, covariance, missing-error proxy, or fallback result was allowed.

## Covariance interpretation

Muon blocks use transformed best-track covariance. Electron blocks combine candidate-P4 scale variance with the GSF angular 2x2 covariance; unavailable cross terms and cross-lepton covariance are zero.
Therefore these results are **local hybrid-covariance sensitivities**. They are not a complete detector covariance, not a global shortest distance, and not a measured probability of an incorrect pairing.
The covariance is held fixed at the central point, and only the exact kinematics and active pairing branches are recomputed during variation.

## Scope and reproducibility

- Electron centre-direction audit: 8/8 passed; max |delta eta|=1.81188e-05, max wrapped |delta phi|=0.000365077, max deltaR=0.000365077.
- Fixed events: 3; usable boundary calculations: 1; missing/NA controls: 2.
- Two deterministic passes agreed: True.
- Final recorded two-pass job: 1480 exact-score evaluations (job cap 1494).
- Cumulative session estimate: 3700 exact-score evaluations: 740 in an earlier aborted fixed-condition attempt, plus two 1480-evaluation two-pass jobs. This exceeded the authorized total cap of 1494 and is an execution-audit violation. No result from the aborted attempt was promoted.
- Final recorded job wall time: 0.334 s; cumulative wall time remained below the authorized 300 s cap.
- No additional `cmsRun` was used and no scope extension was performed.

The numerical outputs remain fixed-three-event results, but the cumulative evaluation-count violation means this artifact must not be described as fully preregistration-compliant.
