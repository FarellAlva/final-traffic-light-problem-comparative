### Table E4 — Extended Synthetic Decision Spaces: 12-D Multi-Period Carryover (E4a) and Tightly Constrained FOV Queue Caps (E4b)

*Out-of-sample evaluation (100 unseen test seeds, N=30 runs) on two explicitly labeled SYNTHETIC extended decision spaces comparing equal-strength Webster extensions against metaheuristics and direct-search baselines.*

| Synthetic Benchmark | Method | Sim Calls | Feasible Rate | OOS Mean J_eq (s) | 95% CI (s) | Extra Metric (W_max or Q_E/Q_W) | vs Analytical Baseline HL (%) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| E4a 12-D Multi-Period [SYNTH] | PerPeriod_Webster_1D | 15,150 | 100% | 43.53 | [42.70, 44.38] | Wmax=45.97 | Baseline | Baseline |
| E4a 12-D Multi-Period [SYNTH] | Carryover_Webster_3D | 6,100 | 100% | 42.39 | [41.75, 43.04] | C=[64, 94, 88] | 0.00% | Analytical Ref |
| E4a 12-D Multi-Period [SYNTH] | PSO_600eval | 3,000 | 100% | 50.42±4.33 | [48.94, 51.96] | Wmax=47.31 | +18.77% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | ABC_600eval | 3,000 | 100% | 54.21±3.34 | [53.08, 55.49] | Wmax=51.05 | +27.43% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | DE_600eval | 3,000 | 100% | 52.95±3.30 | [51.73, 54.06] | Wmax=47.90 | +25.32% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | Hybrid_v9_600eval | 3,000 | 100% | 50.42±6.22 | [48.46, 52.64] | Wmax=47.55 | +17.81% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | Hybrid_Tuned_600eval | 3,000 | 100% | 50.28±4.83 | [48.71, 51.98] | Wmax=48.09 | +18.00% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | CMA_ES_600eval | 3,000 | 100% | 48.75±4.62 | [47.20, 50.44] | Wmax=45.91 | +14.05% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | RandomSearch_600eval | 3,000 | 100% | 71.27±6.70 | [68.95, 73.64] | Wmax=62.51 | +67.48% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | NelderMead_WebWarm_600eval | 3,000 | 100% | 41.96±0.38 | [41.84, 42.10] | Wmax=40.39 | -1.05% | MINOR_LEAD_NelderMead_WebWarm_600eval+EQUIV |
| E4a 12-D Multi-Period [SYNTH] | PSO_1200eval | 6,000 | 100% | 49.91±4.88 | [48.24, 51.68] | Wmax=47.24 | +17.31% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | DE_1200eval | 6,000 | 100% | 47.89±3.95 | [46.68, 49.45] | Wmax=43.88 | +11.78% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | Hybrid_Tuned_1200eval | 6,000 | 100% | 48.71±5.01 | [47.09, 50.44] | Wmax=46.50 | +13.82% | WIN_Carryover_Web3D |
| E4a 12-D Multi-Period [SYNTH] | CMA_ES_1200eval | 6,000 | 100% | 48.41±4.67 | [46.83, 50.09] | Wmax=45.88 | +13.13% | WIN_Carryover_Web3D |
| E4b Tightly Constrained [SYNTH] | Constrained_Webster_1D | 1,850 | 0% | 62.22 | [60.47, 63.88] | Q_E=25.5, Q_W=14.4 | 0.00% | Baseline |
| E4b Tightly Constrained [SYNTH] | Constrained_4D_Grid | 20,700 | 100% | 67.01 | [64.84, 69.14] | Q_E=21.9, Q_W=17.2 | — | Baseline |
| E4b Tightly Constrained [SYNTH] | Constrained_NelderMead | 3,000 | 13.3% | 65.63±3.48 | [64.42, 66.87] | Q_E=23.6, Q_W=16.1 | -67.29% | WIN_Constrained_NelderMead |
| E4b Tightly Constrained [SYNTH] | PSO | 3,000 | 13.3% | 66.57±2.81 | [65.61, 67.59] | Q_E=23.1, Q_W=16.6 | -77.67% | WIN_PSO |
| E4b Tightly Constrained [SYNTH] | ABC | 3,000 | 13.3% | 65.95±3.23 | [64.87, 67.12] | Q_E=23.4, Q_W=16.3 | -75.35% | WIN_ABC |
| E4b Tightly Constrained [SYNTH] | DE | 3,000 | 16.7% | 65.98±3.21 | [64.87, 67.12] | Q_E=23.5, Q_W=16.3 | -73.69% | WIN_DE |
| E4b Tightly Constrained [SYNTH] | Hybrid_v9 | 3,000 | 13.3% | 66.48±2.95 | [65.48, 67.56] | Q_E=23.2, Q_W=16.6 | -79.64% | WIN_Hybrid_v9 |
| E4b Tightly Constrained [SYNTH] | Hybrid_Tuned | 3,000 | 13.3% | 66.38±3.03 | [65.32, 67.47] | Q_E=23.2, Q_W=16.5 | -77.86% | WIN_Hybrid_Tuned |
| E4b Tightly Constrained [SYNTH] | CMA_ES | 3,000 | 20.0% | 65.84±3.66 | [64.57, 67.13] | Q_E=23.5, Q_W=16.2 | -67.09% | WIN_CMA_ES |

> *Note:* E4a has K=3 sequential 275 s periods with unbroken queue carryover (12-D). E4b imposes per-arm G_min=[15,20,15,18] s, C<=120 s, and mean queue caps Q_EAST<=22.0, Q_WEST<=19.0 veh.
