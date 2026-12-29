# Independent-file hybrid linear audit, revised plan

*Historical status on 2026-08-08. Phase A0 passed. Phase B awaited approval. No Phase B exact scores, cmsRun jobs or nonlinear calculations had run.*

## 1. Objective and baseline

Prepare to apply the original 101-event local hybrid covariance, analytic Jacobian, QC and screening rules to 115 complete cases among 121 saved same-flavour events in a different file from the same CMS H→ZZ AODSIM dataset. Preserve all August 1–8 baseline files in place, read-only. Write only to the new derived directory.

## 2. Corrected input inventory

An earlier plan incorrectly stated that complete event-level inputs for all 121 events were missing. Phase A0 rechecked counts, schemas and hashes for these saved inputs.

- `independent_replication_1000.root`
- Truth event, lepton and matching tables and independent selected lepton and electron tables
- DetectorAwareCanary5 and TruthPairing analyzer sources, CMSSW configuration, postprocessing code and runner
- Execution and compilation logs, runtime environment and saved reproduction checks

No raw AODSIM re-extraction is planned. Any future end-to-end verification through `cmsRun` would need a separate plan, one run only, a 300-second cap and zero exact scores.

## 3. Phase A0 admission audit

Only saved files were read, with zero `cmsRun`, exact scores, nonlinear optimizers and baseline writes. The result was **PASS**.

- Derived ROOT SHA-256 `E5E3D96236430BBA01C38A81A8B43943BBBBA9174C2290182D0B99386C468312`.
- From 1,000 raw events, 121 qualified (62 4e and 59 4mu). There were 484 selected-lepton rows, four in each event, and no EventID overlap with the original 101.
- Six 4e events each lacked the official uncertainty for one electron. The remaining 115 complete cases comprise 56 4e and 59 4mu events.
- Truth–ROOT joins succeeded for all 460 rows in all 115 events and every track was available.
- All 460 lepton 3×3 and 115 event 12×12 covariances were finite, symmetric and positive definite.
- Candidate-P4/GSF directions passed for 201/224 electrons and failed for 23. Of the 56 4e events, 37 passed and 19 failed. All 59 4mu events passed pre-Jacobian checks, giving 96 passes overall.

Missing uncertainties and incompatible directions are different conditions. Direction failures diagnose input compatibility and imply no physical failure.

## 4. Fixed Phase B manifest

Use `independent_complete_case_115_manifest.csv` alone. Order the 56 4e events before the 59 4mu events, sorting each channel by increasing EventID, for execution indices 1–115. Keep the six exclusions in `availability_exclusions_6.csv`. Candidate selection does not require a pT-only ranking.

## 5. Unchanged definitions

Retain the 91-event calculation. Each lepton has coordinates `(delta_lnpt, delta_eta, delta_phi)`, giving 12 dimensions per event. Use the piecewise active exact score and analytic score/Jacobian with stored lepton masses. Retain within-lepton covariances, using the full best-track 3×3 for muons and candidate-P4 scale variance plus GSF angular 2×2 for electrons. Assume zero cross-lepton covariance.

Evaluate the center once and both sides of 12 coordinates at `h=1e-5`. Tolerances are `1e-10 GeV` for analytic/exact center scores, `1e-5 GeV/unit` for Jacobian components and `1e-7` for relative L2 error. Require internal active-pair gap `>1e-8 GeV`, `abs(delta_eta)<=0.001`, `abs(wrapped_delta_phi)<=0.001` and `delta_R<=0.0015` for electron direction compatibility.

## 6. Phase B budget

Two deterministic passes require exactly `115 × 25 × 2 = 5,750` event scores, with no reserve. Reject evaluation 5,751. Check the next number and the **150-second** wall cap before each call. Append, flush and fsync the ledger before scoring. Failed-QC events consume the same 25 evaluations per pass. Exclude retries, fallback and changed conditions.

Scaling the 91-event time gives `18.394806 × 115/91 = 23.246182 s`. Scaling the six-event benchmark gives about 37.01 s. The estimate is 23–37 seconds.

## 7. QC categories

Separate the six availability NAs outside the manifest from covariance failure, direction failure, analytic/exact score failure, Jacobian failure, branch-gap failure, active-pair switch and nonfinite or nonpositive projected variance. Make this distinction in the first output, without later reclassification using zero-score checks as in the earlier runner.

## 8. Candidates

Require QC PASS in both passes, matching canonical results and finite hybrid `d_lin <= 3.0` inclusive. This operational threshold has no three-sigma statistical interpretation. Keep the threshold fixed. Do not add distant events if no candidates qualify. Raise a review flag only for zero or at least ten candidates. Stop after the candidate CSV. Nonlinear SLSQP requires a separate plan and approval.

## 9. Excluded paths

No `cmsRun`, raw re-extraction, nonlinear SLSQP, imputation, proxies, adaptive or half-steps, additional directions, retries, fallback, threshold/QC/manifest changes, off-manifest events, baseline writes or Phase B execution without an approval record.

## 10. Runner safeguards

The plan prepared `run_independent_hybrid_linear_audit_115.py` without launching it. Scoring requires exactly `--execute-approved`, a `PHASE_B_EXECUTION_APPROVAL.json` covering 5,750 evaluations and 150 seconds, agreement with the approved plan/runner/manifest/contract hashes, matching input and six-event baseline hashes, and Phase A0 PASS with zero exact scores and 96 pre-Jacobian passes.

## 11. Phase B deliverables

- `score_ledger.jsonl` (5,750 rows), `event_summary_by_pass.csv` (230), `event_results_115.csv` (115)
- `jacobian_audit.csv` (2,760), `stencil_branch_audit.csv` (5,520), `covariance_audit.csv` (575), `candidate_gsf_direction_audit.csv` (224)
- `channel_summary.csv`, `candidate_screening_audit.csv`, `local_nonlinear_candidates.csv`
- `transportability_denominator_cascade.csv`, `direction_gate_file_comparison.csv`, `screening_yield_summary.csv`
- `deterministic_rerun.json`, `execution_integrity.json`, `summary.json`, `PHASE_B_REPORT.md`, `phase_b_artifact_sha256.txt`

## 12. Prespecified interpretation

### Denominators

Report eligibility, availability complete/NA, direction PASS/FAIL, final hybrid QC PASS/FAIL/NA as separate statuses, and candidate count per channel and overall. Require that final PASS + FAIL + NA equals the available complete count, and candidates do not exceed final PASS.

### Comparing direction compatibility across files

Use complete 4e events as the primary comparison unit.

| File | Failed events | Rate | Wilson 95% interval | Failed electron rows |
|---|---:|---:|---|---:|
| Original | 8/32 | 25.0% | [0.1325240092, 0.4210655899] | 11 |
| Independent | 19/56 | 33.9286% | [0.2291997240, 0.4700054699] | 23 |

The difference is +8.928571 percentage points. Multiple failed electrons in the same event do not provide independent evidence. This secondary, descriptive comparison suggests possible variation in candidate-P4/GSF direction compatibility. It cannot establish differences in data quality, detector conditions or physics. A significance test between files is outside the primary analysis.

### Screening yield

For 4e, 4mu and the combined sample, report candidates divided by final hybrid QC passes with Wilson 95% intervals. Exclude direction failures from the denominator. The original descriptive reference is 2/83 total, 1/24 in 4e and 1/59 in 4mu. Replication uses a different file from the same dataset. External validity remains untested.

## 13. Approval boundary

Phase A0 PASS alone did not authorize Phase B. The plan required a separate decision after presenting the manifest, hashes, covariance and direction checks, 5,750-call contract and timing estimate.
