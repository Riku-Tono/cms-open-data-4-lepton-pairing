# PREPARATION AMENDMENT 01

## Scope

This amendment creates a new derived preparation directory and leaves the prior prospective directory and its SHA-fixed files unchanged.

## Pre-execution record

- Stage P executed: **no**
- Exact-score evaluations: **0**
- Targets generated: **0**
- Result files generated: **0**
- Candidate change: **none**
- Candidate order change: **none**
- Step-size change: **none** (`h=0.25`, `h/2=0.125`)
- Scientific analysis-rule change: **none**
- Approval artifact created: **no**
- README changed: **no**

The fixed candidates remain `1:120:35923` (4e) and `1:120:35961` (4mu), in that order.

## Reason for amendment

The old Stage P runner reached exact-ray code through an indirect runtime import. That behavior conflicted with the contract prohibition on semantic parsing of exact-ray code during Stage P, even though Stage P itself had not yet been run.

Old runner SHA-256, recorded for provenance only:

`99D890BB5CD61691DE98B3E249589E7DA654052DAC25AA6F7156BEC7E5BA23A0`

The old runner is not a runtime dependency and is not loaded, compiled, executed, or read by the v2 Stage P runtime.

## Timing and interpretation

This is an implementation-isolation correction made before opening or generating any target artifact. It changes neither candidates nor scientific analysis rules. It only replaces the nonconforming runtime import chain with a local target-free scoring kernel and adds static evidence for the zero target semantic-parse claim.
