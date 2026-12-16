"""
experiments_v10/run_e5_hybrid_tuning_and_cmaes.py
Experiment E5: Fair Chance for the Hybrid & Strong Continuous Baseline (CMA-ES).

Stage E5a (Validation-Only Hyperparameter Grid — NEVER touches test seeds):
  - 27 configurations of TunableHybridPSOABC_v10:
      bee_refinement_ratio in {0.25, 0.50, 0.75}
      stagnation_limit in {2, 4, 8}
      abc_limit in {30, 60, 120}
  - Evaluated on Medium & Hard (J_eq, 600 evals x R=5 CRN = 3,000 sims/run),
    N=10 disjoint tuning seeds (101..110), scored strictly on validation seeds 4000..4019.
  - Selects the single best configuration minimizing mean normalized validation rank across
    Medium + Hard and freezes it in results_v10/e5_hybrid_tuned_config.json.

Stage E5b (Blind Test Evaluation on 100 Unseen Test Seeds 5000..5099):
  - Runs frozen Hybrid-tuned AND canonical Hansen (2016) CMA-ES across
    Easy / Medium / Hard x {equity_delay, mean_wait_only}, N=30 paired seeds (1..30),
    600 evals x R=5 CRN = 3,000 sims/run.
  - Compares paired against frozen v9 PSO, ABC, DE, Hybrid (seeds 1..30) and Webster-1D
    with Holm-Bonferroni correction and +/-5% TOST.
"""

import csv
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fitness import TrafficFitnessEvaluator, calculate_cycle_time
from experiments_v10.solvers_v10 import (
    CMAES_v10,
    MAX_WORKERS,
    TEST_SEEDS_100,
    VAL_SEEDS_20,
    TunableHybridPSOABC_v10,
    apply_holm_to_pair_dicts,
    classify_pair,
    mean_ci95,
    train_seeds_for_run,
)

RESULTS_V9 = BASE_DIR / "results"
OUT_DIR = BASE_DIR / "results_v10"
OUT_DIR.mkdir(exist_ok=True)


def _worker_e5a_grid(args):
    comp, bee_ratio, stag_lim, abc_lim, seed = args
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp,
        horizon_sec=275.0,
        dt=0.5,
        eval_seeds=train_seeds_for_run(seed, r_reps=5),
        objective_mode="equity_delay",
        cycle_max_override=c_max,
    )
    opt = TunableHybridPSOABC_v10(
        ev,
        population_size=30,
        dimension=4,
        max_evals=600,
        bee_refinement_ratio=bee_ratio,
        stagnation_limit=stag_lim,
        abc_limit=abc_lim,
        seed=seed,
        method_label="Hybrid_Grid",
    )
    res = opt.optimize()
    val = ev.evaluate_out_of_sample(res["best_feasible_x"], VAL_SEEDS_20)
    return {
        "complexity": comp,
        "bee_refinement_ratio": bee_ratio,
        "stagnation_limit": stag_lim,
        "abc_limit": abc_lim,
        "seed": seed,
        "val_mean_J": val["oos_mean_J"],
        "val_mean_W": val["oos_mean_W"],
        "val_mean_W_max": val["oos_mean_max_arm_W"],
        "is_feasible": res["is_feasible"],
        "evals": res["evaluations"],
        "sim_calls": res["sim_calls"],
        "scout_activations": res["scout_activations"],
        "colony_restarts": res["colony_restarts"],
        "runtime_sec": res["runtime_sec"],
    }


def _worker_e5b_bench(args):
    method, comp, obj_mode, seed, tuned_cfg = args
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp,
        horizon_sec=275.0,
        dt=0.5,
        eval_seeds=train_seeds_for_run(seed, r_reps=5),
        objective_mode=obj_mode,
        cycle_max_override=c_max,
    )
    if method == "Hybrid_Tuned":
        opt = TunableHybridPSOABC_v10(
            ev,
            population_size=30,
            dimension=4,
            max_evals=600,
            bee_refinement_ratio=tuned_cfg["bee_refinement_ratio"],
            stagnation_limit=tuned_cfg["stagnation_limit"],
            abc_limit=tuned_cfg["abc_limit"],
            seed=seed,
            method_label="Hybrid_Tuned",
        )
    elif method == "CMA_ES":
        opt = CMAES_v10(ev, dimension=4, max_evals=600, sigma0=10.0, seed=seed)
    else:
        raise ValueError(method)

    res = opt.optimize()
    x = res["best_feasible_x"]
    oos = ev.evaluate_out_of_sample(x, TEST_SEEDS_100)
    return {
        "method": method,
        "complexity": comp,
        "objective_mode": obj_mode,
        "seed": seed,
        "is_feasible": res["is_feasible"],
        "evaluations": res["evaluations"],
        "sim_calls": res["sim_calls"],
        "runtime_sec": res["runtime_sec"],
        "train_cost": round(res["best_feasible_cost"], 4),
        "g_north": x[0],
        "g_east": x[1],
        "g_south": x[2],
        "g_west": x[3],
        "cycle_sec": round(calculate_cycle_time(x), 2),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_sd_seed_J": oos["oos_sd_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_max_arm_W"],
        "oos_mean_Q": oos["oos_mean_Q"],
    }


