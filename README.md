# Toy decay identifiability → CMS Open Data 4‑lepton pairing audit

*This README was assembled by an independent technical editor/auditor from the attached
artifacts only. No external numbers were added. Where the saved artifacts cannot decide a
question, this is stated as "undetermined in this artifact set" rather than guessed.*

---

## Bottom line

This is a two‑part research record. **Stages 1–3** are a purely *artificial* (toy) study of when
the decay history `X→Y1Y2→4 particles` becomes indistinguishable from a direct 4‑body decay — no
real particles, no experimental sensitivity. **Stage 4** applies the same *closest‑to‑Z* pairing
heuristic to CMS 2012 Open Data. The central Stage‑4 finding is that on 101 same‑flavour (4e/4mu)
simulated events, the closest‑to‑Z rule agrees with the **generator internal bookkeeping record**
on **59/101 (58.4%)** and disagrees on **42/101** — and the 95% interval on that point estimate
still contains chance (0.5). We do **not** call 58.4% a "physical accuracy": for identical‑flavour
4‑lepton final states the generator history is *one* internal bookkeeping choice, not the unique
observable past. Real‑data pieces (a 26‑candidate 4‑lepton look, a Z‑peak sanity check, a light
strictening of four 120–130 GeV candidates) are **plumbing and sanity checks, not a Higgs
measurement**.

---

## 1. Research question

Two nested questions.

1. *Toy (Stages 1–3):* Under a controllable artificial generator + detector, at what resonance
   width does the sequential‑decay history stop being recoverable — both as an A/B classification
   and as a correct 4‑particle pairing — and *which* pieces of information vanish first?
2. *Open Data (Stage 4):* When the fixed closest‑to‑Z heuristic is applied to CMS simulated
   4‑lepton events, how often does it match the generator ancestry label, and — crucially — is
   that label even a valid ground truth for identical‑flavour final states?

---

## 2. Timeline (Stage 1 → latest audit)

| # | Step | What it did | Source |
|---|---|---|---|
| 1 | **Stage 1** toy | Artificial `X→4p` (A) vs `X→Y1Y2→4p` (B); RAMBO + toy detector; identifiability by width/missing‑rate/etc. | [`artificial_four_particle_decays_README.md`](./project/README.md) |
| 2 | **Stage 2** | Structured‑direct A, relativistic wide‑width B, particle merging, conditional vs domain‑shift, rare‑signal metrics | [`STAGE2_FINAL_REPORT.md`](./project/STAGE2_FINAL_REPORT.md) |
| 3 | **Stage 3** | Order in which decay‑history information is lost as width grows | [`STAGE3_FINAL_REPORT.md`](./project/STAGE3_FINAL_REPORT.md) |
| 4 | **Stage 4 pre‑flight** | CMS Open Data H→ZZ→4l design; fixed selection/weights; quick runner; go/no‑go on TLS/XRootD | [`stage4_cms_open_data_README.md`](./stage4_cms_open_data/README.md) |
| 5 | **Stage 4T truth validation** | Fixed 1,000 AODSIM events; reco pairing vs generator ancestry | [`truth_validation_README.md`](./stage4_cms_open_data/truth_validation/README.md), [`truth_summary.json`](./stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_summary.json) |
| 6 | **Failure atlas (101)** | 59/101 agreement, 42 mismatches characterised | [`FAILURE_ATLAS_REPORT.md`](./failure_atlas_101/FAILURE_ATLAS_REPORT.md), [`events_101.csv`](./failure_atlas_101/events_101.csv) |
| 7 | **Label‑validity audit** | Can the 42 mismatches' generator labels even be trusted? | [`LABEL_VALIDITY_AUDIT.md`](./label_validity_audit_101/LABEL_VALIDITY_AUDIT.md) |
| 8 | **Top‑10 ancestry canary** | Full family trees for the 10 highest‑gap failures | [`TOP10_CANARY_REPORT.md`](./top10_label_canary/TOP10_CANARY_REPORT.md) |
| 9 | **Real data small** | 200k real Run2012B events → 26 4‑lepton candidates | [`cms-real-data-small_REPORT.md`](./cms-real-data-small/REPORT.md), [`summary.json`](./cms-real-data-small/summary.json) |
| 10 | **Z‑peak canary** | Rebuild the known Z peak in ee and mumu | [`z-peak-canary_REPORT.md`](./z-peak-canary/REPORT.md), [`summary.json`](./z-peak-canary/summary.json) |
| 11 | **Strict‑cuts 125 GeV** | Light strictening of the four 120–130 GeV candidates | [`strict-cuts-125gev_REPORT.md`](./strict-cuts-125gev/REPORT.md), [`selected_electrons.csv`](./strict-cuts-125gev/selected_electrons.csv) |
| 12 | **Pairing‑rule strength scan** | Sensitivity of the choice to on‑shell‑Z emphasis w | [`pairing-rule-strength-101_REPORT.md`](./pairing-rule-strength-101/REPORT.md), [`event_classification_101.csv`](./pairing-rule-strength-101/event_classification_101.csv) |
| 13 | **Physical pairing rules** | Agreement among three physically motivated rules | [`physical-pairing-rules-101_REPORT.md`](./physical-pairing-rules-101/REPORT.md), [`rule_agreement_counts.csv`](./physical-pairing-rules-101/rule_agreement_counts.csv) |
| 14 | **Two mass-rule boundary events** | The only 2/101 events where the on-shell-Z and symmetric-propagator rules disagree | [`two-mass-rule-edge-events_REPORT.md`](./two-mass-rule-edge-events/REPORT.md), [`two_events.csv`](./two-mass-rule-edge-events/two_events.csv) |
| 15 | **Pairing-rule geometry (final summary)** | 4×4 rule agreement, four-way vote split, and the mass-rule decision boundary — a visualization of prior results, no new analysis | [`final-pairing-geometry-101_REPORT.md`](./final-pairing-geometry-101/REPORT.md), [`final_pairing_geometry.png`](./final-pairing-geometry-101/final_pairing_geometry.png) |
| 16 | **Minimum observable perturbation audit** | Smallest fixed one-dimensional pT/eta/phi perturbation that flips each rule's choice | [`minimum-observable-perturbation-101_REPORT.md`](./minimum-observable-perturbation-101/REPORT.md), [`event_minimum_perturbations_101.csv`](./minimum-observable-perturbation-101/event_minimum_perturbations_101.csv) |
| 17 | **Fragile-event / candidate-value audit** | Ranking of the least stable events and their candidate pairing values | [`fragile_event_rankings.csv`](./fragile-pairing-events-audit/fragile_event_rankings.csv), [`top10_pairing_candidate_values.csv`](./fragile-pairing-events-audit/top10_pairing_candidate_values.csv) |
| 18 | **Local multivariate boundary audit (4 events)** | 12-dimensional normalized pT+angle boundary distances for four selected events | [`local-multivariate-boundaries-top4_REPORT.md`](./local-multivariate-boundaries-top4/REPORT.md), [`local_boundary_results.csv`](./local-multivariate-boundaries-top4/local_boundary_results.csv) |
| 19 | **Comparison of 181002 and 181079** | Descriptive gradient/geometry comparison of the two most degenerate events | [`comparison-181002-181079_summary.json`](./comparison-181002-181079/summary.json), [`event_level_comparison.csv`](./comparison-181002-181079/event_level_comparison.csv) |
| 20 | **Δm distribution (all 101)** | Distribution of the gap between the two Z1 candidate masses | [`delta-m-distribution-101_REPORT.md`](./delta-m-distribution-101/REPORT.md), [`event_delta_m_101.csv`](./delta-m-distribution-101/event_delta_m_101.csv) |
| 21 | **Δm-bin rule behavior** | Rule agreement and flip behavior by fixed Δm bin | [`delta-m-bin-rule-behavior-101_REPORT.md`](./delta-m-bin-rule-behavior-101/REPORT.md), [`delta_m_bin_rule_behavior.csv`](./delta-m-bin-rule-behavior-101/delta_m_bin_rule_behavior.csv) |
| 22 | **Continuous local-pT boundary geometry (all 101)** | Local linear boundary distance in fractional-pT coordinates and its relation to Δm | [`delta-m-local-pt-boundary-101_REPORT.md`](./delta-m-local-pt-boundary-101/REPORT.md), [`event_local_pt_boundary_101.csv`](./delta-m-local-pt-boundary-101/event_local_pt_boundary_101.csv), [`structural_correlations.csv`](./delta-m-local-pt-boundary-101/structural_correlations.csv) |
| 23 | **Analytic fractional-pT gradient audit** | Closed-form explanation of the local on-shell score-difference gradient for all fixed 101 events, with a finite-difference cross-check and an independent stored-lepton-mass exact-derivative check; **fractional-pT coordinates, η and φ fixed, active Z1 pair fixed** | [`analytic-gradient-audit-101_REPORT.md`](./analytic-gradient-audit-101/REPORT.md), [`DERIVATION.md`](./analytic-gradient-audit-101/DERIVATION.md), [`analytic_vs_finite_difference_101.csv`](./analytic-gradient-audit-101/analytic_vs_finite_difference_101.csv), [`summary.json`](./analytic-gradient-audit-101/summary.json) |

