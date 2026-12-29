# Detector-aware fixed-three-event benchmark plan

## Fixed scope

This benchmark is restricted to exactly three preselected same-flavour events:

| EventID | channel | role |
|---|---|---|
| `1:604:181002` | 4e | complete electron event near the pairing boundary |
| `1:604:181079` | 4e | electron missing-error control |
| `1:608:182137` | 4mu | complete muon event nearest the pairing boundary |

No 101-event extension, extra scan, MELA calculation, or `cmsRun` is authorized. Existing upstream
artifacts are read-only. If the saved ROOT input is insufficient and another `cmsRun` would be needed,
execution stops.

## Mandatory pre-iteration gates

1. Reproduce the saved pT-only values for the two complete events:
   `0.772356341133369` for `1:604:181002` and `1.607839727414928` for
   `1:608:182137`. Both must agree within `max(5e-6, 1e-5*abs(reference))`.
   Failure stops the run before any iterative boundary calculation.
2. For every selected electron, compare the candidate-P4 centre with the GSF-track centre.
   Require `abs(delta eta) <= 1e-3`, wrapped `abs(delta phi) <= 1e-3`, and
   `delta R <= 1.5e-3`. An event that fails is reported as NA; its covariance distance is not calculated.
3. A non-positive or missing active electron candidate-P4 error is not replaced. The event is reported
   separately as NA. ECAL and GSF values remain diagnostics, not imputations.

## Coordinates and covariance

The local coordinates per lepton are `(ln pT, eta, phi)`, giving 12 event coordinates.

- Muons: transform the available best-track 5x5 covariance to the full within-muon 3x3 covariance.
- Electrons: use the active candidate-P4 relative error for `ln pT`, and the GSF-track `(eta,phi)`
  2x2 covariance for angles. The unavailable candidate-scale/GSF-angle cross terms are explicitly zero.
- Cross-lepton covariance is unavailable and explicitly zero, yielding four 3x3 diagonal blocks.
- The covariance is frozen at the central point during iteration.

This is a local hybrid-covariance sensitivity benchmark. It is not a complete detector covariance,
not a detector-calibrated mispairing probability, and not a global shortest distance.

## Fixed numerical algorithm

The exact score is `g = other closest-to-Z score - baseline closest-to-Z score`. Four-vectors,
pair masses, and the active pair inside each matching are recomputed at every score evaluation.

1. Compute a 12-component central finite-difference gradient with step `1e-5`.
2. Form the local linear projection
   `delta_linear = -g Sigma grad(g) / (grad(g)^T Sigma grad(g))`.
3. Starting at scale 1 along `delta_linear`, double the scale at most 8 times to bracket `g=0`.
4. Apply exactly 40 bisection steps inside the first bracket.
5. Whiten the coordinates with the fixed covariance. Use the bisection endpoint as the sole initial
   value for SLSQP minimization of `0.5*||y||^2` subject to exact `g(Ly)=0`.

SLSQP settings and acceptance rules are fixed as follows:

- one start only; no retry with another start or covariance;
- bounds `-8 <= y_i <= 8`;
- maximum 20 optimizer iterations;
- optimizer `ftol = 1e-12`;
- maximum 300 exact-score evaluations per event inside the optimizer;
- final `abs(g) <= 1e-8 GeV`;
- relative KKT stationarity residual `<= 1e-5`;
- finite positive Mahalanobis distance required.

Failure to bracket, covariance non-positive-definiteness, score-evaluation limit, optimizer failure,
constraint failure, or KKT failure produces NA for that event. It does not trigger a fallback model.

## Calculation and time caps

- Main pass: at most about 747 exact-score evaluations.
- Independent deterministic repeat: the same cap.
- Total cap: about 1,494 exact-score evaluations.
- Conservative wall-clock cap: 5 minutes.

If the five-minute cap or fixed scope cannot be respected, execution stops without expanding scope.