def load_v9_runs(csv_path: Path, n_first: int = 30) -> Dict[Tuple[str, str], np.ndarray]:
    tmp: Dict[Tuple[str, str], List[Tuple[int, float]]] = {}
    with open(csv_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sd = int(row["seed"])
            if 1 <= sd <= n_first:
                tmp.setdefault((row["complexity"], row["method"]), []).append((sd, float(row["oos_mean_J"])))
    return {k: np.array([v for _, v in sorted(vals)], dtype=float) for k, vals in tmp.items()}


def main():
    t0 = time.perf_counter()
    print(f"=== [E5] HYBRID HYPERPARAMETER TUNING (VAL-ONLY) & CMA-ES ({MAX_WORKERS} workers) ===")

    # ── Stage E5a: 27-config grid on validation seeds 4000..4019 ──
    bee_ratios = [0.25, 0.50, 0.75]
    stag_lims = [2, 4, 8]
    abc_lims = [30, 60, 120]
    tune_seeds = list(range(101, 111))  # 10 disjoint seeds

    grid_tasks = [
        (comp, br, sl, al, sd)
        for comp in ("medium", "hard")
        for br in bee_ratios
        for sl in stag_lims
        for al in abc_lims
        for sd in tune_seeds
    ]
    print(f"  [E5a] Launching {len(grid_tasks)} validation-only grid runs (27 configs x 2 regimes x 10 seeds)...")
    t_a = time.perf_counter()
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        grid_rows = list(ex.map(_worker_e5a_grid, grid_tasks))
    t_a_elapsed = round(time.perf_counter() - t_a, 2)
    print(f"  [E5a] Completed {len(grid_rows)} grid runs in {t_a_elapsed} s!")

    grid_csv = OUT_DIR / "e5a_hybrid_grid_validation.csv"
    with open(grid_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(grid_rows[0].keys()))
        w.writeheader()
        w.writerows(grid_rows)

    # Aggregate 27 configs strictly on validation seeds
    cfg_table = []
    for br in bee_ratios:
        for sl in stag_lims:
            for al in abc_lims:
                m_vals = [r["val_mean_J"] for r in grid_rows if r["complexity"] == "medium" and r["bee_refinement_ratio"] == br and r["stagnation_limit"] == sl and r["abc_limit"] == al]
                h_vals = [r["val_mean_J"] for r in grid_rows if r["complexity"] == "hard" and r["bee_refinement_ratio"] == br and r["stagnation_limit"] == sl and r["abc_limit"] == al]
                restarts = [r["colony_restarts"] for r in grid_rows if r["bee_refinement_ratio"] == br and r["stagnation_limit"] == sl and r["abc_limit"] == al]
                scouts = [r["scout_activations"] for r in grid_rows if r["bee_refinement_ratio"] == br and r["stagnation_limit"] == sl and r["abc_limit"] == al]
                cfg_table.append({
                    "bee_refinement_ratio": br,
                    "stagnation_limit": sl,
                    "abc_limit": al,
                    "med_val_mean_J": round(float(np.mean(m_vals)), 4),
                    "med_val_sd_J": round(float(np.std(m_vals, ddof=1)), 4),
                    "hard_val_mean_J": round(float(np.mean(h_vals)), 4),
                    "hard_val_sd_J": round(float(np.std(h_vals, ddof=1)), 4),
                    "mean_scouts": round(float(np.mean(scouts)), 2),
                    "mean_colony_restarts": round(float(np.mean(restarts)), 2),
                })

    # Rank each config on Medium and Hard validation mean J (lower = better rank 1..27)
    med_order = np.argsort([c["med_val_mean_J"] for c in cfg_table])
    hard_order = np.argsort([c["hard_val_mean_J"] for c in cfg_table])
    for rk, idx in enumerate(med_order, start=1):
        cfg_table[idx]["med_rank"] = int(rk)
    for rk, idx in enumerate(hard_order, start=1):
        cfg_table[idx]["hard_rank"] = int(rk)
    for c in cfg_table:
        c["mean_rank"] = round(0.5 * (c["med_rank"] + c["hard_rank"]), 2)
        # Normalized score for tie-breaking
        c["sum_val_J"] = round(c["med_val_mean_J"] + c["hard_val_mean_J"], 4)

    cfg_table.sort(key=lambda c: (c["mean_rank"], c["sum_val_J"]))
    best_cfg = cfg_table[0]
    frozen_cfg = {
        "bee_refinement_ratio": best_cfg["bee_refinement_ratio"],
        "stagnation_limit": best_cfg["stagnation_limit"],
        "abc_limit": best_cfg["abc_limit"],
        "selection_basis": "Minimum mean rank on VAL_SEEDS_20 (4000..4019) across Medium + Hard J_eq, N=10 tuning seeds (101..110).",
        "med_val_mean_J": best_cfg["med_val_mean_J"],
        "hard_val_mean_J": best_cfg["hard_val_mean_J"],
        "mean_rank": best_cfg["mean_rank"],
    }
    (OUT_DIR / "e5_hybrid_tuned_config.json").write_text(json.dumps(frozen_cfg, indent=2), encoding="utf-8")
    print(f"  [E5a] FROZEN Hybrid-tuned config: bee_ratio={frozen_cfg['bee_refinement_ratio']}, "
          f"stag_lim={frozen_cfg['stagnation_limit']}, abc_lim={frozen_cfg['abc_limit']} "
          f"(Med val={best_cfg['med_val_mean_J']:.2f} [# {best_cfg['med_rank']}], "
          f"Hard val={best_cfg['hard_val_mean_J']:.2f} [# {best_cfg['hard_rank']}])")
    print("  [E5a] Top 5 validation configs:")
    for c in cfg_table[:5]:
        print(f"    br={c['bee_refinement_ratio']:.2f} sl={c['stagnation_limit']} al={c['abc_limit']:3d} | "
              f"Med={c['med_val_mean_J']:.2f}±{c['med_val_sd_J']:.2f}(#{c['med_rank']:2d}) | "
              f"Hard={c['hard_val_mean_J']:.2f}±{c['hard_val_sd_J']:.2f}(#{c['hard_rank']:2d}) | "
              f"mean_rank={c['mean_rank']:.1f} restarts={c['mean_colony_restarts']:.1f}")

    # ── Stage E5b: Blind test evaluation of Hybrid-tuned & CMA-ES (N=30, 100 unseen test seeds) ──
    bench_tasks = [
        (m, comp, obj, sd, frozen_cfg)
        for m in ("Hybrid_Tuned", "CMA_ES")
        for comp in ("easy", "medium", "hard")
        for obj in ("equity_delay", "mean_wait_only")
        for sd in range(1, 31)
    ]
    print(f"\n  [E5b] Launching {len(bench_tasks)} blind benchmark runs (Hybrid_Tuned & CMA_ES x 6 cells x N=30)...")
    t_b = time.perf_counter()
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        bench_rows = list(ex.map(_worker_e5b_bench, bench_tasks))
    t_b_elapsed = round(time.perf_counter() - t_b, 2)
    print(f"  [E5b] Completed {len(bench_rows)} blind runs in {t_b_elapsed} s!")

    bench_csv = OUT_DIR / "e5b_hybrid_tuned_and_cmaes_runs.csv"
    with open(bench_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(bench_rows[0].keys()))
        w.writeheader()
        w.writerows(bench_rows)

    # Load frozen v9 reference runs (paired seeds 1..30) & Webster-1D
    v9_jeq = load_v9_runs(RESULTS_V9 / "comparative_experiments.csv", n_first=30)
    v9_wavg = load_v9_runs(RESULTS_V9 / "comparative_wait_only.csv", n_first=30)
    v8_json = json.loads((RESULTS_V9 / "v8_verification_experiments.json").read_text(encoding="utf-8"))

    summary_cells = {}
    all_pairs_for_holm = []

    for obj in ("equity_delay", "mean_wait_only"):
        summary_cells[obj] = {}
        v9_map = v9_jeq if obj == "equity_delay" else v9_wavg
        for comp in ("easy", "medium", "hard"):
            w1d_val = v8_json["exp1_webster_1d"][comp][obj]["oos_mean_J"]
            w1d_vec = np.full(30, w1d_val, dtype=float)
            cell_methods = {}
            arrays = {}
            for m in ("Hybrid_Tuned", "CMA_ES"):
                sub = sorted(
                    [r for r in bench_rows if r["method"] == m and r["complexity"] == comp and r["objective_mode"] == obj],
                    key=lambda r: r["seed"],
                )
                arr = np.array([r["oos_mean_J"] for r in sub], dtype=float)
                arrays[m] = arr
                jm, jsd, jci = mean_ci95(arr)
                cell_methods[m] = {
                    "n_runs": len(sub),
                    "feasible_rate": round(float(np.mean([r["is_feasible"] for r in sub])), 4),
                    "oos_mean_J": jm,
                    "oos_sd_run_J": jsd,
                    "oos_ci95_J": jci,
                    "oos_median_J": round(float(np.median(arr)), 4),
                    "oos_mean_W": round(float(np.mean([r["oos_mean_W"] for r in sub])), 3),
                    "oos_mean_W_max": round(float(np.mean([r["oos_mean_W_max"] for r in sub])), 3),
                    "mean_cycle_sec": round(float(np.mean([r["cycle_sec"] for r in sub])), 2),
                    "sim_calls_per_run": 3000,
                }
            for v9m in ("PSO", "ABC", "DE", "Hybrid_PSO_ABC"):
                arr = v9_map[(comp, v9m)]
                arrays[v9m] = arr
                jm, jsd, jci = mean_ci95(arr)
                cell_methods[f"{v9m}_v9_N30"] = {
                    "n_runs": len(arr),
                    "oos_mean_J": jm,
                    "oos_sd_run_J": jsd,
                    "oos_ci95_J": jci,
                    "oos_median_J": round(float(np.median(arr)), 4),
                    "sim_calls_per_run": 3000,
                }

            pairs = {}
            # Key paired comparisons
            pair_specs = [
                ("Hybrid_Tuned", "Hybrid_PSO_ABC", float(arrays["Hybrid_PSO_ABC"].mean())),
                ("Hybrid_Tuned", "PSO", float(arrays["PSO"].mean())),
                ("Hybrid_Tuned", "DE", float(arrays["DE"].mean())),
                ("Hybrid_Tuned", "CMA_ES", float(arrays["CMA_ES"].mean())),
                ("Hybrid_Tuned", "Webster_1D", w1d_val),
                ("CMA_ES", "PSO", float(arrays["PSO"].mean())),
                ("CMA_ES", "DE", float(arrays["DE"].mean())),
                ("CMA_ES", "Webster_1D", w1d_val),
            ]
            for a_name, b_name, ref_v in pair_specs:
                b_arr = w1d_vec if b_name == "Webster_1D" else arrays[b_name]
                pd = classify_pair(arrays[a_name], b_arr, ref_v, name_a=a_name, name_b=b_name)
                pairs[f"{a_name}_vs_{b_name}"] = pd
                all_pairs_for_holm.append(pd)

            summary_cells[obj][comp] = {
                "Webster_1D_oos_J": w1d_val,
                "methods": cell_methods,
                "paired_tests": pairs,
            }

    apply_holm_to_pair_dicts(all_pairs_for_holm)

    print("\n=== [E5b] SUMMARY ON 100 UNSEEN TEST SEEDS (N=30, 3,000 sims/run) ===")
    for obj in ("equity_delay", "mean_wait_only"):
        for comp in ("easy", "medium", "hard"):
            c = summary_cells[obj][comp]
            ms = c["methods"]
            pt = c["paired_tests"]
            print(
                f"  {obj:14s} {comp:6s} | Web1D={c['Webster_1D_oos_J']:.2f} | "
                f"PSO={ms['PSO_v9_N30']['oos_mean_J']:.2f} | "
                f"HybV9={ms['Hybrid_PSO_ABC_v9_N30']['oos_mean_J']:.2f} | "
                f"HybTuned={ms['Hybrid_Tuned']['oos_mean_J']:.2f}±{ms['Hybrid_Tuned']['oos_sd_run_J']:.2f} | "
                f"CMA-ES={ms['CMA_ES']['oos_mean_J']:.2f}±{ms['CMA_ES']['oos_sd_run_J']:.2f} | "
                f"HT_vs_PSO={pt['Hybrid_Tuned_vs_PSO']['hl_pct']:+.2f}%({pt['Hybrid_Tuned_vs_PSO']['verdict']}) | "
                f"CMA_vs_Web1D={pt['CMA_ES_vs_Webster_1D']['hl_pct']:+.2f}%({pt['CMA_ES_vs_Webster_1D']['verdict']})"
            )

    out_summary = {
        "meta": {
            "elapsed_sec": round(time.perf_counter() - t0, 2),
            "e5a_elapsed_sec": t_a_elapsed,
            "e5b_elapsed_sec": t_b_elapsed,
            "workers": MAX_WORKERS,
            "e5a_total_sims": len(grid_rows) * (3000 + 20),
            "e5b_total_sims": len(bench_rows) * (3000 + 100),
        },
        "e5a_frozen_config": frozen_cfg,
        "e5a_all_27_configs_ranked": cfg_table,
        "e5b_blind_test_results": summary_cells,
    }
    (OUT_DIR / "e5_summary.json").write_text(json.dumps(out_summary, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] E5 complete in {out_summary['meta']['elapsed_sec']} s -> {OUT_DIR / 'e5_summary.json'}")


if __name__ == "__main__":
    main()
