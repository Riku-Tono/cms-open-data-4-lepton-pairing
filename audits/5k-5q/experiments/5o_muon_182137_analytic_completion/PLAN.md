# 1:608:182137 analytic-Jacobian numerical-completion test

## Positioning

This is a numerical-completion test after the preceding 12-dimensional SLSQP failure. It is not an
independently prespecified confirmation from the beginning. The predecessor failure artifacts and the
unexecuted cap-400 plan are read-only and remain separate.

## Fixed scope

- Event `1:608:182137` only; 4mu only.
- Keep the existing covariance whitening, finite-difference linear projection, ray-boundary warm start,
  single-start SLSQP, bounds, `maxiter=20`, `ftol=1e-12`, and acceptance tolerances.
- The new method is only an exact stored-mass, piecewise-active 12-dimensional analytic constraint
  Jacobian in `(ln pT, eta, phi)` coordinates.
- Do not run the cap-400 option, another start, fallback, another event, a 101-event extension, or cmsRun.

## Analytic-Jacobian validation

Debug uses at most 100 exact-score calls: three 25-call component checks at the origin, half-ray point,
and saved ray point; then six fixed directions at two step sizes (24 calls), totaling 99 planned calls.
At every point require maximum absolute component error `<=1e-5 GeV/unit`, relative L2 error `<=1e-7`,
and unchanged active pairs in all stencils. Directional derivatives use `h=1e-5` and `5e-6` with the same
absolute/relative tolerances. Any tie, branch switch, non-finite value, or validation failure stops before
formal execution without finite-difference fallback.

## Formal and reproduction phases

Each has a hard cap of 214 exact-score calls: pT-only gate 9; origin analytic/finite-difference check 25;
existing ray reconstruction 43; analytic-Jacobian SLSQP at most 100; final component check 25; six final
direction checks 12. Formal failure produces NA and stops. Formal success permits exactly one independent
reproduction phase.

Acceptance requires optimizer success, `abs(g)<=1e-8 GeV`, relative analytic-KKT residual `<=1e-5`,
finite positive distance, stable active pairs, and all analytic/finite-difference checks passing.

## Shared budgets and output isolation

Debug, formal, and reproduction share a persistent cap of 528 exact-score calls and 120 seconds. The
ledger is appended before every counted call. There is no unbudgeted exact-score debugging. REPORT is
rendered from saved JSON/CSV only and cannot import the physics computation, so wording changes do not
rerun physical calculations.

