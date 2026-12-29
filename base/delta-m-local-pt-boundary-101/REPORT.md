# How Δm relates to the local pT boundary distance

## Definition

With coordinate `u_i = Delta pT_i / pT_i` for each lepton and on-shell score difference g, set `d_local = g(0) / ||grad_u g(0)||_2`.

## Main results

- 79/101 events had both Z1 candidates below 91.2 GeV and 22/101 straddled 91.2 GeV.
- Δm equalled the on-shell score difference numerically in 79/101 events.
- Absolute Delta m vs local distance: Spearman rho=0.8388.
- Relative Delta m vs local distance: Spearman rho=0.8996.
- Same side (79 events), rho=0.9832. Straddling (22 events), rho=0.8532.
- The nonlinear boundary check for local candidates within ±20% per lepton succeeded in 16/101 events.

## Selected events

| event | Delta m | relative Delta m | local pT L2 | rank | exact pT L2 | exact/linear |
|---|---:|---:|---:|---:|---:|---:|
| 1:604:181079 | 0.882 GeV | 1.236% | 1.748% | 1/101 | 1.748% | 0.9999 |
| 1:604:181002 | 0.915 GeV | 1.300% | 1.838% | 2/101 | 1.838% | 0.9999 |

## Interpretation

Most of the correlation follows from the definition. In the 79 same-side events Δm is the numerator of the distance. Differences in gradient norms account for most of the remaining scatter.
In the 22 straddling events Δm differs from the score gap, offering a stricter test of how widely this relationship holds.
All 101 distances are local linear estimates. Their global accuracy far from the boundary is unknown.
