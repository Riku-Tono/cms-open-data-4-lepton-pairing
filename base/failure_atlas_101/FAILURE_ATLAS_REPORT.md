# Mismatches in 101 simulated CMS events

## Scope

- The audit used only the saved Stage 4T outputs for 1,000 fixed events. It required no further CMS processing or data acquisition.
- The primary analysis used 101 4e/4mu events. Each 2e2mu event has just one opposite-sign same-flavour (OSSF) matching and was excluded.
- All 101 events had two valid complete OSSF matchings and one generator matching. A uniform random choice has probability 0.5 of matching the record.
- The original CSVs were unchanged. See manifest.json for input SHA-256 values.

## Results

- Overall agreement 59/101 = 0.5842, Clopper–Pearson 95% CI [0.4818, 0.6814].
- Two-sided exact binomial test against 0.5, p=0.1109. The 101 events alone cannot establish above-chance agreement.
- 42/101 mismatches. Mean score-softmax entropy was 0.0436 for matches and 0.0208 for mismatches. Low entropy does not guarantee agreement.

### By channel

| channel | correct/n | accuracy | exact 95% CI | p vs 0.5 |
|---|---:|---:|---:|---:|
| 4e | 26/42 | 0.6190 | [0.4564, 0.7643] | 0.1641 |
| 4mu | 33/59 | 0.5593 | [0.4240, 0.6884] | 0.4350 |

## Exploratory associations with mismatches

Single-variable AUCs measure separation between mismatches and matches, with the direction chosen to give AUC ≥ 0.5. Intervals use 5,000 group-stratified bootstrap samples. Mann–Whitney tests give p values, and the Benjamini–Hochberg adjustment across 16 quantities gives q values. These associations were explored within the same 101 events and lack independent validation.

### Observables only, excluding rule scores

| feature | failure median | correct median | failure direction | AUC [95% CI] | BH q |
|---|---:|---:|---|---:|---:|
| m(4l) [GeV] | 124.4 | 124.3 | higher | 0.564 [0.446, 0.675] | 0.55 |
| maximum |eta| | 1.552 | 1.436 | higher | 0.524 [0.407, 0.638] | 0.92 |
| pT(4l) [GeV] | 31 | 29.9 | lower | 0.522 [0.408, 0.635] | 0.92 |
| minimum lepton pT [GeV] | 12.12 | 12.27 | higher | 0.507 [0.390, 0.623] | 0.92 |
| minimum all-pair DeltaR | 0.8079 | 0.7814 | lower | 0.507 [0.388, 0.625] | 0.92 |

### Generator-assisted diagnostics unavailable to a reconstruction algorithm

| feature | failure median | correct median | failure direction | AUC [95% CI] | BH q |
|---|---:|---:|---|---:|---:|
| truth-pair m(Z1) [GeV] | 43.4 | 84.75 | lower | 0.976 [0.950, 0.994] | 3.52e-15 |
| truth-pair |m(Z1)-91.2| [GeV] | 47.8 | 6.63 | higher | 0.976 [0.950, 0.994] | 3.52e-15 |
| truth-pair mean DeltaR | 1.527 | 2.457 | lower | 0.762 [0.657, 0.857] | 4.34e-05 |
| cross-pair mean DeltaR | 2.575 | 1.758 | higher | 0.737 [0.636, 0.831] | 0.000213 |
| maximum reco-gen DeltaR | 0.0007604 | 0.0007995 | lower | 0.559 [0.441, 0.673] | 0.556 |
| truth-pair m(Z2) [GeV] | 28.69 | 28.06 | higher | 0.506 [0.385, 0.625] | 0.92 |

### Main pattern distinguishing mismatches

- In all 42 mismatches, even the closer of the two pairs defined by the generator Z indices lay over 20 GeV from 91.2 GeV. The distance exceeded 30 GeV in 39/42.
- Among the 59 matches, 12/59 exceeded 20 GeV. The median generator-paired m(Z1) was 43.40 GeV for mismatches and 84.75 GeV for matches.
- The fixed rule chooses a crossed pair if its mass lies closer to 91.2 GeV. Many mismatches therefore reflect a large disagreement between the ancestry label and the closest-to-Z choice, even when the rule has a clear preference.
- This does not establish a generator error. The CSVs alone cannot distinguish identical-flavour history conventions, Z status-copy handling, mother(0)-only traversal or physical pairing ambiguity.

## Mismatches with large score gaps

Here confidence refers to the gap between the best and second-best Z1 distances. It has no probability calibration. The table shows the ten largest gaps among mismatches.

| event | channel | gap [GeV] | truth mZ1 | truth mZ2 | chosen mZ1 | chosen mZ2 | m4l | pT4l |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 184556 | 4mu | 76.46 | 14.45 | 11.31 | 91.50 | 30.73 | 125.04 | 10.10 |
| 183014 | 4mu | 75.91 | 14.98 | 7.01 | 90.90 | 30.63 | 123.98 | 100.81 |
| 180935 | 4e | 67.64 | 23.09 | 17.64 | 91.67 | 26.18 | 125.22 | 35.53 |
| 184560 | 4mu | 66.58 | 23.59 | 14.80 | 92.23 | 24.40 | 125.33 | 45.69 |
| 183078 | 4mu | 66.54 | 24.06 | 21.08 | 91.80 | 29.07 | 126.54 | 32.83 |
| 182271 | 4e | 61.78 | 29.10 | 28.83 | 90.88 | 33.00 | 126.85 | 3.73 |
| 183149 | 4mu | 61.30 | 21.88 | 13.82 | 83.18 | 33.72 | 124.45 | 17.12 |
| 181065 | 4mu | 51.92 | 38.67 | 19.69 | 90.59 | 28.31 | 122.77 | 46.92 |
| 181013 | 4mu | 51.86 | 39.05 | 10.55 | 90.91 | 22.97 | 125.63 | 32.47 |
| 183147 | 4mu | 51.66 | 31.18 | 29.05 | 99.56 | 33.88 | 134.76 | 24.58 |

## Interpretation

1. The 58.4% point estimate has a 95% interval that includes 0.5. This fixed sample does not establish above-chance agreement.
2. Some mismatches occur when the mass rule strongly favours its chosen pairing. Ambiguity alone cannot describe the pattern.
3. No clear separation emerged for pT(4l), minimum lepton pT, eta, m(4l) or reco–gen DeltaR in these 101 events. The data do not establish boost, low pT or poor matching as a primary explanation.
4. The softmax entropy depends on a fixed width and temperature. It differs from H(truth|observables) and was lower for mismatches than for matches here.
5. Generator-paired quantities and reco–gen DeltaR are diagnostics unavailable as reconstruction features in collision data.
6. Exploring 16 quantities on the same 101 events generates hypotheses. The proposed next step was to audit the ancestry label before expanding the sample.

## Files

- events_101.csv contains derived quantities and outcomes for all 101 events.
- failures_42.csv lists the 42 mismatches.
- high_confidence_failures_top10.csv ranks the ten largest gaps.
- accuracy_summary.csv contains exact intervals and tests against chance.
- feature_associations.csv: medians, AUC bootstrap, p/q
- truth_distance_threshold_counts.csv gives descriptive counts at post hoc distance thresholds.
- accuracy_exact_ci.png / feature_atlas.png / confidence_failures.png
- build_failure_atlas.py regenerates the analysis.
- manifest.json and artifact_sha256.txt document the inputs and outputs.
