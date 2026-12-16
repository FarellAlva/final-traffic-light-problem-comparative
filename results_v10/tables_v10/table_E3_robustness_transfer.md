### Table E3 — Cross-Session Transfer (E3a) and Synthetic ±15% Perturbation Robustness (E3b)

*Cross-session transfer between Morning (11:00) and Midday (12:00) sessions (100 test seeds) and synthetic ±15% per-arm saturation/arrival perturbation robustness across 50 unseen perturbed Hard scenarios (N=30 runs, 3,000 sims/run).*

| Scenario | Method | Regime/Risk | Mean J_eq (s) | 95% CI (s) | CVaR_85 / P90 (s) | Degrad. vs Ref (%) | vs Webster-1D / Rob-Web HL (%) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| E3a Morning→Midday | Webster_Clamped | Transfer | 36.37 | [35.38, 37.37] | P90=42.45 | +7.48% | — | Baseline |
| E3a Morning→Midday | Webster_1D | Transfer | 35.15 | [34.33, 36.03] | P90=39.79 | +3.85% | 0.00% | Baseline |
| E3a Morning→Midday | NelderMead_WebWarm | Transfer | 36.52±1.02 | [36.18, 36.89] | P90=41.73 | +7.90% | +3.96% | MINOR_LEAD_Webster_1D_transfer+EQUIV |
| E3a Morning→Midday | PSO | Transfer | 39.40±4.68 | [37.80, 41.07] | P90=45.25 | +16.44% | +12.95% | WIN_Webster_1D_transfer |
| E3a Morning→Midday | ABC | Transfer | 39.23±3.42 | [38.04, 40.45] | P90=44.91 | +15.93% | +9.91% | WIN_Webster_1D_transfer |
| E3a Morning→Midday | DE | Transfer | 38.57±4.15 | [37.21, 40.16] | P90=44.12 | +13.97% | +6.27% | WIN_Webster_1D_transfer |
| E3a Morning→Midday | Hybrid_v9 | Transfer | 38.93±4.50 | [37.39, 40.52] | P90=44.80 | +15.04% | +9.06% | WIN_Webster_1D_transfer |
| E3a Morning→Midday | Hybrid_Tuned | Transfer | 38.12±3.70 | [36.86, 39.48] | P90=43.72 | +12.63% | +5.39% | WIN_Webster_1D_transfer |
| E3a Morning→Midday | CMA_ES | Transfer | 40.02±4.58 | [38.47, 41.56] | P90=46.44 | +18.26% | +13.35% | WIN_Webster_1D_transfer |
| E3a Midday→Morning | Webster_Clamped | Transfer | 40.10 | [38.72, 41.62] | P90=46.87 | +6.99% | — | Baseline |
| E3a Midday→Morning | Webster_1D | Transfer | 41.34 | [40.00, 42.71] | P90=49.83 | +10.30% | 0.00% | Baseline |
| E3a Midday→Morning | NelderMead_WebWarm | Transfer | 40.41±2.60 | [39.55, 41.37] | P90=48.02 | +7.82% | -2.62% | EQUIVALENT |
| E3a Midday→Morning | PSO | Transfer | 42.02±4.03 | [40.59, 43.53] | P90=50.13 | +12.10% | +1.45% | EQUIVALENT |
| E3a Midday→Morning | ABC | Transfer | 44.34±5.81 | [42.49, 46.58] | P90=52.34 | +18.30% | +4.52% | INCONCLUSIVE |
| E3a Midday→Morning | DE | Transfer | 41.79±3.50 | [40.61, 43.13] | P90=50.06 | +11.49% | +0.45% | EQUIVALENT |
| E3a Midday→Morning | Hybrid_v9 | Transfer | 42.45±4.18 | [40.94, 43.96] | P90=50.97 | +13.25% | +2.44% | INCONCLUSIVE |
| E3a Midday→Morning | Hybrid_Tuned | Transfer | 43.66±5.11 | [41.92, 45.52] | P90=52.86 | +16.47% | +4.50% | INCONCLUSIVE |
| E3a Midday→Morning | CMA_ES | Transfer | 42.62±4.60 | [41.11, 44.32] | P90=51.00 | +13.72% | +1.44% | EQUIVALENT |
| E3b ±15% Perturb [SYNTH] | Nominal_Webster_1D | Det. | 52.45 | [50.22, 54.60] | CVaR=63.67 / P90=62.56 | — | Ref | Baseline |
| E3b ±15% Perturb [SYNTH] | Robust_Webster_1D_Mean | Det. | 53.15 | [51.12, 55.19] | CVaR=63.09 / P90=62.54 | — | Ref | Baseline |
| E3b ±15% Perturb [SYNTH] | Robust_Webster_1D_CVaR85 | Det. | 53.12 | [51.11, 55.18] | CVaR=62.81 / P90=62.24 | — | Ref | Baseline |
| E3b ±15% Perturb [SYNTH] | Robust_WebsterBeta_Mean | Det. | 53.15 | [51.12, 55.19] | CVaR=63.09 / P90=62.54 | — | Ref | Baseline |
| E3b ±15% Perturb [SYNTH] | Robust_WebsterBeta_CVaR85 | Det. | 53.12 | [51.11, 55.18] | CVaR=62.81 / P90=62.24 | — | Ref | Baseline |
| E3b ±15% Perturb [SYNTH] | Rob_PSO | MEAN | 53.64±1.73 | [53.11, 54.35] | CVaR=64.90 / P90=63.30 | +0.92% vs Nom | -0.07% | EQUIVALENT |
| E3b ±15% Perturb [SYNTH] | Rob_ABC | MEAN | 53.31±1.39 | [52.91, 53.88] | CVaR=64.61 / P90=63.00 | -0.25% vs Nom | -0.29% | EQUIVALENT |
| E3b ±15% Perturb [SYNTH] | Rob_DE | MEAN | 53.76±1.50 | [53.28, 54.29] | CVaR=65.62 / P90=63.88 | +0.30% vs Nom | +0.59% | EQUIVALENT |
| E3b ±15% Perturb [SYNTH] | Rob_Hybrid_v9 | MEAN | 53.49±1.61 | [52.99, 54.16] | CVaR=64.95 / P90=63.34 | +0.30% vs Nom | -0.09% | EQUIVALENT |
| E3b ±15% Perturb [SYNTH] | Rob_Hybrid_Tuned | MEAN | 53.49±1.66 | [52.99, 54.18] | CVaR=64.94 / P90=63.33 | +0.49% vs Nom | -0.15% | EQUIVALENT |
| E3b ±15% Perturb [SYNTH] | Rob_CMA_ES | MEAN | 53.36±1.19 | [52.97, 53.84] | CVaR=64.29 / P90=62.90 | +0.22% vs Nom | -0.13% | EQUIVALENT |
| E3b ±15% Perturb [SYNTH] | Rob_PSO | CVAR85 | 54.16±1.75 | [53.56, 54.77] | CVaR=66.19 / P90=64.44 | +3.07% vs Nom | +4.80% | MINOR_LEAD_Robust_Webster_1D_CVaR85 |
| E3b ±15% Perturb [SYNTH] | Rob_ABC | CVAR85 | 53.98±1.62 | [53.49, 54.60] | CVaR=65.82 / P90=64.28 | +1.39% vs Nom | +3.99% | MINOR_LEAD_Robust_Webster_1D_CVaR85 |
| E3b ±15% Perturb [SYNTH] | Rob_DE | CVAR85 | 54.24±1.72 | [53.67, 54.82] | CVaR=65.87 / P90=64.26 | +0.88% vs Nom | +4.34% | MINOR_LEAD_Robust_Webster_1D_CVaR85 |
| E3b ±15% Perturb [SYNTH] | Rob_Hybrid_v9 | CVAR85 | 54.15±1.77 | [53.58, 54.79] | CVaR=66.32 / P90=64.40 | +3.34% vs Nom | +5.46% | WIN_Robust_Webster_1D_CVaR85 |
| E3b ±15% Perturb [SYNTH] | Rob_Hybrid_Tuned | CVAR85 | 53.89±1.59 | [53.35, 54.44] | CVaR=65.82 / P90=64.09 | +2.06% vs Nom | +4.50% | MINOR_LEAD_Robust_Webster_1D_CVaR85 |
| E3b ±15% Perturb [SYNTH] | Rob_CMA_ES | CVAR85 | 53.89±1.49 | [53.38, 54.45] | CVaR=65.46 / P90=64.01 | +2.16% vs Nom | +3.12% | MINOR_LEAD_Robust_Webster_1D_CVaR85 |

> *Note:* E3b is a SYNTHETIC robustness benchmark. Robust Webster-1D selects C* on the exact 50 training perturbation scenarios (3,050 sims), matching metaheuristic training parity (3,000 sims/run).
