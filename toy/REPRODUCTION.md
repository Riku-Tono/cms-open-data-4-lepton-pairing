# Reproducing the toy study

The [full English ZIP](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/download/v3.1.0/cms-open-data-4-lepton-pairing-v3.1.0.zip)
includes the 280 Stage 3 NPZ files. The Git snapshot includes the generators, tests,
figures, tables and run records. To restore the event arrays in a Git checkout,
copy the full ZIP's `toy/outputs/stage3/events/` directory into the corresponding
location. The same files are in `v0.3-stage3/outputs/stage3/events/` in the
[original archive](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/download/v0.3-stage3-full/v0.3-stage3-full.zip).
The [event checksums](EVENT_SHA256SUMS) identify the individual arrays.
The simulation uses no CERN data.

Use a separate working copy for each run, especially for quick runs that overwrite
the full tables. Run the following commands from `toy/`.

## Setup

Create a fresh environment:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` specifies supported minimum versions. `requirements-verified.txt` records the
exact environment used for archive verification on 2026-08-04; it does not reconstruct unknown
patch versions from the original full run.

## Rebuild two tables from saved arrays

With the event arrays in place, run `python stage3_postprocess.py` in a working copy.
The script regenerates `truth_rank_summary.csv` and `information_loss_summary.csv`,
18 rows each. It reads the NPZ files and the saved distance summary, without training
the classifiers or generating events. Compare numeric columns with tolerance for
floating-point and CSV formatting differences.

## Verify and benchmark first

```bash
python -m unittest discover -s tests -v
python benchmark_stage3.py
```

The benchmark runs two full-size conditions and estimates the complete grid. It never launches the
full Stage 3 run. Review its runtime, estimated storage, and available disk space before proceeding.

For a reduced plumbing check:

```bash
python run_stage3.py --quick
```

For the fixed full run, only after reviewing the benchmark and storage estimate:

```bash
python run_stage3.py
python stage3_postprocess.py
```

The archived full configuration uses two toy models, nine widths, 3,000 events per class, 10 outer
seeds, 20 boundary-region seeds, and 2,000 bootstrap replicates. It produced 280 condition-seed runs,
1,680,000 total events, 280 NPZ files, and 7,560 distance rows. The saved full run took 805.81 seconds.

## Outputs and comparison

Stage 3 writes under `outputs/stage3/` and overwrites same-named files. The event arrays occupy about
241 MiB uncompressed. Extract a second copy before rerunning to preserve the archived baseline.

The fixed full-run record is `outputs/stage3/logs/stage3_report.json`. Compare the configuration,
seed/run counts, event manifest, table row counts, and numerical summaries. The SHA-256 values identify the archived files only. Small numerical or
model-training differences can occur across Python, NumPy, and scikit-learn versions.

## Scientific boundary

All Stage 3 results are conditional on artificial generators and a toy detector. A conditional AUC
near chance does not prove complete observational identity: saved one-dimensional distributions and
pairing diagnostics can retain differences. The results are not experimental sensitivity, a real
decay measurement, or a universal information-loss boundary.
