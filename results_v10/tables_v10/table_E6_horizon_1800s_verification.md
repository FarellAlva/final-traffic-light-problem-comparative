### Table E6 — Steady-State Horizon Verification (T = 1,800 s + 300 s Warm-Up, N = 30, Seeds 6000–6049)

*Cross-horizon transfer of top-3 plans from E1–E4 onto 30-min steady state (50 unseen seeds) plus direct 1,800 s Hard re-optimization (600×2 = 1,200 long sims/run, N=30).*

| Experiment Block | Scenario | Method / Plan | Short Horizon (275/825 s) | Steady State (1,800 s) | vs Analytical Ref (1,800 s) | Rank Reversal? |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| E1 Transfer | easy__equity_delay | Webster_1D | 33.84 | 33.28 | Ref | NO |
| E1 Transfer | easy__equity_delay | PSO@W_seeded | 34.48 | 34.22±1.19 | +2.31% (MINOR_LEAD_Webster_1D_1800s+EQUIV) | NO |
| E1 Transfer | easy__equity_delay | RandomSearch@W_seeded | 34.54 | 34.27±1.24 | +2.63% (MINOR_LEAD_Webster_1D_1800s+EQUIV) | NO |
| E1 Transfer | medium__equity_delay | Webster_1D | 37.48 | 38.05 | Ref | NO |
| E1 Transfer | medium__equity_delay | DE@W_box_pm5 | 38.23 | 39.12±0.91 | +2.47% (MINOR_LEAD_Webster_1D_1800s+EQUIV) | NO |
| E1 Transfer | medium__equity_delay | CMA_ES@W_seeded | 38.29 | 39.69±1.81 | +3.18% (MINOR_LEAD_Webster_1D_1800s) | NO |
| E1 Transfer | hard__equity_delay | Webster_1D | 54.33 | 73.84 | Ref | YES |
| E1 Transfer | hard__equity_delay | DE@W_box_pm5 | 53.51 | 75.92±13.59 | +0.57% (INCONCLUSIVE) | YES |
| E1 Transfer | hard__equity_delay | PSO@W_box_pm5 | 53.53 | 78.25±17.85 | +2.59% (INCONCLUSIVE) | YES |
| E1 Transfer | hard__mean_wait_only | Webster_1D | 24.02 | 31.00 | Ref | NO |
| E1 Transfer | hard__mean_wait_only | RandomSearch@W_seeded | 24.27 | 32.69±2.77 | +3.08% (MINOR_LEAD_Webster_1D_1800s) | NO |
| E1 Transfer | hard__mean_wait_only | ABC@W_box_pm5 | 24.41 | 33.53±3.15 | +6.17% (WIN_Webster_1D_1800s) | NO |
| E2 Equity Transfer | Hard α=1.00 | Webster_1D | 81.98 | 107.72 | Baseline | YES |
| E2 Equity Transfer | Hard α=1.00 | Webster_C_beta | 77.90 | 167.47 | Ref | YES |
| E2 Equity Transfer | Hard α=1.00 | Hybrid_v9 | 79.53 | 156.44±45.41 | -7.23% (INCONCLUSIVE) | YES |
| E2 Equity Transfer | Hard α=2.00 | Webster_1D | 137.46 | 208.80 | Baseline | YES |
| E2 Equity Transfer | Hard α=2.00 | Webster_C_beta | 126.43 | 267.55 | Ref | YES |
| E2 Equity Transfer | Hard α=2.00 | ABC | 128.74 | 299.16±67.68 | +11.69% (INCONCLUSIVE) | YES |
| E3a Transfer | medium_to_easy | Webster_1D | 35.15 | 33.84 | Ref | NO |
| E3a Transfer | medium_to_easy | NelderMead_WebWarm | 36.52 | 35.60±0.92 | +5.26% (WIN_Webster_1D_1800s) | NO |
| E3a Transfer | medium_to_easy | Hybrid_Tuned | 38.12 | 37.73±4.61 | +6.98% (WIN_Webster_1D_1800s) | NO |
| E3a Transfer | easy_to_medium | Webster_1D | 41.34 | 79.35 | Ref | YES |
| E3a Transfer | easy_to_medium | NelderMead_WebWarm | 40.41 | 64.62±26.49 | -21.59% (INCONCLUSIVE) | YES |
| E3a Transfer | easy_to_medium | DE | 41.79 | 74.45±32.27 | -9.14% (INCONCLUSIVE) | YES |
| E3b Perturb Transfer | ±15% mean | Robust_Webster_1D_Mean | 53.15 | 105.71 | Ref | NO |
| E3b Perturb Transfer | ±15% mean | Robust_WebsterBeta_Mean | 53.15 | 105.71 | Ref | NO |
| E3b Perturb Transfer | ±15% mean | Rob_ABC | 53.31 | 109.04±17.65 | +0.72% (INCONCLUSIVE) | NO |
| E3b Perturb Transfer | ±15% cvar85 | Robust_Webster_1D_CVaR85 | 62.81 | 186.04 | Ref | NO |
| E3b Perturb Transfer | ±15% cvar85 | Robust_WebsterBeta_CVaR85 | 62.81 | 186.04 | Ref | NO |
| E3b Perturb Transfer | ±15% cvar85 | Rob_CMA_ES | 65.46 | 208.88±20.93 | +12.31% (WIN_Robust_WebsterBeta_CVaR85) | NO |
| E4a 12-D Transfer | K=3×600s | PerPeriod_Web1D | 43.53 | 44.40 | Baseline | YES |
| E4a 12-D Transfer | K=3×600s | Carryover_Web3D | 42.39 | 50.34 | Ref | YES |
| E4a 12-D Transfer | K=3×600s | NelderMead_WebWarm_600eval | 41.96 | 47.28±1.75 | -6.41% (WIN_NelderMead_WebWarm_600eval) | YES |
| E4b Constr Transfer | High G_min+FOV | Constrained_Web1D | 62.22 | 92.90 (Feas=False) | Ref | Check Feas |
| E4b Constr Transfer | High G_min+FOV | Constrained_Grid | 67.01 | 137.57 (Feas=False) | Grid | Check Feas |
| E4b Constr Transfer | High G_min+FOV | PSO | 66.57 | 140.92±12.94 (Feas=0%) | +46.77% (WIN_Constr_Web1D_1800s) | Check Feas |
| E6 Direct 1,800 s | Hard J_eq (600×2) | Webster_1D (1,220 sims) | — | 59.63 | Ref | N/A |
| E6 Direct 1,800 s | Hard J_eq (600×2) | NelderMead_WebWarm | — | 61.18±5.67 | — | N/A |
| E6 Direct 1,800 s | Hard J_eq (600×2) | PSO | — | 61.34±5.47 | — | N/A |
| E6 Direct 1,800 s | Hard J_eq (600×2) | Hybrid_PSO_ABC | — | 61.35±4.10 | — | N/A |
| E6 Direct 1,800 s | Hard J_eq (600×2) | Hybrid_Tuned | — | 62.48±9.74 | +1.94% (MINOR_LEAD_Webster_1D_1220+EQUIV) | N/A |
| E6 Direct 1,800 s | Hard J_eq (600×2) | CMA_ES | — | 60.84±5.37 | +0.11% (EQUIVALENT) | N/A |
| E6 Direct 1,800 s | Hard W_avg (600×2) | Webster_1D (1,220 sims) | — | 28.12 | Ref | N/A |
| E6 Direct 1,800 s | Hard W_avg (600×2) | NelderMead_WebWarm | — | 29.05±2.57 | — | N/A |
| E6 Direct 1,800 s | Hard W_avg (600×2) | PSO | — | 31.12±11.23 | — | N/A |
| E6 Direct 1,800 s | Hard W_avg (600×2) | Hybrid_PSO_ABC | — | 29.25±2.53 | — | N/A |
| E6 Direct 1,800 s | Hard W_avg (600×2) | Hybrid_Tuned | — | 29.25±2.18 | +2.06% (MINOR_LEAD_Webster_1D_1220+EQUIV) | N/A |
| E6 Direct 1,800 s | Hard W_avg (600×2) | CMA_ES | — | 29.06±2.22 | +1.45% (MINOR_LEAD_Webster_1D_1220+EQUIV) | N/A |

> *Note:* Rank reversal compares nominal ordering of the top-3 methods at 275 s (or 825 s for E4a) vs. 1,800 s.
