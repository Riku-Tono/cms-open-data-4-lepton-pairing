# Stage 3 results

The 3 August 2026 run compared two sequential models across nine width ratios.
The [methods](STAGE3_README.md) specify the 20 seeds at widths 0.30–0.50,
10 elsewhere, 3,000 events per class and seed, and the joint diagnostic.
The 280 runs generated 1,680,000 events and 280 NPZ files totalling 252,507,560 bytes.
A forest with 80 trees and maximum depth 14 was fixed in advance.
The full run took 805.807 s (13 min 25.8 s).

The original commands were `python -m unittest discover -s tests -v` and
`python run_stage3.py`. Stage 3 used separate output paths.
The table gives means with 95% intervals from 2,000 seed bootstrap replicates.
“Toy” and “amplitude” abbreviate `fixed_width_toy` and `phase_space_amplitude`.

| model | width | conditional AUC | chi2 pairing accuracy | B entropy | mean chi2 best-second gap |
|---|---:|---:|---:|---:|---:|
| toy | 0.00 | 0.9981 [0.9974, 0.9987] | 0.9998 [0.9997, 0.9999] | 0.0077 | 196.18 |
| toy | 0.10 | 0.8397 [0.8275, 0.8509] | 0.9374 [0.9330, 0.9416] | 0.0534 | 36.37 |
| toy | 0.20 | 0.7357 [0.7298, 0.7417] | 0.8772 [0.8748, 0.8797] | 0.2017 | 10.02 |
| toy | 0.30 | 0.6383 [0.6336, 0.6431] | 0.8188 [0.8159, 0.8215] | 0.4213 | 4.36 |
| toy | 0.35 | 0.6180 [0.6101, 0.6268] | 0.7954 [0.7918, 0.7989] | 0.5299 | 3.17 |
| toy | 0.40 | 0.5898 [0.5847, 0.5946] | 0.7700 [0.7674, 0.7727] | 0.6276 | 2.38 |
| toy | 0.45 | 0.5697 [0.5646, 0.5745] | 0.7461 [0.7417, 0.7505] | 0.7115 | 1.85 |
| toy | 0.50 | 0.5487 [0.5401, 0.5576] | 0.7253 [0.7210, 0.7293] | 0.7806 | 1.48 |
| toy | 0.60 | 0.5143 [0.5009, 0.5270] | 0.6831 [0.6788, 0.6879] | 0.8849 | 1.00 |
| amplitude | 0.00 | 0.9983 [0.9978, 0.9988] | 0.9998 [0.9997, 0.9999] | 0.0072 | 196.83 |
| amplitude | 0.10 | 0.8493 [0.8449, 0.8538] | 0.9476 [0.9461, 0.9495] | 0.0529 | 36.70 |
| amplitude | 0.20 | 0.7445 [0.7371, 0.7522] | 0.8999 [0.8977, 0.9021] | 0.1967 | 10.17 |
| amplitude | 0.30 | 0.6641 [0.6580, 0.6700] | 0.8493 [0.8465, 0.8521] | 0.4109 | 4.47 |
| amplitude | 0.35 | 0.6314 [0.6230, 0.6393] | 0.8308 [0.8278, 0.8336] | 0.5212 | 3.23 |
| amplitude | 0.40 | 0.6029 [0.5971, 0.6093] | 0.8116 [0.8089, 0.8144] | 0.6173 | 2.45 |
| amplitude | 0.45 | 0.5787 [0.5707, 0.5867] | 0.7887 [0.7855, 0.7916] | 0.7018 | 1.90 |
| amplitude | 0.50 | 0.5579 [0.5490, 0.5660] | 0.7707 [0.7673, 0.7738] | 0.7698 | 1.53 |
| amplitude | 0.60 | 0.5368 [0.5313, 0.5427] | 0.7374 [0.7325, 0.7423] | 0.8750 | 1.03 |

The maximum entropy is log(3) = 1.0986. Even at width 0.6 the B entropies
reached only 80.6% and 79.6% of that maximum. Random choice among three matchings
has success probability 1/3.

## Which information faded first?

For description, use the first width at which A/B Jensen–Shannon divergence (JSD)
fell to 0.02 or less. This convention does not imply that the distributions became
identical. The separate prespecified test, mean JSD no larger than twice the SD
across seeds, failed for every observable at every width.

