# Analytic fractional-pT gradient audit for the fixed 101 events

## Conclusion

With fractional-pT coordinates and fixed eta, phi and active Z1 pairs,
the two competing masses and the shared lepton determine the local gradient of the on-shell score difference.
Correcting a sign error in the initial expression gives a sum of all three squared terms.

## Scope and checks

- 101 fixed events (79 both below, 22 straddling)
- Largest difference after recomputing saved finite differences = 7.105e-15
- Largest difference between the closed-form norm and the norm of the four analytic components = 1.421e-14
- 0 candidates changed active Z1 pair in the massless limit.
- 0 candidates changed q sign for the active pair in the massless limit.
- 0 internal Z1 ties at the origin.
- 0 candidates changed active pair within the ±1e-4 finite-difference stencil along a coordinate.
- Nearest within-candidate branch change at local linear distance 0.952704% (1:608:182271, matching 0)

## Errors for 101 events and 404 components

| Comparison | RMS absolute error | Maximum absolute error | Maximum relative error* | Maximum event-vector relative error |
|---|---:|---:|---:|---:|
| Massless derivative vs saved FD | 3.627e-04 | 2.353e-03 | 2.363e-04 | 4.163e-05 |
| Exact stored-mass derivative vs saved FD | 2.644e-09 | 1.923e-08 | 4.022e-09 | 4.476e-10 |
| Massless vs exact stored-mass derivative | 3.627e-04 | 2.353e-03 | 2.363e-04 | 4.163e-05 |

*Relative component errors include only reference components with absolute value above 1e-12. This excludes zero components.

## Shared-lepton component

- Same side (difference), 79 events. The shared component accounts for a mean of 12.4845% and a median of 10.1763% of the squared norm.
- Straddling (sum), 22 events. The shared component accounts for a mean of 63.1631% and a median of 64.3221% of the squared norm.
- On the same side, cancellation leaves a small mass difference. For straddling pairs the masses add. Both unshared contributions remain in either case.

## Substitution for 181079 and 181002

### 1:604:181002

- Masses using stored lepton masses (other/chosen) in GeV, 69.923134 / 70.838063
- Masses in the massless approximation (other/chosen) in GeV, 69.923130 / 70.838058
- q_other/q_chosen = -1 / -1, shared term = difference
- Substitution into the norm gives sqrt{1/4 × [4889.244161 + 5018.030444 + 0.837092]} = 49.769749087
- Analytic gradient (0.457464, -34.9616, 0, 35.419) GeV per unit fractional pT
- Saved finite differences (0.457463, -34.9616, 0, 35.419) GeV per unit fractional pT
- Closed-form norm / finite-difference norm = 49.769749087 / 49.769745285

### 1:604:181079

- Masses using stored lepton masses (other/chosen) in GeV, 70.892085 / 71.773810
- Masses in the massless approximation (other/chosen) in GeV, 70.892083 / 71.773809
- q_other/q_chosen = -1 / -1, shared term = difference
- Substitution into the norm gives sqrt{1/4 × [5025.687398 + 5151.479602 + 0.777440]} = 50.442899502
- Analytic gradient (0, -35.446, 0.440863, 35.8869) GeV per unit fractional pT
- Saved finite differences (0, -35.446, 0.440863, 35.8869) GeV per unit fractional pT
- Closed-form norm / finite-difference norm = 50.442899502 / 50.442898286

## Limits of interpretation

- The reduction to two masses depends on the fractional-pT metric. With absolute pT coordinates or a detector covariance, individual lepton kinematics re-enter through the metric.
- The analytic formula holds locally on a fixed active Z1 branch and does not give a global boundary distance.
- Separate comparisons with exact stored-mass derivatives distinguish the massless approximation error from the numerical finite-difference residual.

## Files

- `analytic_vs_finite_difference_101.csv` gives four components and norms for 101 events.
- `error_metrics.csv` gives errors overall and separately for the same-side and straddling cases.
- `side_class_comparison.csv` compares the 79 and 22 events.
- `component_contribution_summary.csv` gives shared and unshared contributions.
- `internal_z1_branch_audit.csv` checks internal branch changes.
- `target_examples_181079_181002.csv` gives numerical examples.
- `analytic_gradient_error_distributions.png/.pdf` shows the error distributions.
- `DERIVATION.md` gives the derivation.