---

## 3. Data, fixed ranges, event counts

| Piece | Data | Fixed scope | Events |
|---|---|---|---|
| Stages 1–3 | **Artificial** RAMBO / toy amplitude — no real particles | seed 20260802 etc.; `mX=500`, `mY=150` | 50,000/hyp (Stage 1); 1,680,000 total (Stage 3) |
| Stage 4T truth | CMS Open Data **AODSIM** `SMHiggsToZZTo4L_M‑125` (record 9356) | exactly 1,000 input events, `DeltaR<0.1` reco–gen match | 1,000 → 200 four‑lepton → **101** same‑flavour |
| Real data small | **Run2012B** reduced NanoAOD (already‑processed quick outputs) | 200,000 previously‑processed events; 0 new downloads | 26 candidates; **4** in 120–130 GeV |
| Z‑peak canary | **Run2012B** real data | 2 files × 4 strata × 5,000 = **40,000** fixed events | 4,191 dilepton candidates |
| Strict cuts | same fixed `quick_candidates.csv` (SHA‑256 `D9F9…462D`) | intervals `[0,2,3]`, 75,000 events | the same 4 candidates |

Fixed physics constants used throughout Stage 4: `mZ = 91.2 GeV`, score `S = ((mZ1−91.2)/10)²`,
softmax `T = 1.0`, reco–gen `DeltaR < 0.1` ([`truth_summary.json`](./stage4_cms_open_data/truth_validation/outputs/fixed_1000/truth_summary.json)).

---

## 4. Method and main fixed conditions

- **Toy (1–3):** RAMBO 4‑body (A) vs Källén two‑body sequential (B); identical toy detector
  response; RF/logistic/histogram‑likelihood classifiers; width, missing‑rate, mass‑ratio scans;
  ablations and permutation importance (*predictive dependence, not causal effect*).
- **Stage 4 pairing:** For a 4e/4mu event with 2 positive + 2 negative same‑flavour leptons,
  exactly **2** valid OSSF complete matchings exist (the third uses a same‑sign pair). The fixed
  rule ranks each matching by how close its `mZ1` is to 91.2 GeV. 2e2mu has only 1 OSSF matching
  and is **excluded from the primary accuracy**, reported separately.
- **Generator "truth":** a matching is "generator‑record‑correct" only when both reco pairs join
  leptons carrying the same generator‑Z index and the two pairs come from different Z indices —
  i.e. it follows generator ancestry, *not* proximity to 91.2 GeV.

---

## 5. Main results

### 5a. Toy identifiability (Stages 1–3)

| Quantity | Value | Note |
|---|---|---|
| Stage 1 full RF test AUC (A vs B, no width) | 0.9992 | artificial only, not a discovery |
| Stage 2 conditional AUC at `Γ/m = 0.60` | 0.5189 | drops toward chance at large width |
| Stage 3 "history lost first" | best‑second **gap** collapses first (~196 → ~4.4 by `Γ/m=0.3`) | pairing survives longer than A/B class |
| Stage 3 pairing accuracy at `Γ/m=0.6` (toy) | 0.6831 | still above chance 1/3 |

Classification possibility and history‑pairing possibility are **different information and do not
vanish together** ([`STAGE3_FINAL_REPORT.md`](./project/STAGE3_FINAL_REPORT.md)). All values are
conditioned on the artificial generator/detector; they do **not** show real‑process existence or
discovery sensitivity.

### 5b. Stage 4 — closest‑to‑Z vs generator record (101 events)

| Channel | agree / n | agreement | exact 95% CI | p vs 0.5 |
|---|---:|---:|---:|---:|
| all same‑flavour | **59 / 101** | 0.584 | [0.482, 0.681] | 0.111 |
| 4e | 26 / 42 | 0.619 | [0.456, 0.764] | 0.164 |
| 4mu | 33 / 59 | 0.559 | [0.424, 0.688] | 0.435 |

