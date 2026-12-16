# PREREGISTRATION — v10 Comparative & Extended-Regime Study

- **Preregistration timestamp:** 2026-12-16 10:05 WIB (locked **prior** to executing E1–E7)
- **Frozen v9 base commit:** `cde38f35d82f9f3c51281ac3a0a99a48f864fe24`
- **Immutability policy:** Sections 1–5 below are frozen as written. Any runtime fallback or methodological adjustment required during execution will be appended solely under Section 6 (*Appended Deviations*) without altering Sections 1–5.

---

## 1. Frozen Simulator, Constraints, and Seed Disjointness
All v10 experiments reuse the frozen v9 MKJI 1997 point-queue simulator (`headless_sim.py`, `fitness.py`) without recalibration:
- Fixed physics: `F_calib = 0.5800`, `W_e = {N: 6.23, E: 8.41, S: 6.35, W: 8.99} m`, `PCU = 0.6316`, `LTOR = {N: 0.77, E: 0.254, S: 0.0, W: 0.0}`, `L = 16.0 s/cycle`, `dt = 0.5 s`, phase sequence `EAST → WEST → NORTH → SOUTH`, cyclostationary 10-decile Morning feeder.
- Frozen Clerc–Kennedy parameters across PSO and all Hybrid PSO–ABC variants: `w = 0.7298`, `c1 = c2 = 1.49618`, `v_max = 10.0 s`.
- Disjoint seed partitions:
  - **Training CRN seeds per run `s`:** `[700 + s * 10 + k for k in range(R)]` (`R = 5` on 275 s; `R = 2` on 1,800 s).
  - **Validation / tuning seeds (strictly never used for testing):** `4000–4049` (`VAL_50`), `4000–4019` (`VAL_20`).
  - **Unseen 275 s test seeds (evaluated once):** `5000–5099` (`TEST_100`).
  - **Unseen 1,800 s steady-state test seeds (+300 s warm-up):** `6000–6049` (`LONG_50`).
  - **Stochastic independent runs:** `N = 30` paired seeds (`1..30`) for all new v10 experiments (reusing frozen `N = 50` v9 CSV runs where exact protocol matches, and comparing paired subsets `1..30` when pairing against new `N = 30` v10 solvers).

---

## 2. Formal Decision Criteria (Win, Minor Lead, Equivalence, Inconclusive)
Every pairwise comparison between Method A and Method B reports the paired Hodges–Lehmann (HL) shift of `(A − B)` (negative favors A for minimization; positive favors A for Hypervolume maximization), its 95% CI, paired Wilcoxon signed-rank `p`, Holm–Bonferroni adjusted `p_Holm` within the comparison family, and Wilcoxon Two One-Sided Tests (TOST) `p_TOST` at the simulator-derived **$\pm 5\%$ relative margin** ($\Delta = 0.05 \times |\text{Ref}|$):

1. **`WIN` (Practical Superiority):** ALL THREE hold:
   - Relative improvement $\ge 5.0\%$ (`|HL_shift| / Ref >= 0.05` favoring the lower-cost / higher-HV method),
   - 95% HL CI of paired difference strictly excludes `0`, AND
   - Holm–Bonferroni adjusted $p_{\text{Holm}} < 0.05$.
2. **`MINOR_LEAD` (Statistically Detectable Sub-Threshold Lead):** 95% CI excludes `0` AND $p_{\text{Holm}} < 0.05$, but relative shift $< 5.0\%$.
3. **`EQUIVALENT` (Practical Equivalence):** TOST at $\pm 5\%$ yields $p_{\text{TOST}} \le 0.05$. *(Note: a pair can simultaneously be `MINOR_LEAD` and `EQUIVALENT` when a tiny ~1–2% difference is statistically real yet practically negligible below $\pm 5\%$.)*
4. **`INCONCLUSIVE`:** Neither `WIN`/`MINOR_LEAD` nor `EQUIVALENT` is established.

---

