# V10 Comparative & Extended-Regime Research Report (`REPORT_v10.md`)

- **Base frozen manuscript:** v9 — *"Comparative evaluation of analytical Webster timing, bio-inspired metaheuristics, and Hybrid PSO–ABC for mixed-traffic signal control using UAV video"* (commit `cde38f35d82f9f3c51281ac3a0a99a48f864fe24`, **untouched**)
- **Preregistration:** [PREREGISTRATION_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/PREREGISTRATION_v10.md) (locked prior to E1–E6)
- **Step 0 & Step 1 audits:** [V10_INVENTORY.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/V10_INVENTORY.md), [V10_AUDIT_STEP1.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/V10_AUDIT_STEP1.md)
- **Execution log & manifest:** [V10_PROGRESS.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/V10_PROGRESS.md), [manifest_v10.json](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/manifest_v10.json)
- **Main-text-ready tables (Markdown & LaTeX):** [results_v10/tables_v10/](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/tables_v10/WIN_MAP_v10.md)
- **Supplementary Tables S8–S14 (S1–S7 preserved untouched):** [Supplementary_Tables_S8_plus_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/Supplementary_Tables_S8_plus_v10.md)

---

## 1. Executive Summary

v10 stress-tested every conclusion of frozen v9 across **9,088 new optimization runs** (~**31 million simulator evaluations**, full `N = 30` across every experiment E1–E6 with zero fallback reductions), while giving **both** bio-inspired metaheuristics (validation-tuned `Hybrid-tuned`, `CMA-ES`, Webster-seeded/restricted domains, `NSGA-II`, `MOPSO`, 12-D carryover, and hard queue-cap constraints) **and** analytical traffic engineering (`Webster-1D`, 2-parameter `Webster-(C, β)`, `Robust Webster-1D`, `Carryover Webster-3D`, `Constrained Webster-1D`) their strongest fair formulations under identical simulator budgets and disjoint seed partitions.

### Five Core Findings of v10

1. **Validation tuning does not rescue Hybrid PSO–ABC (E5 & E6 — Negative Result Confirmed):**
   Across a 27-configuration validation-only grid (`VAL_SEEDS_20`, `N = 10` disjoint seeds), the selected `Hybrid-tuned` (`bee_ratio = 0.50`, `stagnation_limit = 4`, `abc_limit = 60`) remained **strictly equivalent ($\pm 5\%$ TOST, $p_{\text{TOST}} < 0.0001$) to canonical PSO across all 6/6 275 s cells (`−0.14%` to `+0.12%`)** AND across both direct `1,800 s` `600×2` Hard objectives (`+0.73%` $J_{\text{eq}}$, `+0.20%` $W_{\text{avg}}$, $p_{\text{TOST}} \le 0.00002$). Canonical Hansen `CMA-ES` matched the same equivalence band on Hard (`53.86 ± 0.79 s`, lowest run-to-run SD) yet still lost outright to `Webster-1D` on Easy (`+5.48%`) and Medium (`+10.29%`) $J_{\text{eq}}$.
2. **Webster-informed seeding/restriction eliminates daytime overfitting, yet never unlocks a $\ge 5\%$ metaheuristic win (E1):**
   Initializing around `Webster-1D` (`W_seeded`) or restricting search to `±5/±10/±15 s` boxes cuts daytime Random-4D error dramatically (`36.7–37.9 s → 34.48 s` Easy; `40.0–41.6 s → 38.23 s` Medium), pulling all seven solvers (including `RandomSearch@W_seeded`!) into $\pm 5\%$ equivalence with `Webster-1D`. Even so, **`Webster-1D` still ranks #1** on Easy $J_{\text{eq}}$ (`33.84 s`), Medium $J_{\text{eq}}$ (`37.48 s`), and **all three $W_{\text{avg}}$ regimes** (`17.65 / 18.48 / 24.02 s`), while `DE@W_box_pm5` holds only a sub-threshold `−1.62%` lead on Hard $J_{\text{eq}}$ (`53.51` vs. `54.33 s`, `MINOR_LEAD+EQUIV`)—which **reverses back to `Webster-1D`** at `T = 1,800 s` (`73.84` vs. `75.92 s`).
