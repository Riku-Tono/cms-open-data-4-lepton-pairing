# Detector-aware uncertainty content canary — fixed 5 events

## Findings

- We processed the five fixed EventIDs and audited the 20 leptons that matched the saved selection.
- The pT projection was available for 4/5 events.
- This distance uses a local linear Gaussian approximation with fixed eta and phi and independent leptons. It covers only part of the detector response.

## Event-level pT projections

| event | channel | role | side | z | linear flip probability | usable |
|---|---|---|---|---:|---:|---|
| `1:604:180905` | 4mu | 4mu_massless_correction_stress | both_below | 31.6785 | 1.53522e-220 | True |
| `1:604:181002` | 4e | 4e_selection_boundary_rank_2 | both_below | 0.772356 | 0.219952 | True |
| `1:604:181079` | 4e | 4e_selection_boundary_rank_1 | both_below | NA | NA | False |
| `1:608:182137` | 4mu | 4mu_nearest_selection_boundary | both_below | 1.60784 | 0.0539351 | True |
| `1:608:182396` | 4mu | 4mu_straddling | straddle_91p2 | 24.4876 | 1.00116e-132 | True |

## Missing uncertainty

- Lepton slot 3 (`reco_index=3`) in `1:604:181079` had candidateP4Kind=2 (PF combination) and a stored p4Error of zero.
- This electron has a stored correctedEcalEnergyError of 0.567356646 GeV. We did not substitute it in the denominator because its equivalence to the candidate-P4 error is unestablished.

## Limitations

- We used muons only if the candidate pT and muonBestTrack pT agreed to within 1e-5.
- For electrons we projected p4Error for the stored candidateP4Kind onto the relative pT error at fixed direction. This omits the full electron covariance.
- This step excludes a common systematic scale, correlations between leptons, eta and phi variations, and switches of the internal Z1 branch.
- The flip probability is a local linear Gaussian approximation. It cannot determine whether a physical pairing is correct.
