# CMS 42-event ancestry label audit

## Observations

- We processed all 42 fixed EventIDs and obtained four legacy reco–gen matches per event.
- We saved 28,143 genParticle rows and 64,840 mother/daughter relation rows, with zero unresolved relative indices and zero inconsistent reciprocal links.
- The label changed from mother(0) to the nearest Z over all mothers in 0/42 events and after Z-copy collapse in 0/42.
- The nearest Z was ambiguous under all-mother traversal in 0/42 events. A matched lepton had multiple direct mothers in 0/42 events.
- Z→Z edges joined multiple raw Z indices into a single component in 42/42 events.
- A status-3 Z has parallel daughters, the decay leptons and a status copy with the same four-momentum. Summing all daughters double-counts momentum and gives a maximum relative residual of 1.000e+00.
- The maximum residual was 0.000e+00 for the copy alone and 1.791e-07 for the decay daughters excluding the copy. Both paths separately conserved four-momentum for 84/84 Z bosons.
- As required by selection, the mass rule disagreed with the legacy generator pairing in 42/42 events.
- Reassessment after Z-copy collapse added 0 agreements among the 42 mismatches. Overall agreement was 59/101, or 59/101 after excluding ambiguous labels.
- The CMSSW 5.3.32 GenParticle.h lacks the statusFlags API. We recorded status flags as unavailable for every row.
- The successful run took 2:26.31 wall time and used a peak RSS of 365260 kB. The log had no reliable XRootD byte counter, so the volume transferred is unknown.

## Interpretation

- For these 42 events, using only mother(0) did not appear to change any label.
- Z status copies were present. Collapsing them left all 42 pairings unchanged, giving no evidence of errors from this source.
- The counts were A=0, B=0, C=42 and D=0. Class C denotes internally consistent generator bookkeeping that cannot establish a unique physical pairing.

## Open questions

- We did not save matrix-element contributions for each identical-lepton pairing or interference weights in this AODSIM event record. The audit cannot determine which pairing, if any, dominates physically.
- XRootD transfer volume remains unknown without a reliable counter in the log.

## A plain-language explanation

Imagine four children arriving on two buses. The earlier check grouped them using only the first entry on each passenger record. We checked every entry and allowed for the same bus appearing under different numbers. The groups stayed the same, so we found no reading error. But particles of the same kind carry no name tags in a real experiment. The generator record describes one way to group them, and nature need not single it out.

## Scope and stopping point

- We used the same single fixed AODSIM URL as before.
- `eventsToProcess` restricted processing to the 42 approved EventIDs.
- We did not store the full AODSIM dataset.
- We stopped after the 42-event audit and one approved recount.

## Classification of the 42 fixed mismatches

| Class | Count | Basis |
|---|---:|---|
| A | 0 | The label audit alone cannot establish a physical rule error |
| B | 0 | A unique Z-copy-collapsed label differs from the legacy pairing |
| C | 42 | The generator record is internally consistent, but identical leptons lack a unique observable pairing |
| D | 0 | All-mother traversal or Z-copy collapse leaves the label ambiguous |

## Event-level comparison

