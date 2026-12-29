# Reproducing version 3.1.0

The [GitHub release](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v3.1.0)
provides a full ZIP and its SHA-256 checksum. The Git snapshot contains everything
needed for the saved-table checks and fixed-16 numerical replay. The full ZIP adds
the original Stage 3 event arrays. The [research report](RESEARCH.md) explains the
event selections, calculations and limitations.

| Goal | Requirements |
|---|---|
| Check published values from saved tables | Python 3.13, standard library only |
| Recalculate the 16-event predictions and targets | Local ROOT extract and CSVs in [audits/5r](audits/5r/), pinned Python packages |
| Rebuild Stage 3 truth ranks | [Full ZIP](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/download/v3.1.0/cms-open-data-4-lepton-pairing-v3.1.0.zip) with 280 NPZ files |
| Regenerate the artificial samples | Generators, tests and configuration in [toy](toy/) |
| Repeat CMS reconstruction from source datasets | CERN Open Data access and the [Stage 4 environment](base/stage4_cms_open_data/README.md) |
| Repeat the matrix-element calculation | [JHUGenMELA study](audits/5k-5q/experiments/5n_mela_interference_101/REPORT.md), external dependencies and a matching JHUGenerator distribution |

Download the ZIP and its adjacent `.sha256` file together. From the download
directory, run `sha256sum -c cms-open-data-4-lepton-pairing-v3.1.0.zip.sha256`
or compare the PowerShell result of `Get-FileHash cms-open-data-4-lepton-pairing-v3.1.0.zip`
with the text file. Extract to a short path on Windows. Run calculations that
overwrite outputs in a separate working copy.

## Check the saved observations

Run these commands from the root of the checkout or extracted directory.

```bash
python check_results.py
python audits/5k-5q/verify.py
python audits/5r/verify_package.py --records-only
```

The first command checks toy metrics, reconstructs the 59/101 agreement count,
checks all 42 mismatch records, recomputes the interference comparison and
compares the 14 paired predictions with their targets. The other commands check
the [follow-up studies](audits/5k-5q/README.md) and [fixed-16 records](audits/5r/README.md).
These checks read saved data. They do not generate new CMS events or reproduce
the original chronological separation between prediction and target generation.

## Replay the fixed-16 calculation

Use Python 3.13 in a fresh virtual environment. After installing the packages
the replay works offline.

```bash
python -m pip install -r audits/5r/requirements.txt
python audits/5r/verify_package.py
```

Expect 160 prediction-stage evaluations and 1,228 target-stage evaluations
across two passes. The comparison uses no new evaluations. Fifteen of the 16
events had predictions and 14 had targets. The fixed intersection contains
eight four-electron and six four-muon events. See the
[comparison](audits/5r/results/stage_c_comparison.csv) for both missing outcomes.

## Stages 1–3

Use a separate Python environment. The [toy guide](toy/REPRODUCTION.md) explains
the full grid and benchmark. The full ZIP adds 252,507,560 bytes of event arrays
under `toy/outputs/stage3/events/`. The [individual hashes](toy/EVENT_SHA256SUMS)
identify the same 280 NPZ files as the original Stage 3 release.

```bash
cd toy
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
# With the full arrays, in a disposable copy
python stage3_postprocess.py
```

## Stage 4

In another fresh environment, start from the repository root.

```bash
cd base/stage4_cms_open_data
python -m pip install -r requirements.txt
python -m unittest test_quick_local -v
python -m unittest discover -s truth_validation/tests -v
```

Read the [base guide](base/README.md) for the saved ROOT extracts, pairing
audits and the missing `quick_matchings.csv` intermediate. Regenerating the
intermediate requires the remote quick run. The [truth-validation guide](base/stage4_cms_open_data/truth_validation/README.md)
gives the build steps for `CMSSW_5_3_32` with global tag `START53_V27::All`.
Run the 100-event benchmark and review runtime and XRootD behaviour before
running `cmsRun configs/truth_fixed_1000_cfg.py` from `truth_validation/`.
The benchmark and full configuration use fixed inputs. A local replay of saved
extracts does not exercise the original remote transfer or detector reconstruction.

For the [follow-up experiments](audits/5k-5q/), distinguish original run
contracts from portable verification. The MELA build uses an externally obtained
`JHUGenerator.v7.5.6.tar.gz`. Compare it against the [recorded source digest](audits/5k-5q/experiments/5n_mela_interference_101/source_provenance.txt)
before building. The source datasets, CMS software distribution, external MELA
distribution and Python environments are separate dependencies.

## CERN Open Data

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
[dataset manifest](base/stage4_cms_open_data/manifests/datasets.csv).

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

## Release history

These tags identify the original releases. This edition consolidates
their research results, translates the supporting material and provides portable
checks. For historical files use the checksums of their respective release assets.
The [MIT license](LICENSE) covers this project's software. Each upstream dataset
and software package retains its own terms.

| GitHub tag | Content |
|---|---|
| [v3.1.0](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v3.1.0) | English research archive, saved-table checks, numerical replay and full Stage 3 arrays in the release ZIP |
| [v3.0_5r](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v3.0_5r) | Fixed-16 quadratic predictions and numerical targets (§5r) |
| [v2.0_5k–5q](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v2.0_5k%E2%80%935q) | Uncertainty, ancestry, interference, covariance and pilot studies (§§5k–5q) |
| [v1.0-stage4-reproduction](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v1.0-stage4-reproduction) | Stage 4 reproduction through the gradient audit |
| [v1.0-stage4-current-full](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v1.0-stage4-current-full) | Stage 4 consolidated baseline |
| [v0.4-stage4-early-audits](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v0.4-stage4-early-audits) | First audits of pairing and ancestry |
| [v0.3-stage3-full](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v0.3-stage3-full) | Full Stage 3 toy project with 280 compressed event arrays |
| [v0.2-stage2](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v0.2-stage2) | Stage 2 toy extensions |
| [v0.1-stage1](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v0.1-stage1) | Stage 1 artificial decays |
