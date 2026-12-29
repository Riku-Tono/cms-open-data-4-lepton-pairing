# Execution audit

The scientific scope stayed fixed at the three authorized EventIDs and no additional `cmsRun` was used.
However, the session did not comply with the authorized total exact-score cap.

Recorded calculation attempts:

1. ROOT-to-pandas input attempt: failed before any score evaluation (`0`).
2. Fixed-condition numerical attempt: pT gates and the 4e calculation completed; the 4mu calculation
   hit the fixed optimizer cap and exposed an NA-recording implementation error (`740` score evaluations).
3. Corrected NA-recording job with two deterministic passes: `1480` score evaluations.
4. Two-pass regeneration after REPORT-only presentation changes: `1480` score evaluations.

Cumulative estimate: `740 + 1480 + 1480 = 3700`, exceeding the authorized cap of about `1494`.
The wall-clock cap was not exceeded, no numerical tolerance or per-event optimizer cap was relaxed,
and no value from the aborted attempt was promoted. Nevertheless, the cumulative score-count condition
was violated and the output must be labelled `partial_score_cap_violation`.