The 95% interval **includes chance (0.5)**; in this fixed sample this is *not* confirmation that
the rule beats chance. The 42 mismatches are largely events where the generator ancestry label and
the closest‑to‑Z rule *strongly* conflict (in 42/42, the on‑shell‑closer truth pair is still
>20 GeV from 91.2 GeV) — not merely close ties ([`FAILURE_ATLAS_REPORT.md`](./failure_atlas_101/FAILURE_ATLAS_REPORT.md)).

### 5c. Label‑validity audit

The existing saved ROOT stores only `mother(0)`‑derived Z/H indices — **not** mother counts,
statuses, or generator four‑momenta — so from these files alone the 42 labels cannot be confirmed
correct **or** incorrect. Current exclusive primary classification: **D = 42, A = 0, B = 0, C = 0**
(D = undetermined with the saved information) ([`LABEL_VALIDITY_AUDIT.md`](./label_validity_audit_101/LABEL_VALIDITY_AUDIT.md)).
A full‑family‑tree canary on the top‑10 highest‑gap failures found **0/10** label changes under
all‑mother traversal or Z‑copy collapse; those labels were internally consistent, and the canary's
primary class is **C = 10** — internally consistent bookkeeping, but no unique physical pairing for
identical leptons ([`TOP10_CANARY_REPORT.md`](./top10_label_canary/TOP10_CANARY_REPORT.md)).

### 5d. Pairing‑rule strength scan

Weight `w∈[0.5,1.0]` on `C(w)=w·d1²+(1−w)·d2²` (`w=1` = legacy Z1‑only):

| Classification | count |
|---|---:|
| stable | **65 / 101** |
| rule‑dependent | **34 / 101** |
| near‑tie (`≤1 GeV` at `w=1`) | **2 / 101** |
| events with an analytic flip point in `[0.5,1.0]` | **35** |

Agreement with the generator record is 54/101 at `w=0.50` and 59/101 at `w=1.00`; the scan's
**maximum** was 60/101, but that is a *post‑hoc maximum over the same 101 events* and is **not**
advertised as a performance improvement ([`pairing-rule-strength-101_REPORT.md`](./pairing-rule-strength-101/REPORT.md)).

### 5e. Three physically motivated rules

| | on‑shell‑Z | symmetric propagator | compact ΔR |
|---|---:|---:|---:|
| on‑shell‑Z | 101 | **99** | 23 |
| symmetric propagator | 99 | 101 | 23 |
| compact ΔR | 23 | 23 | 101 |

All three agree on **22/101**. Agreement with the generator record: on‑shell‑Z 59/101, symmetric
propagator 59/101, compact ΔR 43/101. These are explainable fixed **heuristics**, not the full
`H→ZZ*→4l` matrix element (the symmetric‑propagator rule is propagator‑only: no phase space,
couplings, spin correlation, or identical‑particle interference) ([`physical-pairing-rules-101_REPORT.md`](./physical-pairing-rules-101/REPORT.md)).

### 5f. Two events where the mass-based rules disagree

The on‑shell‑Z and symmetric‑propagator rules agree on 99/101; the two exceptions are the only
same‑flavour events where they select different pairings. Both are 4e events near m(4l) ≈ 125 GeV,
so **two simultaneous ~91 GeV Z candidates are kinematically impossible** — the disagreement is the
trade‑off between a slightly more on‑shell‑like Z1 and a higher Z2 mass, sometimes with a more
compact angular pairing.

| event | option | pairing | mZ1, mZ2 [GeV] | mean pair ΔR | selected by |
|---|---|---|---:|---:|---|
| `1:604:181002` | A | `0-1\|2-3` | 69.92, 46.95 | 2.504 | symmetric propagator; generator record |
| `1:604:181002` | B | `0-3\|1-2` | 70.84, 29.13 | 2.138 | on‑shell Z; compact ΔR |
| `1:608:182172` | A | `0-2\|1-3` | 49.86, 40.20 | 1.878 | symmetric propagator; compact ΔR |
| `1:608:182172` | B | `0-3\|1-2` | 53.30, 32.20 | 2.067 | on‑shell Z; generator record |

- **`1:604:181002` is a genuine `near_tie`:** the two Z1 distances differ by only 0.915 GeV and the
  continuous weight scan flips at `w = 0.980285`, close to the Z1‑only endpoint. Option B buys
  0.915 GeV on Z1 but drops Z2 from 46.95 to 29.13 GeV.
- **`1:608:182172` is `rule_dependent`, not `near_tie`:** the Z1 distances differ by 3.441 GeV and
  the scan flips at `w = 0.763425`. The on‑shell‑Z rule takes the closer Z1 (option B); the
  symmetric‑propagator and compact‑ΔR rules take the higher Z2 and smaller mean within‑pair ΔR
  (option A).
- The two events **split their generator‑record agreement**: the symmetric‑propagator rule matches
  the record for `181002`, the on‑shell‑Z rule matches it for `182172`. One event each — so they do
  **not** favor either mass rule overall. This is a concrete rule‑design boundary illustration, not
  a measurement: no systematic uncertainty, background tail, matrix element, or interference was
  computed ([`two-mass-rule-edge-events_REPORT.md`](./two-mass-rule-edge-events/REPORT.md)).

### 5g. Pairing-rule geometry (final summary)

A consolidated view of the rule‑comparison results above — a **visualization of prior numbers, not
a new analysis, physical law, or performance gain** ([`final-pairing-geometry-101_REPORT.md`](./final-pairing-geometry-101/REPORT.md)).
The 4×4 agreement matrix reproduces §5b/§5e (generator record vs on‑shell‑Z / symmetric propagator /
compact ΔR = 59 / 59 / 43; the two mass rules agree 99/101; each mass rule agrees with compact ΔR
only 23/101). The one new breakdown is how the four rules vote per event:

| vote split | events |
|---|---:|
| 4‑0 | 12 |
| 3‑1 | 56 |
| 2‑2 | 33 |

Because only **two** valid OSSF pairings exist per event, a four‑way (ABCD) split is impossible.
The decision‑boundary panel places each event in `Δ(d1²)` vs `Δ(d2²)` coordinates (the difference
*between* the two candidate matchings, not a single selected `(mZ1, mZ2)`); a weight‑`w` mass rule
flips across the line `w·Δd1² + (1−w)·Δd2² = 0`, and points are colored by the fixed classification
(stable 65, rule‑dependent 34, near‑tie 2). Rule agreement or disagreement here does **not** mean
physical correctness or error, and the generator record remains an internal reference, not an
observable rule or a unique physical truth.

