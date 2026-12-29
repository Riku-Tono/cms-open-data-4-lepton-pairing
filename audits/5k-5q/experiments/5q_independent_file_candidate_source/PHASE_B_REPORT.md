# Independent-file 115 complete-case hybrid linear audit

## Job integrity

- Status: **PASS**
- Exact-score evaluations: **5750 / 5750**
- Wall time: **21.819063 s / 150 s**
- Deterministic rerun match: **True**

## Channel-separated event QC

| channel | n | PASS | FAIL | NA | candidates | d_lin min | median | max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 4e | 56 | 37 | 19 | 0 | 0 | 4.4556551 | 22.9908761 | 70.0121666 |
| 4mu | 59 | 59 | 0 | 0 | 1 | 1.84090892 | 35.2517814 | 96.5828295 |

## Fixed-rule nonlinear candidates (selection only)

- `1:119:35599` (4mu), hybrid d_lin=1.84090892

Candidate-count review trigger (0 or >=10): **False**

## Reporting interpretation fixed before execution

- The direction-gate file comparison is a secondary, descriptive pipeline-transportability observation.
- The independent 19/56 (33.9%) versus original 8/32 (25.0%) direction-FAIL rates alone do not establish a difference in electron data quality, detector condition, or physics between files.
- The limited interpretation is that the candidate-P4/GSF direction compatibility profile may differ descriptively between the two files.
- Screening-yield denominators are the final hybrid-QC PASS counts. Direction-FAIL events are not entered as zero-candidate events and are not included in those denominators.
- The 23 independent failed-electron rows are reported separately from the 19 failed events; multiple failed electrons in one event are not counted as independent evidence.
- This is a same-dataset/different-file replication, not external validation.
- A significance test of the file difference is not a primary result.

No nonlinear optimizer, nonlinear candidate execution, cmsRun, missing-electron imputation, adaptive step, extra direction, fallback, retry, condition change, or outside-manifest event was run.
