# Step 1 Audit of Frozen v9 (`V10_AUDIT_STEP1.md`)

- **Audit date:** 2026-12-16 10:12 WIB
- **Frozen v9 base commit:** `cde38f35d82f9f3c51281ac3a0a99a48f864fe24`
- **Source script:** [step1_audit_v9.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/step1_audit_v9.py)
- **Raw outputs:**
  - [step1_audit_summary.json](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/step1_audit_summary.json)
  - [step1f_1800s_n30_runs.csv](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/step1f_1800s_n30_runs.csv) (`540` long-horizon runs, `N = 30`)
  - [fig_step1b_1800s_wavg_distribution.png](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/fig_step1b_1800s_wavg_distribution.png)

> **Integrity note:** Zero v9 result files were modified or overwritten. All findings below explain or augment frozen v9 artifacts additively.

---

## 1a. Forensic Verification of Identical Table 7 Cells (`240×2` vs. `600×2`, Hard 1,800 s)

- **`Webster-1D` (`59.63 ± 7.11 s`):** **NOT a copy error.** Both the `10`-validation-seed sweep (`610` sims) and the `20`-validation-seed sweep (`1,220` sims) independently selected the exact same optimal cycle **`C* = 114.0 s`** (`x = [10.4, 56.0, 10.0, 21.6]`), naturally producing identical 50-test-seed OOS performance (`J_eq = 59.6280 ± 7.1116 s`, `W_avg = 28.1214 ± 3.7424 s`).
- **`Nelder–Mead (Web-Warm)` (`61.95 ± 6.83 s` on Hard `J_eq`):** **NOT a copy error, but an early-stopping convergence artifact.** Across all 3 warm-started simplex restarts, `scipy.optimize.minimize(..., options={"xatol": 0.1, "fatol": 0.05})` terminated once simplex diameter fell below `0.1 s` and objective change below `0.05 s`:
  - On Hard `J_eq` (`N = 20`), **`20/20`** seeds converged before needing additional evaluations (`mean_evals_used = 229.2` under the `240` cap vs. `240.5`, max `274` under the `600` cap), leaving the final `best_x` bit-identical for all 20 runs.
  - On Hard `W_avg` (`N = 20`), **`17/20`** seeds were identical (`mean = 29.4576 s` at `240` cap vs. `29.3783 s` at `600` cap; `3` seeds improved slightly when a simplex ran past 80 evals, max `293`).
  - **Recommended manuscript clarification:** Footnote Table 7 noting `Webster-1D` selected `C* = 114 s` identically under both validation budgets and `Nelder–Mead` terminated early at `229–245` mean evals due to `xatol = 0.1 s, fatol = 0.05 s`.

---

## 1b. Per-Run Outlier Diagnosis: 1,800 s Hard `W_avg` (`600×2`) Mean vs. HL Paradox

- **Observed paradox in v9:** `PSO` reported arithmetic mean `32.30 ± 13.71 s` vs. `Hybrid` `29.53 ± 3.07 s` (a `−2.77 s` mean gap favoring Hybrid), yet the paired Hodges–Lehmann shift was **`+0.015 s (+0.05%)`** (`p = 0.6507`, `W/T/L = 9/1/10`).
- **Root cause (verified across both `N = 20` and `N = 30`, see [fig_step1b_1800s_wavg_distribution.png](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/fig_step1b_1800s_wavg_distribution.png)):**
  - **PSO Seed 3** prematurely converged onto an under-capacitated short cycle `[10.0, 39.6, 10.0, 10.0]` (`C = 85.6 s`), triggering severe oversaturated queue buildup over 30 min (`W_avg = 89.9026 s`). One secondary moderate outlier appeared on **Seed 9** (`37.3892 s` for PSO; `42.3009 s` for Hybrid, both `C = 113.4 s` with `g_W ≈ 18 s`).
  - Meanwhile, the remaining 18/20 (and 28/30) seeds cluster tightly near `~28.6 s` (`PSO` median `28.56 s`, IQR `0.28 s` vs. `Hybrid` median `28.68 s`, IQR `0.29 s`).
  - Because Hodges–Lehmann is the median of pairwise Walsh averages of `(Hybrid − PSO)`, a single `−61 s` paired spike on Seed 3 affects fewer than 10% of Walsh pairs, cleanly exposing that typical-run performance is identical (`+0.05%` at `N = 20`; `+0.07%` at `N = 30`, `p_TOST5 = 0.000002`).