### 5h. Pairing stability, mass degeneracy, and local boundary geometry

All of the following are **derived analyses of the same fixed 101 events** — no new downloads, no
new CMS processing, no independent validation sample. The perturbations are artificial numerical
stress tests; their widths are **not** CMS detector resolution, calibration, or systematic
uncertainties, and no per-species resolution model was used.

**Fixed one-dimensional perturbation audit.** Search bounds were ±20% for a common pT scale and for
a single lepton's pT, and ±100 mrad for a single lepton's eta or phi. Within these bounds an
on‑shell‑Z flip was found for common pT in **6/101**, one‑lepton pT in **5/101**, one‑lepton eta in
**5/101**, and one‑lepton phi in **3/101** events. These are minima *inside the specified
one‑dimensional families*, not global multidimensional distances, and events with no boundary found
are not asserted to be infinitely far from one
([`minimum-observable-perturbation-101_REPORT.md`](./minimum-observable-perturbation-101/REPORT.md)).

**Rare Δm tail.** With `Δm = |mZ1,A − mZ1,B|` and `relative Δm = Δm / ((mZ1,A + mZ1,B)/2)`, over the
101 events absolute Δm has minimum **0.882 GeV**, median **36.936 GeV**, maximum **77.051 GeV**.

| event | Δm | relative Δm | rank | m4l |
|---|---:|---:|---:|---:|
| `1:604:181079` | 0.882 GeV | 1.236% | 1/101 | 122.897 GeV |
| `1:604:181002` | 0.915 GeV | 1.300% | 2/101 | 126.891 GeV |

The sample is entirely M‑125 Higgs signal MC, so this does **not** show that degeneracy concentrates
near 125 GeV, and events outside 118–130 GeV are **not** an experimental background sideband
([`delta-m-distribution-101_REPORT.md`](./delta-m-distribution-101/REPORT.md)).

**Fixed Δm-bin behavior** (counts, not rates alone — the first bins are tiny):

| Δm bin | n | on-shell single-pT flip within ±20% |
|---|---:|---:|
| <1 GeV | 2 | 2/2 |
| 1–2 GeV | 1 | 1/1 |
| 2–5 GeV | 2 | 2/2 |
| 5–10 GeV | 6 | 0/6 |
| ≥10 GeV | 90 | 0/90 |

All 5 events with Δm < 5 GeV flipped under the one‑lepton‑pT ±20% audit; none of the 96 with
Δm ≥ 5 GeV did. This is **structurally expected**, because Δm is closely related to the on‑shell‑Z
decision margin itself — it is not an independent predictive or discovery result. The 5 GeV split
was **not preregistered** and is not a natural physical threshold; the accompanying tests are
exploratory and unadjusted ([`delta-m-bin-rule-behavior-101_REPORT.md`](./delta-m-bin-rule-behavior-101/REPORT.md)).

**Continuous local-pT boundary.** Using fractional coordinates `u_i = ΔpT_i / pT_i` for the four
leptons and `d_local = g(0) / ‖∇_u g(0)‖₂`, where `g` is the on‑shell score difference between the
unselected and selected matching: **79/101** events have both candidate Z1 masses below 91.2 GeV,
and **22/101** straddle it. For the 79 same‑side events Δm equals the on‑shell score margin
algebraically. Spearman correlations with the local boundary distance:

| subset | metric | ρ |
|---|---|---:|
| all 101 | absolute Δm | 0.8388 |
| all 101 | relative Δm | 0.8996 |
| same-side 79 | absolute Δm | 0.9832 |
| straddling 22 | absolute Δm | 0.8532 |
| 4e (42) / 4mu (59) | absolute Δm | ≈0.834 / ≈0.838 |

This strong correlation is **mainly structural, not an independent validation**: Δm supplies the
numerator for the 79 same‑side events, and the remaining spread comes from event‑specific gradient
norms. For straddling events Δm is *not* the exact score margin, and the actual score margin tracks
the local distance more directly. For the two closest events, `1:604:181079` gives a linear local pT
L2 of **1.748%** (nonlinear boundary 1.748%, rank 1/101) and `1:604:181002` gives **1.838%**
(nonlinear 1.838%, rank 2/101) — linear/nonlinear agreement better than 0.01%. A nonlinear boundary
was confirmed for **16** local candidates inside a per‑lepton ±20% box; the remaining distant linear
extrapolations must **not** be read as exact global minima
([`delta-m-local-pt-boundary-101_REPORT.md`](./delta-m-local-pt-boundary-101/REPORT.md)).

**Four-event multivariate audit — a different coordinate system.** The earlier top‑four audit used
normalized **12‑dimensional** coordinates (pT change ÷ 20%; eta/phi change ÷ 0.1 rad) and let pT and
angles move cooperatively. Its "combined audit distance" and the pT/angle components printed in that
table therefore belong to the **combined pT+angle solution** and are *not* competing values against
the later pT‑only L2 distances. In `local_boundary_results.csv` the **pT‑only** rows for `181079` and
`181002` reproduce the later figures of ≈1.748% and ≈1.838%, while the smaller pT numbers in the
top‑four summary (≈1.577% and ≈1.485%) come with simultaneous angle components
([`local-multivariate-boundaries-top4_REPORT.md`](./local-multivariate-boundaries-top4/REPORT.md)).

**181002 versus 181079.** The two events share the two smallest absolute and relative Δm values
among all 101, the two shortest local on‑shell pT boundary distances, both candidates lying below
91.2 GeV, and m4l near 125 GeV. The saved gradient comparison gives a cosine similarity of about
**0.845** using same‑index bookkeeping labels; because cross‑event lepton indices are not a
permutation‑invariant physical correspondence, this is **descriptive similarity only**, not evidence
that the two events form a physical class
([`comparison-181002-181079_summary.json`](./comparison-181002-181079/summary.json)).

### 5i. Real‑data plumbing

| Check | Result |
|---|---|
| 4‑lepton candidates (200k real events, 0 new downloads) | 27 raw → **26** after fixed stream routing (4e=22, 2e2mu=4) |
| candidates in 120 ≤ m(4l) < 130 GeV | **4** — *not* called Higgs events (no background estimate, no formal electron ID) |
| Z‑peak canary (40,000 fixed events, 4,191 candidates) | ee fit center **91.25 GeV**, mumu **90.79 GeV** vs known 91.2 GeV |
| Light strictening of the four 120–130 GeV candidates | **0 / 4** survive all conditions simultaneously — but *not* by formal electron ID |

