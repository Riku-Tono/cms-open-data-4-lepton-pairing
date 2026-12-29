# Pairing-rule geometry in 101 events

## Scope

- The analysis reuses the fixed 101 same-flavour events without further downloads, CMS processing or random draws.
- Every event admits two complete OSSF pairings.
- The generator record serves as an internal reference. It cannot establish a unique observable history.

## 1. Agreement counts for four choices

| | Generator record | On-shell Z | Symmetric propagator | Compact DeltaR |
|---|---:|---:|---:|---:|
| Generator record | 101 | 59 | 59 | 43 |
| On-shell Z | 59 | 101 | 99 | 23 |
| Symmetric propagator | 59 | 99 | 101 | 23 |
| Compact DeltaR | 43 | 23 | 23 | 101 |

The two mass rules agree in 99/101 events. Each agrees with Compact DeltaR in 23/101.

## 2. Four-way vote split

| vote split | events |
|---|---:|
| 4-0 | 12 |
| 3-1 | 56 |
| 2-2 | 33 |

The two available pairings preclude four distinct choices (ABCD).

## 3. Decision boundaries

For matchings 0 and 1, set `x=Delta(d1^2)` and `y=Delta(d2^2)`.
The mass rule with weight w changes selection across `w*x+(1-w)*y=0`.
These coordinates show differences between the candidates directly. A single selected (mZ1,mZ2) point would omit the alternative.
Colours show the fixed classes of 65 stable, 34 rule-dependent and 2 near-tie events.

## Interpretation

- Panels A and B summarise existing choices. They imply no new physical law or performance gain.
- Panel C expresses the existing weight scan as decision boundaries.
- Agreement and disagreement between rules do not establish physical correctness or error.
- This analysis omitted matrix elements, interference, detector systematics and background distributions.
- A subsequent perturbation audit can use these files as input. This run ended before that step.
