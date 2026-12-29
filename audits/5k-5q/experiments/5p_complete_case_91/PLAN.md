# Hybrid linear audit of 91 complete cases

*Historical pre-execution plan. Approval was pending. No runner had been implemented and no exact scores had been evaluated.*

## 1. Objective and interpretation

Check the analytic 12-dimensional Jacobian by central finite differences for the fixed 91 complete cases (32 4e, 59 4mu). Calculate the distance with hybrid covariance fixed at the origin,

$$d_{\rm lin}=\frac{|g_0|}{\sqrt{J\Sigma J^{\mathsf T}}},$$

twice under identical conditions. The second pass tests deterministic repeatability. It provides no independent validation. This distance measures local sensitivity. It cannot characterize the full detector covariance, a global shortest distance or a pairing-error probability. Provide separate 4e and 4mu results.

## 2. Manifest

Use only `complete_case_91_manifest.csv` (SHA-256 `C11EFDCB47DC60B777771D6670C0B2650BE3E14D3EA145BEDEFD0C63F1E6C20C`).

- The 91 rows have unique event IDs. Process 4e first (1–32), then 4mu (33–91), in ascending `event_id` order within each channel.
- Channel, pT-only value, projected sigma, score margin and side class all match `official_complete_case_91.csv`.
- Exclude the ten electrons with missing uncertainties. Do not impute.

## 3. Calculation and evaluation budget

Use the six-event benchmark definition. Order the 12 coordinates by lepton slot 0–3 with `(delta ln pT, delta eta, delta phi)` for each. Evaluate the center once and both sides of every coordinate once at fixed `h=1e-5`. The 24 stencil points plus center cost 25 exact scores per event and pass, 2,275 per pass and **4,550** for two passes.

Before each call check elapsed time and the next evaluation index. For indices through 4,550, append the pre-call row, flush and fsync the ledger before evaluation. Reject 4,551 before appending or scoring. There is no reserve. Exclude step searches, half-steps, additional directions and result-dependent evaluations.

## 4. Time budget

Scaling the measured six-event time gives `1.9311105000087991 × 91/6 = 29.2885092501 s` for the same two passes and 25 evaluations per event. Report **29.29 s** as the estimate. Refuse the next call at or beyond the **120 s** wall-clock cap.

## 5. Covariance and electron direction

- Transform muon best-track covariance to `(ln pT, eta, phi)`.
- Combine candidate-P4 scale variance with the 2×2 GSF angular covariance for electrons.
- Set unavailable scale–angle and cross-lepton covariances to zero. Fix the 12×12 block-diagonal covariance at the center.
- Record symmetry, positive definiteness, extreme eigenvalues and condition number for each 3×3 block and the event matrix.
- Record candidate-P4 versus GSF direction differences for all 128 electrons. Require `|delta eta|<=1e-3`, `|wrapped delta phi|<=1e-3` and `delta R<=1.5e-3`.

## 6. Event quality control

Each event must satisfy all of the following.

- Center analytic/exact score difference at most `1e-10 GeV`.
- Maximum Jacobian component difference at most `1e-5 GeV/unit` and relative L2 difference at most `1e-7`.
- Finite score and Jacobian at center and across the 24 stencil points.
- Internal branch gaps above `1e-8 GeV` at center and all stencil points, without active-pair switches.
- Symmetric positive-definite covariance with finite positive `J Sigma J^T`.
- For 4e, all four direction checks pass.

Record an event with a failed check as NA/FAIL and continue through the manifest, using the same 25 evaluations. No changes, retries or fallbacks. Keep raw diagnostics separate from accepted values. The primary `hybrid_d_lin` is NA on failure.

## 7. Execution integrity and job stops

Audit consecutive unique ledger entries 1–4,550 with 2,275 per pass and 25 per event/pass. Record any events outside the manifest, compare canonical event results between passes, verify unchanged input and baseline hashes, count forbidden operations and record elapsed time against the cap.

