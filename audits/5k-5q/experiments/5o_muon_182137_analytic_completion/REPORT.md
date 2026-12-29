# 1:608:182137 analytic-Jacobian numerical-completion test

## Positioning

This is a **numerical-completion test using an analytic Jacobian after the preceding failure**.
It is not an independently prespecified confirmation from the beginning. The predecessor remains an immutable failure record.

## Result

- Overall status: **success**.
- Debug analytic-gradient validation: **success**.
- Formal status: **success**.
- Reproduction match: `True`.
- pT-only reproduced z: `1.6078397274`.
- Linear local hybrid-covariance distance: `1.60740640726` sigma.
- Ray-boundary distance: `1.61352455597` sigma.
- Accepted iterative distance: `1.61336684101` sigma.
- Relative iterative-minus-linear difference: `0.00370810624857`.
- Final g: `-2.84217094304e-14` GeV.
- Relative analytic-KKT residual: `8.27735520976e-14`.
- SLSQP iterations / score evaluations: `3` / `7`.

## Method and validation

Whitening and the finite-difference ray-boundary warm start were inherited from the predecessor and are not new remedies.
The new element is the exact stored-mass, piecewise-active 12-dimensional analytic constraint Jacobian in `(ln pT, eta, phi)` coordinates.
It was checked against component-wise central finite differences at the origin, half-ray, saved-ray, and accepted endpoint, plus fixed directional derivatives. No finite-difference fallback was permitted.

## Budgets

- Debug: 99 / 100 exact-score calls.
- Formal: 121 / 214.
- Reproduction: 121 / 214.
- New cumulative: 341 / 528.
- Compute wall time: 1.164111 / 120 s.
- REPORT rendering reads stored results only and performs zero exact-score calls.

## Interpretation limit

Any accepted distance is a local hybrid-covariance sensitivity. It is not a complete detector covariance, a global shortest distance, or a measured pairing-error probability.
