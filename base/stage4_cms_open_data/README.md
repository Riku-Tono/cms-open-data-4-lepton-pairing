# CMS Open Data · Stage 4 reconstruction

The reduced NanoAOD run checks whether a fixed Python implementation can
reconstruct four-lepton candidates and compare alternative pairings. A separate
[AODSIM analysis](truth_validation/README.md) checks agreement with generator
ancestry in simulation. The reduced files do not carry that ancestry.

## What the saved run contains

The [quick summary](outputs/quick/quick_summary.json) covers 400,000 input
events in four files, including 200,000 Run2012B collision events. It records
16,593 candidate rows and 23,210 matching rows across data and simulation.
The run requested 168,299,036 bytes of event data in 684.674972 s.
In 431 order checks the largest change in mass was zero. The largest internal
m(4l) cross-check difference was about 2.7 × 10⁻¹² GeV.

Inspect the [candidate table](outputs/quick/quick_candidates.csv),
[cutflow](outputs/quick/quick_cutflow.csv), [overlap checks](outputs/quick/quick_overlap.json)
and [figures](outputs/quick/figures/). The historical source lacked the
intermediate `quick_matchings.csv`. To reconstruct it, rerun the remote quick
analysis in a fresh working copy and check the hashes before using the
derived stability script.

The [small collision sample](../cms-real-data-small/REPORT.md) retained
26 candidates after routing. The [tighter-cut check](../strict-cuts-125gev/REPORT.md)
found missing isolation in 14 of 16 selected electrons near 125 GeV. This
exercise alone cannot support a Higgs measurement or significance estimate.

## Scope of the original design

1. Reconstruct the four-lepton mass distribution using the published CMS
   2012 outreach example as a reference, explicitly specifying cuts and weights.
2. Enumerate all opposite-sign same-flavour (OSSF) pairings. Check which gap
   and entropy quantities from Stage 3 remain meaningful.
3. Consider a comparison of normalised shapes with a small toy sample after
   applying the selection. Absolute yields fall outside this proposed test.

The saved quick run covers only Run2012B data and one ZZ background channel.
It does not complete the full eight-file analysis or a toy-to-data comparison.

## Sources and fixed inputs

