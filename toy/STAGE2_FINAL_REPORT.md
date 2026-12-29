# Stage 2 full run

On 2 August 2026 the study used base seed `20260901`, five independent seeds,
5,000 events per class and condition, and a forest of 100 trees of maximum depth 14.
The 42 conditions produced 210 condition–seed runs and 420 rows across the two
comparisons. Each rare-signal sample had 100,000 background and 50,000 signal events.
The scan took 717.53 s of the 913.20 s total. Intervals use 2,000 seed bootstraps.

The conditional test trains and tests at the same condition. The domain-shift test
freezes a model trained at `mY/mX = 0.30`, zero width and zero merging radius.
Neither comparison tunes the forest at individual grid points. See [methods](STAGE2_README.md).

## Finite width

| ΓY/mY | Conditional mean AUC | Domain-shift mean AUC |
|---:|---:|---:|
| 0.00 | 0.997377 | 0.997801 |
| 0.05 | 0.921701 | 0.838982 |
| 0.10 | 0.852710 | 0.734595 |
| 0.20 | 0.728376 | 0.627642 |
| 0.30 | 0.664239 | 0.579359 |
| 0.40 | 0.587547 | 0.546811 |
| 0.60 | 0.518864 | 0.516873 |

At 0.60 the conditional SD was 0.018914 with 95% interval [0.505034, 0.534869].
The domain-shift SD was 0.006866 with interval [0.512504, 0.522380]. On this grid
the conditional mean first fell below 0.60 at width 0.40. The frozen model crossed
0.60 at 0.30 and 0.55 at 0.40. The wide end of the scan still uses a fixed-width
toy spectrum.

## Mass and merging

Retraining yielded mean AUC ≥ 0.995051 at all 30 points. The frozen model reached
its minimum at `mY/mX = 0.40` and `R_merge = 0.40`, with AUC 0.621545, SD 0.024417
and 95% interval [0.601413, 0.640756]. At the baseline mass ratio 0.30, changing
the radius from 0 to 0.40 took the frozen AUC from 0.997651 to 0.992732.

In these runs the mass shift had a larger effect than merging alone. Smaller masses
did not consistently worsen performance. Both the frozen model and the structured
background distribution matter, so the comparison cannot isolate causal effects.

## Rare signals

Background rejection at 50% signal efficiency averaged 1135.5 ± 170.8 over the five
seeds. Signal efficiency was 0.96464 ± 0.00411 at FPR 10⁻², 0.55703 ± 0.05866 at 10⁻³
and 0.34746 ± 0.15645 at 10⁻⁴. An FPR of 10⁻⁴ represents about ten background events
per seed, making tail estimates sensitive to fluctuations.

| Signal fraction | Average precision | S/√B at FPR 10⁻⁴, N = 10⁶ |
|---:|---:|---:|
| 10⁻¹ | 0.974843 ± 0.002038 | 3662.55 ± 1649.10 |
| 10⁻² | 0.800561 ± 0.014947 | 349.21 ± 157.24 |
| 10⁻³ | 0.318043 ± 0.024076 | 34.76 ± 15.65 |
| 10⁻⁴ | 0.047781 ± 0.006412 | 3.47 ± 1.56 |

The approximation `S/√B` assumes a known expected background and no systematics.
It cannot be interpreted as discovery significance. The fixed-FPR values are the
primary record. The illustrative test-set maximum over three FPRs is excluded
from the conclusions.

## Generation and checks

The symmetric structured-direct RAMBO weight gave sampling acceptance from 3.92%
to 39.77%. The relativistic toy spectrum yielded 60.33% to 100%. The detector
smeared direction and energy, repeatedly added the four-momenta of the nearest
eligible pair, then applied object selections.

All 15 tests in the original run passed. The full-run checks found 42 conditions,
420 scan rows, 20 rare-signal rows and five unique seeds per setting. The two
methods shared their target events. Under a mass shift only the explicit assumed-mass
feature changed for the frozen model.

Corrections covered the 32-bit limit on scikit-learn random states, the pandas
`mode` column/method conflict, the Tk backend in standalone runs, the ordering of
merging and cuts, the distinction between sampling acceptance and retained efficiency,
and labeling the test-set maximum of `S/√B`. The AUC results were retained.

## Interpretation

Both approaches moved close to chance as the sequential width grew. The frozen
model was also sensitive to mass shifts, while retraining retained high AUC on the
mass × merging grid. At prevalence 10⁻⁴, precision–recall metrics and finite tail
statistics are essential. Five seeds limit the precision of the bootstrap intervals.
The chosen direct weight and sequential model cannot establish a universal limit,
a causal merging effect, or sensitivity to real particles in an experiment.
