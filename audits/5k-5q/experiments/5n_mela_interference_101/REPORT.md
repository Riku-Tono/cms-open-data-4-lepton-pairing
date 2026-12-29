# Official JHUGenMELA interference audit for the fixed 101 events

Date: 2026-08-08 JST  
Scope: the previously frozen 101 same-flavour four-lepton events: 42 ancestry-pairing mismatches and 59 matches. No additional `cmsRun` was used.

## Plain-language result

Identical-lepton interference is often nonzero and usually constructive in both groups. It is not larger in the 42 mismatch events than in the 59 matched events in this fixed sample. The mismatch group has a median relative interference of `+4.54%`; the matched group has `+10.03%`. Their distributions overlap broadly.

The pooled median difference, mismatch minus match, is `-5.49` percentage points. A conditional nonparametric bootstrap interval is `[-15.80, +6.16]` percentage points. This interval includes zero. Channel-specific comparisons also include zero and point in different directions. These results do not support the claim that stronger interference explains the ancestry-pairing mismatches.

This is a descriptive association audit of a fixed selected sample. It is not a causal test, a pairing-truth probability, or a statement that one reconstructed pairing is the physical history.

## Frozen definition

For each event, the official JHUGenMELA decay matrix element was evaluated from the four stored reconstructed lepton four-vectors. The complete same-flavour result is `P_full`. Two controls, `P_A` and `P_B`, force each of the two valid OSSF pairings by temporarily assigning the two pairs different charged-lepton flavours while retaining the measured four-vectors.

The same-flavour normalization is

```text
P_no_interference = 0.5 * (P_A + P_B)
P_interference = P_full - P_no_interference
relative_interference = P_interference / P_no_interference
```

The factor `0.5` is the same-flavour symmetry factor used by the official JHUGen source. The small signed reconstructed mass stored in the source table is passed to `TLorentzVector::SetPtEtaPhiM` as its absolute value, matching the one-event benchmark convention.

Configuration:

- collider energy passed to `Mela`: `8 TeV`
- process: `TVar::HSMHiggs`
- matrix element: `TVar::JHUGen`
- selector: `TVar::ZZGG`
- decay mode: `TVar::CandidateDecay_ZZ`
- raw `computeP(probability, false)`
- JHUGenMELA `v7.5.6`; ROOT `6.30.02`; GCC `12.2.1`

## Group results

Relative interference values below are percentages.

| Group | n | Mean | Median | IQR | Range | Positive |
|---|---:|---:|---:|---:|---:|---:|
| Mismatched, all | 42 | +14.10 | +4.54 | +0.19 to +24.57 | -33.48 to +76.79 | 76.2% |
| Matched, all | 59 | +19.83 | +10.03 | +0.43 to +35.04 | -33.57 to +80.65 | 79.7% |
| Mismatched, 4e | 16 | +23.57 | +18.67 | +4.00 to +38.34 | -2.37 to +76.79 | 87.5% |
| Matched, 4e | 26 | +22.38 | +12.99 | +2.09 to +43.19 | -33.57 to +80.65 | 80.8% |
| Mismatched, 4mu | 26 | +8.27 | +1.73 | -0.30 to +12.42 | -33.48 to +55.69 | 69.2% |
| Matched, 4mu | 33 | +17.82 | +8.40 | +0.07 to +25.06 | -12.75 to +73.99 | 78.8% |

## Fixed group comparison

The effect estimate is the median relative-interference difference, mismatch minus match. The interval is a percentile bootstrap with 20,000 resamples and fixed seeds recorded in `group_comparison.csv`. It is conditional on these 101 events and is not a population-level systematic-uncertainty calculation.

| Channel | Mismatch n | Match n | Median difference | Bootstrap 95% interval |
|---|---:|---:|---:|---:|
| All | 42 | 59 | -5.49 pp | -15.80 to +6.16 pp |
| 4e | 16 | 26 | +5.68 pp | -24.22 to +25.28 pp |
| 4mu | 26 | 33 | -6.68 pp | -17.64 to +0.89 pp |

The pooled result and both channel-specific intervals include zero. The 4e and 4mu point estimates have opposite signs. Therefore the fixed sample does not show a stable excess of interference in mismatch events.

## Validation

- Fixed input: 404 rows = 101 events x 4 reconstructed leptons.
- Event groups: mismatch `42` (`4e=16`, `4mu=26`); match `59` (`4e=26`, `4mu=33`).
- Two independent executions: all 23 non-timing fields matched exactly for all 101 events.
- Structured OSSF input orders: 16 per event; all 101 passed, maximum absolute ME difference `0`.
- JHUGen `InterfOn` and nominal `InterfOff`: exactly equal in all 101 events, confirming the one-event API observation.
- Corrected benchmark event `1:604:181002`: relative interference `+25.0719358298%`, exactly reproduced.
- All complete and control matrix elements were finite and positive.

## Reproducibility

Work in a separate scratch copy. To rebuild the image, supply the external archive JHUGenerator.v7.5.6.tar.gz beside the Dockerfile and verify its digest against source_provenance.txt. Build with Docker and pass the local image name to run_all.ps1 using -Image. This compiles the C++ source, runs the 101-event calculation twice, aggregates the results and compares the two runs. The precompiled executable and third-party archive are excluded from this English edition.

Primary files:

- `input_101x4.csv`: frozen physics input and group labels
- `results_101.csv`: event-level matrix elements and interference measures
- `group_summary.csv`: descriptive group statistics
- `group_comparison.csv`: fixed bootstrap comparisons
- `validation.txt`: integrity and benchmark checks
- `reproducibility.txt`: independent-run equality check
- `mela_interference_101.cpp`: MELA calculation
- `prepare_input.py`, `aggregate_results.py`, `compare_runs.py`: input and audit scripts
- `run_all.ps1`, `Dockerfile`: build and execution recipe
- `environment.txt`, `source_provenance.txt`, `artifact_sha256.txt`: environment and hashes

## Limits

- `P_A` and `P_B` are different-flavour controls, not probabilities that A or B is the true pairing.
- `P_full - 0.5*(P_A+P_B)` is the defined exchange-interference comparison; JHUGen `InterfOn - InterfOff` is not used because those settings are equal on this path.
- The raw full-versus-closest-control field is retained only as a labeled cross-normalization diagnostic and is not interpreted as pure interference.
- These 101 events are a fixed selected sample. The bootstrap describes resampling uncertainty within it and does not include detector, reconstruction, theory, or sample-selection systematics.
