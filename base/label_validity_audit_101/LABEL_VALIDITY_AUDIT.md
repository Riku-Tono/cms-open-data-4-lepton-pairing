# Initial audit of generator-ancestry labels for 101 events

## Conclusion

The original saved files alone could not establish whether the ancestry labels were valid for any of the 42 mismatches. The initial exclusive classification was **D=42, A=0, B=0, C=0**. The files lacked the mother graph, Z status and generator/Z four-momenta needed for individual assignment to A, B or C. These explanations remained open.

As overlapping flags, B remained possible in all 42 mismatches and the conceptual limitation in C applied to all 101 same-flavour events. No event qualified as a confirmed physical error of the pairing rule (A) before auditing the label.

## 1. How the analysis constructs reference labels

1. `TruthPairingAnalyzer.cc:202-206` selects only status-1 generator electrons and muons.
2. `traceAncestors` (lines 53–72) follows only `mother(0)` for at most 64 steps per lepton. It saves **the actual GenParticle index** of the first PDG 23 encountered as the Z index, then searches for PDG 25.
3. A lepton is excluded if the path encounters a tau before the Z or fails to find a Z and Higgs. The code does not search other mother paths.
4. Lines 246–266 implement greedy one-to-one reco–gen matching by sorting same-flavour candidates by DeltaR. They impose no charge-sign condition.
5. The output (lines 276–290) includes reconstructed quantities, generator index and PDG ID, Z/H indices from mother(0), and matching DeltaR. It omits mothers, statuses and generator and Z momenta.
6. `truth_postprocess.py:130-143` pairs leptons with the same saved Z index, requiring two distinct Z indices. Proximity to 91.2 GeV plays no part in this definition.
7. Separately, the mass rule (lines 173–198) selects the matching containing the pair closest to 91.2 GeV. A difference between the two selections counts as a mismatch.

## 2. Risks of using mother(0) alone

- The code checks `numberOfMothers()>0` without recording the number or reading any mother beyond index 0.
- When a lepton has several mothers, their ordering can determine acceptance of the Z/H path and the selected Z index.
- The code drops a lepton if only an alternative path reaches H/Z. If multiple paths reach different Z bosons, it accepts one without checking the others.
- Without mother counts or indices in the saved ROOT file, we could not check whether these 101 events contained multiple mothers or whether a complete traversal would change the labels.

## 3. Risks of counting Z status copies separately

- The code uses the raw collection index of the first PDG 23. It does not canonicalise Z→Z copy chains or inspect Z status or daughters.
- Lepton branches could attach to different copies in the same lineage and appear to come from distinct Z bosons. The original code made no comparison after collapsing copies.
- All 101 same-flavour events, including 42/42 mismatches, had `Z=8,9` and `H=6`, with each Z index appearing twice. This is consistent with two Z bosons. Without the PDG IDs, status and mother relations for indices 8 and 9, the pattern cannot distinguish independent Higgs daughters from status copies.
- Requiring two Z indices with two leptons each reuses the mother(0) indices and offers no independent check for copy misidentification.

## 4. Is there a unique physical answer for 4e/4mu?

Identical final-state leptons are quantum mechanically indistinguishable. In general we cannot separate the amplitudes and interference associated with different OSSF pairings. A generator may retain one history for computation and shower bookkeeping without making that history uniquely observable. This limitation (C) applies to all 101 events. Attributing a specific mismatch to interference or non-unique history would require generator settings, the full event graph and ideally matrix-element information. Those inputs were absent here.

## 5. What the original files show for the top ten mismatches

All ten events assigned two leptons each to Z indices 8 and 9 and all four to Higgs index 6. The legacy pairing depends solely on the index match. Both masses lie far from 91.2 GeV, while the alternative pairing has a mass near 91.2 GeV and wins under the mass rule. Missing mother edges and Z records prevent reconstructing why indices 8 and 9 were assigned.

| event | ch | legacy truth pairs | chosen pairs | truth masses [GeV] | chosen masses [GeV] | gap [GeV] |
|---:|---|---|---|---:|---:|---:|
| 184556 | 4mu | 0-1|2-3 | 0-3|1-2 | 14.45, 11.31 | 91.50, 30.73 | 76.46 |
| 183014 | 4mu | 0-2|1-3 | 0-1|2-3 | 14.98, 7.01 | 90.90, 30.63 | 75.91 |
| 180935 | 4e | 0-1|2-3 | 0-3|1-2 | 23.09, 17.64 | 91.67, 26.18 | 67.64 |
| 184560 | 4mu | 0-3|1-2 | 0-1|2-3 | 23.59, 14.80 | 92.23, 24.40 | 66.58 |
| 183078 | 4mu | 0-1|2-3 | 0-3|1-2 | 24.06, 21.08 | 91.80, 29.07 | 66.54 |
| 182271 | 4e | 0-1|2-3 | 0-2|1-3 | 29.10, 28.83 | 90.88, 33.00 | 61.78 |
| 183149 | 4mu | 0-1|2-3 | 0-3|1-2 | 21.88, 13.82 | 83.18, 33.72 | 61.30 |
| 181065 | 4mu | 0-1|2-3 | 0-3|1-2 | 38.67, 19.69 | 90.59, 28.31 | 51.92 |
| 181013 | 4mu | 0-3|1-2 | 0-1|2-3 | 39.05, 10.55 | 90.91, 22.97 | 51.86 |
| 183147 | 4mu | 0-1|2-3 | 0-3|1-2 | 31.18, 29.05 | 99.56, 33.88 | 51.66 |

