# Data provenance and reproducibility

The Stage 4 source is the [original reproduction ZIP](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/download/v1.0-stage4-reproduction/cms-open-data-stage4-reproduction-2026-08-04.zip).
Its SHA-256 is `20a6295efad0f6cce491ea0933c17857a028cf657be9013dc6350de504670fe4`.
Use that archived version when comparing historical file hashes.

This edition includes the analysis scripts, fixed configuration, compact
derived ROOT files, numerical tables, reports and figures. It translates
the reports, generated text and rule labels, replaces local paths with
relative paths and removes caches, redundant files and environment diagnostics.
It retains the two scientific `cmsrun.log` files that document the top-ten
ancestry run and its initial plugin failure. The original source ZIP
preserves the full execution history. Each `manifest.json` here identifies
the files in this edition. Archive-only provenance such as the expected
hash of `quick_matchings.csv` still refers to the historical input.

All numerical CSVs retain the source bytes except three tables in
`physical-pairing-rules-101/` where only names and descriptive text changed.
The scripts for the derived analyses now write under `base/outputs/`
when run using the [offline commands](README.md). The stability script
adds an optional simulation-only replay. The tighter-cut script now retains
standard HTTPS certificate verification. Its [saved report](strict-cuts-125gev/REPORT.md)
documents the original transport limitation.

## External files

- The [reduced-data manifest](stage4_cms_open_data/manifests/datasets.csv)
  identifies CERN Open Data inputs. The [reconstruction guide](stage4_cms_open_data/README.md)
  describes the four-file quick run and the missing intermediate matching table.
- [AODSIM record 9356](https://opendata.cern.ch/record/9356)
  ([DOI](https://doi.org/10.7483/OPENDATA.CMS.G13X.TDSB)) supplies
  generator ancestry in simulation. To rerun from the original data,
  follow the [CMSSW instructions](stage4_cms_open_data/truth_validation/README.md)
  in a separate working directory with a fresh output directory. The
  reference environment is `CMSSW_5_3_32` with `START53_V27::All`.
  The shell wrappers expect a modern Python environment at
  `stage4_cms_open_data/.venv_wsl/` and the Docker variants require the
  original pinned image. Review the 100-event benchmark and transfer
  behaviour before running the 1,000-event configuration.
- The full datasets, CMSSW installations, containers and Python environments
  remain external. Cite the relevant CERN records when reusing these inputs.
  This independent analysis carries no endorsement from CMS or CERN.

## Reading the checks

Replaying the saved ROOT files checks the Python postprocessing. Repeating
a derived audit checks its fixed local inputs. Neither step reprocesses
the original CERN datasets. Floating-point rounding, finite differences,
solver tolerances and rendering libraries can change individual digits
and regenerated hashes. Compare counts, labels, numerical tolerances and
input hashes separately. The [analytic audit](analytic-gradient-audit-101/REPORT.md)
compares with the stored finite differences even on a platform whose own
recomputed differences vary slightly.
