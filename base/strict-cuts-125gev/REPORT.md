# Sensitivity of four candidates near 125 GeV to modestly tighter cuts

**None of the four candidates passed the combined selection.** The isolation
field alone disqualifies all four because each record lacks at least one valid
value. The value −999 marks missing isolation for 14 of 16 selected electrons.
The original `isolation < 0.40` check accepted these missing values.

| m(4e) [GeV] | Valid isolation <0.30 | All electron pT >8 GeV | All pair ΔR >0.10 | Tighter Z windows | Combined |
|---:|---|---|---|---|---|
| 127.33 | Fail | Fail | Pass | Pass | Fail |
| 124.67 | Fail | Fail | Pass | Pass | Fail |
| 122.22 | Fail | Fail | Fail | Pass | Fail |
| 121.74 | Fail | Pass | Fail | Pass | Fail |

## Fixed changes

- Isolation changed from <0.40 to `0 ≤ isolation < 0.30`.
- The minimum electron pT changed from >7 GeV to >8 GeV, keeping the two leading thresholds at >20 and >10 GeV.
- The separation required for every electron pair increased from ΔR > 0.02 to > 0.10.
- The Z windows changed from `40 < mZ1 < 120` and `12 < mZ2 < 120` to `50 < mZ1 < 106` and `15 < mZ2 < 120` GeV.
- The combined test applied all four changes and required `120 ≤ m(4e) < 130 GeV`.

This sensitivity test cannot replace formal CMS electron identification. Passing
a cut does not establish a Higgs signal, and failing does not establish background.
The reduced files cannot test electron identification, rejection of photon
conversions or trigger matching.

## Inputs and reproducibility

The saved run read fixed intervals 0, 2 and 3, covering 75,000 events. HTTP
range requests totalled 20,916,764 bytes. The original run used HTTPS with
certificate verification disabled. Its event comparison recovered all four
run/lumi/event identifiers and reproduced the saved m4l masses within 1e-9 GeV.
The missing-isolation correction used the saved [electron table](selected_electrons.csv)
deterministically. The [current script](audit_125gev_stricter.py) retains
standard TLS verification for future reads.

The SHA-256 of `quick_candidates.csv` was
`D9F9830F8CBC45AC8A4A60A19D6164070303A4F90EC93A570D568D680C96462D`.