**Input‑quality flag:** of the 16 selected electrons in the four candidates, **14 had isolation at
the missing‑value sentinel `−999`** (`isolation_available = False`); the original `isolation < 0.40`
cut passes `−999`, so isolation was effectively inert for these candidates
([`strict-cuts-125gev_REPORT.md`](./strict-cuts-125gev/REPORT.md), verified in `selected_electrons.csv`).

### 5j. Analytic fractional-pT gradient audit

This subsection explains, in closed form, the local gradient of the on-shell score difference used in
§5h, evaluated on **all fixed 101 events**. It is deliberately narrow in scope:

- **fixed 101 events only** (79 both-below, 22 straddling);
- **fractional-pT coordinates** `u_i = ΔpT_i / pT_i`, with **η and φ held fixed**;
- **piecewise-local** analysis with the **active Z1 pair held fixed**;
- **not** a detector-resolution, detector-covariance, or global-boundary analysis
  ([`analytic-gradient-audit-101_REPORT.md`](./analytic-gradient-audit-101/REPORT.md),
  [`DERIVATION.md`](./analytic-gradient-audit-101/DERIVATION.md)).

**Structure.** The two competing active Z1 pairings of an event share **exactly one lepton**. Ordering the
four fractional-pT coordinates as `(shared, other-only, chosen-only, unused)` and writing the two
candidate Z1 masses as `m_a` (the "other" matching) and `m_b` (the "chosen"/selected matching), with
on-shell signs `q_k = sign(m_k − m_Z)`, the massless closed form gives

```
grad g = 1/2 ( q_a m_a − q_b m_b,  q_a m_a,  −q_b m_b,  0 )
```

so the gradient norm follows the **plus-sign** closed form — all three squared terms are **added**:

```
||grad g||^2 = 1/4 [ m_a^2 + m_b^2 + (q_a m_a − q_b m_b)^2 ],   q_k = sign(m_k − m_Z).
```

For the **79 same-side** (both-below) events the shared term is a mass **difference**
(`q_a = q_b`); for the **22 straddling** events it is a mass **sum** (`q_a ≠ q_b`). The two
unique-lepton components (`q_a m_a` and `−q_b m_b`) are always present.

**Which masses enter.** The primary closed form uses the candidate masses `m0_a, m0_b` obtained from
**massless four-vectors**. The derivative computed from the **stored electron/muon rest masses** is kept
**separately as an independent cross-check** against the saved finite difference, not as the primary
formula. The massless form is primary for **interpretability** — only the massless limit collapses to the
clean two-mass expression above — **not for accuracy**: the stored-mass derivative is the more accurate
of the two, matching the saved finite difference to ~1e-8, while the massless form departs from it at the
~1e-3 level (see the error tables below).

**Fixed scope and structural checks** (from
[`summary.json`](./analytic-gradient-audit-101/summary.json) and
[`internal_z1_branch_audit.csv`](./analytic-gradient-audit-101/internal_z1_branch_audit.csv)):

| Check | Value |
|---|---:|
| fixed events | 101 |
| both-below events | 79 |
| straddling events | 22 |
| baseline-selection mismatches | 0 |
| active-Z1-pair changes after switching to the massless model | 0 |
| active-pair `q`-sign changes | 0 |
| exact internal Z1 ties at the origin | 0 |
| active-pair switches in the per-coordinate ±1e-4 finite-difference stencil | 0 |
| max difference: closed-form norm vs norm of the four analytic components | 1.4210854715202004e-14 |

**Exact stored-mass derivative vs saved finite difference** (independent cross-check, 404 components):

| Metric | Value |
|---|---:|
| component RMS absolute error | 2.6443607718971793e-09 |
| component maximum absolute error | 1.923128678527064e-08 |
| maximum event-vector relative error | 4.475563013813169e-10 |

**Massless analytic approximation vs saved finite difference** (404 components):

| Metric | Value |
|---|---:|
| component RMS absolute error | 3.6273790441550404e-04 |
| component maximum absolute error | 2.352876117170055e-03 |
| max component relative error (reference components > 1e-12 only) | 2.3629231766061218e-04 |
| maximum event-vector relative error | 4.16342873822614e-05 |

The stored-mass derivative therefore matches the saved finite difference to ~1e-8 or better, while the
massless approximation departs from it at the ~1e-3 level; the difference between the two is the
finite stored-mass correction, isolated from the numerical finite-difference residual
([`error_metrics.csv`](./analytic-gradient-audit-101/error_metrics.csv)).

**Shared-lepton contribution.** The "shared-component fraction" below is the shared coordinate's share
of the **squared** gradient norm, **not** a fraction of the gradient amplitude
([`component_contribution_summary.csv`](./analytic-gradient-audit-101/component_contribution_summary.csv),
[`side_class_comparison.csv`](./analytic-gradient-audit-101/side_class_comparison.csv)):

| Class | events | mean saved-FD norm | median saved-FD norm | mean shared fraction of squared norm | median shared fraction |
|---|---:|---:|---:|---:|---:|
| same-side / difference | 79 | 49.83110501073093 | 52.330996933004016 | 0.12484488654354996 | 0.10176327590951395 |
| straddling / sum | 22 | 85.74566110595714 | 87.15635311591495 | 0.631631434092001 | 0.6432211204389451 |

*Interpretation (scope-limited):* in these fractional-pT local coordinates, for same-side events the
shared component enters as a mass **difference** and largely cancels, whereas for straddling events it
enters as a mass **sum** and adds; this is why the straddling events carry the larger gradient norms in
this fixed sample. This is a statement about the two active candidate masses and the shared-lepton
topology within the fixed local coordinates only.

**Relation to the §5h same-side correlation.** In the **fully massless same-side model**, `g(0) = Δm`
and `‖∇g‖ = ½√(m_a² + m_b² + Δm²)`, so the local boundary distance reduces exactly to
`d = 2Δm / √(m_a² + m_b² + Δm²)`, using massless masses and the massless Δm. This is an **exact
massless-model reduction**; against the saved **finite-mass** finite-difference distance of §5h it is a
numerically validated **approximation**, not an identity (the saved analysis carries the stored
electron/muon masses). It therefore explains the strong same-side Δm–distance relationship
**structurally**, but does **not** by itself mathematically determine the observed Spearman
**ρ = 0.9832**, because the candidate-mass scale `m_a² + m_b²` also varies across events.

