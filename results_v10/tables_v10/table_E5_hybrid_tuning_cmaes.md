### Table E5 — Validation-Tuned Hybrid PSO–ABC and CMA-ES Blind Test Benchmark (N = 30, 3,000 sims/run)

*Blind 100-seed out-of-sample comparison (275 s) of validation-tuned Hybrid PSO–ABC (bee_ratio=0.5, stag_limit=4, abc_limit=60) and Hansen CMA-ES against frozen v9 solvers and Webster-1D (N=30 paired seeds).*

| Objective | Regime | Webster-1D | PSO (v9) | Hybrid (v9) | Hybrid-Tuned (E5) | CMA-ES (E5) | HT vs PSO HL (%) | CMA vs Web-1D HL (%) | Verdict (HT vs PSO / CMA vs Web-1D) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| J_eq | Easy | 33.84 | 36.68±4.54 | 36.78±4.42 | 36.21±4.09 | 36.79±3.84 | -0.14% (pT=<0.0001) | +5.48% (pH=<0.0001) | EQUIVALENT / WIN_Webster_1D |
| J_eq | Medium | 37.48 | 40.88±3.69 | 40.62±3.66 | 39.98±3.00 | 41.61±3.59 | -0.08% (pT=0.0202) | +10.29% (pH=<0.0001) | EQUIVALENT / WIN_Webster_1D |
| J_eq | Hard | 54.33 | 53.81±1.00 | 53.86±0.89 | 53.84±1.14 | 53.86±0.79 | +0.08% (pT=<0.0001) | -1.07% (pH=0.0287) | EQUIVALENT / MINOR_LEAD_CMA_ES+EQUIV |
| W_avg | Easy | 17.65 | 18.37±0.59 | 18.38±0.62 | 18.40±0.73 | 18.31±0.54 | +0.12% (pT=<0.0001) | +3.64% (pH=<0.0001) | EQUIVALENT / MINOR_LEAD_Webster_1D+EQUIV |
| W_avg | Medium | 18.48 | 18.83±0.40 | 18.86±0.39 | 18.94±0.49 | 18.69±0.24 | +0.06% (pT=<0.0001) | +0.87% (pH=<0.0001) | EQUIVALENT / MINOR_LEAD_Webster_1D+EQUIV |
| W_avg | Hard | 24.02 | 24.79±1.62 | 24.81±1.64 | 24.50±0.46 | 24.48±0.44 | -0.10% (pT=<0.0001) | +1.49% (pH=<0.0001) | EQUIVALENT / MINOR_LEAD_Webster_1D+EQUIV |

> *Note:* All iterative solvers used 600 evals × R=5 CRN = 3,000 sims/run (0.825M eval-s). pT = +/-5% TOST p-value; pH = Holm-adjusted Wilcoxon p-value.
