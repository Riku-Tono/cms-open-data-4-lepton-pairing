# Pairing-rule weight scan in 101 events

## Conclusion

- Stable in 65/101 events.
- Rule-dependent in 34/101 events.
- Near ties in 2/101 events (Z1 distance gap at most 1 GeV at w=1).
- The scan contained 35 flip points. Near ties take classification priority, so this count can differ from the rule-dependent count.

## Fixed sensitivity test

For each pairing, define `d1=|mZ1-91.2|` and `d2=|mZ2-91.2|`.
Choose the pairing that minimises `C(w)=w*d1^2+(1-w)*d2^2` at 501 values of w from 0.50 to 1.00 in steps of 0.001.
At w=0.50 both Z candidates receive equal weight. At w=1.00 only the original Z1 distance matters. This simplified test represents neither an official CMS rule nor a matrix element.
Multiplying the entire score by a positive constant preserves ranks. Adjusting the relative Z1/Z2 weights gives a simple test in which the ranking can change.

## Classes in priority order

1. Near tie if the two Z1 distances differ by at most 1 GeV at w=1.
2. Rule-dependent if the event is outside the near-tie class and has an analytic flip point in 0.50 ≤ w ≤ 1.00.
3. Stable otherwise.

## Results

- Across all flip points, min=0.5047, median=0.6595, max=0.9803.
- Agreement with the generator record was 54/101 at w=0.50 and 59/101 at w=1.00.
- The scan reached a maximum of 60/101. This post hoc peak on the same events does not validate performance.

## Examples

- Stable event 1:611:183014.
- Rule-dependent event 1:604:181083.
- Near-tie event 1:604:181079.

## Limits of interpretation

The generator stores one pairing for bookkeeping. It may have no unique observable counterpart for 4e/4mu.
This scan measures sensitivity to the rule. It omits matrix elements, interference and signal sensitivity.
Stability does not establish physical correctness and a flip does not establish error.