Stop only for a hash mismatch, a manifest/composition/four-lepton join mismatch, a proposed index above 4,550, elapsed time of at least 120 seconds before the next call, or a requested or executed forbidden path. Record different canonical results as an execution-integrity failure with no new run. Event QC failures alone do not stop the job.

## 8. Comparison with pT alone

Join the existing `pt_only_z` from the manifest. Save `hybrid_d_lin_raw`, accepted `hybrid_d_lin`, signed difference `hybrid_d_lin - pt_only_z`, absolute difference and relative difference for positive pT-only values. Include projected variance, Jacobian discrepancies, center and stencil gaps, branch switches, covariance and direction QC.

Report each channel in its own row and section, including counts, PASS/FAIL/NA, candidates, finite minima/medians/maxima, differences from pT-only results, Jacobian discrepancies, switches and covariance/direction failures. Use pooled counts only to account for execution.

## 9. Prespecified screening rule

The operational screen `hybrid d_lin <= 3` avoids tracking distant boundaries under covariance fixed at the center. It supplies no statistical three-sigma guarantee or theoretical validity radius. The earlier mass difference, pT-only distance and ±20% perturbation metrics cannot calibrate this threshold directly.

Include a row in `local_nonlinear_candidates.csv` only if both passes pass event QC, the canonical reruns agree and the finite hybrid distance is at most 3. Do not add distant events. The pT-only screen found two events (one per channel), and the six-event benchmark showed similar pT-only and hybrid values. This motivated an expectation of roughly two candidates, in the single digits, without imposing an acceptance criterion.

For zero or at least ten candidates, first review denominators, angular covariance, Jacobian, branch gaps and channel counts in `candidate_screening_audit.csv`. The planned work stops at selection.

## 10. Exclusions

Exclude nonlinear SLSQP and any other nonlinear optimizer, additional `cmsRun`, imputation or proxies, adaptive and half-steps, extra directions, alternative starting points, fallback, retries, condition changes, unlisted events and nonlinear execution on candidates.

## 11. Planned additions after approval

| File | Content |
|---|---|
| `EXECUTION_APPROVAL_2026-08-08.md` | Scope and pre-run digests |
| `run_linear_audit_91.py` | Fixed runner |
| `score_ledger.jsonl` | 4,550 pre-call rows |
| `event_summary_by_pass.csv` | 182 pass-event rows |
| `event_results_91.csv` | 91 canonical results |
| `jacobian_audit.csv` | 2,184 pass-event-coordinate rows |
| `stencil_branch_audit.csv` | 4,368 rows including stencil side |
| `covariance_audit.csv` | 364 lepton blocks and 91 event matrices |
| `candidate_gsf_direction_audit.csv` | 128 electron rows |
| `channel_summary.csv` | Two channel rows |
| `candidate_screening_audit.csv` | Channel denominators, counts and review triggers |
| `local_nonlinear_candidates.csv` | Zero or more selected candidates |
| `deterministic_rerun.json` | Pass agreement by event and job |
| `execution_integrity.json` | Ledger, wall time, prohibited operations and baseline hashes |
| `summary.json` | Job results and fixed conditions |
| `REPORT.md` | Channel results |
| `artifact_sha256.txt` | Hashes for new artifacts |

The planned 17 additions and three initial files give 20 files.

## 12. Baseline preservation

Before scoring, record the SHA-256 values of the existing plan, manifest and contract in the approval record. Check the six-event `artifact_sha256.txt` and recalculate its 11 entries. Verify the six-event runner, summary and four inputs. Confine writes to the 91-event directory. After execution, recheck the three original files, six-event outputs and inputs, recording before/after agreement in `execution_integrity.json`. Reference digests appear in `execution_contract.json`. Stop before the first or next call on a mismatch.

## 13. Approval boundary

The initial scope covered only this plan, the 91-event manifest and execution contract. Implementation and evaluation required fresh approval for the fixed 4,550 calls and 120-second cap.