---

## 1c. Complete `Hybrid vs. DE` Equivalence Matrix (`N = 50`, 275 s)

Frozen v9 Table 6 displayed `Hybrid vs. DE` on Easy only. Computing all six regime × objective cells directly from frozen `comparative_experiments.csv` and `comparative_wait_only.csv` (`N = 50` paired seeds):

| Objective | Regime | Mean Diff (`Hyb − DE`, s) | HL Shift (s) | HL Shift (%) | 95% HL CI (s) | $p_{\text{Wilcoxon}}$ | $p_{\text{TOST,}\pm 5\%}$ | W / T / L | Classification |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| $J_{\text{eq}}$ | Easy | `+0.5977` | `−0.1272` | `−0.36%` | `[−0.490, +0.279]` | `0.3230` | `0.0008` | `32 / 0 / 18` | **EQUIVALENT** |
| $J_{\text{eq}}$ | Medium | `+0.1541` | `−0.0752` | `−0.19%` | `[−0.336, +0.136]` | `0.4548` | `<0.0001` | `28 / 0 / 22` | **EQUIVALENT** |
| $J_{\text{eq}}$ | Hard | `+0.0235` | `−0.0622` | `−0.11%` | `[−0.290, +0.153]` | `0.5721` | `<0.0001` | `27 / 0 / 23` | **EQUIVALENT** |
| $W_{\text{avg}}$ | Easy | `+0.0913` | `+0.0416` | `+0.23%` | `[−0.110, +0.307]` | `0.6501` | `<0.0001` | `26 / 1 / 23` | **EQUIVALENT** |
| $W_{\text{avg}}$ | Medium | `−0.0882` | `−0.0626` | `−0.33%` | `[−0.175, +0.009]` | `0.0594` | `<0.0001` | `34 / 0 / 16` | **EQUIVALENT** |
| $W_{\text{avg}}$ | Hard | `−0.2482` | `−0.1673` | `−0.67%` | `[−0.372, −0.062]` | `0.0013` | `<0.0001` | `35 / 0 / 15` | **MINOR_LEAD + EQUIV** |

**Takeaway:** `Hybrid PSO–ABC` is strictly practically equivalent to `DE` ($\pm 5\%$ TOST, all $p_{\text{TOST}} \le 0.0008$) in **all 6/6** regime–objective cells.

---

## 1d. Complete `ABC` Performance Audit Across Easy, Medium, and Hard (`N = 50`, 275 s)

Frozen v9 already executed `N = 50` runs of `ABC` across all three regimes (archived in `comparative_experiments.csv`, `comparative_wait_only.csv`, and Table S7a/S7b), but Main Tables 4–5 only displayed ABC on Hard. Full Easy/Medium/Hard audit:

