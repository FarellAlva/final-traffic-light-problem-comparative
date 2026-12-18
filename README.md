# Analytical Webster Timing versus Metaheuristics (PSO, ABC, and Hybrid PSO–ABC) for Signal Control of Motorcycle-Dense Intersections Calibrated from UAV Video

> **Research & Bio-Inspired Computing Repository — Informatics, Universitas Pradita**  
> **Authors:** Farell Alvaro Theriono, Mickhael Niklas ([ORCID: 0009-0003-5389-5186](https://orcid.org/0009-0003-5389-5186)), Handri Santoso  
> **UAV Source Data:** 4K UHD nadir UAV footage (`3840 × 2160 @ 59.94 fps`, `11m 33s` total; `272 s` Morning 11:00 WIB & `275 s` Midday 12:00 WIB at a 4-arm Indonesian urban intersection with `46.8%` motorcycle share)  
> **Raw Video Note:** The raw `7.09 GB` UAV recording in `data_generation_baseline/video_drone_real/` is git-ignored (see [`README_VIDEO_ASLI.txt`](data_generation_baseline/video_drone_real/README_VIDEO_ASLI.txt)); compact annotated 720p preview videos (`< 14 MB`), full tracking CSVs (`106,321` rows), calibration audits, and experiment logs are tracked directly in this repository.

---

## 1. Study Overview & End-to-End Pipeline

This repository implements an end-to-end, preregistered comparative evaluation of **analytical Webster extensions** (`Webster Clamped`, `Webster-1D`, `Webster-(C, β)`, `Robust Webster-1D`, `Carryover Webster-3D`) against **bio-inspired metaheuristics** (`PSO`, `ABC`, `Hybrid PSO–ABC` Default & Tuned, `MOPSO`, `DE`, `GA`, `NSGA-II`) and **continuous optimization baselines** (`CMA-ES`, `Nelder–Mead`) on a UAV-calibrated MKJI 1997 point-queue intersection simulator.

```text
[4K Nadir UAV Video — Morning 11:00 (272 s) & Midday 12:00 (275 s)]
   │
   ▼  data_generation_baseline/code/01_prepare_segments.py → 03_detect_and_track.py
[ORB+RANSAC Stabilization → YOLO11m-OBB (4W) + BG-Residual (Motorcycles) + ByteTrack]
   │  Three-tier CV Audit (08_validate_cv_accuracy.py): Unseen 4W F1 = 0.981, Moving Crossing Recall = 95.0%
   ▼  04_extract_traffic_metrics.py → 05_build_sim_dataset.py → 09_audit_calibration_and_mkji.py
[MKJI 1997 Point-Queue Simulator Calibration (F_calib = 0.5800 on Morning; Midday Held Out)]
   │  Hold-out Saturation MAPE = 8.69% (EAST 1.8%, WEST 15.6%) | Matched-FOV Queue MAPE = 34.4%
   ▼  fitness.py + experiments/run_comparative_experiments.py + experiments_v10/run_e1..e6_*.py
[Out-of-Sample Evaluation: 100 Unseen Seeds (275 s) + 50 Unseen Steady-State Seeds (1,800 s)]
   │  Equal 3,000 sim/run budget • R = 5 CRN • Friedman + Holm-Wilcoxon + ±5% TOST Equivalence
```

---

## 2. UAV Calibration, Demand Regimes & Objective Formulation

### 2.1 Field Measurements & Calibration
- **Intersection Geometry (non-LTOR effective widths):** `NORTH = 2L` (`6.23 m`), `EAST = 3L` dominant arterial (`8.41 m`, `54.9%` of volume), `SOUTH = 2L` minor (`6.35 m`, `4.5%`), `WEST = 3L` arterial (`8.99 m`).
- **Observed Traffic Mix:** `51.1%` cars/MPVs, `46.8%` motorcycles, `2.1%` heavy vehicles (`0.6316 PCU/veh` under MKJI 1997 protected equivalents: $\text{emp}_{\text{MC}} = 0.20$, $\text{emp}_{\text{HV}} = 1.30$).
- **Inferred Field Signal Plan (`data/existing_signal_baseline.json`):** Fixed-time 4-phase sequence (`EAST → WEST → NORTH → SOUTH`), cycle $C = 115.1\text{ s}$ with intergreen $16.0\text{ s}$ (`3.0 s` yellow + `1.0 s` all-red per phase).
- **Cross-Session Calibration (`data/simulator_calibration_report.json`):** Single scalar $F_{\text{calib}} = 0.5800$ fit strictly on Morning sustained discharge waves (`gaps ≤ 1.8 s`), yielding per-arm capacities $S_d \in [3{,}433,\,4{,}953]\text{ veh/h}$. Held-out Midday validation achieves `8.69%` saturation-flow MAPE (`1.8%` EAST, `15.6%` WEST) and `34.4%` matched-FOV delayed-queue MAPE; all optimization comparisons are reported honestly as simulator-internal benchmarks.

### 2.2 Three Evaluation Regimes

| Regime | Data Source | Total Flow | Saturation Ratio ($Y$) | Cycle Bound ($C$) |
| :--- | :--- | :---: | :---: | :---: |
| **Easy** (`S1_SIANG_1200_REAL`) | **Observed Real UAV** (Midday 12:00 WIB) | `3,220 veh/h` | `0.491` | $60 \le C \le 180\text{ s}$ |
| **Medium** (`S2_PAGI_1100_REAL`) | **Observed Real UAV** (Morning 11:00 WIB) | `3,812 veh/h` | `0.575` | $60 \le C \le 180\text{ s}$ |
| **Hard** (`S3_SORE_1700_PROJECTED`) | **Synthetic Parametric Stress** ($1.35\times$ Morning) | `5,146 veh/h` | `0.776` | **Strict $60 \le C \le 120\text{ s}$** |

### 2.3 Fitness & Objective Functions ([`fitness.py`](fitness.py))
Decision vector $x = [g_N,\, g_E,\, g_S,\, g_W]$ with pedestrian-cleared bounds $G_{\min} = 10.0\text{ s}$, $G_{\max} = 60.0\text{ s}$, and $C(x) = \sum g_d + 16.0\text{ s}$:

1. **Primary Objective — Equity-Penalized Delay (pure seconds, $\alpha_{\text{eq}} = 0.50$):**
   $$J_{\text{eq}}(x) = W_{\text{avg}}(x) + \alpha_{\text{eq}}\,W_{\max}(x) + P(x)$$
2. **Webster-Aligned Mean Delay ($\alpha_{\text{eq}} = 0.0$):** $J(x) = W_{\text{avg}}(x) + P(x)$.
3. **Quadratic Constraint Penalty $P(x)$:** `50.0` per $\text{s}^2$ for green-bound violations and `25.0` per $\text{s}^2$ for cycle-bound violations ($P(x) = 0$ for feasible plans).
4. **Selection Fitness (ABC / Hybrid onlooker roulette):** $F(x) = \frac{1}{1 + \max(0,\, J(x))}$.
5. **Multi-Objective (MOPSO & NSGA-II):** Simultaneous Pareto minimization of $(W_{\text{avg}}(x) + P(x),\; W_{\max}(x) + P(x))$, scored via 2-D Hypervolume (`HV`, reference point `(40.0, 75.0) s`).

---

## 3. Key Empirical Findings

All stochastic optimizers share an identical `600 candidates × 5 CRN seeds = 3,000 sims/run` budget (`N = 30–50` runs) and are tested strictly out-of-sample on `100` unseen `275 s` seeds (`5000–5099`) and `50` unseen `1,800 s` steady-state seeds (`6000–6049`). Practical superiority requires $\ge 5\%$ relative Hodges–Lehmann gain, 95% CI excluding 0, and Holm-adjusted $p < 0.05$; practical equivalence uses $\pm 5\%$ TOST.

### 3.1 Core 6-Model Performance Summary

| Model | Easy `275 s` ($J_{\text{eq}}$) | Medium `275 s` ($J_{\text{eq}}$) | Hard `275 s` ($J_{\text{eq}}$) | 3-Regime Avg Saving vs. Field | Hard `1,800 s` Steady-State ($J_{\text{eq}}$) | Hard Multi-Obj. Pareto `HV ↑` (Cost) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Field Existing (`115.1 s`)** | `47.40 s` | `48.78 s` | `67.22 s` | `0.0%` *(baseline)* | `220.5 s` | — |
| **Webster-1D** *(Analytical)* | **`33.84 s`** | **`37.48 s`** | `54.33 s` | **`+23.6%` (#1)** | **`59.6 s` (−73%, #1)** | `313.9` (`3.1k` sims) |
| **Webster Clamped** *(Classic)* | `34.57 s` | `38.50 s` | `56.72 s` | `+21.3%` | — | `189.7` *(1 fixed point)* |
| **Hybrid PSO–ABC (Tuned)** | `36.21 s` | `39.98 s` | `53.84 s` | `+20.5%` *(≈ PSO)* | `62.5 s` *(≈ PSO)* | `356.6` (`15k` sims, 5-α) |
| **PSO** *(Canonical)* | `36.68 s` | `40.88 s` | `53.81 s` | `+19.6%` | `61.3 s` | `358.6` (`15k` sims, 5-α) |
| **ABC** | `38.59 s` | `41.15 s` | `54.02 s` | `+18.0%` | — | `358.3` (`15k` sims, 5-α) |
| **MOPSO** *(Multi-Objective)* | — | — | `W_max 47.35 s` | *Pareto multi-option* | *Requires $\rho < 1$ check* | **`385.9` (`3k` sims, #1)** |

*(Additional comparators evaluated in `experiments_v10/` and `results_v10/`: `Webster-(C, β)` `HV = 396.6` at `45.8k` sims, `CMA-ES` `60.8 s` at `1,800 s`, `DE`, `GA`, `Nelder–Mead`, `NSGA-II`, `Random Search`, `Robust Webster-1D`, and `Carryover Webster-3D`.)*

### 3.2 Four Scientific Conclusions
1. **Honest Null Result for Hybrid PSO–ABC:** Both default and validation-tuned `Hybrid PSO–ABC` are practically equivalent to canonical `PSO`, `DE`, and `CMA-ES` within $\pm 5\%$ TOST (`< 0.3 s` difference on Hard; worse by `+7%` under tight `240×2` steady-state budgets). Stability gains come from `R = 5` CRN variance control rather than hybridization.
2. **Webster-1D is the Default Daily & Steady-State Standard:** Across observed daytime regimes, cross-session transfer (`+5%` to `+13%` over swarms), `±15%` demand perturbations (`Robust Webster-1D`: `186 s` vs. `209 s` `CVaR_85` at `1,800 s`), and direct `30-minute` steady-state optimization (`59.6 s`, `-73%` vs. field `220.5 s`), analytical Webster extensions match or outperform all single-objective metaheuristics at negligible compute cost.
3. **Where Bio-Inspired Search Genuinely Wins:**
   - **Multi-Objective Trade-offs (`MOPSO`):** Produces a full 19-point fast-vs-fair Pareto front in a single `3,000`-sim pass (`HV = 385.9`, cutting worst-arm wait to `47.35 s`) — **15× cheaper** than `Webster-(C, β)` (`45.8k` sims) and **5× cheaper** than 5-weight scalarized `PSO`/`Hybrid`/`ABC` sweeps (`15k` sims), while outperforming `NSGA-II` (`HV = 296.7`) at equal budget.
   - **Non-Proportional Hard Queue Caps:** Under hard physical FOV queue caps (`Q_E ≤ 22`, `Q_W ≤ 19`), proportional Webster rules become `0%` feasible while free 4-D solvers cut penalized cost by `67%–80%` on `275 s` windows.
4. **Short-Window Evaluations Can Reverse Rankings:** Testing `275 s`-optimized high-equity ($\alpha = 1.0$) plans over `1,800 s` triggers **5 rank reversals** (`78 → 167.5 s`) due to eastbound oversaturation ($\rho > 1$). Steady-state horizon verification is mandatory before field deployment.

---

## 4. Repository Structure & Deliverables

The final manuscripts and presentation deck are placed directly in the **repository root** for quick access (and mirrored in `paper_juti/` and `presentation/`). All internal preregistration, audit, and progress reports are organized under `docs/`.

```text
final-traffic-light-problem-comparative/
├── JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light.pdf                  # Final Paper PDF (English)
├── JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_ID.pdf               # Final Paper PDF (Indonesian)
├── Presentasi_Webster_Metaheuristik_UAV_Pradita_Final.pptx               # Final 16-slide Pradita deck
├── paper_juti/                         # Complete submission package: EN & ID (.docx/.pdf), supplements, 44 refs & figures
│   ├── JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light(.docx/.pdf & _ID)
│   ├── Supplementary_Material_JUTI(.docx/.pdf & _ID)                    # Supplementary Tables S1–S14
│   ├── references_mendeley_44.bib / .ris & verified_references_44.json  # 44 verified peer-reviewed refs
│   ├── referensi/                                                       # Downloaded reference PDFs
│   └── figures/                                                         # Publication figures (PNG)
├── presentation/
│   ├── Presentasi_Webster_Metaheuristik_UAV_Pradita_Final.pptx / .pdf   # Final 16-slide deck (3 embedded videos)
│   └── media_clips/                                                     # Compact H.264 MP4 video clips & diagrams
├── docs/                               # Preregistration, signal/data audits, experiment reports & changelog (.md)
├── data_generation_baseline/
│   ├── code/                           # 01–09 UAV tracking, extraction, calibration & CV audit pipeline
│   ├── video_processed/                # Annotated 720p UAV tracking & timer preview videos
│   └── video_drone_real/               # Git-ignored 4K raw footage (see README_VIDEO_ASLI.txt)
├── data/                               # Extracted tracks CSV, observations, calibration & trajectory samples
├── simulator/                          # Interactive 2D visual traffic simulator (pygame)
├── experiments/                        # Core benchmark runners, statistical analysis, diagnostics & sanity tests
├── experiments_v10/                    # Preregistered E1–E6 experiment runners & solvers (MOPSO, CMA-ES, NSGA-II)
├── results/ & results_v10/             # Raw per-run CSVs, statistical JSONs, LaTeX tables & manifest
├── headless_sim.py                     # MKJI 1997 cyclostationary point-queue simulator
├── fitness.py                          # Equity-Penalized Delay J_eq(x), penalties P(x), & 5-case audit
├── observation_data.py                 # Calibrated UAV traffic dataset loader
└── pso_optimizer.py / abc_optimizer.py / hybrid_pso_abc.py / de_ga_optimizers.py
```

---

## 5. Reproducing the Pipeline

```bash
# 1. Verify fitness function & 5-case pre-optimization sanity audit
python fitness.py

# 2. (Optional) Re-run UAV extraction & calibration audit (requires tracking outputs / raw video)
cd data_generation_baseline/code
python 04_extract_traffic_metrics.py
python 05_build_sim_dataset.py
python 08_validate_cv_accuracy.py
python 09_audit_calibration_and_mkji.py
cd ../..

# 3. Run core comparative benchmarks & statistical analysis
python experiments/run_comparative_experiments.py
python experiments/statistical_analysis.py

# 4. Run preregistered extended suites (E1–E6: Webster-informed, MOO/MOPSO, Robustness, 1,800 s)
python experiments_v10/step0_regression_check.py
python experiments_v10/run_e5_hybrid_tuning_and_cmaes.py
python experiments_v10/run_e1_webster_informed.py
python experiments_v10/run_e2_equity_and_moo.py
python experiments_v10/run_e3_robustness_transfer.py
python experiments_v10/run_e4_extended_space.py
python experiments_v10/run_e6_horizon_1800s.py

# 5. Launch interactive 2D traffic simulator visualization
cd simulator
python simulator.py
```

---

## 6. Limitations & Future Work

- Field observations come from a single Indonesian urban intersection (`~9` usable minutes across Morning and Midday); `Hard` (`1.35×`) is a synthetic stress projection that preserves daytime directional asymmetry.
- Hold-out delayed-queue error is `34.4%` (`EAST` over-prediction), so all savings are strictly simulator-internal.
- Future work includes micro-simulation cross-validation in **SUMO** (explicit motorcycle sub-lane filtering) and coordinated multi-intersection corridors.