Aplanarity separated classes weakly even at zero width. Its JSD values were 0.0155
and 0.0137, with overlaps of 0.914 and 0.919. Matching entropy was also a weak
class discriminator at zero width. Within B it grew monotonically with width.

The mean gap between the best two χ² scores within B fell from about 196 to 36,
10 and 4.4 at widths 0.1, 0.2 and 0.3. The best candidate lost its large margin
well before the pairing itself approached random choice. From zero width to 0.1,
JSD dropped from about 0.81 to 0.18 for pair mass difference, 0.80 to 0.18 for
best pair mass and 0.42 to 0.08 for thrust. These three retained much of the
remaining discrimination.

| First width at JSD ≤ 0.02 | Fixed-width toy | Phase-space model |
|---:|---|---|
| 0 | Aplanarity | Aplanarity, matching entropy |
| 0.20 | Maximum pair mass | Maximum pair mass |
| 0.30 | Best-to-second gap, minimum pair mass, sphericity | Best-to-second gap, minimum pair mass |
| 0.35 | — | Sphericity |
| 0.40 | Matching entropy, thrust | — |
| 0.45 | Best pair mass, pair mass difference | Thrust, pair mass difference |
| 0.50 | — | Best pair mass |

At width 0.6, all nine divergences lay in 0.0107–0.0130 for the toy and
0.0117–0.0159 for the phase-space model. These differences remained larger
than seed fluctuations in this large sample. The
[summary](outputs/stage3/tables/information_loss_summary.csv) supplies exact values.

## What did the matchings retain?

The [pooled truth ranks](outputs/stage3/tables/truth_rank_summary.csv) include only
fully observed B events. These fractions weight events equally, while the main
table averages over seeds.

| Model at width 0.6 | Rank 1 | Rank 2 | Rank 3 | Accuracy using mass difference alone |
|---|---:|---:|---:|---:|
| Fixed-width toy | 0.6831 | 0.2349 | 0.0820 | 0.5989 |
| Phase-space model | 0.7373 | 0.2203 | 0.0423 | 0.6283 |

Compatibility of both masses with the assumed resonance retained more pairing
information than their difference alone. From zero width to 0.6 the true/crossed
mean mass separation shrank from about 52.1 to 34.4 GeV for the toy and from
52.1 to 45.2 GeV with phase space. The corresponding mean ΔR separations changed
from 0.482 to 0.318 and 0.479 to 0.460. More pairing information survived in the
second model.

## Joint diagnostic and verification

Neither model met all four criteria at any width. Only the toy at 0.6 met the AUC
condition. No point approached 1/3 pairing accuracy within 0.05, reached 0.9 log(3)
in B entropy or met the distance condition on five observables. Classification
approached chance while the pairing still retained information.

- The original test run passed 20/20 tests. All 280 event files were present.
- The three principal tables contained 280 seed rows, 7,560 distance rows
  (280 × 9 × 3) and 18 model–width summaries.
- Array checks covered all three pairs of masses, both score orderings, the
  three ranked scores, gaps, softmax, entropy, truth rank, true and crossed
  masses and ΔR, and event shapes. The classifier received no truth arrays.
- Both classes had fully observed fractions close to 0.87.

## Corrections and interpretation

1. An early check showed that a narrow fixed χ² scale kept entropy artificially
   low for broad events. The width-aware scale in the methods was fixed before
   the full run.
2. The first derived rank table expected a missing manifest column and raised
   `KeyError`. The corrected code reads the model from NPZ metadata.
3. The first table included incomplete B events. Requiring B and `valid_four`
   brought the pooled fractions within 4.1 × 10⁻⁵ of the original seed means.
4. The toy's mean true-pair mass drifted from 149.996 to 161.512 GeV with width.
   The truncated spectrum and kinematic boundary make this model-dependent.
5. Seed SDs for conditional AUC reached about 0.02 near the boundary. A single
   seed can give an unstable classification.

The large advantage of the best candidate faded first. Event shapes and some
pair-mass summaries weakened next. Resonance-related masses retained information
longest. Even at width 0.6 the classification and pairing questions have distinct
answers. The two toy models cannot establish experimental sensitivity, the existence
of an intermediate state, or a unique quantum history. Exchange terms, interference,
running widths and vertex structure remain outside the phase-space model.
