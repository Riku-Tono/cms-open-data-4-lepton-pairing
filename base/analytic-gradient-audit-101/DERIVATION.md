# From analytic derivatives to finite differences

## Local coordinates

For lepton i, write `u_i = Delta pT_i / pT_i` and hold eta, phi and the stored mass fixed.
The massless approximation gives

`m_ij^2 = 2 pT_i pT_j [cosh(Delta eta) - cos(Delta phi)]`

so at the origin `partial m_ij / partial u_i = partial m_ij / partial u_j = m_ij/2`.

## On-shell score difference

`s_k = |m_k - mZ|`, `q_k = sign(m_k - mZ)`, 
and `g = s_other - s_chosen`. The competing Z1 pairs share one lepton.
Order the components as shared, other only, chosen only and unused. This gives

`grad g = (1/2) (q_a m_a - q_b m_b, q_a m_a, -q_b m_b, 0)`

and hence

`||grad g||^2 = (1/4) [m_a^2 + m_b^2 + (q_a m_a - q_b m_b)^2]`.

All three terms are squared components and enter with a plus sign. The shared term involves a mass difference on the same side and a mass sum for straddling pairs.

## Exact derivative with stored masses

Apply `pT -> pT(1+u)` at fixed eta, phi and rest mass. For the four-vector sum `P = p_i + p_j`, evaluate
`dm/du_i = (P dot dp_i/du_i) / m` directly. The massless limit gives `m/2`.

## Scope

This local derivative applies within a region where the active Z1 pair at the origin stays fixed. A tie between the two pairs within a candidate makes the score nondifferentiable.
The closed form requires modification for absolute pT coordinates, angular variations or a detector covariance metric.
