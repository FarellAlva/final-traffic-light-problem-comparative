# V10 Changelog (Relative to Frozen v9)

- **Frozen v9 base commit:** `cde38f35d82f9f3c51281ac3a0a99a48f864fe24`
- **v10 completion timestamp:** 2026-12-16 11:51 WIB
- **Zero-mutation verification (`git diff --name-only cde38f35d82f9f3c51281ac3a0a99a48f864fe24`):** Confirmed **0 frozen v9 files modified**. Simulator physics (`F_calib = 0.5800`, `L = 16.0 s`, MKJI widths `W_e`, `PCU = 0.6316`, `LTOR`), v9 source modules (`headless_sim.py`, `fitness.py`, `pso_optimizer.py`, `abc_optimizer.py`, `hybrid_pso_abc.py`, `de_ga_optimizers.py`), v9 CSVs/JSONs under `results/`, and the v9 manuscript/supplementary files under `paper_juti/` remain **100% untouched**.

---

## 1. Documentation & Governance Additions (Top-Level)

| File | Role |
| :--- | :--- |
| [V10_INVENTORY.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/V10_INVENTORY.md) | Step 0 complete repository map, frozen v9 seed/solver/CSV audit, environment check (SUMO/CMA/pymoo status). |
| [V10_PROGRESS.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/V10_PROGRESS.md) | Live step-by-step execution log with wall-clock timings, simulation counts, and status across Steps 0–2 and E1–E7. |
| [PREREGISTRATION_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/PREREGISTRATION_v10.md) | Immutable pre-experimental protocol locked *before* E1–E6 execution (Section 1–5 untouched; exact WIN / MINOR_LEAD / EQUIVALENT / INCONCLUSIVE criteria). |
| [V10_AUDIT_STEP1.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/V10_AUDIT_STEP1.md) | Complete Step 1 forensic audit of frozen v9 (1a–1g: identical Table 7 rows, PSO Seed-3 outlier diagnosis, Med/Hard Hybrid-vs-DE TOST, Easy/Med ABC audit, global 30-test Holm survival, `N=20` vs `N=30` 1,800 s rerun, v9 manuscript inconsistencies). |
| [V10_CHANGELOG.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/V10_CHANGELOG.md) | This exact additive diff relative to frozen v9. |
| [REPORT_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/REPORT_v10.md) | Complete v10 scientific synthesis, WIN-MAP, preregistration deviation log, skipped E7 rationale, negative results, explicit Supported vs. Unsupported claims matrix, and non-destructive suggested manuscript edits. |

---

## 2. New Config-Driven, Seeded Code (`experiments_v10/`)