## 3. Experimental Hypotheses & Pre-Committed Protocols (E1–E7)

### E5 — Fair Chance for the Hybrid & Strong Continuous Baseline (Run First so `Hybrid-tuned` Enters E1–E3)
- **Design:** Grid search over Hybrid PSO–ABC hyperparameters strictly on **validation seeds (`4000–4019`)** across Medium and Hard (`J_eq`, `600` evals × `R=5` = `3,000` sims/run, `N = 10` tuning seeds `101..110` disjoint from benchmark seeds `1..30`):
  - `bee_refinement_ratio` $\in \{0.25, 0.50, 0.75\}$ (elite fraction),
  - `stagnation_limit` (scout trigger) $\in \{2, 4, 8\}$,
  - `abc_limit` (bee trial abandonment / reset horizon) $\in \{30, 60, 120\}$.
  - Total grid: 27 configurations evaluated on validation seeds; the single configuration minimizing mean normalized validation rank across Medium + Hard is frozen as **`Hybrid-tuned`** and evaluated blind on unseen test seeds (`5000–5099`) across E1–E3.
- **CMA-ES Baseline:** Canonical Hansen (2016) CMA-ES (`sigma0 = 10.0 s`, box-clamped `[G_min, G_max]^4`, equal `600` evals × `R=5` = `3,000` sims/run, `N = 30`).
- **Hypothesis H-E5:** Validation-tuned `Hybrid-tuned` will remain practically `EQUIVALENT` ($\pm 5\%$) to canonical PSO, DE, and CMA-ES on 4-D 275 s regimes, confirming that lack of hybrid gain is structural rather than mis-tuning.

### E1 — Webster-Informed Search (Factorial)
- **Factors:**
  - Methods (7): `{PSO, ABC, Hybrid (v9), Hybrid-tuned (E5), DE, CMA-ES, Random Search}`.
  - Initialization / search domain (5):
    1. `Random-4D` (reused verbatim from frozen v9 CSVs for PSO/ABC/Hybrid/DE/RandomSearch; newly run for `Hybrid-tuned` & `CMA-ES`),
    2. `W-seeded` (initial population Gaussian-perturbed around `Webster-1D` plan with $\sigma = 3.0\text{ s}$ plus exact `Webster-1D` seed; full `[G_min, G_max]^4` search bounds),
    3. `W-restricted (±5 s)`,
    4. `W-restricted (±10 s)`,
    5. `W-restricted (±15 s)` (box-constrained around `Webster-1D` plan intersected with `[G_min, G_max]^4`).
  - Regimes: `Easy`, `Medium`, `Hard`.
  - Objectives: `J_eq (alpha=0.5)` and `W_avg`.
- **Budget:** Equal `600` evals × `R = 5` CRN = `3,000` sims/run (`0.825M` eval-s) per search method (`N = 30` paired seeds `1..30`); `Webster-1D` deterministic cost (`3,050` sims Hard / `6,050` Easy–Med) reported separately.
- **Hypothesis H-E1:** Seeding or restricting search around `Webster-1D` eliminates the daytime random-init overfitting penalty, bringing metaheuristics to `EQUIVALENT` ($\pm 5\%$) with `Webster-1D`, without producing a `≥5%` `WIN` on Easy, Medium, or Hard `W_avg`/`J_eq`.

