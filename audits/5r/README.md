# Fixed-16 quadratic ray audit (§5r)

How well does the local quadratic approximation predict where the preferred lepton
pairing changes along a fixed direction? Among **14 comparable events** in a fixed
cohort of 16, the quadratic estimate had a smaller relative error than the linear
estimate in **all 14**. Both estimates were compared with numerical boundaries on
the same rays. The [comparison table](results/stage_c_comparison.csv) keeps every
event, including both missing outcomes.

## Reproduce the comparison

Run either set of commands from the repository root. Use Python 3.13 for the tested
environment. The pinned NumPy version requires Python 3.12 or newer.

**Check saved records with the Python standard library.** This verifies the hashes
of 23 original files and recomputes the comparison from the recorded predictions
and targets. It skips the two numerical calculations that produced them.

```bash
python audits/5r/verify_package.py --records-only
```

**Replay all three stages.** In a fresh virtual environment, install the pinned
dependencies. The replay then runs offline from the supplied ROOT extract and CSVs.
It writes temporary ledgers outside the repository and leaves saved results unchanged.

```bash
python -m pip install -r audits/5r/requirements.txt
python audits/5r/verify_package.py
```

The full replay ends with `PACKAGE VERIFICATION: PASS`. It reconstructs the
selection from the independent-file summary, runs both numerical stages twice,
and checks the event records, detailed scores, call sequences and comparison
against the originals. The records-only command ends with
`RECORD VERIFICATION: PASS`.

The original code requires exact agreement for the score at the origin, and the
linear distance must match within 5 × 10⁻¹² σ. The replay uses the original
absolute and relative tolerances of 2 × 10⁻¹² when comparing floating-point
results with the saved records. The two passes on one machine must match
exactly. Platform-dependent math libraries can affect these checks.

## Read the results

The [selection manifest](inputs/candidate_selection_manifest.csv) lists eight
4e and eight 4mu events with low linear distances after the fixed exclusions.
The source summary contains 115 events, of which 96 passed quality control.

| Stage | Calculation | Recorded result | Event-score evaluations, both passes |
|---|---|---|---:|
| [P](PLAN_STAGE_P.md) | Predict a quadratic root from five evaluations along the fixed ray | [15 predictions and 1 NA](results/quadratic_predictions_pretarget.json) | 160 |
| [T](PLAN_STAGE_T.md) | Find the first sign-change bracket on the same ray and bisect it 40 times | [14 targets and 2 NAs](results/exact_ray_targets_precomparison.json) | 1,228 |
| [C](PLAN_STAGE_C.md) | Compare only events with both a prediction and a target | [14 paired events and 2 NAs](results/stage_c_report.md) | 0 |

During Stage T the active pair changed for `1:122:36334` and `1:121:36059`.
For the latter, Stage P also detected a sign change in the selected mass relative
to the Z mass. Both cases remain in the table. The 14 paired events comprise
eight 4e and six 4mu events.

The median reduction in absolute relative error was **0.0794076141**, about
7.94 percentage points. All 14 quadratic distances were above their ray targets.
This selected cohort does not establish a population bias, a calibrated error
probability or performance on another dataset. Each target is a numerical root
on a single ray with a fixed local hybrid covariance. It does not measure the
global shortest distance to a pairing boundary.

## Provenance and scope

The [v3.0_5r release](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/tag/v3.0_5r)
contains the original audit package. Its ZIP digest is
`eef697844403939531439b21fbf05e66563f60e0e7251692c4207538cede5f6e`.
The [file manifest](SHA256SUMS) lists byte-preserved inputs, results, the shared
scoring kernel, Stage C plan and dependency pins. The ROOT file is a derived
extract from the [CMS AODSIM dataset](https://opendata.cern.ch/record/9356).

This edition translates the Stage P and T plans and extracts the numerical
functions from the original runners into [stage_p.py](stage_p.py),
[stage_t.py](stage_t.py) and [stage_c.py](stage_c.py). All paths resolve locally.
The full [verifier](verify_package.py) uses the original replay allowance of
one hour per numerical stage. The plans describe the original time limits,
approvals and file names. No approval is needed for the offline replay.

The historical package retains the original preparation scripts, machine-specific
path inventories, approval files, complete manifests and earlier README snapshots.
This replay cannot reproduce the original pre-target timing or determine what a
person knew. It verifies the calculations using the archived inputs.