| event | generator Z masses [GeV] | legacy | all mother | Z-copy collapsed | mass-rule masses [GeV] | mother change | copy change |
|---:|---:|---|---|---|---:|---:|---:|
| 180935 | 23.1704674,17.6209126 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 91.6749709,26.178655 | 0 | 0 |
| 181002 | 67.9626999,46.790287 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 70.8380635,29.1318626 | 0 | 0 |
| 181013 | 39.0494843,10.480092 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 90.9129206,22.9657219 | 0 | 0 |
| 181065 | 19.9749374,39.4456978 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 90.5892915,28.3052547 | 0 | 0 |
| 181083 | 45.1267853,58.8134537 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 85.3798287,26.0588813 | 0 | 0 |
| 181104 | 41.4039383,55.7285385 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 94.0168972,20.7567771 | 0 | 0 |
| 181115 | 70.2390518,33.6458702 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 90.9897251,27.1217631 | 0 | 0 |
| 181146 | 39.9384232,37.6201057 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 89.5715239,30.7744582 | 0 | 0 |
| 182112 | 42.9604568,25.0950279 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 57.3976966,42.6258358 | 0 | 0 |
| 182153 | 15.3047848,44.4372864 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 88.1205011,30.0115933 | 0 | 0 |
| 182182 | 49.0816612,38.5397682 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 90.5007506,8.9918873 | 0 | 0 |
| 182204 | 23.4347935,40.2962227 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 92.0254733,30.8712808 | 0 | 0 |
| 182217 | 3.96438932,42.3775787 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 86.5289566,36.2438114 | 0 | 0 |
| 182227 | 37.158226,4.82397509 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 74.0611153,47.1190725 | 0 | 0 |
| 182249 | 6.73227835,47.1843033 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 76.8747061,35.2002272 | 0 | 0 |
| 182250 | 48.7797012,43.7572021 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 90.4471397,8.78993867 | 0 | 0 |
| 182260 | 53.000061,50.0419884 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 91.7163204,18.4059164 | 0 | 0 |
| 182271 | 28.736887,28.3390274 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 90.880635,33.0004618 | 0 | 0 |
| 182294 | 52.5203438,28.4326992 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 88.7477131,9.54160778 | 0 | 0 |
| 182327 | 52.9571266,49.495491 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 92.4286791,30.2767756 | 0 | 0 |
| 182388 | 90.6226654,14.6490021 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 38.7791497,23.9148029 | 0 | 0 |
| 183014 | 7.12117243,15.0289984 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 90.8961623,30.6335318 | 0 | 0 |
| 183048 | 38.3439522,41.8060074 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 89.5434826,32.6834142 | 0 | 0 |
| 183049 | 47.4456062,41.7554893 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 87.253171,25.0061754 | 0 | 0 |
| 183078 | 23.6029415,21.1140766 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 91.8013337,29.0670395 | 0 | 0 |
| 183092 | 40.9143219,31.036768 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 96.2340603,6.30321099 | 0 | 0 |
| 183128 | 43.985321,37.6799393 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 54.9248062,41.4924015 | 0 | 0 |
| 183147 | 31.4113789,26.1681824 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 99.5567216,33.8758058 | 0 | 0 |
| 183149 | 21.8721867,13.8822813 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 83.1826238,33.722578 | 0 | 0 |
| 183194 | 17.7916756,91.2061539 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 60.8945808,17.4377926 | 0 | 0 |
| 183258 | 54.4291573,51.8547745 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 78.3662254,35.0554228 | 0 | 0 |
| 183263 | 61.2816887,30.3303623 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 69.5337058,33.1911442 | 0 | 0 |
| 183271 | 43.4134407,13.977973 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 90.7600761,19.6975509 | 0 | 0 |
| 183295 | 44.1384659,45.4042091 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 88.7008818,14.1573347 | 0 | 0 |
| 183298 | 49.6133156,26.7404385 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 66.4930519,40.5178083 | 0 | 0 |
| 184534 | 44.2727013,59.6025162 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 73.869786,13.055339 | 0 | 0 |
| 184537 | 24.7450943,33.468811 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 81.1746378,38.1264688 | 0 | 0 |
| 184538 | 39.2853775,30.4386902 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 89.4570402,28.1151191 | 0 | 0 |
| 184556 | 14.5388088,11.2769032 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 91.4965182,30.7301096 | 0 | 0 |
| 184560 | 14.8795357,23.3368702 | 0-3|1-2 | 0-3|1-2 | 0-3|1-2 | 92.2307681,24.4012398 | 0 | 0 |
| 184594 | 55.7457581,50.2290535 | 0-1|2-3 | 0-1|2-3 | 0-1|2-3 | 82.1760827,24.3567118 | 0 | 0 |
| 184600 | 62.3744316,34.5615273 | 0-2|1-3 | 0-2|1-3 | 0-2|1-3 | 83.4449165,14.9690174 | 0 | 0 |

The `family_trees/` directory contains the detailed trees. The CSV files store all particles, edges and Z momentum balances.
