# V10 Execution Progress Log

- **Started:** 2026-12-16 09:57 WIB
- **Frozen v9 commit:** `cde38f35d82f9f3c51281ac3a0a99a48f864fe24`
- **Workers:** 14 CPU workers (`ProcessPoolExecutor` on 16-thread host)

| Step | Description | Start (WIB) | End (WIB) | Status | Compute Used / Notes |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Step 0 | Inventory & exact v9 regression check | 09:57 | 10:03 | **DONE (PASS)** | 19.0 s wall; bit-exact `0.000000` diff on Easy Webster-1D (`33.8411 s`) & Med Hybrid seed=1 (`38.5997 s`). Speed: `6.20 ms` (275 s), `14.15 ms` (1,800 s). SUMO not installed. |
| Step 2 | Write immutable `PREREGISTRATION_v10.md` | 10:04 | 10:05 | **DONE (LOCKED)** | Locked BEFORE E1–E6 execution; defines WIN/MINOR_LEAD/EQUIVALENT/INCONCLUSIVE rules, budgets, seeds, hypotheses. |
| Step 1 | Audit v9 (1a–1g) + `N=30` 1,800 s rerun & diagnostic plot | 10:03 | 10:12 | **DONE** | `319.0 s` wall (`540` long-horizon runs, `388,800` long sims = `700M` eval-s); wrote `V10_AUDIT_STEP1.md` + `fig_step1b_1800s_wavg_distribution.png`. |
| Lib | Build modular `experiments_v10/solvers_v10.py` | 10:08 | 10:12 | **DONE** | PSO/ABC/DE/TunableHybrid/CMA-ES/NM/RS + `Webster-(C,β)` + NSGA-II/MOPSO + E3b/E4a/E4b evaluators. |
| E5 | Hybrid hyperparameter grid (val-only) + CMA-ES | 10:13 | 10:20 | **DONE** | `321.1 s` wall (`900` runs, `2.75M` sims). Frozen `Hybrid-tuned`: `bee_ratio=0.50, stag_lim=4, abc_lim=60`. `Hybrid-tuned` EQUIVALENT to `PSO` on 6/6 cells (`-0.14%` to `+0.12%`); `Webster-1D` beats `CMA-ES` on Easy/Med $J_{\text{eq}}$ (`+5.48%`/`+10.29%`). |
| E1 | Webster-informed search factorial (7 methods × 5 init/box × 3 regimes × 2 obj) | 10:21 | 11:06 | **DONE** | `2,704.6 s` wall (`5,130` new runs, `15.9M` sims, full `N=30`, zero fallback). W-seeding/box removes daytime overfitting (`36.7→34.5 s` Easy, `40.9→38.2 s` Med) to `±5%` EQUIV, yet `Webster-1D` still leads Easy/Med $J_{\text{eq}}$ and ALL 3 $W_{\text{avg}}$ regimes; `DE@W_box_pm5` reaches `-1.62%` (`MINOR_LEAD+EQUIV`) on Hard $J_{\text{eq}}$. |
| E2 | Equity & multi-objective (E2a ABC/Hybrid $\alpha_{\text{eq}}$, E2b Webster-$(C,\beta)$, E2c NSGA-II + MOPSO) | 11:06 | 11:22 | **DONE** | `949.8 s` wall (`1,560` scalar + `4,545` `Webster-(C,β)` + `90` MOO runs). `Webster-(C,β)` (`β=0.80`) drops Hard `Wmax` to `48.53 s` (`J=77.90 s` @ $\alpha=1.0$, highest `HV=396.58`, `IGD=0.810 s` @ `45.8k` sims); `MOPSO_3k` reaches `HV=385.88±24.28` in `3,000` sims (`5×` cheaper than scalarized 5-$\alpha$ `353–358` & `NSGA-II_15k` `381.43`). |
| E3 | Robustness & transfer (E3a cross-session, E3b $\pm 15\%$ perturbation mean + CVaR) | 11:23 | 11:28 | **DONE** | `279.2 s` wall (`424` transfer + `360` robust runs). E3a Morning→Midday: `Webster-1D` (`35.15 s`) WINS against ALL 6 metaheuristics (`+5.39%` to `+13.35%`); E3b Mean: EQUIV (`-0.29%` to `+0.59%`); E3b $\text{CVaR}_{85}$: `Robust_Webster_1D` (`62.81 s`) leads ALL 6 robust metaheuristics (`+3.12%` to `+5.46%`). |
| E4 | Extended decision space (E4a 12-D $K=3$ periods, E4b constrained $G_{\min}$ + FOV cap) | 11:28 | *(running)* | **IN PROGRESS** | Full `N=30` across 12-D `K=3` carryover (600 & 1,200 evals) + tightly constrained `G_min=[15,20,15,18]` & FOV caps `Q_E<=22, Q_W<=19`. |
| E6 | Horizon verification (`T=1,800 s`, `N=30`, top-3 plans from E1–E4) | — | — | PENDING | — |
| E7 | SUMO cross-simulator check | — | — | **SKIPPED (logged)** | SUMO / TraCI / sumolib not installed on host (checked in Step 0). |
| Deliverables | Manifest, S8+ tables, Main MD+LaTeX tables, WIN-MAP, Changelog, `REPORT_v10.md` | — | — | PENDING | — |