The reference is S. Wunsch's [CERN Open Data record 12360](https://opendata.cern.ch/record/12360)
(2021), [DOI 10.7483/OPENDATA.CMS.F7HD.P3K4](https://doi.org/10.7483/OPENDATA.CMS.F7HD.P3K4).
The educational ROOT RDataFrame example simplifies the full CMS analysis,
omitting small backgrounds beyond ZZ and systematic uncertainties.
The [dataset manifest](manifests/datasets.csv) gives file names, URLs,
DOIs, sizes and the quick-run flags.

| Inputs | CERN records | Approximate size |
|---|---|---:|
| Higgs simulation | 12361 | 40.4 MiB |
| ZZ simulation, three channels | 12362–12364 | 495.4 MiB |
| DoubleMuParked data, 2012B/C | 12365–12366 | 7.2 GiB |
| DoubleElectron data, 2012B/C | 12367–12368 | 4.3 GiB |

The original estimate was 535.8 MiB of simulation and 11.5 GiB of data, or
about 12.02 GiB overall. The optional references were
[record 5500](https://opendata.cern.ch/record/5500)
([DOI](https://doi.org/10.7483/OPENDATA.CMS.JKB8.RR42)) and
[record 5501](https://opendata.cern.ch/record/5501)
([DOI](https://doi.org/10.7483/OPENDATA.CMS.JKB8.D634)).
The latter contains 24 processed files (1.5 MiB) intended for distribution
checks. Reconstructed lepton branches are not guaranteed, limiting their use
for event-level pairing. The analysis did not use the record 5200 candidate CSV.

## Reference selection and weights

The original plan used `skim.cxx` in the
[CMS outreach repository](https://github.com/cms-opendata-analyses/HiggsToFourLeptonsNanoAODOutreachAnalysis).
The historical instructions referenced a `2012` branch while the plan referred
to `master`. Record the exact reference commit for any direct comparison.
The bundled [configuration](config.py), [reconstruction functions](quick_physics.py)
and [runner](run_quick.py) specify the local implementation.

| Parameter | Reference value |
|---|---|
| Integrated luminosity | 11.58 fb⁻¹ |
| Higgs | 0.0065 pb / 299,973 generated events |
| ZZ → 4mu | 0.077 pb / 1,499,064 |
| ZZ → 4e | 0.077 pb / 1,499,093 |
| ZZ → 2e2mu | 0.18 pb / 1,497,445 |
| ZZ scale factor | 1.386 |
| Muon | pT > 5 GeV, absolute eta < 2.4, relative isolation < 0.40 |
| Electron | pT > 7 GeV, absolute eta < 2.5, relative isolation < 0.40 |
| Impact parameters | SIP3D < 4, absolute dxy < 0.5 and absolute dz < 1.0 |
| Leading/subleading pT for 2e2mu | Either the muon or electron pair exceeds 20/10 GeV |
| Pair separation | ΔR > 0.02 |
| Mass windows | 40 < mZ1 < 120 and 12 < mZ2 < 120 GeV |
| Z reference mass | 91.2 GeV |

The reference example allows 2e2mu in more than one stream. For the primary
result, assign 4mu and 2e2mu to DoubleMuParked and 4e to DoubleElectron.
Compare streams by `(run, luminosityBlock, event)` at input, selection and
candidate level. The saved [overlap checks](outputs/quick/quick_overlap.json)
give zero shared event IDs at each of these stages. The channel routing
still matters because it affects which candidates enter the primary count.

## Branch inventory and mass reconstruction

The [portal branch list](manifests/branches.csv) and [observed branches](outputs/quick/stage_c_branches.csv)
document identifiers, muon and electron counts, pT, eta, phi, mass, charge,
dxy, dz, their uncertainties, relative isolation, primary vertex information
and missing transverse momentum. All four files had the same 32 branches.
None contained `GenPart_*`, mother indices or a saved m4l branch. The code
recomputes m4l from reconstructed lepton four-vectors. Comparing two such
calculations tests implementation consistency and supplies no generator label.

## Pairing and score

Enumerate complete OSSF pairings with no repeated lepton. For 4e or 4mu with
two positive and two negative leptons, two pairings survive. The third would
contain same-sign pairs. In 2e2mu there is one allowed pairing.

For each matching k, Z1 is the pair closest to the reference Z mass. Use

```text
S_k = ((mZ1_k - 91.2 GeV) / 10 GeV)^2
p_k = exp(-S_k/T) / sum_j exp(-S_j/T),  T = 1
gap = |mZ1_second - mZ| - |mZ1_best - mZ|  [GeV]
```

The score ranks pairings. The softmax does not supply a physical likelihood.
The scale and temperature were fixed before examining results. The runner also
records the difference between the two scores. For 2e2mu the distance gap is
undefined and entropy is zero by construction. Only 4e and 4mu contribute to
the primary means. Their entropy ceiling of log(2) differs from log(3) in Stage 3.

The matching table records mZ1, mZ2, distance, rank, score and angular separations.
Candidate rows contain m4l, the best two scores, gaps, entropy, channel, event
identifiers, sample and weight. The runner assigns no truth label to collision data.

## Reproduction

The [offline guide](../README.md) covers unit tests and local ROOT postprocessing.
For a remote rerun use a **fresh working copy** since the quick runner writes
to `outputs/quick/`. Use Linux or WSL with Python, the packages in
[requirements.txt](requirements.txt) and XRootD Python bindings. The runner
uses POSIX `SIGALRM`. The [historical WSL environment](outputs/quick/wsl_stage4_environment_result.json)
used Python 3.14.4 and system XRootD bindings 5.9.1.

The following commands each access CERN. Review the scope and output of
each step separately.

```bash
python outputs/quick/xrootd_probe_1mib.py
python inventory_remote.py
python benchmark_higgs_4x1000.py
python run_quick.py
```

The four quick files are `SMHiggsToZZTo4L.root`, `ZZTo2e2mu.root`,
`Run2012B_DoubleMuParked.root` and `Run2012B_DoubleElectron.root`.
For a file with N entries, take 25,000 events starting at each of
`floor(k*N/4)` for k = 0, 1, 2, 3. This fixes a maximum of 400,000 events
and avoids selecting windows based on observed counts. The analysis checks
cutflows, candidate counts, masses, input ordering, duplicate IDs and finite
weights. Requested payload bytes exclude protocol overhead. Derived checksums
refer to local outputs and cannot verify a partial remote ROOT file.

The planned bins were 40–120 GeV for mZ1 and 12–120 GeV for mZ2 in 4 GeV
steps, a gap range of 0–25 in unit steps with separate overflow, entropy
from 0 to log(2) in steps of 0.05, and ΔR from 0 to 5 in steps of 0.1.
For specific plotted quantities and final edges, see `run_quick.py`.

## Historical checks and limits

- On 3 August 2026, dependency installation succeeded under Windows Python
  3.14.5. The initial HTTPS probe failed certificate validation before any
  response. The system trust store retry also received zero payload bytes.
  The quick-run preflight stopped without disabling TLS verification.
- A separate XRootD probe read 1,048,576 bytes and confirmed the ROOT signature
  without saving the payload. The first WSL environment lacked `ensurepip`.
  After environment setup, an initial launch could not access WSL and stopped
  before any CERN read.
- The subsequent [metadata check](outputs/quick/stage_c_four_file_inventory_audit.json)
  accessed four files although the preceding authorisation covered one Higgs
  simulation file. This exceeded the planned scope. It requested 224,759 bytes
  in 19.10528 s for metadata describing 49,356,413 entries. It read no event
  arrays and performed no quick analysis.
- The [Higgs-only transfer benchmark](outputs/quick/higgs_4x1000_benchmark_audit.json)
  read 32 branches for four 1,000-event ranges starting at 0, 74,993, 149,986
  and 224,979. It excluded selection, histogramming, array storage and other
  files. Its 64 MiB payload threshold applied after each range, with a 180 s
  timeout. It requested 27,763,711 bytes in 21.440037 s (186.566843 events/s).
  The historical linear extrapolation to 400,000 events was 2.586 GiB and
  35.73 min for transfer alone. The actual quick-run results appear above.
- The eight-file full run would require separate preparation. Verify exact
  file sizes, throughput, storage (the original plan allowed at least 25 GiB),
  the reference commit, branch inventory, cutflow and outstanding discrepancies
  before downloading and hashing complete files. The quick runner does not
  initiate that full download.

The simplified selection omits detailed calibration and some backgrounds.
The OSSF constraint, off-shell Z2 kinematics and object selection all limit
comparisons with the toy model.
