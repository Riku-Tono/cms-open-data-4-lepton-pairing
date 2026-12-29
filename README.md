# Four-lepton pairing in CMS Open Data

**Version 3.1.0** · [Zenodo record](https://zenodo.org/records/25770791) · DOI [10.5281/zenodo.25770791](https://doi.org/10.5281/zenodo.25770791)

When four electrons or four muons appear in an event, two opposite-sign pairings are
possible. How often does choosing the pair closest to the Z mass recover the pairing
recorded by the event generator? How sensitive is that choice to small changes in
the measured momenta?

**The closest-to-Z rule agreed with the generator record in 59 of 101 simulated events
(58.4%).** Tracing every mother and collapsing repeated Z copies left all 42
disagreements unchanged. The 95% interval for agreement includes 50%. For identical
leptons, a generator label does not establish a unique observable decay history.

[Full research report](RESEARCH.md) · [Reproduction and data sources](RELEASES.md) ·
[Download the full English ZIP](https://github.com/Riku-Tono/cms-open-data-4-lepton-pairing/releases/download/v3.1.0/cms-open-data-4-lepton-pairing-v3.1.0.zip) ·
[Citation](CITATION.cff)

## What the data show

| Question | Finding | Evidence |
|---|---|---|
| Can classification and pairing lose information at different rates? | In the fixed-width toy at Γ/m = 0.6, classification AUC fell to 0.5143 while the pairing rule still recovered 68.31% of the sequential labels. | [Toy study](toy/STAGE3_FINAL_REPORT.md) |
| Which events entered the CMS comparison? | Of 1,000 simulated events, 200 qualified. The primary sample contained 42 four-electron and 59 four-muon events. The 99 mixed-flavour events were recorded separately. | [Selection](base/stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_summary.json) · [101 events](base/failure_atlas_101/events_101.csv) |
| Did the ancestry construction explain the mismatches? | No pairing labels changed in the 42-event ancestry audit. | [Ancestry audit](audits/5k-5q/experiments/5m_ancestry_audit_42/ANCESTRY_AUDIT_42_REPORT.md) |
| Was interference larger in the mismatch group? | The median difference, mismatch minus match, was −5.49 percentage points. The conditional bootstrap interval [−15.80, +6.16] includes zero. | [JHUGenMELA analysis](audits/5k-5q/experiments/5n_mela_interference_101/REPORT.md) |
| How well did the local approximation predict a change in pairing? | In a separate fixed cohort of 16, 14 had both a prediction and a numerical target. The quadratic estimate reduced relative error in all 14. The other two remain in the table. | [Protocol and replay](audits/5r/) · [All 16 rows](audits/5r/results/stage_c_comparison.csv) |

The numerical targets follow individual directions in a local covariance model. They
cannot establish a global shortest distance, a calibrated detector error probability
or performance outside the selected sample. The [collision-data checks](base/cms-real-data-small/REPORT.md)
test event selection and reconstruction. They make no Higgs identification or
significance claim. The [limitations](RESEARCH.md#10-limitations) cover the scope
of each study.

## Check the saved results

From the repository root, use Python 3.13 to run these offline checks. They use only
the standard library.

```bash
python check_results.py
python audits/5k-5q/verify.py
python audits/5r/verify_package.py --records-only
```

To replay the fixed-16 calculation from its saved inputs, activate a fresh virtual
environment and run the following commands.

```bash
python -m pip install -r audits/5r/requirements.txt
python audits/5r/verify_package.py
```

The [reproduction guide](RELEASES.md) separates checks on saved records, numerical
replay and jobs that require CERN data or CMS software. The Git snapshot includes
the compact results. The full ZIP also contains all 280 simulated Stage 3 event arrays.

## Navigate the research record

| Directory | Contents |
|---|---|
| [toy](toy/) | Stages 1–3, artificial four-particle generators, tests and summaries |
| [base](base/) | Stage 4 through §5j, CMS selection, pairing rules, stability and gradients |
| [audits/5k-5q](audits/5k-5q/) | Lepton uncertainties, ancestry, interference, covariance and the two-event pilot |
| [audits/5r](audits/5r/) | Fixed-16 protocol, inputs, predictions, numerical targets and comparison |

## Citation and data credit

Cite Riku Tono, *Four-lepton pairing in CMS Open Data: from toy decay models to a
generator-ancestry audit*, version 3.1.0, DOI [10.5281/zenodo.25770791](https://doi.org/10.5281/zenodo.25770791).
See [CITATION.cff](CITATION.cff) for the
software citation. Please also cite the [CERN Open Data records](RELEASES.md#cern-open-data)
used in your analysis. This independent work has no endorsement from CMS or CERN.
The [MIT license](LICENSE) covers this project's software. Upstream data and
software retain their own terms.
