# V10 Repository Inventory & Step 0 Regression Check

- **Repository root:** `d:\biocomputing-7\final-traffic-light-problem-comparative`
- **Frozen v9 Git commit (`HEAD`):** `cde38f35d82f9f3c51281ac3a0a99a48f864fe24`
- **Hardware & Python environment:** 16 logical CPUs (14 `ProcessPoolExecutor` workers used), Python 3.12, `numpy` OK, `scipy` OK, `matplotlib` OK.
- **Missing external packages (logged transparently):**
  - `cma`: not installed → implement self-contained canonical Hansen (2016) CMA-ES in `experiments_v10/solvers_v10.py`.
  - `pymoo`: not installed → implement self-contained canonical Deb et al. (2002) NSGA-II (fast non-dominated sort + crowding distance + SBX + polynomial mutation) and MOPSO in `experiments_v10/solvers_v10.py`.
  - `sumo` / `traci` / `sumolib`: not installed (`shutil.which("sumo") -> None`) → E7 (SUMO cross-check) will be logged as skipped per execution policy.

---

## 1. Frozen Core Simulator & Observation Data (Untouched in v10)
| Component | Path | Key Frozen Constants / Scope |
| :--- | :--- | :--- |
| Point-queue simulator | `headless_sim.py` (`FastIntersectionSimulator`) | `F_calib = 0.5800`, `L = 16.0 s` (`Y=3.0, AR=1.0, SU=1.0, EG=1.0`), `W_e = {N:6.23, E:8.41, S:6.35, W:8.99} m`, `PCU = 0.6316`, `LTOR = {N:0.77, E:0.254, S:0.0, W:0.0}`, phase order `EAST → WEST → NORTH → SOUTH`, cyclostationary 10-decile Morning feeder (`C_up = 115.1 s`), FIFO CRN arrival cache (`_ARRIVAL_STREAM_CACHE`). |
| Fitness & constraints | `fitness.py` (`TrafficFitnessEvaluator`) | `G_MIN = 10.0 s`, `G_MAX = 60.0 s`, `CYCLE_MIN = 60.0 s`, `CYCLE_MAX = 180.0 s` (Hard override `120.0 s`), `J_eq = W_avg + alpha_eq * W_max + P(x)` (`alpha_eq = 0.50`), `mean_wait_only` (`W_avg + P(x)`), `0.1 s` quantization. |
| Demand profiles | `observation_data.py`, `data/observations.json`, `data/drone_real_metrics.json` | Easy (Midday 12:00 Real: `3,220 veh/h`, `Y=0.491`), Medium (Morning 11:00 Real: `3,812 veh/h`, `Y=0.575`), Hard (Synthetic `1.35×` Morning: `5,146 veh/h`, `Y=0.776`, `C ≤ 120 s`). |
| 30-s demand bins | `data/drone_real_bins_30s.csv` | 18 empirical 30-second bins (`pagi_1100` bins 1–9, `siang_1200` bins 1–9) with per-arm vehicle counts, PCUs, and queue snapshots (source for E4a multi-period `K=3`). |
| Calibration & CV audits | `data/simulator_calibration_report.json`, `data/cv_validation_report.json` | Morning-to-Midday saturation MAPE `8.69%` (`E 1.79%, W 15.60%`), FOV queue MAPE `34.43%`, Unseen-12 4W F1 `0.981`, moving crossings `57/60 = 95.0%`. |

---

## 2. Frozen v9 Solvers & Baselines
| Solver / Baseline | Source File & Class/Function | Frozen v9 Settings |
| :--- | :--- | :--- |
| PSO (Canonical) | `pso_optimizer.py` (`PSOOptimizer`, `PSOConfig`) | `num_particles=30`, `w=0.7298`, `c1=c2=1.49618`, `v_max=10.0`, `max_evals=600` (× `R=5` CRN = 3,000 sims). |
| ABC (Canonical) | `abc_optimizer.py` (`ABCOptimizer`, `ABCConfig`) | `SN=15` (30 bees), `limit=60`, `max_evals=600`. |
| Hybrid PSO–ABC | `hybrid_pso_abc.py` (`HybridPSOABCOptimizer`, `HybridConfig`) | `population_size=30`, `w=0.7298`, `c1=c2=1.49618`, `bee_refinement_ratio=0.50`, `stagnation_limit=4`, `enable_bee_refinement=True`, `enable_scout_reset=True`. |
| DE/rand/1/bin | `de_ga_optimizers.py` (`DEOptimizer`) | `population_size=30`, `F=0.5`, `CR=0.9`, `max_evals=600`. |
| GA (SBX) | `de_ga_optimizers.py` (`GAOptimizer`) | `population_size=30`, `pc=0.9`, `eta_c=15`, `pm=0.25`, `max_evals=600`. |
| Random Search | `de_ga_optimizers.py` (`run_random_search_benchmark`) | Uniform random in `[G_min, G_max]^4`, `max_evals=600`. |
| Analytical Webster | `de_ga_optimizers.py` (`compute_webster_optimal_plan`) | `C_web = (1.5L+5)/(1-Y)`, proportional `y_d/Y` splits; `clamp_cycle=True` (proportional shedding to `C_max`) & `False` (no cycle cap, `G ≤ 60 s`). |
| Webster-1D | `run_v8_verification.py` (`run_webster_1d_search`) | 1-D cycle grid `C ∈ [60, C_max]` (1 s step), proportional `y_d/Y` splits, ranked on validation seeds `4000–4049`. |
| Nelder–Mead 4-D | `run_v8_verification.py` (`_run_single_nelder_mead`) | 3 multi-starts (Cold random vs. Webster-warm), `initial_simplex` step `4.5 s`, equal `600` evals × `R=5` CRN. |
| 4-D Reference Grid | `run_grid_and_sensitivity.py` → `results/coarse_grid_reference.json` | 3 s coarse grid + 1 s local refinement (25,250 evals), validation-selected (`4000–4049`) → unseen test (`5000–5099`). |

