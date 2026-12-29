# Detector uncertainties, ancestry and local pairing boundaries

These are the saved inputs and results for sections 5k–5q of the [research record](../../RESEARCH.md). A missing electron error, an ambiguous generator label and a large boundary distance describe different questions. The table below links each result to the experiment that addresses it.

## Check the saved evidence

From this directory, use Python 3.10 or later. The first check requires only the standard library.

```sh
python verify.py
```

The command reads the [current manifest](manifest/files_sha256.csv), checks each listed file by size and SHA-256, and verifies counts, distances, score budgets and the three original pilot result hashes. It independently recounts affected electrons and events, compares the two saved matrix-element runs on all 23 non-timing fields, and recalculates the two pilot errors. A successful check ends with `OVERALL: PASS` and writes no results.

## Recompute the derived tables

To replay the seven postprocessors in sections 5k–5n, install the scientific Python dependencies in an isolated environment and run the following commands.

```sh
python -m pip install numpy pandas scipy uproot matplotlib
python replay.py
```

The replay reads the bundled ROOT and CSV files, processes each stage in a fresh temporary folder and compares the resulting CSV tables to their saved counterparts. Text must match exactly. Numeric comparisons allow an absolute tolerance of `1e-12` or relative tolerance of `1e-10`. The 36 comparisons include a copied input table in the ancestry audit. For section 5n the replay repeats the summary statistics and bootstrap using the saved matrix elements. It does not download collision data, invoke CMSSW or recalculate the matrix elements.

The tested stack was CPython 3.13, NumPy 2.6.0, pandas 3.1.2, SciPy 1.18.1, uproot 5.7.9 and Matplotlib 3.11.2. The replay uses a noninteractive plotting backend.

## Results and interpretation

| Section | Evidence | What the audit established |
|---|---|---|
| 5k | [Five-event check](experiments/5k_detector_aware_canary_5/REPORT.md) | Nineteen of 20 leptons had a usable pT projection, giving four complete events. |
| 5l | [Availability](experiments/5l_uncertainty_availability_101/REPORT.md) and [sensitivity](experiments/5l_pt_projection_sensitivity_101/REPORT.md) | Ten of 168 electrons had kind 2 and a stored error of zero. The 91 complete events comprise 32 4e and 59 4mu events. The alternative uncertainty models describe sensitivity only. |
| 5l | [Independent file](experiments/5l_independent_availability_replication/replication/REPORT.md) and [overlap](experiments/5l_overlap_diagnostic_416/REPORT.md) | The same pattern occurred in 6/248 electrons from another file in the same dataset. None of the pooled 16 kind-2 electrons shared a seed category with kind 1. Treat electrons in the same event as clustered. |
| 5m | [All-mother ancestry](experiments/5m_ancestry_audit_42/ANCESTRY_AUDIT_42_REPORT.md) | Tracing all mothers and collapsing Z copies changed none of the 42 mismatched labels. The 59/101 agreement measures consistency with generator records. |
| 5n | [JHUGenMELA interference](experiments/5n_mela_interference_101/REPORT.md) | The difference in median interference was −5.49 percentage points, with a conditional bootstrap interval spanning zero. This sample cannot establish a causal explanation. |
| 5o | [Initial three events](experiments/5o_detector_aware_3event_benchmark/REPORT.md), [budget violation](experiments/5o_detector_aware_3event_benchmark/EXECUTION_AUDIT.md) and [analytic completion](experiments/5o_muon_182137_analytic_completion/REPORT.md) | The initial session exceeded its cumulative score cap. The later 4mu result of 1.613366841 σ was an adaptive completion. The preparation for a 400-call retry remained unexecuted. |
| 5p | [Six-event preflight](experiments/5p_fixed6_preflight/REPORT.md) and [91 complete cases](experiments/5p_complete_case_91/REPORT.md) | Eighty-three of 91 events passed the hybrid quality checks. Two met the operational candidate threshold. |
| 5q | [Independent-file selection](experiments/5q_independent_file_candidate_source/PHASE_B_REPORT.md) and [two-event comparison](experiments/5q_prospective_two_event/stage_c/stage_c_report.md) | Both prespecified events had smaller absolute errors under the quadratic approximation. Both predictions were high. Two events cannot establish population accuracy or calibration. |

The [claim index](CLAIMS_MATRIX.csv) connects numerical claims to individual files. [Shared inputs](shared_inputs/) contain the fixed truth tables and analytic gradients. The [fixed-16 extension](../5r/) is a separate experiment.

## Provenance and historical hashes

This English edition derives from the August 5–9, 2026 reproducibility set (source archive SHA-256 `008fb3b0f0d59f23e416b32e2ee3c149e6be1ac065dea60398f8b7c62bae032d`). It translates reports, experimental plans and report-generating code. The edition removes machine-specific paths, exposure-scan text snippets, conversations, earlier README copies, caches, duplicate review copies, prebuilt programs and the third-party generator distribution. The retained logs record scientific execution. The exposure index preserves counts, file hashes and classifications with identifying paths and excerpts omitted.

The current manifest uses `sha256` for this edition and `original_sha256` for a corresponding source file where available. Historical manifests, contracts, approval records and preparation plans describe the original runs. Their digests and pre-execution status statements refer to those runs. The plans precede the later reports. Paths beginning with `historical/` denote earlier external records. The three sealed section 5q prediction, target and comparison JSON files retain their original bytes.

## Upstream execution limits

Processing the fixed AODSIM inputs requires CMSSW 5_3_32, the recorded legacy Linux environment and access to the specified CMS data. Rebuilding the matrix-element calculation requires Docker, ROOT and the external JHUGenerator v7.5.6 distribution identified in [source provenance](experiments/5n_mela_interference_101/source_provenance.txt). The experimental runners for sections 5o–5q are preserved for inspection. Their original hash guards and write-once conditions can reject translated files and existing outputs. Use the read-only verifier to inspect this release. A new numerical experiment would require a separate working directory and its own recorded inputs and hashes.
