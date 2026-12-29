# Can four observed particles reveal their decay history?

The first study compares a direct decay (A, `X → p1 p2 p3 p4`) with a sequential decay
(B, `X → Y1 Y2` followed by `Y1 → p1 p2` and `Y2 → p3 p4`). Both generators produce four
massless particles. The reference case has a parent at rest, `mX = 500 GeV`,
`mY = 150 GeV` and a reproducible random seed. The particles and detector are artificial.

| Study | Main question | Record |
|---|---|---|
| Stage 1 | Can classifiers distinguish the two generators under the reference conditions? | [Full results](FINAL_REPORT.md) |
| Stage 2 | What happens under a wider resonance, particle merging, distribution shift or low signal prevalence? | [Methods](STAGE2_README.md) · [Results](STAGE2_FINAL_REPORT.md) |
| Stage 3 | When does the classification score lose sensitivity relative to the pairing diagnostics? | [Methods](STAGE3_README.md) · [Results](STAGE3_FINAL_REPORT.md) · [Reproduction](REPRODUCTION.md) |

## Stage 1 setup

Run commands from this directory in a disposable copy. The runners overwrite existing output
files with the same names. Use a fresh environment as described in [REPRODUCTION.md](REPRODUCTION.md).

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python run_all.py --quick
```

The quick run uses 2,500 events per hypothesis and a smaller scan. Run `python run_all.py`
for 50,000 events per hypothesis, all one-variable scans and the 6 × 5 grid.
Use `--skip-scan` to benchmark the baseline only. Figures, tables and logs go to
[outputs](outputs/). Stage 2 uses `outputs_stage2/` and Stage 3 uses `outputs/stage3/`.

## Generation

Four-vectors use `(E, px, py, pz)`, metric `(+---)` and `c = 1`. The RAMBO algorithm samples
uniform Lorentz-invariant four-body phase space for A. A common boost brings auxiliary null
vectors into their total centre-of-mass frame. A single rescaling sets the invariant mass to
`mX`. B uses exact two-body kinematics from the Källén function and isotropic angles in
each rest frame. The zero-width case fixes both intermediate masses. At finite width a
truncated Breit–Wigner (Cauchy form) requires positive masses and `mY1 + mY2 < mX`.
An optional parent boost samples exponential transverse momentum and Gaussian rapidity.
The tests cover arbitrary boosts, their inverses and covariance of total four-momentum.

## Detector response

Both samples use the same response. Energy smearing follows
`σE/E = sqrt(a²/E + b²)` with `a = 0.10` and `b = 0.01`. A Gaussian in the tangent
plane perturbs the direction. Reconstructing `(E, E n)` keeps each four-vector on shell.
Efficiency, independent loss, `|η| < 2.5` and `pT > 5 GeV` are separate switches.
An unobserved particle has a zero vector and a Boolean mask. No momentum is imputed.

## Pairings and features

The observed slots are shuffled independently in each event. We compare the generator
pairing in B (evaluation only), the pairing with the smallest mass difference, the one
with the smallest sum of squared deviations from the assumed `mY`, and all three
perfect matchings taken together.

Features include the observed multiplicity, four-body mass, all six pair masses and
their sorted values, four triplet masses, six opening angles, absolute differences in
η and wrapped φ, four transverse momenta and four energies with ranks in the shuffled
slots. Other features describe the extreme pair masses, the two masses with the smallest
difference, all three pairings, compatibility with `mY`, thrust, sphericity
`3(λ2 + λ3)/2` and aplanarity `3λ3/2`. Eigenvalues of the normalized momentum tensor
are in descending order. The thrust calculation enumerates the signed sums of the four
momenta as candidate axes.

## Evaluation and scans

The stratified split allocates 60% to training, 20% to validation and 20% to testing.
Only training and validation data determine standardization, histogram bins, cut
thresholds and random forest depth. The comparison covers a physics cut, standardized
logistic regression, a random forest and a training-histogram likelihood ratio.
Saved diagnostics include ROC curves, AUC, accuracy, precision, recall, confusion
matrices, calibration and score distributions. Feature ablations and permutation
importance measure predictive dependence. They cannot establish causal effects.

| Scan variable | Values |
|---|---|
| `mY/mX` | 0.05, 0.10, 0.20, 0.30, 0.40, 0.48 |
| Resolution coefficient `a` | 0, 0.05, 0.10, 0.20, 0.30 |
| Missing fraction | 0, 0.02, 0.05, 0.10, 0.20 |
| `ΓY/mY` | 0, 0.01, 0.05, 0.10, 0.20 |

The fixed forest also runs on the mass-ratio × resolution grid. The plot draws contours
at AUC 0.55 and 0.60 when the grid crosses those values. The full run on 2 August 2026
(seed `20260802`) gave a baseline forest AUC of 0.999249. The lowest one-variable AUC
was 0.769067 at width ratio 0.20. No point on the two-dimensional grid fell below 0.60.
See the [run report](outputs/logs/run_report.json) and [test metrics and controls](FINAL_REPORT.md).

## Scope

The model uses a constant RAMBO matrix element, isotropic angles and a simplified
width distribution. It omits spin, interference, backgrounds, particle species,
clustering and pileup. Masking missing objects is an idealization. The Stage 1 grid
keeps the parent boost fixed. Future checks could vary the boost, matrix element,
spin correlations, backgrounds, correlated efficiencies and generator assumptions,
and repeat across independent seeds with confidence intervals. These runs cannot
establish the existence of a real particle or experimental sensitivity.
