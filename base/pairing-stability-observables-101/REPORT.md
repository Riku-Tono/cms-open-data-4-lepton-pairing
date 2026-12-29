# Sensitivity to the pairing rule and event-level stability in four-lepton events

## Conclusion

- We recovered the classifications for 101 simulated events, with 65 stable, 34 rule-dependent and 2 near ties.
- For each event, `selection_entropy` measures changes across the rule family (0 for a constant selection and 1 for a flip at the midpoint).
- A fixed logistic regression used separate kinematic variables to identify the 36 non-stable events, excluding pair masses, flip points and score differences used in defining the labels. Repeated out-of-fold ROC AUC was 0.462, balanced accuracy was 0.482 and the Brier score was 0.265.
- The strongest exploratory single-variable separation came from `minimum all-pair DeltaR` with AUC 0.574 (bootstrap 95% interval [0.457, 0.680], BH q=0.975). This search used the same 101 events and lacks independent validation.

## Avoiding circular prediction

`analytic_flip_weight`, Z1/Z2 mass differences, C(w) and the best–second gap enter the stability labels directly. We excluded them to prevent recalculating the target from model inputs.

The model used only the following fixed inputs.

- m(4l)
- pT(4l)
- Minimum lepton pT
- Maximum |eta|
- Minimum DeltaR over all lepton pairs
- Channel (4e/4mu)

We repeated stratified five-fold cross-validation 20 times, predicting each event 20 times on folds excluded from training. We fixed the 0.5 threshold and model settings before viewing results and performed no model selection or hyperparameter search.

## Application to collision data for reference

We applied the same formula to the 22 existing Run2012B 4e records with two OSSF pairings.

- Stable, 14
- Rule-dependent, 5
- Near ties, 3

The 22 records contain missing electron isolation values and lack formal electron identification. These counts describe the sensitivity of the saved kinematic records to the rule. They cannot estimate a fraction of validated physics candidates. Four 2e2mu records were excluded because only one complete OSSF matching is available.

## Interpretation

`selection_entropy` measures changes in selection over w in [0.5,1]. It has no probability-of-correctness interpretation. Stability cannot establish physical correctness, and instability cannot identify background. The primary evaluation used no generator ancestry.

## Scope

- No new downloads
- No new CMS event processing
- 101 existing simulated events with two pairings each
- 22 existing 4e records from data for reference
- Source artifacts unchanged and input SHA-256 values verified