### E2 — Equity & Multi-Objective Frontier
- **(E2a) Scalarized $\alpha_{\text{eq}}$ Sweep (`{0.0, 0.25, 0.50, 1.0, 2.0}`):** Run `ABC`, `Hybrid`, `Hybrid-tuned`, and `CMA-ES` (`N = 30`, `600` evals × `R = 5`, 100 test seeds) on **Hard** (completing v9's `PSO-RR` & `NM-Warm`) AND on **Easy & Medium** (`{0.0, 0.50, 1.0, 2.0}`) to test whether equity trade-offs hold on daytime loads.
- **(E2b) Analytical 2-Parameter `Webster-(C, β)`:** Generalizes proportional splitting to $g_d \propto y_d^\beta$ across $\beta \in \{0.10, 0.20, \dots, 1.50\}$ (15 values) × cycle $C \in [60, C_{\max}]$ (1 s step), selected strictly on validation seeds (`4000–4049`, cost reported explicitly), tested once on `5000–5099`.
  - **Hypothesis H-E2b:** By lowering $\beta < 1$ to shift green share toward minor arms, `Webster-(C, β)` breaks `Webster-1D`'s `55.30 s` worst-arm floor and reproduces (within $\pm 5\%$ `EQUIVALENT`) `PSO-RR`'s worst-arm relief (`50.68 s` at $\alpha = 1.0$, `49.80 s` at $\alpha = 2.0$).
- **(E2c) Multi-Objective NSGA-II & MOPSO (Single-Run $W_{\text{avg}}$ vs. $W_{\max}$ Pareto Front):**
  - Run canonical `NSGA-II` (pop `30`, `600` evals × `R = 5` = `3,000` sims AND `15,000`-sim matched-to-5-weight-sweep run, `N = 30` runs) and `MOPSO` (pop `30`, archive `30`, `3,000` sims, `N = 30` runs) on Hard (`C ≤ 120 s`).
  - Metrics on 100 unseen test seeds: **Hypervolume (HV)** against fixed reference point `(W_avg_ref = 40.0 s, W_max_ref = 75.0 s)`, **IGD** against the pooled non-dominated set across all E2 methods, and total simulator-call cost ratio vs. 5-weight scalarized sweeps & `Webster-(C, β)`.

### E3 — Robustness & Out-of-Distribution Transfer
- **(E3a) Cross-Session Transfer:** Evaluate Morning-optimized plans (`Medium` regime) blindly on Midday (`Easy`, 100 test seeds) and Midday-optimized plans blindly on Morning (`Medium`, 100 test seeds) across `Webster`, `Webster-1D`, `Nelder–Mead`, `PSO`, `ABC`, `DE`, `Hybrid`, `Hybrid-tuned`, `CMA-ES`. Metrics: mean $J_{\text{eq}}$, P90 delay, degradation vs. in-distribution optimum.
- **(E3b) Input Perturbation ($\pm 15\%$ Per-Arm Saturation & Arrival Perturbations, Synthetic Robustness Benchmark):**
  - Generate `100` fixed LHS/seeded perturbed scenarios (per-arm `sat_mult_d ∈ [0.85, 1.15]` and `arr_mult_d ∈ [0.85, 1.15]` around Hard/Medium nominal, split `50` training-perturbation scenarios + `50` disjoint unseen test-perturbation scenarios).
  - **Fair information parity:** Robust metaheuristics (`PSO`, `ABC`, `Hybrid`, `Hybrid-tuned`, `DE`, `CMA-ES`, `N = 30`) optimize both **Mean $J_{\text{eq}}$** and **$\text{CVaR}_{85}$** over the training perturbation set (`600` evals × `5` sampled scenarios = `3,000` sims/run); **Robust `Webster-1D`** selects its cycle `C*` on the EXACT same training perturbation set under both Mean and $\text{CVaR}_{85}$; nominal-only versions of every method are reported alongside.
  - Metrics on 50 unseen test perturbation scenarios: Mean $J_{\text{eq}}$, P90 delay, and degradation vs. per-scenario oracle/nominal.

### E4 — Extended Decision Spaces (Explicitly Labeled **SYNTHETIC**)
- **(E4a) Synthetic 12-D Multi-Period Plan (`K = 3` Sequential Periods with Continuous Queue Carryover):**
  - Derived from `data/drone_real_bins_30s.csv`: partition Morning+Midday+Synthetic-Surge into `K = 3` contiguous 275 s periods (`P1: Midday bins`, `P2: Morning bins`, `P3: 1.35× Surge bins`, total `825 s` + `120 s` warm-up) where residual queues at the end of Period $k$ carry directly into Period $k+1$ (no reset!). Decision vector is 12-D `[g_1..g_4, g_5..g_8, g_9..g_12]`.
  - Equal-strength baselines: (i) **Independent Per-Period `Webster-1D`** (`3 × 1-D`), and (ii) **Joint Carryover `Webster-3D`** (searching `[C_1, C_2, C_3]` with carryover on validation seeds).
  - Search solvers: `PSO`, `ABC`, `Hybrid`, `Hybrid-tuned`, `DE`, `CMA-ES`, `Random Search` (`N = 30`, `600` evals × `R = 5` = `3,000` sims/run — plus a `1,200`-eval budget check if 12-D under-converges, logged explicitly).
- **(E4b) Synthetic Tightly Constrained Plan (High $G_{\min}$ + Hard FOV Queue Caps):**
  - Per-arm minimum greens `G_min = {N: 15.0, E: 20.0, S: 15.0, W: 18.0} s` (`C ≤ 120.0 s` on Hard) PLUS mean standing-queue constraints `Q_E ≤ 22.0 veh` & `Q_W ≤ 19.0 veh` (camera FOV capacities, enforced with feasibility-first constraint handling and quadratic violation penalty).
  - Equal-strength baselines: (i) **`Webster-1D` with clamp-and-renormalize** (enforcing per-arm `G_min` + `C ≤ 120 s` + selecting feasible `C*` on validation seeds), (ii) **Constrained `Nelder–Mead`** (`N = 30`, `3,000` sims/run), and (iii) **Constrained 4-D Grid** (validation-selected).
  - Search solvers: `PSO`, `ABC`, `Hybrid`, `Hybrid-tuned`, `DE`, `CMA-ES` (`N = 30`, `3,000` sims/run).
  - Metrics: Feasible Solution Rate (%), Feasible Mean $J_{\text{eq}}$ & 95% CI, queue-cap violation rate.

### E6 — Steady-State Horizon Verification (`T = 1,800 s + 300 s` Warm-Up)
- Re-evaluate the **top-3 plans/methods** from each scenario in **E1–E4** at `T = 1,800 s` (+ `300 s` warm-up; for E4a, `K = 3 × 600 s = 1,800 s`), across unseen seeds `6000–6049` (`50` test seeds), using **`N = 30`** independent runs for stochastic re-evaluated solvers and reporting rank changes / reversals vs. 275 s.

### E7 — Cross-Simulator Check in SUMO (Lowest Priority)
- Checked in Step 0 (`V10_INVENTORY.md`): SUMO binary, `traci`, and `sumolib` are not installed on this host. Logged transparently as **SKIPPED** per execution policy; no synthetic SUMO numbers will be generated.

---

## 4. Reporting & Integrity Guarantees
- Every search-based comparison reports BOTH simulator call count and simulated evaluation seconds (`eval-s`) alongside wall-clock time.
- Every Webster baseline receives full information parity and its strongest natural extension (`Webster-1D`, `Webster-(C, β)`, `Robust Webster-1D`, `Carryover Webster-3D`, `Constrained Webster-1D`).
- All scenarios—including every scenario where Webster wins—are reported with equal prominence in `WIN-MAP` and `REPORT_v10.md`.
- Raw per-run CSVs for every experiment and `results_v10/manifest_v10.json` (git commit, seeds, configs, software versions) are saved under `results_v10/`.

---

## 5. Fallback Order (Pre-Committed)
If compute constraints arise, reduce `N` or seeds uniformly across all compared methods and record the adjustment under Section 6. Drop order only if total compute is insufficient: `E7` (already skipped: SUMO absent) → `E4b` → `E4a` → `E3b` → reduce `N` in `E6`. Never drop Steps 0–2, E1, E2, or E5.

---

## 6. Appended Deviations (Populated Only After Execution Starts)
*(None as of preregistration lock: 2026-12-16 10:05 WIB.)*