| Module | Function |
| :--- | :--- |
| [step0_regression_check.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/step0_regression_check.py) | Verifies bit-exact reproduction of frozen v9 Easy `Webster-1D` (`33.8411 s`, diff `0.000000`) and Medium `Hybrid` seed 1 (`38.5997 s`, diff `0.000000`) + single-core timing & tool availability audit. |
| [step1_audit_v9.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/step1_audit_v9.py) | Executes all Step 1 audits (`1a–1g`), runs `540` long-horizon (`1,800 s`, `N=30`) paired runs, computes 6-test and 30-test Holm survival, and renders [fig_step1b_1800s_wavg_distribution.png](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/fig_step1b_1800s_wavg_distribution.png). |
| [solvers_v10.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/solvers_v10.py) | Modular v10 solver library: generalized `PSO_v10`, `ABC_v10`, `DE_v10`, `TunableHybridPSOABC_v10` (active `abc_limit`), canonical Hansen (2016) `CMAES_v10`, `RandomSearch_v10`, `NelderMead_v10`, analytical `webster_beta_split`, Deb (2002) `NSGA2_v10`, `MOPSO_v10`, exact 2-D Hypervolume & IGD, `PerturbedScenarioEvaluator`, `MultiPeriodTrafficEvaluator` (12-D carryover), `ConstrainedFOVTrafficEvaluator`, and preregistered paired Holm + TOST classifier. |
| [run_e5_hybrid_tuning_and_cmaes.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/run_e5_hybrid_tuning_and_cmaes.py) | E5a validation-only 27-config Hybrid grid (`540` runs, seeds `101..110`, `VAL_SEEDS_20`) + E5b blind 100-seed test benchmark of frozen `Hybrid-tuned` & `CMA-ES` (`360` runs, `N=30`). |
| [run_e1_webster_informed.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/run_e1_webster_informed.py) | E1 full `7 × 5 × 3 × 2` Webster-informed factorial (`5,130` new runs, `N=30`, zero fallback; reuses frozen v9 Random-4D & E5b runs). |
| [run_e2_equity_and_moo.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/run_e2_equity_and_moo.py) | E2a (`1,560` scalarized $\alpha_{\text{eq}}$ runs across Hard/Med/Easy), E2b (`4,545` analytical `Webster-(C, β)` plans), and E2c (`90` `NSGA-II` 3k/15k + `MOPSO` 3k runs + [fig_e2_pareto_webster_beta_nsga2.png](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/fig_e2_pareto_webster_beta_nsga2.png)). |
| [run_e3_robustness_transfer.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/run_e3_robustness_transfer.py) | E3a cross-session transfer (`424` Morning↔Midday evaluations, `N=30`) + E3b synthetic `±15%` per-arm perturbation benchmark (`100` scenarios, `360` robust runs under Mean & `CVaR_85`, equal-information `Robust Webster-1D` & `Robust Webster-(C, β)`). |
| [run_e4_extended_space.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/run_e4_extended_space.py) | E4a synthetic 12-D `K=3` continuous-carryover benchmark (`360` runs at 600 & 1,200 evals + `Carryover_Webster_3D`) + E4b synthetic tightly constrained `G_min=[15,20,15,18]` & FOV caps (`Q_E<=22, Q_W<=19`, `210` runs + `Constrained_Webster_1D` + `Constrained_4D_Grid`). |
| [run_e6_horizon_1800s.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/run_e6_horizon_1800s.py) | E6 steady-state `T = 1,800 s (+300 s)` verification (`558` cross-horizon transfers of E1–E4 top-3 plans + `120` direct Hard `600×2` runs for `Hybrid-tuned` & `CMA-ES`, `N=30`, seeds `6000..6049`). |
| [build_v10_deliverables.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/experiments_v10/build_v10_deliverables.py) | Programmatic builder producing Markdown + LaTeX tables (`table_E1..E6`, `WIN_MAP_v10`), Supplementary Tables **S8–S14**, E1 heatmap figure, and SHA256-verified `manifest_v10.json`. |

---

## 3. New Raw Results, Tables, Supplementary S8–S14, Figures & Manifest (`results_v10/`)

- **Raw per-run CSVs (`12` files):** `step1f_1800s_n30_runs.csv`, `e5a_hybrid_grid_validation.csv`, `e5b_hybrid_tuned_and_cmaes_runs.csv`, `e1_webster_informed_runs.csv`, `e2a_alpha_sweep_runs.csv`, `e2c_moo_runs.csv`, `e3a_cross_session_transfer.csv`, `e3b_robustness_runs.csv`, `e4a_multiperiod_12d_runs.csv`, `e4b_constrained_fov_runs.csv`, `e6_transfer_1800s_runs.csv`, `e6_direct_1800s_hybrid_tuned_cmaes.csv`.
- **Structured JSON summaries & configs (`9` files):** `step0_regression_check.json`, `step1_audit_summary.json`, `e5_hybrid_tuned_config.json`, `e5_summary.json`, `e1_summary.json`, `e2_summary.json`, `e3b_perturbed_scenarios_100.json`, `e3_summary.json`, `e4_summary.json`, `e6_summary.json`, `manifest_v10.json`.
- **Main-text-ready tables (`results_v10/tables_v10/`, Markdown + LaTeX pairs):** `table_E1_webster_informed_factorial`, `table_E2_equity_pareto_hypervolume`, `table_E3_robustness_transfer`, `table_E4_extended_synthetic_spaces`, `table_E5_hybrid_tuning_cmaes`, `table_E6_horizon_1800s_verification`, `WIN_MAP_v10`.
- **Supplementary extension (preserving v9 S1–S7 untouched):** [Supplementary_Tables_S8_plus_v10.md](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/results_v10/Supplementary_Tables_S8_plus_v10.md) (Tables **S8–S14**).
- **New diagnostic figures (`3` PNGs):** `fig_step1b_1800s_wavg_distribution.png`, `fig_e1_webster_informed_heatmap.png`, `fig_e2_pareto_webster_beta_nsga2.png`.

