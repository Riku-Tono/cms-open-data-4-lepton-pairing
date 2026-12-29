# Fixed-16 prospective quadratic ray audit — Stage P v2

English translation of the original prediction plan. The instructions below describe
the historical experiment. Local directory names have been shortened.

## Objective

On an independent file from the same H → ZZ AODSIM dataset, compare a quadratic
prediction of the boundary along a ray with the linear prediction. Estimate curvature
at the origin and generate exact-ray targets later. The descriptive comparison uses
16 fixed events in the lower `d_lin` range among events that passed quality control.
It does not assess population accuracy, generalization, external validation or a
universal curvature law.

## Fixed cohort

Start with the 96 events that passed quality control in the independent-file
hybrid-linear audit. Exclude the known exact-ray event `1:119:35599` and the two
prospective pilot events `1:120:35923` and `1:120:35961`. Within each channel, rank
the remaining events by ascending `hybrid_d_lin` alone and keep the first eight.
Retain all 16 events in the order recorded in
[`candidate_selection_manifest.csv`](inputs/candidate_selection_manifest.csv).
Do not replace or supplement an event on NA or failure.

| Channel | Events | Fixed linear distance range (σ) |
|---|---:|---:|
| 4e | 8 | 7.166033170570912–13.645839146817398 |
| 4mu | 8 | 11.03052536076364–20.078860661151072 |

## Prediction

On each event's fixed linear direction in `(ln pT, eta, phi)`, evaluate only
`t = 0, +0.25, −0.25, +0.125, −0.125` in units of σ. Calculate the central
second differences `b_h` and `b_h_over_2`, the Richardson estimate
`b_R = (4 b_{h/2} - b_h) / 3` and the positive quadratic root `d_quad`.
Require exact agreement between two deterministic passes.

The fixed budget is 16 events × 5 evaluations × 2 passes = 160 event-score
evaluations. Each evaluates the two fixed opposite-sign, same-flavour matchings,
for 320 pairing-score calls. The hard elapsed-time limit is 20 seconds.

Stage P must not read the exact-ray targets, the Stage T runner or any existing
target values. It must not generate targets, run bisection or SLSQP, compare
results or interpret them. Record the prediction JSON and its SHA-256 first.

## Prior target exposure

Search for all 16 EventIDs under the designated project folders for
1–4 and 6–10 August 2026 and the local collision project. Exclude the v1 and v2
preparation directories to avoid self-reference. Search supported plain text
and members of ZIP and TAR archives. For each match, record the EventID,
container, member, position or context, artifact role and whether a numerical
exact-ray target was visible for that candidate.

Stop on any numerical target exposure, scan error or unprocessed supported file.
Never substitute another candidate automatically. The summary records SHA-256
digests of the inventory, search-root audit and error CSV. The runner must also
verify each underlying file.

## Static analysis of the runner

Parse the abstract syntax trees of the runner and target-free kernel without
executing them. Record the file hashes, import graph, calls and paths in
`stage_p_runtime_import_audit.json` and `stage_p_forbidden_reference_audit.csv`.
The runner and kernel are the only local runtime modules. Allow only the Python
standard library, NumPy, pandas and uproot. Exclude dynamic loading, legacy and
exact-ray runners, target reads, doubling, bisection, SLSQP or other optimizers,
comparisons and reporting. `ScoreModel.__init__` must not call `matching_score`.

Before any score evaluation, verify all input sizes and digests, the exposure
audit's internal hashes, zero exposed targets, zero scan errors, the current
runner, kernel and runtime audit hashes, and every required exclusion check.
Each check must be present, pass and report zero matches.

## Time limit and final checks

Check the 20-second limit before every event score, before sealing the prediction
JSON, before writing the score CSV and repeat records, before writing the integrity
record and before creating the artifact manifest. A passing integrity record
requires final elapsed time below 20 seconds. If the limit is crossed after
writing the manifest, record the time violation as a failure and regenerate the
manifest. Never retain an over-budget pass.

## Subsequent stages

Prepare and execute Stage T under separate approval only after Stage P passes.
Follow the exact ray for all 16 events in the same order without reading the
numerical prediction values. Mark an event NA for a branch change, cusp or tie,
a sign change in a selected mass relative to MZ, or lack of a sign reversal
through scale 256. Keep its place in the cohort.

Stage C is the first stage to read predictions and targets together. Use these
primary event-level quantities.

```text
E_lin  = abs(d_lin - d_ray) / d_ray
E_quad = abs(d_quad - d_ray) / d_ray
DeltaE = E_lin - E_quad
signed_quadratic_residual = (d_quad - d_ray) / d_ray
```

Supplement these quantities with the number of improvements, median `DeltaE`,
the number and reasons for NA outcomes and a descriptive comparison of
`d_lin` and `E_quad`. Do not derive p-values, confidence intervals, success
probabilities or generalization claims from the 16 events.

## Timing estimate and preparation boundary

The two-event pilot took 0.2458 s for Stage P and 0.7386 s for Stage T.
Proportional estimates are about 2 s and 6 s, respectively. Greater distances
may require more bracket-search evaluations. Fix the Stage T budget separately
when implementing that stage.

At the end of preparation, the approval record and all Stage P results must be
absent. Report the exposure and static audits and the hashes, then stop pending
approval for the original Stage P run.
