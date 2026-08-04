# Releases

This project records the progression from an artificial four-particle decay study to a CMS Open
Data four-lepton pairing audit. The current reproducible package is Stage 4. Earlier stages are
preserved as ZIP release assets rather than expanded in the main repository.

## 1. Quick reproduction

Download and extract `cms-open-data-stage4-reproduction-2026-08-04.zip`, then verify its SHA-256
against `cms-open-data-stage4-reproduction-2026-08-04.sha256.txt`.

For the Python-side checks:

```bash
cd stage4_cms_open_data
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s truth_validation/tests -v
```

For the AODSIM truth-validation run:

1. Prepare `CMSSW_5_3_32` with global tag `START53_V27::All`.
2. Copy and compile the analyzer as described in `truth_validation/README.md`.
3. Run `truth_validation/run_benchmark_100.sh` first.
4. Review the benchmark runtime, environment, and XRootD behaviour.
5. Only then, from `truth_validation/`, run `cmsRun configs/truth_fixed_1000_cfg.py` in the
   documented CMSSW setup and postprocess the ROOT output.

The saved reports and compact outputs can be inspected without downloading the complete CMS input
datasets. A full rerun requires network access to CERN Open Data and the documented CMS software
environment.

## 2. CERN Open Data locations

### Reduced NanoAOD analysis and inputs

- Analysis/workflow: [CERN Open Data record 12360](https://opendata.cern.ch/record/12360), DOI
  [`10.7483/OPENDATA.CMS.F7HD.P3K4`](https://doi.org/10.7483/OPENDATA.CMS.F7HD.P3K4)
- Higgs simulation: [record 12361](https://opendata.cern.ch/record/12361)
- ZZ simulations: [4mu, record 12362](https://opendata.cern.ch/record/12362),
  [4e, record 12363](https://opendata.cern.ch/record/12363), and
  [2e2mu, record 12364](https://opendata.cern.ch/record/12364)
- DoubleMuon collision data: [Run2012B, record 12365](https://opendata.cern.ch/record/12365) and
  [Run2012C, record 12366](https://opendata.cern.ch/record/12366)
- DoubleElectron collision data: [Run2012B, record 12367](https://opendata.cern.ch/record/12367) and
  [Run2012C, record 12368](https://opendata.cern.ch/record/12368)

The corresponding XRootD URIs and fixed quick-run selection are stored in
`stage4_cms_open_data/manifests/datasets.csv`.

### AODSIM truth-validation input

- Dataset: [CERN Open Data record 9356](https://opendata.cern.ch/record/9356)
- DOI: [`10.7483/OPENDATA.CMS.G13X.TDSB`](https://doi.org/10.7483/OPENDATA.CMS.G13X.TDSB)
- Dataset name:
  `/SMHiggsToZZTo4L_M-125_8TeV-powheg15-JHUgenV3-pythia6/Summer12_DR53X-PU_S10_START53_V19-v1/AODSIM`
- Fixed input file:
  `029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root`
- Fixed XRootD URL:

```text
root://eospublic.cern.ch//eos/opendata/cms/MonteCarlo2012/Summer12_DR53X/SMHiggsToZZTo4L_M-125_8TeV-powheg15-JHUgenV3-pythia6/AODSIM/PU_S10_START53_V19-v1/10000/029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root
```

## 3. Version history

| Tag | Release asset | Summary |
|---|---|---|
| `v0.1-toy-baseline` | `v0.1-stage1-toy-project.zip` | Artificial direct-vs-sequential four-particle decay baseline |
| `v0.2-toy-stage2` | `v0.2-stage2-toy-project.zip` | Width, merging, conditional/domain-shift, and rare-signal extensions |
| `v0.3-toy-stage3` | `v0.3-stage3-toy-project-full.zip` | Full toy information-loss study, including generated event arrays |
| `v0.4-pairing-audit` | `v0.4-failure-atlas-101.zip` | Failure atlas for the fixed 101 same-flavour simulated events |
| `v0.5-label-audit` | `v0.5-label-validity-audit-101.zip` | Audit of generator-ancestry label validity |
| `v0.6-ancestry-canary` | `v0.6-top10-label-canary.zip` | Full ancestry checks for ten selected events |
| `v0.7-stability-audit` | `v0.7-minimum-observable-perturbation-101.zip` | Numerical pairing-stability audit |
| `v1.0.0-stage4-reproduction` | `cms-open-data-stage4-reproduction-2026-08-04.zip` | Current Stage 4 code, fixed configuration, saved compact outputs, and derived audits |

The current Stage 4 reproduction ZIP has SHA-256:

```text
20A6295EFAD0F6CCE491EA0933C17857A028CF657BE9013DC6350DE504670FE4
```

Two unversioned `legacy-reference-bundle-*.zip` files preserve the original collected handoff
materials. They are archival convenience bundles, not additional scientific versions.

## 4. Important notes

- Stages 1–3 are artificial toy studies. They do not establish experimental sensitivity or the
  existence of a physical process.
- The reduced NanoAOD files do not provide the generator ancestry needed for the truth-pairing
  comparison. The fixed AODSIM sample is used for that separate validation.
- Generator ancestry is simulation bookkeeping. For identical-flavour four-lepton final states it
  is not guaranteed to be the unique physically observable history.
- The saved 120–130 GeV real-data candidates are plumbing and sanity checks, not identified Higgs
  events and not a significance measurement.
- Run the 100-event benchmark before the fixed 1,000-event CMSSW job. Do not silently change the
  dataset, file, event count, matching threshold, or global tag.
- Virtual environments, package caches, full CMS datasets, and CMSSW installations are not bundled.
  Rebuild them from the documented requirements.
- `quick_matchings.csv` was not available in the final local source tree and is treated as a
  regenerable intermediate. The fixed `quick_candidates.csv` used by the saved downstream audits is
  included.
- Cite the CERN Open Data records and DOIs used. CERN and CMS do not endorse this independent work.
- Data and upstream analysis records have their own stated licenses. A separate license must be
  selected for this repository; do not infer the repository license from the CERN records.