---

## 4. Audited JUTI v10 Manuscript, Supplementary Material, Figures & 44-Ref Mendeley Package (`paper_juti/`)

Frozen v9 manuscript files (`JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v9.docx/.pdf`, `Supplementary_Material_JUTI_v9.docx/.pdf`, `generate_juti_paper.py`, `generate_supplementary_v9.py`, `verify_juti_docx.py`, `verified_references_39.json`, `references_mendeley_39.*`) remain **100% preserved**. New v10 publication artifacts:

| File | Description |
| :--- | :--- |
| [build_verified_bibliography_v10.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/paper_juti/build_verified_bibliography_v10.py) | Preserves `[1]..[39]` verbatim and appends 5 CrossRef-verified foundational DOIs (`[40]` Nelder & Mead 1965, `[41]` Hansen & Ostermeier 2001 CMA-ES, `[42]` Deb et al. 2002 NSGA-II, `[43]` Coello Coello et al. 2004 MOPSO, `[44]` Rockafellar & Uryasev 2000 CVaR) → `verified_references_44.json`, `references_mendeley_44.bib`, `references_mendeley_44.ris`. |
| [build_v10_figures.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/paper_juti/build_v10_figures.py) | Renders 300-DPI publication figures `fig10_v10_e1_webster_informed_heatmap.png` (Main Fig. 6), `fig11_v10_pareto_and_1800s.png` (Main Fig. 7), and `figS4_v10_1800s_outlier_diagnosis.png` (Supplementary Fig. S4). |
| [generate_juti_paper_v10.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/paper_juti/generate_juti_paper_v10.py) | Builds 15-page JUTI v10 manuscript (`JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v10.docx` + synced canonical `.docx/.pdf`): resolves all Step 1 v9 audit findings (`1a–1g`), aligns 4 findings across Abstract/Intro/Conclusion, integrates E1–E6 & `WIN-MAP` (8 tables, 7 figures, 13 native OMML equations, 57 native Mendeley `CSL_CITATION` fields in strict ascending order `[1]..[44]`). |
| [generate_supplementary_v10.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/paper_juti/generate_supplementary_v10.py) | Builds 17-page companion `Supplementary_Material_JUTI_v10.docx` (+ synced canonical `.docx/.pdf`), preserving frozen Tables S1–S7, Algorithm S1, and Figs. S1–S3 verbatim while appending Tables **S8–S14** and **Fig. S4**. |
| [verify_juti_docx_v10.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/paper_juti/verify_juti_docx_v10.py) | Exhaustive 12-point XML, Mendeley 44-ref CSL, strict ascending citation order `[1]..[44]`, OMML, media, author/ORCID, and stale-v9-token audit (**12/12 PASS, 0 errors**). |
| [export_v10_pdfs.py](file:///d:/biocomputing-7/final-traffic-light-problem-comparative/paper_juti/export_v10_pdfs.py) | Microsoft Word COM PDF renderer with automatic `--end-page` header synchronization (`2026: 1 – 15`) and page PNG export for visual inspection. |
