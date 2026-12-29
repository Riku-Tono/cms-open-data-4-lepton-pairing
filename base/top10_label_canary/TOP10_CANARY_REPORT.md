# CMS top-10 ancestry label canary audit

## Findings

- All ten fixed EventIDs were processed, each with four legacy reco–gen matches.
- The output contains 5,838 generator particles and 13,436 mother/daughter relations, with no unresolved relative indices or inconsistent cross-references.
- Switching from mother(0) to the nearest Z across all mothers changed 0/10 labels. Collapsing Z copies changed 0/10.
- The nearest Z was ambiguous under all-mother traversal in 0/10 events. A matched lepton had multiple direct mothers in 0/10.
- In 10/10 events, Z→Z edges linked several raw Z indices into one component. Each event paired status-3 Z indices 8/9 with status-2 copies 15/16.
- Each status-3 Z has both lepton daughters and a parallel status copy with the same four-momentum. Summing every daughter double counts the momentum, giving a maximum relative residual of 1.000e+00.
- The maximum residual was 0.000e+00 against the copy alone and 1.325e-07 against decay daughters excluding the copy. Both paths separately conserved four-momentum for 20/20 Z bosons.
- The mass rule disagreed with the legacy generator pairing in 10/10 events, as expected from selection.
- CMSSW 5.3.32 lacks the statusFlags API in GenParticle.h. All rows mark status flags as unavailable.
- The successful run took 2:33.32 and used 361448 kB peak RSS. The log lacked reliable XRootD received-byte counts, leaving the transfer volume unknown.
- The first attempt stopped before event processing because the plugin package hierarchy was incomplete (elapsed 0:20.07, exit 65). The original run retained its log and retried the same ten events after correcting only the placement.

## Interpretation

- For these ten events we found no label change attributable to the exclusive use of mother(0).
- Z status copies existed. Collapsing them left the ten pairings unchanged, so they did not explain label errors in this sample.
- The generator graphs yielded consistent labels for all ten events. For 4e/4mu this bookkeeping history does not identify a unique observable quantum history, so the canary assigns C=10.

## Open questions

- This canary covers only the ten mismatches with the largest gaps. The results cannot be extrapolated to the other 32.
- The saved AODSIM record for this audit lacks matrix-element contributions and interference weights for the identical-lepton pairings, leaving their relative physical importance unresolved.
- The XRootD transfer volume remains unknown without reliable counters in the log.

## Plain-language explanation

Imagine four children stepping off two buses. The old method grouped them by checking only the first parent field in a list. We checked every parent field and whether the same bus appeared under a second number. The groups stayed the same. This checked how we read the list. In an experiment identical particles carry no name tags, so a generator list need not reveal a unique history. We found no reading error, but the list gives just one way to group the leptons.

## Run limits

- The run used the same single AODSIM URL.
- `eventsToProcess` specified only the ten approved EventIDs.
- The run did not store the full AODSIM input.
- The canary stopped before processing all 42 cases or running additional analyses.

## A/B/C/D classes for the top ten only

| Class | Count | Basis |
|---|---:|---|
| A | 0 | A label audit cannot establish physical errors by the rule |
| B | 0 | Neither all-mother traversal nor Z-copy collapse changed any of the ten legacy labels |
| C | 10 | Consistent generator bookkeeping without a unique physical pairing for identical leptons |
| D | 0 | Label construction traced in all ten cases. Matrix-element contributions remain a separate question |

## Event-by-event comparison

| event | generator Z masses [GeV] | legacy | all mother | Z-copy collapsed | mass-rule masses [GeV] | mother change | copy change |
|---:|---:|---|---|---|---:|---:|---:|
| 180935 | 23.1704674,17.6209126 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 91.6749709,26.178655 | 0 | 0 |
| 181013 | 39.0494843,10.480092 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 90.9129206,22.9657219 | 0 | 0 |
| 181065 | 19.9749374,39.4456978 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 90.5892915,28.3052547 | 0 | 0 |
| 182271 | 28.736887,28.3390274 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 90.880635,33.0004618 | 0 | 0 |
| 183014 | 7.12117243,15.0289984 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 90.8961623,30.6335318 | 0 | 0 |
| 183078 | 23.6029415,21.1140766 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 91.8013337,29.0670395 | 0 | 0 |
| 183147 | 31.4113789,26.1681824 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 99.5567216,33.8758058 | 0 | 0 |
| 183149 | 21.8721867,13.8822813 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 83.1826238,33.722578 | 0 | 0 |
| 184556 | 14.5388088,11.2769032 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 91.4965182,30.7301096 | 0 | 0 |
| 184560 | 14.8795357,23.3368702 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 92.2307681,24.4012398 | 0 | 0 |

Detailed trees appear in `family_trees/`. The CSV files contain all particles and edges and the Z momentum balances.
