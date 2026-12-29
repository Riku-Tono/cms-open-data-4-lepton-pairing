# Stage C two-event comparison

## 1. Computational integrity

- Execution integrity: **PASS**
- Exact-score evaluations: **0**
- Pairing-score calls: **0**
- Prediction semantic reads: **1**
- Target semantic reads: **1**
- Deterministic comparison repeat: **exact match**

Computational PASS indicates that the fixed SHA, isolation, cross-stage, and deterministic-calculation rules were satisfied. It is not a scientific accuracy verdict.

## 2. Fixed two-event results

| event | channel | epsilon_quad | epsilon_quad_percent | linear_abs_error | quadratic_abs_error | improvement |
|---|---|---:|---:|---:|---:|---|
| 1:120:35923 | 4e | 0.00364254613895 | 0.364254613895 | 0.306491861967 | 0.0173463400231 | IMPROVED |
| 1:120:35961 | 4mu | 7.6335855699e-05 | 0.0076335855699 | 0.0227683957454 | 0.000342525254638 | IMPROVED |

## 3. Measured facts

The primary results are the two event-level signed relative errors shown above.
Quadratic absolute error was smaller than linear absolute error in 2 of 2 fixed events.
Quadratic overpredictions: 2; underpredictions: 0.

## 4. Limited interpretation

In these two preregistered events, the quadratic prediction showed the recorded signed relative error against the exact-ray target.
This is a descriptive prospective pilot restricted to the two fixed events.

## 5. Excluded claims

No population accuracy, generalization performance, universal curvature law, discovery, external validation, correlation, trend, or success-probability estimate is claimed.