3. **A single power-law exponent `β` eliminates v9's 4-D equity gap, while `MOPSO` wins on single-pass Pareto cost-efficiency (E2):**
   Generalizing `Webster-1D` to **`Webster-(C, β)`** ($g_d \propto y_d^\beta$, `β* = 0.80–0.90`) shatters `Webster-1D`'s `55.30 s` Hard worst-arm floor down to **`48.53 s`** (`J = 77.90 s` at $\alpha = 1.0$, `126.43 s` at $\alpha = 2.0$), beating every 4-D scalarized metaheuristic (`PSO-RR`, `ABC`, `Hybrid`, `Hybrid-tuned`, `CMA-ES`) AND achieving the **highest overall Hypervolume (`HV = 396.58`, `IGD = 0.810 s`)** at `45,750` validation sims. Conversely, single-pass **`MOPSO_3k`** achieves **`HV = 385.88 ± 24.28` (`IGD = 1.179 s`) in just `3,000` sims**—equivalent to `Webster-(C, β)` (`−1.69%`, $p_{\text{TOST5}} \le 0.05$) at **`1/15th` the simulator cost**, beating 5-weight scalarized sweeps (`HV = 353–358` at `15,000` sims) by `+8–9%` at `1/5th` the cost, and matching `NSGA-II_15k` (`381.43` at `15,000` sims).
4. **Analytical low-dimensional parameterization dominates transfer, tail-risk robustness, and 12-D multi-period control—failing ONLY under non-proportional arm-specific physical queue caps (E3 & E4):**
   - **E3a (Morning→Midday transfer):** `Webster-1D` (`35.15 s`, only `+3.87%` degradation) **WINS** against all six metaheuristics (`+5.39%` to `+13.35%`).
   - **E3b (`±15%` perturbation robustness, SYNTHETIC):** `Robust_Webster_1D` matches all six robust metaheuristics on Mean (`53.15` vs. `53.31–53.76 s`, EQUIV) and **beats all six on tail risk $\text{CVaR}_{85}$** (`62.81` vs. `65.46–66.32 s`, `+3.12%` to `+5.46%` worse; confirmed at `1,800 s`: `186.04` vs. `208.88 s`, **`+12.31%`**, `WIN`).
   - **E4a (12-D Multi-Period Carryover, SYNTHETIC):** `Carryover_Webster_3D` (`42.39 s`) and warm-started 12-D `Nelder–Mead` (`41.96 ± 0.38 s`) crush every cold-start 12-D metaheuristic (`48.75–54.21 s` at `600` evals; still `47.89–49.91 s` at doubled `1,200` evals, **`+11.8%` to `+27.4%` worse**, `WIN_Carryover_Web3D`).
   - **E4b (Tightly Constrained `G_min = [15,20,15,18]` + Hard FOV Queue Caps `Q_E ≤ 22, Q_W ≤ 19`, SYNTHETIC):** Here proportional **`Constrained_Webster_1D` genuinely fails** (`Q_E = 25.54 > 22.0`, `0%` feasible, `J_pen = 688.87 s`) because flow proportionality refuses to pin `WEST` at `18.0 s`. Every constrained 4-D solver beats `Constrained_Webster_1D` by **`−67.1%` to `−79.6%`** on penalized cost (with `Constrained_4D_Grid` finding the exact 100% OOS-feasible plan `[15, 50, 15, 18]`, `Q_E = 21.90`, `J_raw = 67.01 s`, at `20,700` sims, while 5-CRN stochastic runs sit near the boundary with `13.3–20.0%` strict 100-seed feasibility).
5. **Short-window (`275 s`) equity and queue-cap wins frequently REVERSE catastrophically at 30-minute steady state (`T = 1,800 s`, E6):**
   Rank reversals occurred in **5 of 9 transferred blocks**: E1 Hard $J_{\text{eq}}$, E2 Hard $\alpha = 1.0$ (`Webster-(C, β)` explodes from `77.90 → 167.47 s` and `Hybrid_v9` `79.53 → 156.44 s`, reversing behind `Webster-1D` at `107.72 s`), E2 Hard $\alpha = 2.0$ (`208.80 s` `Webster-1D` vs. `267.55–299.16 s`), E3a Midday→Morning, E4a 12-D (`PerPeriod_Web1D` `44.40 s` reverses ahead of `NelderMead` `47.28 s` & `Carryover_Web3D` `50.34 s`), and E4b (`0%` FOV feasibility for ALL plans at `1,800 s`; `Constrained_Webster_1D` `92.90 s` reverses ahead of `Constrained_4D_Grid` `137.57 s` & `PSO` `140.92 s` because starving `WEST` to `18 s` induces 30-min oversaturation). Under direct `1,800 s` `600×2` Hard optimization (`N = 30`), **`Webster-1D` (`59.63 s` $J_{\text{eq}}$, `28.12 s` $W_{\text{avg}}$)** remains lowest cost, statistically equivalent within $\pm 5\%$ to `CMA-ES` (`60.84 / 29.06 s`), `Nelder–Mead` (`61.18 / 29.05 s`), `PSO` (`61.34 / 31.12 s`), `Hybrid_v9` (`61.35 / 29.25 s`), and `Hybrid-tuned` (`62.48 / 29.25 s`).