**Worked examples** (from
[`target_examples_181079_181002.csv`](./analytic-gradient-audit-101/target_examples_181079_181002.csv)).
The gradient vectors below are printed in **physical lepton-index order** `(u0, u1, u2, u3)`, **not** the
canonical `(shared, other-only, chosen-only, unused)` order of the formula above; the per-event index
mapping is given with each example.

`1:604:181002` — massless other/chosen masses **69.92313036889585 / 70.83805787655506 GeV**,
`q_other = q_chosen = −1` (shared term is a difference); indices shared=0, other-only=1, chosen-only=3,
unused=2:

- analytic massless gradient `(0.45746375382960025, −34.96156518444793, 0, 35.41902893827753)`
- closed-form norm **49.769749086799806**
- saved finite-difference norm **49.7697452846256**

`1:604:181079` — massless other/chosen masses **70.89208275962014 / 71.77380860949629 GeV**,
`q_other = q_chosen = −1` (shared term is a difference); indices shared=2, other-only=1, chosen-only=3,
unused=0:

- analytic massless gradient `(0, −35.44604137981007, 0.4408629249380738, 35.88690430474814)`
- closed-form norm **50.44289950226834**
- saved finite-difference norm **50.442898286124404**

Both examples above are **4e** events, where the massless approximation is at its best (their
massless-vs-finite-difference vector relative errors are ~8e-8 and ~3e-8). A representative **4μ** event
shows the typical — and worst — massless departure, because the approximation error is driven by the
muon mass:

`1:604:180905` — **4μ**, same-side; massless other/chosen masses **24.621186397148737 /
88.6468016747457 GeV**, `q_other = q_chosen = −1` (difference); indices shared=3, other-only=0,
chosen-only=1, unused=2:

- analytic massless gradient `(−12.310593198574368, 44.32340083737285, 0, 32.012807638798485)`
- closed-form / massless norm **56.044040000787994**
- exact stored-mass norm **56.043052199775374**
- saved finite-difference norm **56.04305220149693**
- massless-vs-finite-difference vector relative error **4.16342873822614e-05** (the sample maximum);
  exact-mass-vs-finite-difference vector relative error **8.9485529764465e-11**

So for this event the exact stored-mass derivative reproduces the saved finite difference to ~1e-10,
while the massless form differs in the fifth significant figure of the norm — the interpretability /
accuracy trade-off made concrete.

**Within-candidate Z1 branch audit.** Within the fixed local region:

- **no event is nondifferentiable at the origin** because of an exact internal Z1 tie (0 origin ties);
- **no active pair changes** in the ±1e-4 coordinate stencil (0 switches);
- the nearest locally estimated internal branch is **event `1:608:182271`, matching `0`**, at a
  **local linear** fractional-pT L2 distance of **0.009527043578052046**.

Across all **202 candidate matchings** the local-linear internal-branch distance spans
**0.9527% to 133.44%** L2, and taking the nearest branch per event spans **0.9527% to 114.87%**. These
are **local linear estimates, not verified radii of validity**, so the large values must **not** be read
as exact branch-free neighborhoods; the 0.9527% minimum is the tightest local region and stays well
outside the ±1e-4 stencil. That figure is a **local linear estimate of the internal branch distance,
not an exact nonlinear branch distance**, and it does not assert that the closed form carries across an
internal Z1 branch ([`internal_z1_branch_audit.csv`](./analytic-gradient-audit-101/internal_z1_branch_audit.csv)).

---

## 6. Figures

| Figure | Shows |
|---|---|
| [`m4l_data_vs_mc.png`](./cms-real-data-small/m4l_data_vs_mc.png) | quick m(4l) real data vs MC, low statistics |
| [`z_peak_ee_mumu.png`](./z-peak-canary/z_peak_ee_mumu.png) | ee/mumu Z peaks vs known 91.2 GeV |
| [`strength_scan_overview.png`](./pairing-rule-strength-101/strength_scan_overview.png) | agreement vs `w`; the scan max 60 is a post‑hoc peak on these 101 events |
| [`representative_examples.png`](./pairing-rule-strength-101/representative_examples.png) | stable / rule‑dependent / near‑tie crossings |
| [`final_pairing_geometry.png`](./final-pairing-geometry-101/final_pairing_geometry.png) | 4×4 rule agreement, four-way vote split (12/56/33), and the mass-rule decision boundary |
| [`minimum_perturbation_stability.png`](./minimum-observable-perturbation-101/minimum_perturbation_stability.png) | minimum fixed one-dimensional perturbation that flips each rule; artificial stress test, not detector resolution |
| [`delta_m_distribution_101.png`](./delta-m-distribution-101/delta_m_distribution_101.png) | Δm distribution over the 101 events, with 181079 and 181002 in the rare low tail |
| [`delta_m_bin_rule_behavior.png`](./delta-m-bin-rule-behavior-101/delta_m_bin_rule_behavior.png) | rule agreement and flip behavior by fixed Δm bin (n = 2, 1, 2, 6, 90) |
| [`delta_m_local_pt_boundary_101.png`](./delta-m-local-pt-boundary-101/delta_m_local_pt_boundary_101.png) | Δm vs local linear pT boundary distance, split by same-side and straddling events |
| [`analytic_gradient_error_distributions.png`](./analytic-gradient-audit-101/analytic_gradient_error_distributions.png) | analytic massless norm vs saved finite-difference norm; component-error distributions; shared-component contribution for same-side vs straddling events; stored-mass correction vs numerical finite-difference residual |

---

## 7. Problems found and corrected wording

Where numbers differ across documents, the *later* audit wins and the change is shown as
"earlier wording → post‑audit wording"; discrepancies are **not** silently merged.

- **"Physical accuracy" → "agreement with the generator internal record."** 59/101 (58.4%) is
  agreement with generator bookkeeping, not a physical correctness rate. For 4e/4mu, generator
  history is one internal bookkeeping choice, **not** the unique observable past.
- **"The rule beats chance" → undetermined.** The 95% CI on 58.4% contains 0.5.
- **"The 42 failures are the rule's real errors" → undetermined (D=42).** The saved ROOT lacks the
  ancestry graph/status/four‑momenta needed to confirm the labels; class A = 0 confirmed.
