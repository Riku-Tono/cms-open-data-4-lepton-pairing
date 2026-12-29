# Covariate overlap between kind=1 and kind=2 in 416 electrons

## Findings

We quantified the overlap of continuous kinematic and stored uncertainty inputs one variable at a time. The seed categories have no common support.
All 16 kind=2 electrons have `ecalDrivenSeed=false, trackerDrivenSeed=true`. All 400 kind=1 electrons have `ecalDrivenSeed=true`, leaving no kind=1 reference electron in the same seed cell.
Applying an uncertainty model calibrated on kind=1 to kind=2 therefore requires extrapolation across categories, even where continuous variables look similar.
Covariate overlap alone cannot establish identical error mechanisms or justify transferring a model.

## Samples and clustering

- The sample comprises 400 kind=1 and 16 kind=2 electrons, 416 in total.
- The closest comparison subgroup (`kind=1 && ecalDrivenSeed=true && trackerDrivenSeed=true`) has 370 electrons.
- Each of 16 events contains exactly one kind=2 electron. No event contains more than one. We ran no electron-level significance test.
- We summarized the original and independent samples separately and used the pooled results only for description.

## Coverage by the central 95% of the closest kind=1 subgroup

- `candidate_pt` falls inside the central 95% of the closest kind=1 subgroup for 14/16 kind=2 electrons.
- `abs_eta` falls inside the central 95% of the closest kind=1 subgroup for 16/16 kind=2 electrons.
- `relative_ecal_error` falls inside the central 95% of the closest kind=1 subgroup for 16/16 kind=2 electrons.
- `relative_track_pt_error` falls inside the central 95% of the closest kind=1 subgroup for 14/16 kind=2 electrons.
- `candidate_track_pt_ratio` falls inside the central 95% of the closest kind=1 subgroup for 10/16 kind=2 electrons.
- `event_pt_rank` falls inside the central 95% of the closest kind=1 subgroup for 16/16 kind=2 electrons.

These central ranges describe univariate support. They do not establish joint multivariate support or equivalent error mechanisms. The CSV records nearest-neighbor distances for each of the 16 electrons.

## Differences and isolated observations

- Median |eta| was higher in kind=2 than in the closest kind=1 subgroup (1.323 vs 0.732), as was median relative track-pT error (0.255 vs 0.187).
- Only 10/16 values of `candidate_pt / track_pt` fell within the central 95% range, indicating variation in the relation between candidate and track pT among kind=2 electrons.
- Event 1:608:182324 had `candidate_pt / track_pt=5.155` and the largest multivariate nearest-neighbor distance, 4.425 IQR units. A single calibration for all 16 electrons would be especially risky here.
- We plotted separate ECDFs for the original and independent samples. Given the small sample, we described the direction of differences and individual support without a significance test.

## Structural differences in the stored fields

- Finite values of `correctedEcalEnergyError` and of `track_pt_error` derived from track covariance are available even for kind=2.
- All 16 kind=2 electrons have the sentinel 999 in `electron_track_momentum_error` and `electron_combined_p4_error`. Exclude these sentinels from numerical comparisons and calibration.
- All 16 kind=2 electrons have a candidate-P4 error of exactly zero. This does not imply zero true uncertainty.

## Implications

These results cannot establish whether a kind=1 error model transfers to kind=2. Any proxy evaluated later should be treated as an explicit sensitivity model across seed categories. It would not recover the official uncertainty.
