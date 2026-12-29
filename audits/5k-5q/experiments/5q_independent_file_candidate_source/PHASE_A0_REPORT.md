# Phase A0 artifact admission audit report

## Outcome

**PASS**

The saved independent-file artifacts are suitable for the Phase B hybrid linear audit of 115 complete cases. No raw AODSIM re-extraction ran.

## Execution integrity

- exact-score evaluations: **0**
- cmsRun executions: **0**
- nonlinear executions: **0**
- baseline writes: **0**
- input artifacts unchanged during audit: **true**

The first audit stopped because the checking script expected an unsaved derived event_id column in two truth tables. The source data stayed unchanged. Reconstructing the ID from run/luminosityBlock/event corrected the schema requirement. The full audit then passed from a fresh start. Neither attempt evaluated the exact score.

## Artifact identity

- ROOT: `independent_replication_1000.root`
- size: 650,287 bytes
- SHA-256: `E5E3D96236430BBA01C38A81A8B43943BBBBA9174C2290182D0B99386C468312`
- expected SHA match: **true**

The input_artifact_manifest.csv and input_artifact_sha256.txt records cover paths, sizes, hashes and row or line counts. The ROOT trees and branches and CSV schemas are in schema_audit.json.

## Independently recomputed counts

| item | result |
|---|---:|
| processed raw events | 1,000 |
| eligible same-flavour events | 121 |
| 4e | 62 |
| 4mu | 59 |
| selected-lepton rows | 484 |
| events with exactly 4 selected rows | 121/121 |
| EventID overlap with original fixed 101 | 0 |
| missing official-uncertainty electrons | 6 |
| affected distinct 4e events | 6 |
| complete cases | 115 |
| complete 4e | 56 |
| complete 4mu | 59 |

The six excluded events appear in availability_exclusions_6.csv and the fixed order of the 115 events in independent_complete_case_115_manifest.csv.

## Zero-score input and covariance audit

- truth–ROOT object join: 460/460 rows, 115/115 events
- track available: 460/460
- required scalar/track-covariance nonfinite values: 0
- lepton 3×3 covariance finite: 460/460
- lepton 3×3 covariance symmetric: 460/460
- lepton 3×3 covariance positive definite: 460/460
- event 12×12 covariance finite: 115/115
- event 12×12 covariance symmetric: 115/115
- event 12×12 covariance positive definite: 115/115

See zero_score_covariance_audit.csv for the detailed results.

## Electron candidate-P4/GSF direction gate

| scope | PASS | FAIL |
|---|---:|---:|
| electron rows | 201 | 23 |
| complete 4e events | 37 | 19 |
| complete 4mu events | 59 | 0 |

- audited electron rows: 224
- maximum `abs(delta_eta)`: 0.00018820323972892471
- maximum `abs(wrapped_delta_phi)`: 0.01075939403979742
- maximum `delta_R`: 0.010759394177993991
- failure reason: `candidate_p4_gsf_direction_failure`
- failed leptons: 23
- failed events: 19

See zero_score_direction_audit.csv for details. A failure here diagnoses incompatible inputs and does not establish a physical error.

## Channel status before Jacobian/stencil QC

| channel | complete | PASS | FAIL | NA |
|---|---:|---:|---:|---:|
| 4e | 56 | 37 | 19 | 0 |
| 4mu | 59 | 59 | 0 | 0 |
| total | 115 | 96 | 19 | 0 |

The 96 passes reflect covariance and direction compatibility before Phase B. The final QC denominator follows analytic score, Jacobian, branch and stencil checks in Phase B.

## Stop condition

At the time of the Phase A0 report, Phase B had not run and no PHASE_B_EXECUTION_APPROVAL.json existed. The runner stops without that record. For the subsequent execution see PHASE_B_REPORT.md.
