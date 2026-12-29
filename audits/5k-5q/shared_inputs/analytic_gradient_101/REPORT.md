# Analytic fractional-pT gradient audit for 101 events

## Findings

With fixed eta, phi and active Z1 pair in fractional-pT coordinates, the two competing Z masses and their shared lepton explain the local gradient of the on-shell score difference. The corrected formula adds all three squared terms. The initial expression had an incorrect minus sign.

## Checks

- The fixed 101 events include 79 with both masses below the reference and 22 straddling it.
- The maximum difference on recomputing the saved finite differences was 7.105e-15.
- The maximum difference between the closed-form norm and the four-component analytic norm was 1.421e-14.
- Setting masses to zero changed neither the active Z1 pair nor the sign of its q for any candidate.
- No internal Z1 branches tied at the origin. No active pair switched on any ±1e-4 coordinate stencil.
- The nearest local linear distance to an internal branch was 0.952704% (1:608:182271, matching 0).

## Errors across 101 events and 404 components

| Comparison | RMS absolute error | Max absolute error | Max relative error | Max event-vector relative error |
|---|---:|---:|---:|---:|
| Massless analytic vs saved finite difference | 3.627e-04 | 2.353e-03 | 2.363e-04 | 4.163e-05 |
| Exact stored-mass analytic vs saved finite difference | 2.644e-09 | 1.923e-08 | 4.022e-09 | 4.476e-10 |
| Massless vs exact stored-mass analytic | 3.627e-04 | 2.353e-03 | 2.363e-04 | 4.163e-05 |

Component relative errors include only reference magnitudes greater than 1e-12.

## Shared-lepton component

For the 79 same-side events the shared term depends on a difference of masses. Its mean contribution to the squared norm was 12.4845% and its median 10.1763%. For the 22 straddling events the masses add. The mean was 63.1631% and median 64.3221%. The two unshared components remain in both cases.

## Two examples

In both events `q_other/q_chosen` is −1 / −1, so the shared term is a difference. The mass columns below give other / chosen in GeV. Gradient components are in GeV per unit fractional pT.

| Quantity | 1:604:181002 | 1:604:181079 |
|---|---|---|
| Stored masses | 69.923134 / 70.838063 | 70.892085 / 71.773810 |
| Massless approximation | 69.923130 / 70.838058 | 70.892083 / 71.773809 |
| Norm formula | sqrt[(4889.244161 + 5018.030444 + 0.837092)/4] | sqrt[(5025.687398 + 5151.479602 + 0.777440)/4] |
| Analytic gradient | (0.457464, -34.9616, 0, 35.419) | (0, -35.446, 0.440863, 35.8869) |
| Saved finite difference | (0.457463, -34.9616, 0, 35.419) | (0, -35.446, 0.440863, 35.8869) |
| Closed-form norm | 49.769749087 | 50.442899502 |
| Finite-difference norm | 49.769745285 | 50.442898286 |

## Interpretation and files

The two-mass reduction depends on the fractional-pT metric. Absolute pT coordinates and detector covariance reintroduce lepton-specific kinematics. The formula is local to a branch with fixed active Z1 pair. It cannot determine a global boundary distance. The stored-mass derivative separates the massless approximation error from numerical finite-difference residuals.

Here `analytic_vs_finite_difference_101.csv` contains the four components and norms for all 101 events. The original audit additionally recorded `error_metrics.csv`, `side_class_comparison.csv`, `component_contribution_summary.csv`, `internal_z1_branch_audit.csv`, `target_examples_181079_181002.csv`, the `analytic_gradient_error_distributions` figure and `DERIVATION.md`.