| Objective | Regime | ABC Mean ± SD (s) | 95% Mean CI (s) | Median (IQR) | vs. PSO HL (%) | vs. DE HL (%) | vs. Hybrid HL (%) | vs. Webster-1D HL (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| $J_{\text{eq}}$ | Easy | `37.92 ± 3.40` | `[37.00, 38.92]` | `36.90 (4.10)` | `+5.31%` ($p=0.0005$) | `+5.19%` ($p<0.0001$) | `+5.06%` ($p=0.0018$) | `+10.47%` ($p<0.0001$) |
| $J_{\text{eq}}$ | Medium | `41.19 ± 2.76` | `[40.46, 41.97]` | `40.21 (5.35)` | `+2.88%` ($p=0.0086$) | `+2.87%` ($p=0.0023$) | `+2.62%` ($p=0.0129$) | `+10.11%` ($p<0.0001$) |
| $J_{\text{eq}}$ | Hard | `54.04 ± 1.39` | `[53.69, 54.43]` | `53.55 (1.22)` | `+0.13%` ($p=0.5148$, EQ) | `−0.07%` ($p=0.7667$, EQ) | `−0.11%` ($p=0.6667$, EQ) | `−0.99%` ($p=0.0056$, EQ) |
| $W_{\text{avg}}$ | Easy | `18.50 ± 0.59` | `[18.35, 18.66]` | `18.53 (0.80)` | `+0.33%` (EQ) | `+1.19%` (EQ) | `+0.93%` (EQ) | `+4.63%` ($p<0.0001$) |
| $W_{\text{avg}}$ | Medium | `18.98 ± 0.52` | `[18.85, 19.13]` | `18.81 (0.53)` | `+0.66%` (EQ) | `+0.21%` (EQ) | `+0.63%` (EQ) | `+2.06%` ($p<0.0001$, EQ) |
| $W_{\text{avg}}$ | Hard | `24.56 ± 0.45` | `[24.44, 24.69]` | `24.39 (0.44)` | `+0.31%` (EQ) | `−0.55%` (EQ) | `+0.31%` (EQ) | `+1.85%` ($p<0.0001$, EQ) |

**Important finding missed by v9 Main Table 4:** Under Easy $J_{\text{eq}}$, canonical `ABC` (`37.92 s`) actually trails `PSO`, `DE`, and `Hybrid` by **`+5.06%` to `+5.31%`** (`p ≤ 0.0018`, failing $\pm 5\%$ TOST) due to slower single-coordinate exploration over 600 evals, and trails `Webster-1D` by **`+10.47%`** (`Easy`) and **`+10.11%`** (`Medium`). Showing ABC only on Hard in Main Table 4 inadvertently hid ABC's daytime weakness.

---

## 1e & 1f. Global Holm–Bonferroni Survival and `N = 20` vs. `N = 30` Expansion on `T = 1,800 s`

We re-ran all 6 long-horizon (`1,800 s + 300 s` warm-up) stochastic conditions (`PSO`, `Hybrid`, `Nelder–Mead Web-Warm` × `N = 30` paired seeds `1..30` = `540` long-horizon runs) and computed Holm adjustments across BOTH the **6-test Hybrid-vs-PSO family** and the **30-test global 1,800 s family**:

| Condition (`1,800 s`) | Budget | `N=20` PSO / Hybrid (s) | `N=20` Raw $p$ | `N=20` Holm-6 / Holm-30 | `N=30` PSO / Hybrid (s) | `N=30` HL Shift (%) | `N=30` Raw $p$ | `N=30` Holm-6 / Holm-30 | `N=30` $p_{\text{TOST,}\pm 5\%}$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Med $J_{\text{eq}}$ | `240×2` | `40.44` / `42.23` | `0.0328` | `0.1638` / `0.4915` (NS) | `40.14` / `42.16` | `+3.25%` | `0.0120` | **`0.0482`** / `0.1446` | `0.1143` |
| Med $W_{\text{avg}}$ | `240×2` | `20.17` / `20.79` | `0.0637` | `0.1938` / `0.8284` (NS) | `20.27` / `20.66` | `+1.10%` | `0.1241` | `0.3724` / `0.8387` (NS) | **`0.0001` (EQ)** |
| Hard $J_{\text{eq}}$ | `240×2` | `67.57` / `74.29` | `0.0484` | `0.1938` / `0.6782` (NS) | `65.36` / `75.61` | `+4.32%` | `0.0007` | **`0.0037`** / **`0.0131`** | `0.4197` |
| Hard $W_{\text{avg}}$ | `240×2` | `32.65` / `37.12` | `0.0005` | **`0.0029`** / **`0.0101`** | `31.61` / `36.96` | **`+6.95%`** | `0.0001` | **`0.0003`** / **`0.0011`** | `0.9210` |
| Hard $J_{\text{eq}}$ | `600×2` | `61.76` / `61.84` | `0.7381` | `1.0000` / `1.0000` (NS) | `61.34` / `61.35` | `+0.04%` | `0.8665` | `0.9624` / `1.0000` (NS) | **`<0.0001` (EQ)** |
| Hard $W_{\text{avg}}$ | `600×2` | `32.30` / `29.53` | `0.6507` | `1.0000` / `1.0000` (NS) | `31.12` / `29.25` | `+0.07%` | `0.4812` | `0.9624` / `1.0000` (NS) | **`<0.0001` (EQ)** |

- **Key audit insight:** Under `N = 20`, v9's unadjusted `p = 0.0484` (`Hard J_eq 240×2`) and `p = 0.0328` (`Med J_eq 240×2`) **did not survive** Holm adjustment. Increasing power to **`N = 30`** clarifies the exact mechanism:
  1. Under the compressed `240×2` budget, `Hybrid` genuinely suffers an evaluation-dilution penalty on Hard (`+4.32%` on $J_{\text{eq}}$, global Holm $p = 0.0131$; **`+6.95%`** `WIN_PSO` on $W_{\text{avg}}$, global Holm $p = 0.0011$) because Phase 2 consumes 15 of every 45 evals, leaving only ~5 PSO velocity generations.
  2. Restoring `600` evals (`600×2`, `N = 30`) completely restores **strict equivalence** (`+0.04%`, $p_{\text{TOST5}} < 0.0001$ on $J_{\text{eq}}$; `+0.07%`, $p_{\text{TOST5}} < 0.0001$ on $W_{\text{avg}}$).
  3. Across all `N = 30` 1,800 s conditions, **`Webster-1D`** (`59.63 s` Hard $J_{\text{eq}}$, `28.12 s` Hard $W_{\text{avg}}$) remains the lowest-cost plan (beating `Hybrid` by `−6.81%` to `−13.99%` under `240×2`, and remaining `−1.16%` to `−1.98%` ahead even under `600×2`, with `Nelder–Mead Web-Warm` practically equivalent to `Webster-1D`, `p_TOST5 ≤ 0.0005`).

---

## 1g. v9 Manuscript Inconsistencies Catalogued for Suggested Revision (Do Not Edit Frozen v9)

1. **Findings count mismatch:** Abstract states *"Three findings emerge"* and Introduction lists *"three contributions"*, whereas Section 5 Conclusion enumerates *"four concrete findings"*.
2. **Main Tables 4–5 solver asymmetry:** `ABC` is shown on Hard (where it ties for lowest mean `54.04 s`) but omitted from Easy and Medium rows of Main Tables 4–5 (hiding ABC's `+5.1–5.3%` Easy lag behind PSO/DE/Hybrid and `+10.5%` lag behind Webster-1D).
3. **Main Table 6 coverage gap:** `Hybrid vs. DE` TOST is printed for Easy only, omitting Medium and Hard (both strictly equivalent within $\pm 5\%$, $p_{\text{TOST}} < 0.0001$).
4. **Main Table 6 `W/T/L` inconsistency:** `1,800 s` Hard `240×2` Hybrid-vs-PSO displays `— (N=20)` whereas `600×2` displays `9 / 1 / 10`. Exact `N = 20` (`7/0/13` $J_{\text{eq}}$, `1/0/19` $W_{\text{avg}}$) and `N = 30` (`8/0/22` $J_{\text{eq}}$, `3/0/27` $W_{\text{avg}}$) counts are now documented above.
5. **Main Table 7 unfootnoted identical rows:** Identical `Nelder–Mead` (`61.95 ± 6.83 s`) and `Webster-1D` (`59.63 ± 7.11 s`) rows across `240×2` and `600×2` lack an explanatory footnote (early simplex convergence vs. identical `C* = 114 s` optimum).
6. **Unadjusted `1,800 s` $p$-values:** v9 reported raw `p = 0.0484` and `p = 0.0328` without Holm correction (`N = 20` fails Holm; `N = 30` clarifies that Hard `240×2` survives global Holm while Medium `240×2` does not).
7. **Unexplained `PSO` `600×2` `W_avg` mean-vs-HL discrepancy:** `32.30 ± 13.71 s` vs. `Hybrid` `29.53 ± 3.07 s` alongside `HL = +0.05%` lacked diagnosis of Seed 3 (`89.90 s` oversaturated trap).