- **Scan maximum 60/101 → not a performance claim.** It is a post‑hoc maximum over the same events.
- **Stage 3 derived‑table bugs** (a `KeyError` on a mis‑assumed manifest column; inclusion of
  events with <4 objects) were fixed and re‑reconciled to the original seed means (max diff 4.1e‑5)
  ([`STAGE3_FINAL_REPORT.md`](./project/STAGE3_FINAL_REPORT.md)).
- **Stage 4 scope deviation logged:** a canary approved for a 1‑file Higgs‑MC transfer actually
  connected to 4‑file metadata; event arrays/quick analysis were not run and the overrun was
  recorded ([`stage4_cms_open_data_README.md`](./stage4_cms_open_data/README.md)).

---

## 8. Reproduction and main scripts

```powershell
# Stages 1–3 (artificial)
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python run_all.py --quick        # 2,500 events/hyp
python run_all.py                # full: 50,000 events/hyp
python run_stage2.py             # → outputs_stage2/
python run_stage3.py             # → outputs/stage3/
```

- **Stage 4T truth:** run the **100‑event** benchmark first, review ETA, then the fixed
  1,000‑event config; postprocess with `truth_postprocess.py`. The runner refuses any
  `CMSSW_VERSION` other than `CMSSW_5_3_32` ([`truth_validation_README.md`](./stage4_cms_open_data/truth_validation/README.md)).
- **Failure atlas:** `build_failure_atlas.py` regenerates the 101‑event derived analysis.
- **Ancestry canary:** CMSSW `TruthPairingAnalyzer.cc` + all‑mother/Z‑copy audit on 10 fixed EventIDs.
- **Analytic gradient audit:** `run_analytic_gradient_audit.py` is a derived, read‑only audit that pins
  the SHA‑256 of its three fixed input files, checks the 101 / 79 / 22 event counts, and verifies the
  baseline pairing selection before comparing the closed‑form gradient against the saved finite
  difference and the exact stored‑mass derivative ([`analytic-gradient-audit-101/run_analytic_gradient_audit.py`](./analytic-gradient-audit-101/run_analytic_gradient_audit.py)).
- Every artifact folder carries `summary.json` / `manifest.json` / `artifact_sha256.txt` for
  input/output auditing. The fixed real‑data candidate file SHA‑256 is
  `D9F9830F8CBC45AC8A4A60A19D6164070303A4F90EC93A570D568D680C96462D`.

---

## 9. Suggested artifact layout

Relative links above assume this consolidated tree (rename your dated Codex folders to match):

```
.
├── project/
│   ├── README.md                     # Stage 1 (= artificial_four_particle_decays_README.md)
│   ├── STAGE2_FINAL_REPORT.md
│   └── STAGE3_FINAL_REPORT.md
├── stage4_cms_open_data/
│   ├── README.md                     # Stage 4 pre-flight
│   └── truth_validation/
│       ├── README.md
│       └── outputs/fixed_1000/truth_summary.json
├── failure_atlas_101/                # FAILURE_ATLAS_REPORT.md, events_101.csv
├── label_validity_audit_101/         # LABEL_VALIDITY_AUDIT.md
├── top10_label_canary/               # TOP10_CANARY_REPORT.md
├── cms-real-data-small/              # REPORT.md, summary.json, m4l_data_vs_mc.png
├── z-peak-canary/                    # REPORT.md, summary.json, z_peak_ee_mumu.png
├── strict-cuts-125gev/               # REPORT.md, selected_electrons.csv
├── pairing-rule-strength-101/        # REPORT.md, event_classification_101.csv, *.png
├── physical-pairing-rules-101/       # REPORT.md, rule_agreement_counts.csv, rule_definitions.csv
├── two-mass-rule-edge-events/        # REPORT.md, two_events.csv
├── final-pairing-geometry-101/       # REPORT.md, final_pairing_geometry.png
├── minimum-observable-perturbation-101/  # REPORT.md, event_minimum_perturbations_101.csv, *.png
├── fragile-pairing-events-audit/     # fragile_event_rankings.csv, top10_pairing_candidate_values.csv
├── local-multivariate-boundaries-top4/   # REPORT.md, local_boundary_results.csv
├── comparison-181002-181079/         # summary.json, event_level_comparison.csv
├── delta-m-distribution-101/         # REPORT.md, event_delta_m_101.csv, *.png
├── delta-m-bin-rule-behavior-101/    # REPORT.md, delta_m_bin_rule_behavior.csv, *.png
├── delta-m-local-pt-boundary-101/    # REPORT.md, event_local_pt_boundary_101.csv, structural_correlations.csv, *.png
└── analytic-gradient-audit-101/
    ├── REPORT.md
    ├── DERIVATION.md
    ├── analytic_vs_finite_difference_101.csv
    ├── error_metrics.csv
    ├── side_class_comparison.csv
    ├── component_contribution_summary.csv
    ├── internal_z1_branch_audit.csv
    ├── target_examples_181079_181002.csv
    ├── analytic_gradient_error_distributions.png
    ├── analytic_gradient_error_distributions.pdf
    ├── run_analytic_gradient_audit.py
    ├── summary.json
    └── artifact_sha256.txt
```

---

## 10. Limitations

- Stages 1–3 are artificial: constant matrix element or propagator‑only amplitude, isotropic
  angles, no spin/interference/background/pileup. Results condition on this toy generator and
  detector and show neither real‑process existence nor discovery sensitivity.
- No matrix element or interference was computed anywhere. We therefore do **not** claim to have
  "proven interference is the cause" or "found the correct pairing."
- Generator ancestry is MC bookkeeping. For identical‑flavour 4‑lepton final states it can be a
  unique internal record but is **not** guaranteed to be the unique physically observable past.
- The Z‑peak canary guarantees only the basic chain — charge/momentum → invariant mass — not
  4‑electron quality or pairing correctness.
- The three fixed rules are explainable heuristics, not a full `H→ZZ*→4l` matrix element.
- The strength‑scan maximum (60/101) is a post‑hoc maximum over the same 101 events, not an
  improvement.
- The four 120–130 GeV real‑data candidates are **not** Higgs events; background estimation and
  formal electron ID are missing, and 14/16 selected electrons had isolation at the `−999` sentinel.
- 2e2mu is descriptive only (single OSSF matching) and excluded from the primary accuracy.
- The perturbation widths in §5h are artificial numerical stress‑test coordinates, **not** CMS
  detector resolution, electron/muon calibration, or systematic uncertainties; electrons and muons
  received the same dimensionless protocol with no per‑species resolution model.
- The minimum flip perturbations are minima *within* the specified one‑dimensional families
  (±20% pT, ±100 mrad angle), not global multidimensional minimum distances. Events with no boundary
  found inside those bounds are not claimed to have none.
