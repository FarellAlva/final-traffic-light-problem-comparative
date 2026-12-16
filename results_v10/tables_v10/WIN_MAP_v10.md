### WIN-MAP — Complete Regime-by-Regime Winner, Margin, Equivalence, and Cost Ratio Summary (v10)

*Unified map of every v10 scenario comparing analytical Webster extensions and bio-inspired / continuous metaheuristics with equal prominence.*

| Scenario | Objective | Winner (Lowest Cost / Highest HV) | Runner-Up / Comparator | Margin (HL %) | 95% HL CI | Equivalent (±5%)? | Cost Ratio (Winner / Comp) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 275 s Easy (Random-4D) | J_eq (α=0.5) | Webster-1D | DE | -4.24% | [-1.88, -0.97] | NO | 2.02× |
| 275 s Easy (E1 W-Informed) | J_eq (α=0.5) | Webster-1D | PSO@W_seeded | -1.93% | [-0.86, -0.26] | YES | 0.67× |
| 275 s Medium (Random-4D) | J_eq (α=0.5) | Webster-1D | Hybrid_Tuned | -4.58% | [-3.67, -0.96] | NO | 2.02× |
| 275 s Medium (E1 W-Informed) | J_eq (α=0.5) | Webster-1D | DE@W_box_pm5 | -1.98% | [-0.99, -0.54] | YES | 0.67× |
| 275 s Hard (Random-4D) | J_eq (α=0.5) | PSO | Webster-1D | -1.29% | [-0.93, -0.34] | YES | 0.98× |
| 275 s Hard (E1 W-Informed) | J_eq (α=0.5) | DE@W_box_pm5 | Webster-1D | -1.62% | [-1.04, -0.68] | YES | 1.98× |
| 275 s Easy (Random-4D) | W_avg | Webster-1D | DE | -3.38% | [-0.90, -0.41] | YES | 2.02× |
| 275 s Easy (E1 W-Informed) | W_avg | Webster-1D | PSO@W_box_pm10 | -0.72% | [-0.28, -0.01] | YES | 0.67× |
| 275 s Medium (Random-4D) | W_avg | Webster-1D | CMA_ES | -0.87% | [-0.24, -0.11] | YES | 2.02× |
| 275 s Medium (E1 W-Informed) | W_avg | Webster-1D | Hybrid_v9@W_box_pm10 | -0.83% | [-0.23, -0.10] | YES | 0.67× |
| 275 s Hard (Random-4D) | W_avg | Webster-1D | CMA_ES | -1.49% | [-0.54, -0.25] | YES | 1.02× |
| 275 s Hard (E1 W-Informed) | W_avg | Webster-1D | RandomSearch@W_seeded | -0.76% | [-0.32, -0.09] | YES | 0.50× |
| E2 Hard Equity (α=1.00) | J(α=1.00) | Webster-(C,β=0.80) | Hybrid_v9 | -1.71% | [-2.27, -0.61] | YES | 15.25× |
| E2 Hard Equity (α=2.00) | J(α=2.00) | Webster-(C,β=0.80) | ABC | -1.69% | [-3.68, -0.71] | YES | 15.25× |
| E2c Hard Multi-Objective | Hypervolume (↑) | Webster-(C,β) | MOPSO_3k | +1.69% | [-0.19, 14.69] | YES | 15.25× |
| E3a Morning→Midday | Transfer J_eq | Webster-1D | NelderMead_WebWarm | -3.96% | [-1.74, -0.98] | YES | 2.02× |
| E3a Midday→Morning | Transfer J_eq | NelderMead_WebWarm | Webster-1D | -2.62% | [-2.13, -0.11] | YES | 0.50× |
| E3b ±15% Perturb [SYNTH] (MEAN) | Perturbed MEAN | Robust_Webster_1D_Mean | Rob_ABC | +0.29% | [-0.24, 0.30] | YES | 1.02× |
| E3b ±15% Perturb [SYNTH] (CVAR85) | Perturbed CVAR85 | Robust_Webster_1D_CVaR85 | Rob_CMA_ES | -3.12% | [-3.92, -0.81] | NO | 1.02× |
| E4a 12-D Multi-Period [SYNTH] | Carryover J_eq | NelderMead_WebWarm_600eval | Carryover_Web3D | -1.05% | [-0.58, -0.30] | YES | 0.49× |
| E4b Tightly Constrained [SYNTH] | Constrained J_eq | PSO | Constrained_Web1D | -77.67% | [-575.55, -396.44] | NO | 1.62× |
| E6 Hard 1,800 s Direct (600×2) | 1,800 s J_eq | Webster-1D (1,220) | CMA_ES | -0.11% | [-0.81, 0.57] | YES | 1.02× |
| E6 Hard 1,800 s Direct (600×2) | 1,800 s W_avg | Webster-1D (1,220) | NelderMead_WebWarm | -1.39% | [-0.55, -0.24] | YES | 1.02× |

> *Note:* Margin reports paired Hodges-Lehmann shift (%) favoring Winner (negative = lower cost; positive = higher HV for E2c). Practical WIN requires >=5% margin, 95% CI excluding 0, and Holm p<0.05.
