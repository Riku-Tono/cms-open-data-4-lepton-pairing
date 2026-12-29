# Stage 2 methods

Stage 2 studies distribution shift, wide resonances, particle merging and rare signals.
It writes to [outputs_stage2](outputs_stage2/) and leaves the Stage 1 results in
`outputs/` intact. Run `python run_stage2.py --quick` for a workflow check or
`python run_stage2.py` for the full configuration in a working copy. The quick run
uses two seeds, 700 events per class and 15 conditions. Use it only for timing and
detecting failures. The [report](STAGE2_FINAL_REPORT.md) covers the full run.

## Two comparisons

- **Conditional separability.** Split independently generated events at each condition
  into 60% training, 20% validation and 20% test sets. Train the fixed random forest
  at that condition and evaluate on its own test set.
- **Domain shift.** Train once per seed at `mY/mX = 0.30`, `Γ/m = 0` and
  `R_merge = 0`, freeze the classifier and apply it to all events in an independently
  generated target sample. Keep the explicit mass assumption at 150 GeV even when
  the target mass changes.

Both comparisons draw on the same target events. The full scan uses five independent
seeds per point and reports mean AUC, sample standard deviation and a 95% interval
from 2,000 bootstrap samples of seeds. The forest settings stay fixed across the grid.
The outer test set never enters hyperparameter selection.

## Width and background

The sequential model draws squared masses by inverse Cauchy sampling of
`ρ(s) ∝ 1 / ((s − mY²)² + (mY ΓY)²)`, subject to `s > 0` and
`sqrt(s1) + sqrt(s2) < mX`. Width ratios are 0, 0.05, 0.1, 0.2, 0.3, 0.4 and 0.6.
The run records proposal counts and acceptance rates. This toy spectrum omits
running width, threshold factors and a full gauge-invariant amplitude.

The structured direct model reweights RAMBO phase space symmetrically over all
three pair partitions with
`w = 1 + k Σ exp(−((mab − mY)² + (mcd − mY)²)/(2σ²))`.
The defaults are `k = 8` and `σ = 0.35 mY`. Rejection sampling uses the bound
`1 + 3k` and records acceptance. The model has no narrow intermediate or
generation-order tag.

## Merging

After energy and direction smearing, repeatedly merge the nearest pair by adding
four-momenta while `ΔR < R_merge`. Then apply efficiency, missing-object and η
and transverse-momentum selections to the clusters. The scan crosses
`R_merge = 0, 0.05, 0.1, 0.2, 0.4` with `mY/mX = 0.05, 0.10, 0.20, 0.30, 0.40, 0.48`.

## Rare signals

Sample weights set signal prevalence to 10⁻¹, 10⁻², 10⁻³ or 10⁻⁴ for the
precision–recall curves and average precision. The analysis also estimates background
rejection at 50% signal efficiency, signal efficiency at false-positive rates (FPRs)
of 10⁻², 10⁻³ and 10⁻⁴, and `S/√B` for one million events at each fixed FPR.
Selecting the largest of these three values on the test sample can induce bias.
That column is purely illustrative. With 100,000 background and 50,000 signal
events per seed, the nominal FPR step is 10⁻⁵. Estimates in the tail remain uncertain.

The saved figures separate mean AUC, the standard deviation across seeds and
`log10(1 − AUC)`. Heatmaps label each cell. Tables retain individual seeds,
bootstrap summaries, generation acceptance, raw rare-signal values and summaries.
JSON files record the execution.