- The all‑101 boundary distances are **local linear** values; only 16 local candidates had a
  nonlinear boundary confirmed inside a per‑lepton ±20% box. Distant linear extrapolations are not
  exact global minimum distances.
- The Δm‑bin tests are exploratory, unadjusted, and rest on small bins (n = 2, 1, 2, 6, 90); the
  5 GeV split was chosen post hoc and is not a natural physical threshold.
- The strong Δm–boundary correlation is largely algebraic: for the 79 same‑side events Δm *is* the
  score‑margin numerator, so this is not independent validation.
- The 181002/181079 gradient cosine (~0.845) uses same‑index bookkeeping labels and is not a
  permutation‑invariant physical correspondence.
- The two‑mass reduction of §5j is **specific to the fractional‑pT metric**. In absolute‑pT
  coordinates or under a detector covariance, per‑lepton kinematics re‑enter through the
  metric/Jacobian, so the closed form does not transfer unchanged.
- The §5j result is **piecewise local** and assumes the **active Z1 pair remains fixed**; it is
  **not** a global minimum‑boundary result.
- The §5j result is **not** a CMS‑resolution or detector‑instability result, and **no independent
  event sample was tested** — all figures come from the same fixed 101 events.

---

## 11. What is worth doing next — and what not to over‑interpret now

**Scientifically valuable next:**

1. **Audit the generator ancestry label before enlarging the sample.** Re‑run the fixed top‑10
   canary approach on all 42 EventIDs: save every mother/daughter edge, status, and four‑momentum;
   emit `mother(0)`, all‑mother, and Z‑copy‑collapsed labels together; flag ambiguity instead of
   forcing one. Re‑evaluate accuracy only *after* the 42‑event label audit completes.
2. Where feasible, bring in matrix‑element / interference weights so that "which pairing is
   physically preferred" becomes answerable rather than assumed.
3. Independent seeds and confidence intervals for the toy scans; parent‑boost, spin correlation,
   background and generator‑systematics extensions.
4. **The analytic local‑boundary denominator is now explained (§5j) — treat that step as done.**
   Within the fractional‑pT metric, `‖∇_u g‖` reduces to the two active candidate masses and the
   shared‑lepton topology, matched to the saved finite difference and to an exact stored‑mass
   derivative. A **detector‑aware distance remains future work**, but should **not** be built from a
   uniform 1–2% smearing. Instead, in order:
   - first verify **which per‑electron and per‑muon uncertainty or covariance quantities are actually
     available** in the fixed 2012 AODSIM representation;
   - treat **electrons and muons separately**;
   - distinguish a **diagonal resolution approximation** from a **covariance‑aware metric**;
   - validate on an **independently fixed sample**;
   - do **not** call a resolution‑weighted distance a measured pairing‑error probability.
   None of these detector‑aware steps has been done here: all §5h/§5j numbers come from the same fixed
   101 events under dimensionless coordinates.

**Do NOT over‑interpret now:** do not report 58.4% as physical accuracy; do not call the 42
mismatches confirmed rule errors; do not treat the scan's 60/101 as an improvement; do not call the
120–130 GeV real‑data candidates Higgs events; do not call any of Stages 1–3 experimental
sensitivity, discovery significance, or a Higgs re‑discovery.

---

## 12. Fact / interpretation / unverified separation

- **Measured facts (in the artifacts):** 59/101 agreement and its exact CI; 42 mismatches with
  their gaps; stable 65 / rule‑dependent 34 / near‑tie 2, 35 flip‑point events; three‑rule agreement
  99/99/23/22; the two mass‑based rules differ on exactly **2/101** (`1:604:181002`, `1:608:182172`),
  of which only `181002` is in the fixed `near_tie` class; the four-rule vote split is 4‑0 = 12,
  3‑1 = 56, 2‑2 = 33 (a four-way split is impossible with two pairings per event); the fixed-sample
  Δm distribution (min 0.882, median 36.936, max 77.051 GeV) with `181079` and `181002` ranked 1st
  and 2nd; the Δm-bin counts 2/1/2/6/90 and their flip counts; the verified local boundary distances
  1.748% and 1.838% with linear/nonlinear agreement better than 0.01%; the Spearman correlations
  0.8388 / 0.8996 / 0.9832 / 0.8532; 26 real candidates, 4 in 120–130 GeV; Z‑peak fit centers 91.25 / 90.79 GeV; 0/4
  survive strict cuts; 14/16 electrons at `−999`; and, for the analytic gradient audit (§5j), the
  closed‑form/analytic‑component norm agreement (max difference 1.42e‑14), the exact stored‑mass
  derivative vs saved finite‑difference agreement (component RMS 2.64e‑09, max 1.92e‑08), the 79 / 22
  difference‑ vs sum‑relation split with its shared‑component squared‑norm fractions (mean 0.1248 /
  0.6316), and the branch‑audit counts (0 origin ties, 0 active‑pair switches in the ±1e‑4 stencil).
- **Interpretation:** the 42 mismatches concentrate where ancestry and closest‑to‑Z strongly
  conflict; classification and pairing information are distinct in the toy study; Δm is a compact
  indicator of an event's proximity to the on‑shell mass‑rule decision boundary; and, within
  fractional‑pT local coordinates, the local‑boundary denominator is explained by the two active
  candidate masses and their shared‑lepton topology (§5j).
- **Structural qualification:** much of the Δm–boundary correlation is algebraically expected rather
  than discovered — for the 79 same‑side events Δm *is* the score‑margin numerator, and the flip
  behavior across the Δm bins follows from the same relation. The 5 GeV bin split was post hoc, the
  tests are unadjusted, and the smallest bins hold 2, 1, and 2 events.
- **Unverified / undetermined in this artifact set:** whether the 42 generator labels are correct
  (D=42); whether the rule truly beats chance; whether interference causes any specific failure;
  detector‑level instability (the perturbations are artificial, not resolution models); physical
  pairing correctness; generalization to any independent sample; background behavior; a full
  matrix‑element treatment; the real XRootD byte totals for several jobs (no reliable counter in the logs);
  and — for the analytic gradient audit specifically — detector‑level instability, any detector‑aware
  ranking, the global (non‑local) boundary distance, generalization to an independently fixed sample,
  and physical pairing correctness. The §5j closed form is a coordinate‑dependent statement inside the
  fractional‑pT metric with the active Z1 pair fixed, not a coordinate‑independent geometry.
