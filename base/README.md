# Stage 4 · Four-lepton reconstruction and pairing

This directory contains the English edition of the
[4 August 2026 Stage 4 package](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v1.0-stage4-reproduction).
The [research report](../RESEARCH.md) follows the project beyond the analyses here.
The [data guide](DATA_AND_REPRODUCIBILITY.md) describes the source files and release changes.

## Read the saved results

| Question | Where to look |
|---|---|
| Which simulated events entered the comparison? | [Fixed 1,000-event summary](stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_summary.json) and [101 same-flavour events](failure_atlas_101/events_101.csv) |
| Which 42 disagreed with the generator? | [Mismatch patterns](failure_atlas_101/FAILURE_ATLAS_REPORT.md), [initial label audit](label_validity_audit_101/LABEL_VALIDITY_AUDIT.md) and [ten-event follow-up](top10_label_canary/TOP10_CANARY_REPORT.md) |
| How do the pairing rules differ? | [Weight scan](pairing-rule-strength-101/REPORT.md), [rule comparison](physical-pairing-rules-101/REPORT.md) and [decision geometry](final-pairing-geometry-101/REPORT.md) |
| What changes a selection? | [Perturbations](minimum-observable-perturbation-101/REPORT.md), [local boundaries](delta-m-local-pt-boundary-101/REPORT.md) and [analytic gradients](analytic-gradient-audit-101/REPORT.md) |
| What can we infer from collision data? | [Reconstruction](stage4_cms_open_data/README.md), [Z peak](z-peak-canary/REPORT.md), [26 candidates](cms-real-data-small/REPORT.md) and [tighter cuts](strict-cuts-125gev/REPORT.md) |

The initial label audit classified all 42 mismatches as unresolved given the files
then available. The ten-event follow-up and the [subsequent 42-event audit](../audits/5k-5q/experiments/5m_ancestry_audit_42/ANCESTRY_AUDIT_42_REPORT.md)
added the missing ancestry evidence. The closest-to-Z rule agreed with the
generator in **59/101** events. The reference label records generator bookkeeping
and cannot establish a unique physical decay history.

## Offline checks

Run these commands from `base/` in a fresh Python environment. Package
installation may require internet access. The checks below use local inputs.

```bash
python -m pip install -r stage4_cms_open_data/requirements.txt
cd stage4_cms_open_data
python -m unittest test_quick_local -v
python -m unittest discover -s truth_validation/tests -v
cd ..
```

To recompute the event tables from the compact saved ROOT files, run

```bash
python stage4_cms_open_data/truth_validation/truth_postprocess.py --input stage4_cms_open_data/truth_validation/outputs/truth_benchmark_100.root --output-dir outputs/benchmark_100
python stage4_cms_open_data/truth_validation/truth_postprocess.py --input stage4_cms_open_data/truth_validation/outputs/truth_fixed_1000.root --output-dir outputs/fixed_1000
```

The 1,000-event output should contain 200 eligible events, including 42 4e,
59 4mu and 99 2e2mu. Compare the resulting CSVs with the
[saved tables](stage4_cms_open_data/truth_validation/outputs/fixed_1000/).
Expect minor floating-point differences across platforms. The rule selections
and agreement counts are discrete checks.

## Replay the downstream analyses

Each command below reads the **archived inputs**. Outputs go under
`base/outputs/`, so these commands can run independently. Preserve the
original bytes of the archived inputs for scripts that verify SHA-256.
The top-ten postprocessor also reads the scientific runtime log. A fresh
replay omits the separate historical failure unless its original log is
present in the destination.

```bash
python failure_atlas_101/build_failure_atlas.py --input-dir stage4_cms_open_data/truth_validation/outputs/fixed_1000 --output-dir outputs/failure_atlas_101
python label_validity_audit_101/build_label_validity_audit.py --truth-dir stage4_cms_open_data/truth_validation/outputs/fixed_1000 --atlas-dir failure_atlas_101 --source-dir stage4_cms_open_data/truth_validation --root-file stage4_cms_open_data/truth_validation/outputs/truth_fixed_1000.root --output-dir outputs/label_validity_audit_101
python top10_label_canary/postprocess_canary.py --root top10_label_canary/top10_ancestry_audit.root --log top10_label_canary/cmsrun.log --source-dir top10_label_canary --output-dir outputs/top10_label_canary
python pairing-rule-strength-101/analyze_pairing_strength_101.py
python physical-pairing-rules-101/compare_physical_pairing_rules_101.py
python final-pairing-geometry-101/build_final_pairing_geometry.py
python minimum-observable-perturbation-101/analyze_minimum_perturbation_101.py
python local-multivariate-boundaries-top4/analyze_local_multivariate_boundaries.py
python delta-m-distribution-101/analyze_delta_m_distribution_101.py
python delta-m-bin-rule-behavior-101/analyze_delta_m_bin_rule_behavior.py
python delta-m-local-pt-boundary-101/analyze_delta_m_local_pt_boundary_101.py
python analytic-gradient-audit-101/run_analytic_gradient_audit.py
```

The optional stability model also needs scikit-learn. The following mode
recomputes the simulated-event tables and cross-validation metrics only.

```bash
python -m pip install "scikit-learn==1.10.0"
python pairing-stability-observables-101/analyze_pairing_stability_observables.py --mc-only
```

For the full model including the 22 collision records, first regenerate
`quick_matchings.csv` as described in the [reconstruction guide](stage4_cms_open_data/README.md).
Omit `--mc-only` only once the quick-run files match the expected hashes.
The [saved comparison](pairing-stability-observables-101/REPORT.md) is available offline.