### Checks for reco–gen assignment problems

- All 42 mismatches had four distinct generator indices. Inconsistent reconstructed charge and generator PDG sign occurred in 0/42 events and index uniqueness failed in 0/42. Maximum matching DeltaR was 0.01294 (cut 0.1).
- The stored fields provide no evidence that gross reco–gen misassignment explains the 42 cases. The greedy algorithm and its omission of charge still merit review.

## Ancestry information available at this stage

| Field | Available | Notes |
|---|---|---|
| Four reconstructed leptons | Yes | pT, eta, phi, mass and charge |
| Matched generator lepton index/PDG | Yes | Index and PDG ID only |
| All mothers per lepton | No | Missing mother edges |
| All Z/H ancestors | No | Only the first Z and subsequent Higgs indices from mother(0) |
| Particle status and status flags | No | Missing output branch |
| Generator lepton/Z/H four-momenta | No | Missing output branch |
| Momentum balance between a Z and all direct daughters | No | Missing Z, daughter graph and generator four-momenta |
| Comparing mother(0) with all-mother labels | No | Missing alternative mother edges |

The 76,418-byte ROOT file contained only `truthLeptons` with 15 branches and `eventSummary` with seven. The job streamed the remote AODSIM file via XRootD without a local copy.

## Initial exclusive classification

| Class | Count | Basis |
|---|---:|---|
| A. Physical error of the rule | 0 confirmed | Label validity unverified |
| B. Label issue from mother(0) or status copies | 0 confirmed | Possible in code, no event graph to test actual occurrence |
| C. No unique physical answer | 0 assigned | Conceptual limitation for all 101, unconfirmed as the primary cause of each mismatch |
| D. Insufficient information | 42 | Missing ancestry graph, status or four-momenta |

The table gives mutually exclusive assignments. The overlapping flags were B still possible in 42 and C applicable to 42.

## Proposed follow-up at the time of this audit

Keep Stage 4T unchanged and use a separate analyzer.

1. Start with the ten fixed EventIDs. Traverse all mothers from each matched generator lepton by breadth-first or depth-first search, saving all reachable particles and edges.
2. For each relevant lepton, Z, Higgs and direct daughter, store index, PDG ID, status, available status flags, px/py/pz/E/mass and all mother/daughter indices. Explicitly flag unavailable status information if CMSSW 5.3.32 lacks the API.
3. Compare the legacy mother(0), all-mother and canonical lineage labels after collapsing connected Z→Z copies. Flag ambiguous paths instead of selecting one silently.
4. Compare each Z four-momentum with the sum over **all direct daughters**. Final-state radiation can invalidate a lepton-only sum. The later canary also checked for parallel status copies that would otherwise cause double counting.
5. Review the graphs and label changes for the ten events before a separately authorised extension to 42 fixed EventIDs. Defer reassessment of agreement until that audit is complete.

### Time and storage estimates

- Observed durations were 1 min 31.26 s for 100 events and 1 min 10.53 s for 1,000 events, dominated by variation in start-up and file opening. Peak RSS was about 395 MB.
- A ten-event canary in the first 1,000 events of the same remote file was expected to take 1–2 min, use 0.4–0.6 GB RSS and produce less than 10 MB of output and logs.
- The estimate for the 42 fixed EventIDs over the same range was 1–3 min, 0.4–0.6 GB RSS and less than 20 MB of output and logs.
- The logs gave no XRootD received-byte counts. The plan called for measurement in the canary and required no full AODSIM download.

This was a proposal at this stage. The initial audit required no CMSSW reprocessing, remote connection or download.

## Integrity checks

- Same-flavour events with Z=8,9 and H=6 numbered 101/101.
- analyzer SHA-256: `E5AB94158DDBD6AB2819DC42F92FF4DC75A750AC917DB4FAC2821626D668F841`.
- postprocessor SHA-256: `A750A00F57AEE104663781C9069627EF4E5C37793C92E63AFEFD98DA43D944DA`.
- manifest.json and artifact_sha256.txt recorded hashes for the inputs, source and derived files.
