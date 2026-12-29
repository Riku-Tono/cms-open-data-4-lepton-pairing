# Two events where the two mass-based pairing rules disagree

## Scope

- Existing fixed 101 same-flavour events only; no new generation or CMS processing.
- These are the only 2/101 events where the on-shell-Z rule and the symmetric-propagator rule select different pairings.
- They are not the same category as the two `near_tie` events: event `181002` is `near_tie`, while event `182172` is `rule_dependent`.

## Event-level values

| event | option | pairing | mZ1, mZ2 [GeV] | mean pair DeltaR | selected by |
|---:|---|---|---:|---:|---|
| 181002 | A | `0-1|2-3` | 69.92, 46.95 | 2.504 | symmetric propagator; generator record |
| 181002 | B | `0-3|1-2` | 70.84, 29.13 | 2.138 | on-shell Z; compact DeltaR |
| 182172 | A | `0-2|1-3` | 49.86, 40.20 | 1.878 | symmetric propagator; compact DeltaR |
| 182172 | B | `0-3|1-2` | 53.30, 32.20 | 2.067 | on-shell Z; generator record |

## What makes them boundary cases

### Event 181002

- The two Z1 distances differ by only 0.915 GeV.
- The on-shell-Z rule gains 0.915 GeV on Z1 by choosing option B, but option B lowers Z2 from 46.95 to 29.13 GeV.
- The continuous weight scan flips at `w = 0.980285`, very close to the Z1-only endpoint `w=1`.
- This is a genuine near-tie under the fixed 1 GeV Z1-distance definition.

### Event 182172

- The two Z1 distances differ by 3.441 GeV, so it is not a near-tie under the fixed definition.
- The on-shell-Z rule chooses option B because its Z1 is closer to 91.2 GeV.
- The symmetric-propagator and compact-DeltaR rules choose option A because it has the higher Z2 mass and smaller mean within-pair DeltaR.
- The continuous scan flips at `w = 0.763425`; this is a rule-dependent event rather than an almost-equal Z1 choice.

## Corrections to avoid

- Neither event has two Z candidates both near 91 GeV. With m(4l) near 125 GeV, two simultaneous 91 GeV candidates are kinematically impossible.
- The trade-off is instead: make Z1 slightly closer to 91.2 GeV, or retain a higher Z2 mass and sometimes a more compact angular pairing.
- The two events split their generator-record agreement: the symmetric-propagator rule agrees for event 181002, while the on-shell-Z rule agrees for event 182172. They do not establish that either rule is superior.
- This fixed signal-MC audit did not calculate a systematic uncertainty, a background tail, a matrix element, or interference. Those effects must not be claimed as measured here.
- The fact that the two mass rules agree on 99/101 shows robustness only between those two mass heuristics. The compact-DeltaR rule agrees with each mass rule on only 23/101.

## Interpretation

These two events are useful as concrete rule-design boundary examples. They show exactly where two explainable mass heuristics encode different preferences. They do not identify a unique physical pairing, and generator bookkeeping is not treated as the unique observable truth for identical-flavour final states.
