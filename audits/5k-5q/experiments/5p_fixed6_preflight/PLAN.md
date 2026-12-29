# Fixed-six benchmark plan for the analytic Jacobian and hybrid linear distance

*Historical plan before execution. The six-event benchmark was awaiting approval. No calculations had run.*

## Scope

Before extending the audit to all 91 complete cases, check six fixed events by channel. Compare the analytic 12-dimensional Jacobian at the origin against central finite differences and evaluate the local linear distance using the hybrid covariance fixed at that point,

$$d_{\rm lin}=\frac{|g_0|}{\sqrt{J\Sigma J^{\mathsf T}}}.$$

This distance measures local sensitivity. It does not supply a full detector covariance, a global shortest distance or a pairing-error probability. Exclude nonlinear SLSQP, further `cmsRun` calls, imputation for the 10 electrons with missing errors and the 91-event calculation.

## Deterministic selection

Within each channel in `official_complete_case_91.csv` (SHA-256 `C08627069BAC54304B9987D62309659E175F7AA96A7F0CB5958C3575654FF7A8`), sort by increasing `pt_projected_z`, then increasing `event_id`. For 4e take the lower median at rank 16, using `floor((n+1)/2)` and excluding rank 17. For 4mu take rank 30.

| channel | position | rank / n | event_id | existing pT-only z |
|---|---|---:|---|---:|
| 4e | minimum | 1 / 32 | `1:604:181002` | 0.7723563411333689 |
| 4e | lower median | 16 / 32 | `1:608:182255` | 17.335204296801123 |
| 4e | maximum | 32 / 32 | `1:616:184538` | 74.51701087043024 |
| 4mu | minimum | 1 / 59 | `1:608:182137` | 1.607839727414928 |
| 4mu | median | 30 / 59 | `1:604:181053` | 35.45523814641541 |
| 4mu | maximum | 59 / 59 | `1:611:183149` | 111.12294132932018 |

The fixed manifest is `selected_events.csv`. Read-only checks confirmed four selected leptons per event in the existing availability table.

## Fixed calculation

For each event and pass, follow these steps.

1. Evaluate the exact score `g0` once at zero displacement. Compare with the analytic score, active pair and internal branch gap within each matching.
2. Order coordinates by lepton slot 0–3 with `(delta ln pT, delta eta, delta phi)` for each slot.
3. Use one evaluation at each of `+h` and `-h` for every coordinate with `h=1e-5`. Use these central differences for the 12-dimensional Jacobian. Exclude step searches, half-steps and additional directions.
4. At all 24 stencil points, record active-pair IDs, internal branch gaps for baseline and other matchings, and any switch relative to the origin.
5. Record both Jacobians, component differences, maximum absolute difference and relative L2 difference.
6. Check the fixed 12×12 block-diagonal hybrid covariance and calculate `d_lin` from `g0` and the analytic Jacobian.
7. For each electron in 4e, save the differences in direction between candidate P4 and GSF track (`delta eta`, wrapped `delta phi`, `delta R`).

Transform muon best-track covariance to `(ln pT, eta, phi)`. Combine candidate-P4 scale variance with the GSF 2×2 angular covariance for electrons. Set unavailable scale–angle and cross-lepton covariance to zero. Keep covariance fixed at the origin.

## Evaluation budget

The origin and both sides of 12 directions cost 25 exact scores per event per pass. Six events require 150 calls per pass. Two separate deterministic passes require exactly **300**. The absolute job cap is **400**. Stop on preflight failure or exception even if fewer than 300 evaluations have run. Prohibit any path beyond 300, including adaptive steps, extra directions and result-dependent retries. Stop before reaching 400.

## Quality control and stopping rules

Require the following for each event.

- Analytic and exact scores at the origin differ by at most `1e-10 GeV`.
- The largest Jacobian component difference is at most `1e-5 GeV/unit` and relative L2 difference at most `1e-7`.
- Score and Jacobian are finite at the center and across the stencil. The projected variance `J Sigma J^T` is finite and positive.
- Every 3×3 block and the 12×12 matrix are symmetric and positive definite.
- The internal active-pair gap exceeds `1e-8 GeV`.
- For 4e, require `|delta eta|<=1e-3`, `|wrapped delta phi|<=1e-3` and `delta R<=1.5e-3`.

Record any active-pair switch on the stencil as a Jacobian validation failure. Record input or covariance failures as NA/FAIL without imputation. Continue the remaining fixed events with 25 evaluations per pass unless a job-level stopping rule applies.

Stop the job for an input SHA-256 mismatch, incorrect composition (32 4e and 59 4mu), incorrect selected ID/rank or four-lepton join, an attempt to exceed 300 scores, elapsed time of 120 seconds, a required overwrite of an unapproved existing result, or a prohibited calculation (nonlinear optimization, additional `cmsRun`, imputation or an event outside the selection).

Overall PASS requires six QC passes, exact agreement of canonical results, 150 evaluations per pass and 300 total. Report failures under the original conditions.

## Planned outputs

| File | Contents |
|---|---|
| `run_benchmark.py` | Runner implementing the approved contract |
| `score_ledger.jsonl` | 300 calls with pass, event, stencil and side |
| `event_summary.csv` | 12 pass-event rows with `g0`, `d_lin`, projected variance and QC |
| `jacobian_audit.csv` | 144 rows comparing analytic and finite-difference components |
| `stencil_branch_audit.csv` | 288 rows of active pairs and internal gaps |
| `covariance_audit.csv` | Block and event definiteness, eigenvalues and condition numbers |
| `candidate_gsf_direction_audit.csv` | 4e candidate-P4 and GSF direction checks |
| `deterministic_repeat.json` | Canonical comparison across passes |
| `summary.json`, `REPORT.md`, `artifact_sha256.txt` | Results, limits and reproducibility record |

Create new files only and leave the plan, manifest and contract untouched.

## Timing and subsequent 91-event proposal

The earlier three-event job took 0.334 s for 1,480 evaluations, and analytic completion took 1.164 s for 341. Allowing for implementation and I/O differences, the estimated duration is **2–10 s** with an absolute **120 s** cap.

Use the measured six-event duration, not this initial estimate, to estimate the two-pass extension as `T91 = T6 × 91/6`. Report a conservative cap accounting for observed event variation and fixed I/O. The preliminary design anticipated `91 × 25 × 2 = 4,550` scores and a provisional absolute cap of 5,000. The subsequent 91-event plan fixes its own final limits.

Only the plan, selected-event manifest and execution contract existed at this point. Runner implementation and scoring required separate approval. The six-event approval excluded the extension.
