### Table E1 — Webster-Informed Search Factorial Matrix (7 Methods × 5 Domains × 3 Regimes × 2 Objectives, N = 30)

*Out-of-sample mean ± SD_run (s) across 100 unseen 275 s test seeds (N=30 runs, 3,000 sims/run) comparing Random-4D, Webster-seeded, and Webster-restricted (±5, ±10, ±15 s) domains against Webster-1D.*

| Obj | Regime | Webster-1D | Domain | PSO | ABC | Hybrid-v9 | Hybrid-Tuned | DE | CMA-ES | RandomSearch | Best vs Web-1D (HL %, TOST) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| J_eq | Easy | 33.84 | Random_4D | 36.68±4.54 | 38.59±3.72 | 36.78±4.42 | 36.21±4.09 | 35.56±2.01 | 36.79±3.84 | 44.14±3.24 | DE: +4.24% (MINOR_LEAD_Webster_1D) |
| J_eq | Easy | 33.84 | W_seeded | 34.48±0.71 | 34.58±1.13 | 34.67±0.85 | 34.58±0.96 | 34.54±0.69 | 34.76±1.09 | 34.54±1.06 | PSO: +1.93% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Easy | 33.84 | W_box_pm5 | 35.01±1.05 | 35.06±1.18 | 34.88±1.07 | 34.86±1.04 | 34.89±1.02 | 35.25±1.03 | 35.69±0.93 | Hybrid_Tuned: +2.66% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Easy | 33.84 | W_box_pm10 | 34.87±1.15 | 35.30±1.17 | 34.99±1.16 | 35.01±1.23 | 35.12±1.27 | 35.39±1.43 | 36.77±1.06 | PSO: +2.67% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Easy | 33.84 | W_box_pm15 | 34.82±1.03 | 35.62±1.52 | 34.82±1.37 | 34.80±1.25 | 35.25±1.31 | 36.11±2.38 | 37.25±1.28 | Hybrid_Tuned: +2.31% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Medium | 37.48 | Random_4D | 40.88±3.69 | 41.15±2.68 | 40.62±3.66 | 39.98±3.00 | 40.28±3.27 | 41.61±3.59 | 47.16±3.20 | Hybrid_Tuned: +4.58% (MINOR_LEAD_Webster_1D) |
| J_eq | Medium | 37.48 | W_seeded | 38.54±0.87 | 38.41±0.75 | 38.35±0.77 | 38.42±0.90 | 38.45±0.82 | 38.29±0.73 | 38.52±1.41 | CMA_ES: +2.03% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Medium | 37.48 | W_box_pm5 | 38.49±1.02 | 38.78±1.07 | 38.51±1.01 | 38.57±1.11 | 38.23±0.57 | 38.33±0.75 | 39.26±0.87 | DE: +1.98% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Medium | 37.48 | W_box_pm10 | 38.82±1.63 | 38.86±0.95 | 38.67±1.22 | 38.61±1.08 | 38.48±0.87 | 38.62±1.62 | 40.21±0.90 | DE: +2.46% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Medium | 37.48 | W_box_pm15 | 38.90±2.05 | 39.17±1.44 | 38.55±0.93 | 38.47±0.79 | 38.78±1.58 | 39.29±2.09 | 41.73±1.98 | Hybrid_Tuned: +2.44% (MINOR_LEAD_Webster_1D+EQUIV) |
| J_eq | Hard | 54.33 | Random_4D | 53.81±1.00 | 54.02±1.29 | 53.86±0.89 | 53.84±1.14 | 54.13±1.15 | 53.86±0.79 | 64.43±6.71 | PSO: -1.29% (EQUIVALENT) |
| J_eq | Hard | 54.33 | W_seeded | 53.71±0.87 | 53.66±0.96 | 53.75±0.88 | 53.65±0.69 | 53.70±0.83 | 53.66±0.85 | 54.00±1.03 | Hybrid_Tuned: -1.34% (MINOR_LEAD_Hybrid_Tuned+EQUIV) |
| J_eq | Hard | 54.33 | W_box_pm5 | 53.53±0.61 | 53.70±0.82 | 53.66±0.67 | 53.57±0.61 | 53.51±0.56 | 53.68±0.92 | 53.95±0.90 | DE: -1.62% (MINOR_LEAD_DE+EQUIV) |
| J_eq | Hard | 54.33 | W_box_pm10 | 53.88±1.00 | 53.92±1.04 | 53.85±1.06 | 53.79±0.84 | 53.72±0.67 | 53.86±0.96 | 55.13±1.39 | DE: -1.21% (MINOR_LEAD_DE+EQUIV) |
| J_eq | Hard | 54.33 | W_box_pm15 | 53.82±0.93 | 54.05±0.96 | 53.90±1.14 | 53.93±1.14 | 53.87±1.15 | 53.92±1.03 | 55.42±1.77 | PSO: -1.17% (EQUIVALENT) |
| W_avg | Easy | 17.65 | Random_4D | 18.37±0.59 | 18.53±0.61 | 18.38±0.62 | 18.40±0.73 | 18.28±0.58 | 18.31±0.54 | 21.13±1.43 | DE: +3.38% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Easy | 17.65 | W_seeded | 17.84±0.29 | 17.88±0.34 | 17.85±0.31 | 17.84±0.33 | 17.87±0.34 | 17.84±0.26 | 17.86±0.33 | PSO: +0.90% (EQUIVALENT) |
| W_avg | Easy | 17.65 | W_box_pm5 | 17.86±0.31 | 17.86±0.28 | 17.85±0.28 | 17.83±0.30 | 17.83±0.28 | 17.91±0.27 | 18.18±0.36 | DE: +0.90% (EQUIVALENT) |
| W_avg | Easy | 17.65 | W_box_pm10 | 17.83±0.34 | 17.92±0.37 | 17.84±0.33 | 17.85±0.40 | 17.87±0.33 | 17.90±0.32 | 18.59±0.50 | PSO: +0.72% (EQUIVALENT) |
| W_avg | Easy | 17.65 | W_box_pm15 | 18.18±0.79 | 18.12±0.64 | 18.13±0.77 | 18.13±0.77 | 18.13±0.73 | 18.11±0.68 | 18.84±0.56 | CMA_ES: +1.76% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Medium | 18.48 | Random_4D | 18.83±0.40 | 18.92±0.44 | 18.86±0.39 | 18.94±0.49 | 18.96±0.45 | 18.69±0.24 | 21.93±1.30 | CMA_ES: +0.87% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Medium | 18.48 | W_seeded | 18.69±0.25 | 18.69±0.18 | 18.75±0.28 | 18.71±0.26 | 18.68±0.20 | 18.68±0.22 | 18.68±0.20 | CMA_ES: +0.91% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Medium | 18.48 | W_box_pm5 | 18.73±0.26 | 18.79±0.24 | 18.69±0.21 | 18.70±0.19 | 18.70±0.23 | 18.67±0.17 | 18.76±0.15 | CMA_ES: +0.93% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Medium | 18.48 | W_box_pm10 | 18.70±0.23 | 18.89±0.41 | 18.66±0.17 | 18.70±0.24 | 18.72±0.21 | 18.71±0.20 | 19.10±0.27 | Hybrid_v9: +0.83% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Medium | 18.48 | W_box_pm15 | 18.73±0.29 | 18.98±0.41 | 18.69±0.22 | 18.78±0.41 | 18.77±0.32 | 18.78±0.37 | 19.44±0.50 | Hybrid_v9: +0.99% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Hard | 24.02 | Random_4D | 24.79±1.62 | 24.59±0.47 | 24.81±1.64 | 24.50±0.46 | 25.01±1.29 | 24.48±0.44 | 32.31±2.95 | CMA_ES: +1.49% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Hard | 24.02 | W_seeded | 24.47±0.41 | 24.45±0.40 | 24.44±0.38 | 24.47±0.41 | 24.50±0.45 | 24.46±0.35 | 24.27±0.32 | RandomSearch: +0.76% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Hard | 24.02 | W_box_pm5 | 24.47±0.51 | 24.41±0.34 | 24.50±0.51 | 24.50±0.50 | 24.45±0.38 | 24.44±0.37 | 24.92±0.56 | ABC: +1.32% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Hard | 24.02 | W_box_pm10 | 24.47±0.39 | 24.49±0.45 | 24.46±0.43 | 24.49±0.49 | 24.47±0.45 | 24.46±0.38 | 25.45±0.67 | CMA_ES: +1.53% (MINOR_LEAD_Webster_1D+EQUIV) |
| W_avg | Hard | 24.02 | W_box_pm15 | 24.49±0.45 | 24.48±0.47 | 24.49±0.41 | 24.51±0.44 | 24.53±0.43 | 24.48±0.45 | 26.16±1.18 | ABC: +1.40% (MINOR_LEAD_Webster_1D+EQUIV) |

> *Note:* Webster-1D deterministic search cost: 6,050 sims (Easy/Med) and 3,050 sims (Hard). Every search method used strictly 3,000 sims/run (0.825M eval-s).
