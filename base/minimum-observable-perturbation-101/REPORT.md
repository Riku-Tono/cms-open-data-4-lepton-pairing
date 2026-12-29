# Numerical stability and minimum perturbations of observables in 101 events

## Conclusion

This audit measures numerical stability under fixed artificial perturbations. It does not estimate CMS detector resolution, systematics or covariance.

### Smallest selection flips found in the fixed range

| rule | common pT scale | one-lepton pT | one-lepton eta | one-lepton phi |
|---|---|---|---|---|
| On-shell Z | 6/101 found; median 16.71%, minimum 13.38% | 5/101 found; median 4.789%, minimum 2.442% | 5/101 found; median 53.28 mrad, minimum 28.74 mrad | 3/101 found; median 60.39 mrad, minimum 48.72 mrad |
| Symmetric mass cost | 17/101 found; median 17.72%, minimum 9.341% | 7/101 found; median 10.44%, minimum 5.518% | 2/101 found; median 56.39 mrad, minimum 25.21 mrad | 1/101 found; median 22.31 mrad, minimum 22.31 mrad |
| Compact DeltaR | 0/101 found within the fixed bound | 0/101 found within the fixed bound | 3/101 found; median 44 mrad, minimum 21.77 mrad | 6/101 found; median 69.62 mrad, minimum 39.19 mrad |

`minimum` gives the smallest threshold among the 101 events. The median uses only events with a boundary inside the search range. A missing boundary does not imply infinite distance.

## Design

- The input comprises the fixed 101 existing events, with 4e/4mu counts {'4mu': 59, '4e': 42}. No additional downloads were needed.
- The search covers ±20% for common and single pT changes and ±100 mrad for one eta or phi.
- For each event and width we estimated flip rates with 5,000 trials and seed 20260803. The pT widths were 0.1, 0.2, 0.5, 1 and 2%, and the eta/phi widths were 0.5, 1, 2, 5 and 10 mrad.
- A common pT change scales all four leptons together. Independent pT changes scale them separately. Directional perturbations vary each eta and phi independently.
- Electrons and muons share one fractional and angular perturbation protocol. We saved channel-specific tables without assuming measured resolutions for either species.

## Checks

- Largest error in reproducing the stored masses = 4.992e-13 GeV.
- Compact DeltaR was invariant under pT perturbations by construction in 202/202 rows.
- Sign checks immediately before and after the minimum boundary passed in 55/55 cases.
- Every rule received the same perturbation trials. The output includes flip counts and rates per event.

## Limits of interpretation

Each minimum applies within a specified one-dimensional perturbation family. It does not minimise the distance globally over all observables.
Gaussian widths define stress tests and do not represent CMS electron or muon calibration or resolution uncertainties.
We neither perturbed the generator record nor used it to judge correctness.
