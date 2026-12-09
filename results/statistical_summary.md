# STATISTICAL ANALYSIS REPORT: COMPARATIVE & HYBRID OPTIMIZATION (PSO vs ABC vs HYBRID PSO-ABC)

## 1. Descriptive Statistics per Method and Complexity (30 Independent Runs, Budget: 3,000 Evaluations)

| Method | Complexity | Feas (%) | Mean Cost ± Std | Median Cost | IQR | Min Cost | Max Cost | Delay W (s) | Queue Q (veh) | Runtime (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **PSO** | Easy | 100.0% | 47.63 ± 1.50 | **47.68** | 1.70 | 44.59 | 50.37 | 17.09s | 15.27 | 6.322s |
| **ABC** | Easy | 100.0% | 47.67 ± 1.50 | **47.74** | 1.71 | 44.59 | 50.37 | 17.1s | 15.29 | 6.951s |
| **Hybrid_PSO_ABC** | Easy | 100.0% | 47.95 ± 1.95 | **47.91** | 1.70 | 44.59 | 54.87 | 17.2s | 15.37 | 6.634s |
| **PSO** | Medium | 100.0% | 55.94 ± 4.07 | **54.97** | 2.64 | 52.06 | 74.92 | 17.93s | 19.01 | 6.833s |
| **ABC** | Medium | 100.0% | 55.26 ± 2.02 | **55.13** | 2.46 | 50.63 | 59.81 | 17.71s | 18.77 | 7.078s |
| **Hybrid_PSO_ABC** | Medium | 100.0% | 55.33 ± 2.11 | **54.82** | 2.93 | 51.89 | 59.80 | 17.74s | 18.8 | 6.922s |
| **PSO** | Hard | 100.0% | 81.09 ± 3.69 | **81.10** | 3.38 | 71.92 | 89.45 | 21.02s | 30.03 | 7.221s |
| **ABC** | Hard | 100.0% | 81.41 ± 3.68 | **81.56** | 3.28 | 72.24 | 90.23 | 21.1s | 30.15 | 7.507s |
| **Hybrid_PSO_ABC** | Hard | 100.0% | 81.14 ± 3.61 | **81.10** | 3.27 | 71.92 | 89.23 | 21.04s | 30.05 | 7.383s |
| **Hybrid_NoScout_Ablation** | Medium | 100.0% | 55.44 ± 2.43 | **54.82** | 2.93 | 51.89 | 63.18 | 17.77s | 18.84 | 6.848s |
| **CurrentPractice_RealExisting** | Easy | 100.0% | 81.27 ± 3.16 | **80.77** | 4.04 | 75.58 | 89.02 | 29.15s | 26.06 | 0.005s |
| **CurrentPractice_RealExisting** | Hard | 100.0% | 148.26 ± 7.95 | **147.72** | 11.32 | 132.18 | 166.57 | 38.43s | 54.91 | 0.005s |
| **CurrentPractice_RealExisting** | Medium | 100.0% | 95.85 ± 4.24 | **94.58** | 4.72 | 90.52 | 110.30 | 30.77s | 32.54 | 0.005s |

## 2. Inferential Statistics: Paired Wilcoxon Signed-Rank Test & Cohen's d Effect Size (N = 30 Runs)

| Comparison Hypothesis | Complexity | Median (M1 vs M2) | Wilcoxon W | p-value | Significance | Cohen's d | Effect Size |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Hybrid vs PSO (Easy)** | Easy | 47.91 vs 47.68 | 4.0 | 3.4523e-01 | ns (p >= 0.05) | 0.183 | **Negligible** |
| **Hybrid vs ABC (Easy)** | Easy | 47.91 vs 47.74 | 57.0 | 8.6468e-01 | ns (p >= 0.05) | 0.160 | **Negligible** |
| **Hybrid vs PSO (Medium)** | Medium | 54.82 vs 54.97 | 3.0 | 4.6521e-01 | ns (p >= 0.05) | -0.190 | **Negligible** |
| **Hybrid vs ABC (Medium)** | Medium | 54.82 vs 55.13 | 79.0 | 5.1953e-01 | ns (p >= 0.05) | 0.034 | **Negligible** |
| **Hybrid vs Ablation_NoScout (Medium)** | Medium | 54.82 vs 54.82 | 1.0 | 6.5472e-01 | ns (p >= 0.05) | -0.051 | **Negligible** |
| **Hybrid vs PSO (Hard)** | Hard | 81.10 vs 81.10 | 11.0 | 3.2699e-01 | ns (p >= 0.05) | 0.014 | **Negligible** |
| **Hybrid vs ABC (Hard)** | Hard | 81.10 vs 81.56 | 56.0 | 8.1400e-04 | *** (p < 0.001) | -0.073 | **Negligible** |