### Table E2 — Multi-Objective W_avg vs. W_max Pareto Quality on Hard (Hypervolume, IGD, Cost Ratio)

*Out-of-sample Hypervolume (fixed reference (40.0, 75.0) s; higher is better) and IGD against the pooled non-dominated front on Hard (C <= 120 s, 100 unseen test seeds, N=30 runs).*

| Method (Hard C ≤ 120 s) | Budget (Sims) | Cost Ratio vs 3k | Front Pts (OOS) | Hypervolume (ref 40,75) | 95% CI (HV) | IGD vs Pooled Front (s) | vs Webster-(C,β) HV HL (%) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Pooled Reference Front (All E2) | — | — | 90 | 425.51 | — | 0.000 | — | Reference |
| Webster-1D (β=1.0, 50 val) | 3,050 | 1.02× | 10 | 313.93 | Det. | 3.524 | — | Baseline |
| Webster-(C, β) (15 β × 61 C, 50 val) | 45,750 | 15.25× | 20 | 396.58 | Det. | 0.810 | 0.00% | Analytical 2-P |
| NSGA_II_3k | 3,000 | 1.0× | 7.5 | 296.66±121.96 | [250.67, 338.11] | 4.362±5.029 | -17.01% | WIN_Webster_C_beta |
| MOPSO_3k | 3,000 | 1.0× | 15.4 | 385.88±24.28 | [376.75, 393.83] | 1.179±0.660 | -1.69% | EQUIVALENT |
| NSGA_II_15k | 15,000 | 5.0× | 17.5 | 381.43±27.45 | [371.05, 390.68] | 1.281±0.760 | -3.10% | MINOR_LEAD_Webster_C_beta |
| Scalar5_ABC (5-α sweep) | 15,000 | 5.0× | ≤5 | 358.30±27.28 | [348.09, 367.51] | 2.381±0.713 | -9.65% | — |
| Scalar5_Hybrid_v9 (5-α sweep) | 15,000 | 5.0× | ≤5 | 353.35±34.40 | [339.99, 364.72] | 2.611±1.336 | -10.90% | — |
| Scalar5_Hybrid_Tuned (5-α sweep) | 15,000 | 5.0× | ≤5 | 356.64±28.83 | [346.21, 366.27] | 2.450±0.996 | -10.07% | — |
| Scalar5_CMA_ES (5-α sweep) | 15,000 | 5.0× | ≤5 | 357.74±26.49 | [348.29, 367.24] | 2.306±0.768 | -9.84% | WIN_Webster_C_beta |

> *Note:* Webster-(C,β) grid evaluates 15 β × 61 cycles × 50 val seeds = 45,750 sims once deterministically. Scalarized 5-α sweeps consume 5 × 3,000 = 15,000 sims/run.
