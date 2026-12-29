# Stage 1 full run

On 2 August 2026 the full run used seed `20260802`, 50,000 events per hypothesis,
66 features and a stratified 60/20/20 split. The full calculation took 340.48 s,
including 28.81 s for baseline generation and feature construction.

## Run record

The commands were `python -m unittest discover -s tests -v` and `python run_all.py`.
All eight original Stage 1 tests passed. They checked boost invariants, inverse
and total-momentum transformations, RAMBO conservation and mass shells, two-body
decay, both generators, the B true-pair mass, reconstructed mass shells, split
separation and leakage of generator history.

- The [guide](README.md) describes the configuration, kinematics, generation,
  detector, features, models, evaluation, scan and runner. The [tests](tests/)
  include kinematics, generation, detector and leakage checks.
- [Figures](outputs/figures/) show ROC, calibration, score and pair-mass
  distributions and the AUC heatmap.
- [Tables](outputs/tables/) contain model metrics, ablations, permutation
  importance, one-variable scans and the heatmap values.
- The [machine-readable report](outputs/logs/run_report.json) records the run diagnostics.

## Test performance

| Method | AUC | Accuracy | Precision | Recall |
|---|---:|---:|---:|---:|
| Physics cut | 0.887436 | 0.93305 | 0.99441 | 0.87100 |
| Logistic regression | 0.979236 | 0.94085 | 0.90990 | 0.97860 |
| Random forest | 0.999249 | 0.99180 | 0.99279 | 0.99080 |
| Histogram likelihood | 0.985495 | 0.92725 | 0.94033 | 0.91240 |

## Pairing and ablation

Among 43,655 fully observed B events, minimizing the difference between the two
masses recovered the generator pairing in 0.987630 of events. Minimizing deviations
from the assumed `mY` gave 0.999817. The feature builder takes no history argument.

| Feature set | Test AUC |
|---|---:|
| Pair masses | 0.998570 |
| Angles | 0.944763 |
| Event shapes | 0.922621 |
| Momenta | 0.902674 |
| All features in the ablation run | 0.999321 |
| Excluding the assumed-mass feature | 0.999290 |

Permuting `target_pair_chi2` gave the largest validation AUC drop (0.05917).
Its predictive importance alone cannot explain the performance or establish causality.

## Scan limits

The lowest one-variable AUC was 0.769067 at `ΓY/mY = 0.20`. The AUC was 0.977060
at 20% loss and 0.993738 at `a = 0.30`. The minimum over the 6 × 5 mass-ratio ×
resolution grid was 0.991610. Neither the 0.60 nor the 0.55 contour appeared.
The plot reports “No AUC < 0.60 grid point”. This leaves conditions outside the grid open.

## Conservation and controls

| Diagnostic | Saved value |
|---|---:|
| Maximum four-momentum residual | 2.757 × 10⁻¹² GeV |
| Maximum mass-shell residual | 9.604 × 10⁻¹⁰ GeV² |
| Reconstructed B true-pair mass, mean ± SD | 149.9994 ± 1.5553 GeV |
| Fraction within 5% of `mY` | 1.0 |
| Largest A occupancy in any 2 GeV bin | 0.00830 |
| Shuffled-label AUC, five repeats | 0.498841 ± 0.003079 |
| Same-generator AUC, five repeats | 0.495911 ± 0.005525 |
| AUC change after permuting particles | 1.433 × 10⁻⁵ |
| Training/test overlap and prohibited feature names | 0 and 0 |

## Corrections and limits

A safe denominator fixes division by zero in an unselected `np.where` branch for zero
boost. The mass-shell tolerance was set to 10⁻⁸ GeV² to accommodate double-precision
roundoff at 500 GeV. The measured residual is reported above. The batch plots use Agg
and a local configuration after a Tk failure. Five fixed null repeats replaced unstable
single trials. A standard Python installation resolved user-level package permissions.

Under this configuration the resonance structure carries substantial information.
Finite width caused the largest loss among the tested changes. Removing the explicit
mass feature still left high AUC. The checks passed their stated tolerances.
This study cannot identify real particles, explain CERN data, measure discovery
sensitivity or establish a universal boundary. Parent-boost scans, backgrounds,
spin, interference, nonconstant matrix elements, pileup, reconstruction systematics
and independent-seed confidence intervals lie outside Stage 1.
