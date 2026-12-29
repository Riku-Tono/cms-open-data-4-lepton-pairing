# Channel-separated pT projection and missing-electron sensitivity

## Findings

- Using only official stored values gave 91 complete cases. We summarized the 59 4μ and 32 4e events separately.
- We substituted values for the 10 missing electron errors only under four explicit alternative models. These substitutions do not recover official uncertainties.
- We reproduced all four usable events from the five-event check within the prescribed tolerance. Event 181079 remained outside the official complete cases.

## Official complete cases by channel

| channel | n | z min | z median | z max | z<1 | z<2 | max linear-Gaussian flip |
|---|---:|---:|---:|---:|---:|---:|---:|
| 4e | 32 | 0.772356 | 18.189 | 74.517 | 1 | 1 | 0.219952 |
| 4mu | 59 | 1.60784 | 35.4552 | 111.123 | 0 | 1 | 0.0539351 |

## Alternative models

- `ecal_relative`: sigma_u = correctedEcalEnergyError / correctedEcalEnergy
- `gsf_relative`: sigma_u = GSF-track covariance projected to fractional pT
- `inverse_variance_independent`: sigma_u = 1/sqrt(1/sigma_ecal^2 + 1/sigma_gsf^2); independence proxy
- `quadrature_conservative`: sigma_u = sqrt(sigma_ecal^2 + sigma_gsf^2); conservative proxy

All four sensitivity models replace only the 10 missing electron errors. Inputs for the other 394 leptons remain unchanged.

## Limitations

- The local linear Gaussian model projects pT alone, fixes eta and phi, and sets covariance between leptons to zero.
- The alternative models cannot recover the official PF-combination error.
- The model flip probability does not measure the physical rate of incorrect pairing.
- A separate audit covers independent-sample validation.
