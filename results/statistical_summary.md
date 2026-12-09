# STATISTICAL ANALYSIS REPORT: COMPARATIVE & HYBRID OPTIMIZATION (PSO vs ABC vs HYBRID PSO-ABC)

## 1. Descriptive Statistics per Method and Complexity (30 Independent Runs, Budget: 3,000 Evaluations)

| Method | Complexity | Feas (%) | Mean Cost ± Std | Median Cost | IQR | Min Cost | Max Cost | Delay W (s) | Queue Q (veh) | Runtime (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **PSO** | Easy | 100.0% | 35.13 ± 0.92 | **35.23** | 1.52 | 33.71 | 36.67 | 18.38s | 8.38 | 9.383s |
| **ABC** | Easy | 100.0% | 34.99 ± 0.65 | **34.96** | 1.00 | 34.03 | 36.45 | 18.3s | 8.34 | 6.627s |
| **Hybrid_PSO_ABC** | Easy | 100.0% | 35.15 ± 0.84 | **35.28** | 1.12 | 33.57 | 36.76 | 18.39s | 8.38 | 6.973s |
| **PSO** | Medium | 100.0% | 50.10 ± 0.86 | **50.28** | 1.21 | 48.30 | 51.63 | 19.48s | 15.31 | 7.608s |
| **ABC** | Medium | 100.0% | 50.02 ± 0.77 | **50.05** | 1.11 | 48.29 | 51.21 | 19.45s | 15.28 | 6.611s |
| **Hybrid_PSO_ABC** | Medium | 100.0% | 49.98 ± 0.86 | **50.05** | 1.32 | 48.13 | 51.05 | 19.44s | 15.27 | 6.411s |
| **PSO** | Hard | 100.0% | 62.16 ± 0.53 | **62.14** | 0.70 | 61.02 | 63.38 | 20.42s | 20.87 | 8.641s |
| **ABC** | Hard | 100.0% | 62.26 ± 0.54 | **62.30** | 0.83 | 61.38 | 63.10 | 20.45s | 20.9 | 6.387s |
| **Hybrid_PSO_ABC** | Hard | 100.0% | 62.14 ± 0.57 | **62.03** | 0.86 | 61.02 | 63.22 | 20.41s | 20.86 | 6.399s |
| **Hybrid_NoScout_Ablation** | Medium | 100.0% | 50.01 ± 0.89 | **50.05** | 1.38 | 48.13 | 51.28 | 19.45s | 15.28 | 6.321s |

## 2. Inferential Statistics: Paired Wilcoxon Signed-Rank Test & Cohen's d Effect Size (N = 30 Runs)

| Comparison Hypothesis | Complexity | Median (M1 vs M2) | Wilcoxon W | p-value | Significance | Cohen's d | Effect Size |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Hybrid vs PSO (Easy)** | Easy | 35.28 vs 35.23 | 152.0 | 7.7751e-01 | ns (p >= 0.05) | 0.022 | **Negligible** |
| **Hybrid vs ABC (Easy)** | Easy | 35.28 vs 34.96 | 176.0 | 2.4507e-01 | ns (p >= 0.05) | 0.218 | **Small** |
| **Hybrid vs PSO (Medium)** | Medium | 50.05 vs 50.28 | 81.0 | 2.3044e-01 | ns (p >= 0.05) | -0.132 | **Negligible** |
| **Hybrid vs ABC (Medium)** | Medium | 50.05 vs 50.05 | 98.5 | 2.2952e-01 | ns (p >= 0.05) | -0.039 | **Negligible** |
| **Hybrid vs Ablation_NoScout (Medium)** | Medium | 50.05 vs 50.05 | 4.0 | 3.4523e-01 | ns (p >= 0.05) | -0.033 | **Negligible** |
| **Hybrid vs PSO (Hard)** | Hard | 62.03 vs 62.14 | 42.5 | 5.2995e-01 | ns (p >= 0.05) | -0.049 | **Negligible** |
| **Hybrid vs ABC (Hard)** | Hard | 62.03 vs 62.30 | 38.5 | 1.3026e-02 | * (p < 0.05) | -0.224 | **Small** |