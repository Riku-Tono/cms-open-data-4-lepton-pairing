# Stage 4T: small AODSIM truth-pairing validation

This directory is independent of Stages 1--4. It does not modify their code or
outputs.

## Question

For simulated `H -> ZZ -> 4l` events only, test whether the Z pairing selected
from reconstructed leptons agrees with the generator ancestry stored in CMS
AODSIM.

This is not a truth study on collision data. Real data have no generator
ancestry. Generator ancestry is an MC bookkeeping label, not an observable or a
claim that a unique quantum-mechanical history exists.

## Fixed source

- CERN Open Data record: 9356
- DOI: `10.7483/OPENDATA.CMS.G13X.TDSB`
- Dataset: `/SMHiggsToZZTo4L_M-125_8TeV-powheg15-JHUgenV3-pythia6/Summer12_DR53X-PU_S10_START53_V19-v1/AODSIM`
- Recommended environment: `CMSSW_5_3_32`, global tag `START53_V27::All`
- Official Level-3 file: `029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root`
- File events stated by the official example: 7,499

The fixed XRootD URL is stored in both configuration files. No fallback URL,
TLS bypass, or full-file download is used.

## Validation definition

The CMSSW analyzer:

1. reads `genParticles`, `muons`, and `gsfElectrons`;
2. selects stable generator electrons/muons with a Z ancestor and a Higgs
   ancestor, rejecting a tau ancestor before the Z;
3. selects baseline reconstructed leptons (`muon pT > 5 GeV, |eta| < 2.4`;
   `electron pT > 7 GeV, |eta| < 2.5`);
4. performs one-to-one same-flavour reco--gen matching by globally sorted
   `DeltaR`, fixed at `DeltaR < 0.1`;
5. writes one row per matched lepton plus one event-summary row.

`truth_postprocess.py` then enumerates all OSSF complete matchings for events
with exactly four matched leptons from two generator Z bosons. It ranks each
matching using the already fixed Stage-4 rule

`S = ((mZ1 - 91.2 GeV) / 10 GeV)^2`,

where Z1 is the pair closer to 91.2 GeV. A matching agrees with the generator label only when
both reconstructed pairs connect leptons having the same generator-Z index and
the two pairs come from different Z indices.

The primary agreement rate is reported only for `4e` and `4mu` events.
`2e2mu` has only one OSSF matching and is reported separately.

## Rerunning CMSSW

Use a separate copy with an empty outputs directory to protect the archived files.
The shell wrappers expect a separate Python environment at `../.venv_wsl/`
for the modern Python postprocessor. The two fixed configurations are

- `configs/truth_benchmark_100_cfg.py`: exactly 100 input events.
- `configs/truth_fixed_1000_cfg.py`: exactly 1,000 input events.

Run the 100-event benchmark first. Record elapsed time and any XRootD statistics
printed by CMSSW. Do not run the 1,000-event job until the benchmark-derived ETA
and observed transfer behaviour have been reviewed.

## CMSSW placement

Inside an already prepared `CMSSW_5_3_32` environment:

```bash
mkdir -p "$CMSSW_BASE/src/Stage4/TruthValidation/plugins"
cp cmssw/Stage4/TruthValidation/plugins/BuildFile.xml \
   cmssw/Stage4/TruthValidation/plugins/TruthPairingAnalyzer.cc \
   "$CMSSW_BASE/src/Stage4/TruthValidation/plugins/"
cd "$CMSSW_BASE/src"
scram b -j 2
```

Benchmark command from this directory:

```bash
mkdir -p outputs
/usr/bin/time -v cmsRun configs/truth_benchmark_100_cfg.py \
  2>&1 | tee outputs/truth_benchmark_100.log
```

Postprocess only after `truth_benchmark_100.root` exists:

```bash
../.venv_wsl/bin/python truth_postprocess.py \
  --input outputs/truth_benchmark_100.root \
  --output-dir outputs/benchmark_100
```

The same setup, compile, benchmark, and postprocess sequence is available as
`run_benchmark_100.sh`. It refuses to run unless `CMSSW_VERSION` is exactly
`CMSSW_5_3_32`. It never invokes the 1,000-event configuration.

## Outputs

- `truth_leptons.csv`: matched reco/gen rows
- `truth_events.csv`: event-level pairing result
- `truth_matchings.csv`: all valid OSSF matchings and scores
- `truth_summary.json`: denominators, channel counts, agreement, exclusions,
  constants, and SHA-256 hashes
