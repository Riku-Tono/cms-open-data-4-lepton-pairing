# Stage 3 methods

Stage 3 follows information about decay history in each of the three perfect matchings
of four particles. It keeps Stage 1 and Stage 2 intact and writes under
`outputs/stage3/`. See the [reproduction instructions](REPRODUCTION.md)
and [results](STAGE3_FINAL_REPORT.md).

## Design

The full run uses width ratios 0, 0.1, 0.2, 0.3, 0.35, 0.4, 0.45, 0.5 and 0.6,
with 20 seeds per width from 0.30 through 0.50 and 10 at each remaining width.
Each seed supplies 3,000 events per class. The `--quick` option checks the workflow only.
The postprocessor reads saved NPZ arrays to reconstruct truth ranks and information-loss
tables without rerunning the simulation.

- `fixed_width_toy` draws the two squared masses independently from the Stage 2
  relativistic Breit–Wigner product, subject to the kinematic boundary.
- `phase_space_amplitude` also applies the parent two-body phase-space factor
  `sqrt(λ(mX²,s1,s2))/mX²` for factorized four-body phase space with constant scalar vertices.

The second model still assigns a fixed generator pairing. It omits identical-particle
exchange, interference between matchings, running width, vertex structure and a full
gauge-invariant amplitude. The plots and tables keep the two models separate.

## Event arrays

Each NPZ concatenates A and B and stores `label` and `valid_four`. The
`matching_masses` array has shape `(events, 3, 2)` in the order
`(01)(23), (02)(13), (03)(12)`. The records retain both mass-difference and width-aware
χ² scores, ordered matchings, best, second and worst scores, the gap between the first
two, softmax probabilities and entropy.

The χ² score sums `((m_pair − mY)/σ_eff)²` over the two pairs, with
`σ_eff/mY = sqrt(0.05² + (ΓY/mY)²)`. The 5% floor represents detector resolution.
Letting the scale increase with width avoids excessive confidence in a chance
pairing under a narrow likelihood. The alternative mass-difference score and its
entropy depend less on the assumed mass.

For B, the arrays include `truth_matching`, its rank, and the mass and ΔR of the
two true and four crossed pairs. A uses −1 or NaN for truth quantities.
The classifier gets only `build_features` output. Generator truth arrays are
excluded. The primary matching and distribution analyses require all four particles
to be observed. The complete fraction is recorded separately.

## Distribution distances

For each seed we compare the best pair mass, pair mass difference, best-to-second
gap, matching entropy, thrust, sphericity, aplanarity, minimum pair mass and maximum
pair mass. Wasserstein-1 uses the untrimmed samples. Jensen–Shannon divergence
(JSD) and the overlap coefficient use 80 common bins spanning the pooled 0.1st to
99.9th percentiles of A and B.

## Prespecified joint diagnostic

The [assessment](outputs/stage3/tables/indistinguishability_assessment.csv) records
each condition separately and their conjunction.

1. Mean conditional AUC ≤ 0.55 and lower endpoint of its 95% interval ≤ 0.52.
2. χ² pairing accuracy within 0.05 of 1/3.
3. B matching entropy ≥ 0.9 log(3).
4. At least five of nine observables have mean JSD ≤ twice the standard deviation across seeds.

This operational threshold describes the chosen simulation. At width ratios 0.3–0.6,
the narrow-width approximation and a classical picture of two independently decaying
intermediates can become unreliable. A generator pairing is an evaluation label.
It cannot establish a unique measurable history for a broad quantum process.