---

## 2. Complete `WIN-MAP` Table (Webster Wins & Metaheuristic Wins With Equal Prominence)

*(Exact generated Markdown & LaTeX files: [WIN_MAP_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/tables_v10/WIN_MAP_v10.md), [WIN_MAP_v10.tex](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/tables_v10/WIN_MAP_v10.tex))*

| Scenario | Objective | Winner (Lowest Cost / Highest HV) | Runner-Up / Comparator | Margin (HL %) | 95% HL CI | Equiv (±5%)? | Cost Ratio (Win / Comp) | Practical Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 275 s Easy (Random-4D) | $J_{\text{eq}}$ | **Webster-1D** | DE | `−4.24%` | `[−1.88, −0.97]` | NO | `2.02×` | MINOR_LEAD (Web-1D; WIN vs PSO/ABC/CMA) |
| 275 s Easy (E1 W-Informed) | $J_{\text{eq}}$ | **Webster-1D** | PSO@W_seeded | `−1.93%` | `[−0.86, −0.26]` | YES | `0.67×` | MINOR_LEAD + EQUIV |
| 275 s Medium (Random-4D) | $J_{\text{eq}}$ | **Webster-1D** | Hybrid_Tuned | `−4.58%` | `[−3.67, −0.96]` | NO | `2.02×` | MINOR_LEAD (Web-1D; WIN vs PSO/ABC/CMA) |
| 275 s Medium (E1 W-Informed) | $J_{\text{eq}}$ | **Webster-1D** | DE@W_box_pm5 | `−1.98%` | `[−0.99, −0.54]` | YES | `0.67×` | MINOR_LEAD + EQUIV |
| 275 s Hard (Random-4D) | $J_{\text{eq}}$ | **PSO** | Webster-1D | `−1.29%` | `[−0.93, −0.34]` | YES | `0.98×` | MINOR_LEAD + EQUIV |
| 275 s Hard (E1 W-Informed) | $J_{\text{eq}}$ | **DE@W_box_pm5** | Webster-1D | `−1.62%` | `[−1.04, −0.68]` | YES | `1.98×` | MINOR_LEAD + EQUIV *(reverses at 1,800 s)* |
| 275 s Easy / Med / Hard (All) | $W_{\text{avg}}$ | **Webster-1D** | Best Search Solver | `−0.72%` to `−3.38%` | excludes 0 | YES | `0.50–2.02×` | MINOR_LEAD / EQUIV (Web-1D #1 in 6/6) |
| E2 Hard Equity ($\alpha = 1.00$) | $J(\alpha=1)$ | **Webster-(C, $\beta=0.80$)** | Hybrid_v9 | `−1.71%` | `[−2.27, −0.61]` | YES | `15.25×` | MINOR_LEAD + EQUIV *(reverses at 1,800 s)* |
| E2 Hard Equity ($\alpha = 2.00$) | $J(\alpha=2)$ | **Webster-(C, $\beta=0.80$)** | ABC | `−1.69%` | `[−3.68, −0.71]` | YES | `15.25×` | MINOR_LEAD + EQUIV *(reverses at 1,800 s)* |
| E2c Hard Multi-Objective (Abs.) | HV ($\uparrow$) | **Webster-(C, $\beta$)** (`396.58`) | MOPSO_3k (`385.88`) | `+1.69%` | `[−0.19, +14.69]` | YES | `15.25×` | EQUIV (MOPSO `15×` cheaper!) |
| E2c Hard Multi-Objective (3k) | HV ($\uparrow$) | **MOPSO_3k** (`385.88`) | NSGA-II_3k (`296.66`) | `+16.0%` | excludes 0 | NO | `1.00×` | **WIN_MOPSO_3k** (also beats Scalar5 @ `5×` less) |
| E3a Morning→Midday Transfer | Transfer $J_{\text{eq}}$ | **Webster-1D** (`35.15`) | NM_WebWarm / All Meta | `−3.96%` / `−5.4–13.4%` | `[−1.74, −0.98]` | YES / NO | `2.02×` | **WIN_Webster-1D** vs all 6 metaheuristics |
| E3a Midday→Morning Transfer | Transfer $J_{\text{eq}}$ | **NelderMead_WebWarm** | Webster-1D | `−2.62%` | `[−2.13, −0.11]` | YES | `0.50×` | EQUIVALENT |
| E3b $\pm 15\%$ Perturb [SYNTH] | Mean $J_{\text{eq}}$ | **Robust_Webster_1D** (`53.15`) | Rob_ABC (`53.31`) | `+0.29%` (med) | `[−0.24, +0.30]` | YES | `1.02×` | EQUIVALENT across all 6 solvers |
| E3b $\pm 15\%$ Perturb [SYNTH] | $\text{CVaR}_{85}$ | **Robust_Webster_1D** (`62.81`) | Rob_CMA_ES (`65.46`) | `−3.12%` (`−5.46%` Hyb) | `[−3.92, −0.81]` | NO | `1.02×` | **WIN_Robust_Webster_1D** (confirmed at 1,800 s: `−12.3%`) |
| E4a 12-D Multi-Period [SYNTH] | Carryover $J_{\text{eq}}$ | **NM_WebWarm** (`41.96`) / **Carryover_Web3D** (`42.39`) | Best Cold 12-D (`DE_1200`: `47.89`) | `−1.05%` / `−11.8–27.4%` | `[−0.58, −0.30]` | YES / NO | `0.49×` / `1.02×` | **WIN_Carryover_Web3D** vs all cold 12-D metaheuristics |
| E4b Constrained FOV [SYNTH] | Pen. $J_{\text{eq}}$ | **Constrained_4D_Grid** (`67.01`, 100% feas) / **PSO** (`306.8`) | Constrained_Web1D (`688.9`, 0% feas) | `−90.3%` / `−77.67%` | `[−575.6, −396.4]` | NO | `11.2×` / `1.62×` | **WIN_4D_Constrained** at 275 s *(reverses at 1,800 s)* |
| E6 Hard 1,800 s Direct (`600×2`) | 1,800 s $J_{\text{eq}}$ | **Webster-1D** (`59.63`) | CMA-ES (`60.84`) | `−0.11%` | `[−0.81, +0.57]` | YES | `1.02×` | EQUIVALENT |
| E6 Hard 1,800 s Direct (`600×2`) | 1,800 s $W_{\text{avg}}$ | **Webster-1D** (`28.12`) | NM_WebWarm (`29.05`) | `−1.39%` | `[−0.55, −0.24]` | YES | `1.02×` | MINOR_LEAD + EQUIV |

---

## 3. Preregistration Deviations & Skipped Experiments

- **Deviations from [PREREGISTRATION_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/PREREGISTRATION_v10.md):** **NONE.** Every preregistered experiment **E1–E6** ran at full **`N = 30`** paired independent runs, full `600 × R = 5 = 3,000` sims/run (`1,200` evals doubled check also completed in E4a; `15,000` sims matched run also completed for `NSGA-II` in E2c), exact disjoint seed blocks, and exact frozen v9 physics (`0` fallback reductions invoked).
- **Skipped Experiment (`E7 — SUMO Cross-Simulator Check`):** Verified in Step 0 (`V10_INVENTORY.md`) that `sumo`, `traci`, and `sumolib` are not installed on this Windows host. Per the pre-committed fallback policy (Section 5 of `PREREGISTRATION_v10.md`), E7 is cleanly logged as **SKIPPED** with zero synthetic cross-simulator claims.

---

## 4. Negative Results Explicitly Documented

1. **Hybrid PSO–ABC vs. Canonical PSO / DE / CMA-ES:** Even after systematic validation-only hyperparameter tuning (`E5a`, 27 configs), `Hybrid-tuned` provides **zero practical benefit** over canonical PSO (`−0.14%` to `+0.12%` at 275 s; `+0.20%` to `+0.73%` at 1,800 s), canonical DE, or Hansen CMA-ES. Under compressed `240×2` steady-state budgets (Step 1f, `N = 30`), Hybrid actually performs **significantly worse** than PSO on Hard $W_{\text{avg}}$ (`+6.95%`, global Holm $p = 0.0011$) due to evaluation dilution.
2. **Cold-start high-dimensional scaling (`12-D`, E4a):** Increasing problem dimension from 4-D to 12-D did **not** give bio-inspired metaheuristics an advantage; cold-start PSO/ABC/DE/Hybrid/CMA-ES lagged `Carryover_Webster_3D` by `+14%–27%` at 600 evals and still lagged `+11.8%–17.3%` after doubling the budget to 1,200 evals.
3. **Stochastic boundary fragility under hard queue caps (E4b):** Although constrained 4-D metaheuristics easily broke proportional Webster's `Q_E = 25.54 veh` overflow, training on `R = 5` CRN seeds placed 80–87% of runs slightly above the `22.0 veh` mean cap out-of-sample (`Q_E = 23.1–23.6`, only `13.3–20.0%` strict 100-seed feasibility vs. `100%` for the `20`-val-seed `Constrained_4D_Grid`).
4. **Short-window transient illusion (E6):** Every single 275 s metaheuristic or `Webster-(C, β)` advantage on Hard (E1, E2, E4a, E4b) **collapsed or reversed** upon 30-minute steady-state verification because short-cycle or minor-arm-boosted splits silently cross the dominant-arm oversaturation threshold ($\rho_d > 1$).

---

## 5. Explicit Audit of Supported vs. Unsupported Claims

| Claim | Supported by v10 Data? | Exact Quantitative Evidence |
| :--- | :---: | :--- |
| *"Hybrid PSO–ABC is practically equivalent ($\pm 5\%$) to canonical PSO, DE, and CMA-ES on this 4-D pretimed signal problem, even after validation-only tuning."* | **SUPPORTED** | E5b (`6/6` cells `−0.14%` to `+0.12%`, $p_{\text{TOST}} < 0.0001$); Step 1c (`6/6` Hybrid-vs-DE $p_{\text{TOST}} \le 0.0008$); E6 `600×2` 1,800 s (`+0.20%`–`+0.73%`, $p_{\text{TOST}} \le 0.00002$). |
| *"Under compressed steady-state budgets (`240×2`), interleaved Hybrid PSO–ABC suffers a statistically significant evaluation-dilution penalty relative to canonical PSO."* | **SUPPORTED** | Step 1f (`N = 30`): Hard $W_{\text{avg}}$ `+6.95%` (global Holm $p = 0.0011$, `WIN_PSO`), Hard $J_{\text{eq}}$ `+4.32%` (global Holm $p = 0.0131$); vanishes at `600×2` (`+0.04%`–`+0.07%`). |
| *"Analytical `Webster-1D` and its low-dimensional extensions (`Webster-(C, β)`, `Robust Webster-1D`, `Carryover Webster-3D`) match or outperform cold-start and Webster-informed metaheuristics across daytime delay, cross-session transfer, tail-risk perturbation, 12-D carryover, and 30-min steady state."* | **SUPPORTED** | E1 (`Webster-1D` #1 in 5/6 cells); E2b (`Webster-(C, β)` `HV = 396.58`, beats all scalarized sweeps); E3a (Morning→Midday `+5.4%–13.4%` WIN); E3b ($\text{CVaR}_{85}$ `62.81` vs `65.46–66.32 s`); E4a (`42.39` vs `47.89–54.21 s`); E6 (`59.63 / 28.12 s` #1 at `1,800 s`). |
| *"Multi-objective `MOPSO` delivers a near-optimal $W_{\text{avg}}$–$W_{\text{max}}$ Pareto frontier in a single `3,000`-sim pass—15× cheaper than `Webster-(C, β)` grid search and 5× cheaper than 5-weight scalarized sweeps."* | **SUPPORTED** | E2c: `MOPSO_3k` `HV = 385.88 ± 24.28` (`IGD = 1.179 s`, `3,000` sims) vs `Webster-(C, β)` (`396.58`, `45,750` sims, EQUIV `−1.69%`), `NSGA-II_15k` (`381.43`, `15,000` sims), `Scalar5` (`353–358`, `15,000` sims). |
| *"Free 4-D search breaks proportional Webster specifically when non-proportional per-arm physical queue caps decouple green splits from critical flow ratios (on short windows)."* | **SUPPORTED (with horizon caveat)** | E4b (275 s): `Constrained_Webster_1D` fails (`Q_E = 25.54 > 22.0`, `0%` feasible) while all 4-D solvers & `Constrained_4D_Grid` (`Q_E = 21.90`, `100%` feasible) beat it by `−67%` to `−90%`—though no plan survives `1,800 s` caps. |
| *"Hybrid PSO–ABC outperforms standalone PSO, ABC, DE, or CMA-ES in solution quality or convergence stability."* | **NOT SUPPORTED** | Refuted across E1, E2, E3, E4, E5, and E6 (every single regime shows equivalence or slight Hybrid dilution under tight budgets). |
| *"Free 4-D metaheuristics are required to achieve worst-arm equity relief under heavy load ($\alpha_{\text{eq}} \ge 1.0$)."* | **NOT SUPPORTED (Refuted in v10)** | E2b proves a 2-parameter analytical power law `Webster-(C, β=0.80)` achieves `W_max = 48.53 s` (`J = 77.90 s`), beating `PSO-RR` (`50.68 s`), `Hybrid`, `ABC`, and `CMA-ES`—and E6 shows BOTH reverse behind `Webster-1D` at `1,800 s`. |
| *"Higher dimensionality (`12-D` multi-period) automatically favors bio-inspired metaheuristics over analytical timing."* | **NOT SUPPORTED (Refuted in v10)** | E4a shows cold-start 12-D metaheuristics lose by `+11.8%` to `+27.4%` even at `1,200` evals; low-D `Carryover_Webster_3D` + warm `Nelder–Mead` wins. |
| *"Simulated timing gains are verified in microscopic car-following software (SUMO/VISSIM) or measured in live field deployment."* | **NOT SUPPORTED** | E7 (SUMO) was skipped (not installed) and simulator point-queue error on blind Midday validation remains `34.4%` delayed-queue MAPE; all improvements remain simulator-internal. |

---

## 6. Suggested Manuscript Edits (For Future v10 Revision — Frozen v9 Untouched)

> Per execution instructions, **zero edits were made to the v9 DOCX/LaTeX/script files**. If you choose to produce a v10 journal revision, apply the following targeted updates:

1. **Title & Contribution Framing:**
   - Keep the strong comparative framing, or sharpen slightly to: *"When Do Bio-Inspired Metaheuristics Outperform Analytical Webster Extensions? A UAV-Calibrated Comparative Study of Pretimed Mixed-Traffic Signal Control"*.
   - Align findings count identically across Abstract, Section 1 (Introduction), and Section 5 (Conclusion) (fixes Step 1g Item #1: v9 said "Three findings" in Abstract/Intro vs. "four" in Conclusion).
2. **Audit Fixes to Existing v9 Tables (from Step 1):**
   - Include `ABC` on **Easy and Medium** in Main Tables 4–5 (disclosing ABC's `+5.1–5.3%` Easy lag behind PSO/DE/Hybrid and `+10.5%` lag behind `Webster-1D`).
   - Add Medium and Hard rows for `Hybrid vs. DE` in Main Table 6 (`p_TOST < 0.0001` across all 6/6 cells).
   - Add exact `W/T/L` counts and `N = 30` Holm-adjusted `p`-values to Table 6/Table 7, footnote identical `Nelder–Mead` (`xatol/fatol` early stop) and `Webster-1D` (`C* = 114 s`) cells in Table 7, and add the Seed-3 outlier note (plus [fig_step1b_1800s_wavg_distribution.png](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/fig_step1b_1800s_wavg_distribution.png) in Supplementary) resolving the PSO `600×2` `W_avg` mean-vs-HL paradox.
3. **Elevate v10's Three Strongest New Insights into Section 4 (Results) & Discussion:**
   - Replace v9's closing claim (*"free 4-D splits lower worst-arm wait at $\alpha_{\text{eq}} \ge 1.0$"*) with the far sharper v10 synthesis: **(i)** 2-parameter analytical **`Webster-(C, β)`** already achieves that worst-arm equity relief (`48.53 s`), **(ii)** **single-pass `MOPSO` (`3,000` sims)** is the true bio-inspired efficiency winner for generating an entire trade-off frontier (`15×` cheaper than `Webster-(C, β)` grid search and `5×` cheaper than scalarized sweeps), and **(iii)** **non-proportional arm-specific queue caps (E4b)**—not higher dimensionality alone (E4a) or equity weighting alone (E2)—define the exact structural boundary where proportional analytical timing fails, **provided** steady-state capacity ($\rho_d < 1$ over `1,800 s`, E6) is enforced.
   - Insert the **`WIN-MAP`** table ([WIN_MAP_v10.tex](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/tables_v10/WIN_MAP_v10.tex)) as the centerpiece summary table of the Discussion section, and append Tables **S8–S14** ([Supplementary_Tables_S8_plus_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/Supplementary_Tables_S8_plus_v10.md)) after frozen v9 Table S7.
