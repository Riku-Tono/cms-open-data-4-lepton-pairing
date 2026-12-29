# Local gradients and multivariate boundary distances for the four leading events

## Conclusion

Using the same fixed artificial perturbation coordinates, we estimated a linear boundary from the local gradient and minimised the L2 distance to the boundary using the original nonlinear score.

| event | rule | combined audit distance | pT L2 | max | angle L2 | max | nonlinear/linear |
|---|---|---:|---:|---:|---:|---:|---:|
| 1:604:181079 | on_shell_z | 0.082999 | 1.577% | 1.127% | 2.597 mrad | 1.891 mrad | 1.0006 |
| 1:604:181002 | on_shell_z | 0.082599 | 1.485% | 1.061% | 3.621 mrad | 2.380 mrad | 0.9991 |
| 1:604:181159 | compact_delta_r | 0.154580 | 0.000% | 0.000% | 15.458 mrad | 10.985 mrad | 1.0008 |
| 1:608:182172 | symmetric_mass_cost | 0.111420 | 1.059% | 0.719% | 9.804 mrad | 5.596 mrad | 1.0003 |

## Coordinates and interpretation

- u_pt = fractional change in each lepton pT / 20%.
- u_eta, u_phi = angular changes for each lepton / 0.1 rad.
- The combined distance is the L2 norm of the 12 components of u.
- The files report separate results for pT only, angles only and the combined fit.
- Several variables can move together, so distances can fall below the earlier thresholds for changing one variable at a time.

## Checks

- Nonlinear boundary optimisation passed 11/11 applicable checks.
- Number of structurally invariant or inapplicable cases (pT only for Compact DeltaR) = 1.
- Maximum boundary residual = 8.527e-14.
- The distance uses no CMS resolution or covariance weighting and cannot quantify experimental measurement uncertainty.
