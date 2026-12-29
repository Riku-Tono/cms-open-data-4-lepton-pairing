# Fixed 101-event uncertainty-availability audit

## Findings

- We audited all 404 selected leptons (168 electrons and 236 muons) in the fixed 101 events.
- `candidateP4Kind=2 && p4Error==0.0` held for 10/168 electrons in 10/42 4e events.
- An active candidate-P4 error was available for 158/168 electrons.
- All prescribed best-track checks passed for 236/236 muons.
- All four uncertainties were available in 91/101 events.

## Electron audit

- 0 kind=2 electrons had a nonzero error.
- 0 kind=2 electrons had ecalDrivenSeed=true.
- Reproduction of kind=2/error=0 in check event `1:604:181079`, reco_index=3 was True.
- Distribution of affected electrons per 4e event (kind=2/error=0) — 0 in 32 events, 1 in 10 events.
- Affected EventIDs — `1:604:180965`, `1:604:181079`, `1:604:181104`, `1:604:181111`, `1:608:182217`, `1:608:182259`, `1:608:182266`, `1:608:182324`, `1:611:183165`, `1:616:184565`.
- Seed and preselection flags document the processing path. We draw no inference about a physical cause or a dependence on low pT.

## Muon audit

- A best track was available for 236/236 muons.
- The counts with finite, symmetric and positive-definite covariance were 236, 236 and 236, respectively.
- ptError, etaError and phiError were all finite and positive for 236/236 muons.
- The maximum covariance asymmetry was 0. The minimum eigenvalue across all tracks was 3.6596e-10.
- The maximum relative pT difference between candidate and best track was 4.96525e-08. The maximum relative discrepancy between the covariance transformation and ptError was 3.26074e-16.

## Criteria and limitations

- We tested the stored electron value with an exact `== 0.0` comparison and used no ECAL or GSF substitute.
- For muons we required maximum covariance asymmetry <= 1e-12, minimum eigenvalue > 0, relative candidate/best-track pT difference < 1e-05, and relative difference between the covariance transformation and ptError < 1e-09.
- The audit covers availability of stored uncertainties. It does not calculate a complete detector-aware distance.
- We computed no z values, flip probabilities or custom PF electron error model.