---

## 3. Frozen Seed Lists & Result Files
| Seed Set | Values | Usage |
| :--- | :--- | :--- |
| Optimizer run seeds | `1..50` (275 s); `1..30` (Pareto); `1..20` (v8/v9 1,800 s) | Paired RNG & CRN training seeds per run. |
| CRN training seeds | `[700 + seed * 10 + k for k in range(R)]` (`R=5` at 275 s; `R=2` at 1,800 s) | Common Random Numbers shared identically across solvers per seed. |
| Validation seeds | `4000..4049` (`VAL_SEEDS_50`); `4000..4019` (`VAL_SEEDS_20`); `4000..4009` (`VAL_10`) | Strictly disjoint selection/tuning seeds (Webster-1D, grid, Top-10 re-ranking, E5 tuning). |
| Unseen 275 s test seeds | `5000..5099` (`TEST_SEEDS_100`) | 100 unseen test realizations evaluated once out-of-sample. |
| Unseen 1,800 s test seeds | `6000..6049` (`LONG_TEST_SEEDS_50`) | 50 unseen 30-min steady-state realizations (+300 s prepended warm-up). |

### Exact Source Mapping for Frozen v9 Supplementary Tables S1–S7
- **Table S1 (Hardware & CV):** `data/cv_validation_report.json` → `paper_juti/generate_supplementary_v9.py`
- **Table S2 (5-Case Sanity):** `test_sanity.py` → `paper_juti/generate_supplementary_v9.py`
- **Table S3 (R=1 vs R=5 & Re-Ranking):** `results/r1_vs_r5_ablation.json`, `results/overfit_reranking_ablation.json` (generated by `run_comparative_experiments.py` & `run_v6_diagnostics.py`)
- **Table S4a/S4b (|∂J/∂g| & Multi-Margin TOST):** `results/equivalence_margin_derivation.json`, `results/wilcoxon_tests.json`, `results/wait_only_statistical_summary.json`, `results/v8_verification_experiments.json`, `results/v9_verification_experiments.json`
- **Table S5 (Sensitivity & 2-D Regime Map):** `data/simulator_calibration_report.json`, `results/sensitivity_analysis.json`, `results/regime_map_2d.json` (generated by `run_grid_and_sensitivity.py` & `run_v6_diagnostics.py`)
- **Table S6a/S6b/S6c (Webster-1D, NM, Pareto CIs, 1,800 s):** `results/v8_verification_experiments.json`, `results/v9_verification_experiments.json`
- **Table S7a/S7b (Full Unmerged 275 s Solvers):** `results/comparative_experiments.csv`, `results/comparative_wait_only.csv`

---

## 4. Step 0 Exact Regression Check (`experiments_v10/step0_regression_check.py`)
| Check | Frozen v9 Value | Reproduced Value | Abs Diff | Status |
| :--- | :---: | :---: | :---: | :---: |
| Easy Webster-1D $J_{\text{eq}}$ | `33.8411 s` (`[10.0, 22.9, 10.0, 12.1]`) | `33.8411 s` (`[10.0, 22.9, 10.0, 12.1]`) | `0.000000` | **PASS (bit-exact)** |
| Medium Hybrid PSO–ABC (seed=1) | `38.5997 s` (`[10.0, 31.0, 10.3, 14.7]`, 50-run mean `40.1119`) | `38.5997 s` (`[10.0, 31.0, 10.3, 14.7]`) | `0.000000` | **PASS (bit-exact)** |
| Speed Benchmark (`dt = 0.5 s`) | — | `6.20 ms/sim` (275 s); `14.15 ms/sim` (1,800 s; `2.28×` wall ratio) | — | **Verified** |

Raw check output saved to `results_v10/step0_regression_check.json`.
