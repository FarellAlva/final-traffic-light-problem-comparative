"""
run_grid_and_sensitivity.py
Coarse-to-Fine 4-D Lattice Verification (Leakage-Free Validation/Test Split) & Sensitivity Sweeps:
  1. Brute-force 4-D coarse-to-fine lattice strictly selects top-5 basins AND winners on held-out
     Validation Seeds (4000..4049, ZERO test leakage!), then evaluates the winning plan ONCE on
     unseen Test Seeds (5000..5099) at dt=0.5s, horizon=275s -> results/coarse_grid_reference.json
  2. Multi-Parameter Sensitivity Sweeps (horizon=275s, dt=0.5s, R=5 CRN training, 50 OOS test seeds,
     N=15 paired seeds) over:
       - G_min in {7.0, 10.0, 12.0, 15.0} s (fixed optimizer evaluator.g_min clamp!)
       - alpha_eq in {0.0 (W_avg), 0.25, 0.50, 1.00} + legacy W+2Q
       - MKJI capacity multiplier sat_scale in {0.80, 0.90, 1.00, 1.15, 1.25}
       - Physical lost time L in {12s, 16s (Baseline), 20s, 24s}
     -> results/sensitivity_analysis.json
"""

import os
import sys
import json
import time
from concurrent.futures import ProcessPoolExecutor
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fitness import TrafficFitnessEvaluator, calculate_cycle_time
from pso_optimizer import PSOOptimizer, PSOConfig
from abc_optimizer import ABCOptimizer, ABCConfig
from hybrid_pso_abc import HybridPSOABCOptimizer, HybridConfig
from de_ga_optimizers import compute_webster_optimal_plan, DEOptimizer

RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(RESULTS_DIR, exist_ok=True)
VAL_SEEDS_20 = list(range(4000, 4020))
VAL_SEEDS_50 = list(range(4000, 4050))
TEST_SEEDS_50 = list(range(5000, 5050))
TEST_SEEDS_100 = list(range(5000, 5100))


def _eval_batch(args):
    comp, pts, seeds = args
    ev = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seed=seeds[0])
    return [ev.evaluate_out_of_sample(p, seeds) for p in pts]


def run_coarse_to_fine_grid(max_workers: int = 14):
    print("\n[*] Running Leakage-Free 4-D Coarse-to-Fine Lattice Verification (Select on Val 4000..4049 -> Test 5000..5099)...")
    grid_report = {}
    t0 = time.perf_counter()

    for comp in ["easy", "medium", "hard"]:
        c_max = 120.0 if comp == "hard" else 180.0
        cands = []
        for gn in range(10, 44, 4):
            for ge in range(12, 58, 2):
                for gs in range(10, 28, 4):
                    for gw in range(10, 44, 4):
                        cyc = gn + ge + gs + gw + 16.0
                        if 60.0 <= cyc <= c_max:
                            cands.append([float(gn), float(ge), float(gs), float(gw)])

        chunk_size = max(50, len(cands) // max_workers + 1)
        batches = [(comp, cands[i:i + chunk_size], VAL_SEEDS_20[:10]) for i in range(0, len(cands), chunk_size)]
        coarse_res = []
        with ProcessPoolExecutor(max_workers=max_workers) as ex:
            for b in ex.map(_eval_batch, batches):
                coarse_res.extend(b)
        coarse_res.sort(key=lambda z: z["oos_mean_J"])

        top_centers = [z["x"] for z in coarse_res[:5]]
        fine_set = set()
        for cx in top_centers:
            for dn in [-2, -1, 0, 1, 2]:
                for de in [-2, -1, 0, 1, 2]:
                    for ds in [0, 1, 2]:
                        for dw in [-2, -1, 0, 1, 2]:
                            cand = (
                                float(max(10.0, min(60.0, cx[0] + dn))),
                                float(max(10.0, min(60.0, cx[1] + de))),
                                float(max(10.0, min(60.0, cx[2] + ds))),
                                float(max(10.0, min(60.0, cx[3] + dw))),
                            )
                            cyc = sum(cand) + 16.0
                            if 60.0 <= cyc <= c_max:
                                fine_set.add(cand)
        fine_cands = [list(c) for c in sorted(fine_set)]

        # Stage 2: Score 1.0s refinement STRICTLY on Validation Seeds (4000..4049) — ZERO test leakage!
        f_chunk = max(20, len(fine_cands) // max_workers + 1)
        f_batches = [(comp, fine_cands[i:i + f_chunk], VAL_SEEDS_50) for i in range(0, len(fine_cands), f_chunk)]
        val_fine = []
        with ProcessPoolExecutor(max_workers=max_workers) as ex:
            for fb in ex.map(_eval_batch, f_batches):
                val_fine.extend(fb)
        val_fine.sort(key=lambda z: z["oos_mean_J"])

        # Select ONLY validation top-5, then evaluate ONCE blindly on Test Seeds (5000..5099)
        top5_x = [v["x"] for v in val_fine[:5]]
        ev_test = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seed=5000)
        test_top5 = [ev_test.evaluate_out_of_sample(x, TEST_SEEDS_100) for x in top5_x]
        val_winner_x = val_fine[0]["x"]
        test_winner = test_top5[0]

        grid_report[comp] = {
            "validation_seeds": "4000..4049",
            "test_seeds": "5000..5099",
            "coarse_grid_evaluated_points": len(cands),
            "fine_grid_evaluated_points": len(fine_cands),
            "validation_selected_best_x": val_winner_x,
            "validation_best_cycle_sec": round(calculate_cycle_time(val_winner_x), 1),
            "validation_50seed_mean_J": val_fine[0]["oos_mean_J"],
            "test_100seed_unseen_mean_J": test_winner["oos_mean_J"],
            "test_100seed_unseen_sd_J": test_winner["oos_sd_J"],
            "test_100seed_unseen_W": test_winner["oos_mean_W"],
            "test_100seed_unseen_max_arm_W": test_winner["oos_mean_max_arm_W"],
            "top_5_val_plans_scored_on_test": test_top5,
        }
        print(f"  [{comp:6s}] Coarse={len(cands)} + Fine={len(fine_cands)} | Val Winner={val_winner_x} (Val50 J={val_fine[0]['oos_mean_J']:.3f}) -> Test100 J={test_winner['oos_mean_J']:.3f} +/- {test_winner['oos_sd_J']:.2f}")

    out_path = os.path.join(RESULTS_DIR, "coarse_grid_reference.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(grid_report, f, indent=2)
    print(f"  -> Saved Grid Reference in {time.perf_counter()-t0:.1f}s to {out_path}")
    return grid_report


def _run_sens_cell(task):
    param_group, param_val, comp, ev_kwargs, seed_list = task
    oos_res = {m: [] for m in ["Webster", "PSO", "ABC", "Hybrid", "DE"]}
    x_plans = {m: [] for m in ["PSO", "ABC", "Hybrid", "DE"]}

    ev_w = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seed=5000, **ev_kwargs)
    web = compute_webster_optimal_plan(ev_w, clamp_cycle=True)
    web_oos = ev_w.evaluate_out_of_sample(web["best_feasible_x"], TEST_SEEDS_50)
    web_mean_j = web_oos["oos_mean_J"]
    wbu = compute_webster_optimal_plan(ev_w, clamp_cycle=False)
    ev_w_unc = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seed=5000,
                                       cycle_max_override=300.0, **ev_kwargs)
    wbu_oos = ev_w_unc.evaluate_out_of_sample(wbu["best_feasible_x"], TEST_SEEDS_50)

    for sd in seed_list:
        tr_seeds = [700 + sd * 10 + k for k in range(5)]
        for m_name in ["PSO", "ABC", "Hybrid", "DE"]:
            ev_tr = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seeds=tr_seeds, **ev_kwargs)
            budget = 600
            if m_name == "PSO":
                res = PSOOptimizer(ev_tr, PSOConfig(max_evals=budget, seed=sd)).optimize()
            elif m_name == "ABC":
                res = ABCOptimizer(ev_tr, ABCConfig(SN=15, limit=60, max_evals=budget, seed=sd)).optimize()
            elif m_name == "Hybrid":
                res = HybridPSOABCOptimizer(ev_tr, HybridConfig(max_evals=budget, stagnation_limit=4, seed=sd)).optimize()
            else:
                res = DEOptimizer(ev_tr, max_evals=budget, seed=sd).optimize()
            x_opt = res["best_feasible_x"]
            ev_test = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seed=5000, **ev_kwargs)
            oos = ev_test.evaluate_out_of_sample(x_opt, TEST_SEEDS_50)
            oos_res[m_name].append(oos["oos_mean_J"])
            x_plans[m_name].append(x_opt)

    summary = {
        "param_group": param_group,
        "param_value": str(param_val),
        "complexity": comp,
        "Webster_x": web["best_feasible_x"],
        "Webster_oos50_J": web_mean_j,
        "Webster_unclamped_x": wbu["best_feasible_x"],
        "Webster_unclamped_C_raw": wbu["C_web_unclamped"],
        "Webster_unclamped_raw50_J": wbu_oos["oos_mean_J"],
    }
    for m_name in ["PSO", "ABC", "Hybrid", "DE"]:
        vals = oos_res[m_name]
        summary[f"{m_name}_oos50_mean"] = round(float(np.mean(vals)), 3)
        summary[f"{m_name}_oos50_sd"] = round(float(np.std(vals, ddof=1)), 3)
        summary[f"{m_name}_mean_cycle"] = round(float(np.mean([calculate_cycle_time(x, all_red_t=ev_kwargs.get("all_red_t", 1.0)) for x in x_plans[m_name]])), 1)
        summary[f"{m_name}_mean_min_g"] = round(float(np.mean([min(x) for x in x_plans[m_name]])), 2)
    return summary


def run_sensitivity_analysis(max_workers: int = 14):
    print("\n[*] Running Multi-Parameter Sensitivity Analysis (Medium & Hard, 10 paired seeds x 50 OOS seeds, R=5 CRN)...", flush=True)
    t0 = time.perf_counter()
    seeds_sens = list(range(1, 11))
    cells = []
    for comp in ["medium", "hard"]:
        for gmin in [7.0, 10.0, 12.0, 15.0]:
            cells.append(("G_min_sec", gmin, comp, {"g_min": gmin}, seeds_sens))
        for aeq in [0.0, 0.25, 0.50, 1.00]:
            cells.append(("alpha_eq", aeq, comp, {"alpha_eq": aeq}, seeds_sens))
        cells.append(("objective_mode", "legacy_W+2Q", comp, {"objective_mode": "legacy_w2q"}, seeds_sens))
        for ssc in [0.80, 0.90, 1.00, 1.15, 1.25]:
            cells.append(("sat_scale", f"{ssc:.2f}x", comp, {"sat_scale": ssc}, seeds_sens))
        for lbl, ar, su, eg in [
            ("L=12s (AR=0,SU=0,EG=0)", 0.0, 0.0, 0.0),
            ("L=16s (AR=1,SU=1,EG=1)", 1.0, 1.0, 1.0),
            ("L=20s (AR=1,SU=2,EG=1)", 1.0, 2.0, 1.0),
            ("L=24s (AR=2,SU=2,EG=1)", 2.0, 2.0, 1.0),
        ]:
            cells.append(("lost_time_L", lbl, comp, {"all_red_t": ar, "startup_lost_t": su, "end_gain_t": eg}, seeds_sens))
        for amode in ["cyclostationary", "uniform"]:
            cells.append(("arrival_mode", amode, comp, {"arrival_mode": amode}, seeds_sens))

    results = []
    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        for res in ex.map(_run_sens_cell, cells):
            results.append(res)
            print(f"  [Sens {res['complexity']:6s}] {res['param_group']:14s}={res['param_value']:22s} | Web={res['Webster_oos50_J']:6.2f} (Unc={res['Webster_unclamped_raw50_J']:6.2f}) | PSO={res['PSO_oos50_mean']:6.2f} ABC={res['ABC_oos50_mean']:6.2f} Hyb={res['Hybrid_oos50_mean']:6.2f} DE={res['DE_oos50_mean']:6.2f} | min_g={res['PSO_mean_min_g']:.1f}", flush=True)

    out_path = os.path.join(RESULTS_DIR, "sensitivity_analysis.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"  -> Saved Sensitivity Report in {time.perf_counter()-t0:.1f}s to {out_path}", flush=True)
    return results


def _run_regime_cell(args):
    dsc, l_val, ar, su, eg, gmin, cmax = args
    kw = {"demand_scale": dsc, "all_red_t": ar, "startup_lost_t": su, "end_gain_t": eg,
          "g_min": gmin, "cycle_max_override": cmax}
    ev_w = TrafficFitnessEvaluator(complexity="medium", horizon_sec=275.0, dt=0.5, eval_seed=5000, **kw)
    web = compute_webster_optimal_plan(ev_w, clamp_cycle=True)
    web_oos = ev_w.evaluate_out_of_sample(web["best_feasible_x"], TEST_SEEDS_50)["oos_mean_J"]
    wbu = compute_webster_optimal_plan(ev_w, clamp_cycle=False)
    ev_unc = TrafficFitnessEvaluator(complexity="medium", horizon_sec=275.0, dt=0.5, eval_seed=5000,
                                     demand_scale=dsc, all_red_t=ar, startup_lost_t=su, end_gain_t=eg,
                                     g_min=gmin, cycle_max_override=300.0)
    wbu_oos = ev_unc.evaluate_out_of_sample(wbu["best_feasible_x"], TEST_SEEDS_50)["oos_mean_J"]

    de_vals, pso_vals = [], []
    for sd in range(1, 9):
        tr_seeds = [700 + sd * 10 + k for k in range(5)]
        ev_tr_de = TrafficFitnessEvaluator(complexity="medium", horizon_sec=275.0, dt=0.5, eval_seeds=tr_seeds, **kw)
        ev_tr_pso = TrafficFitnessEvaluator(complexity="medium", horizon_sec=275.0, dt=0.5, eval_seeds=tr_seeds, **kw)
        x_de = DEOptimizer(ev_tr_de, max_evals=600, seed=sd).optimize()["best_feasible_x"]
        x_pso = PSOOptimizer(ev_tr_pso, PSOConfig(max_evals=600, seed=sd)).optimize()["best_feasible_x"]
        de_vals.append(ev_w.evaluate_out_of_sample(x_de, TEST_SEEDS_50)["oos_mean_J"])
        pso_vals.append(ev_w.evaluate_out_of_sample(x_pso, TEST_SEEDS_50)["oos_mean_J"])
    swarm_best = min(float(np.mean(de_vals)), float(np.mean(pso_vals)))
    return {
        "demand_scale": dsc,
        "Y_flow_ratio": web["Y_flow_ratio"],
        "L_sec": l_val,
        "g_min": gmin,
        "cycle_max": cmax,
        "Webster_C_raw": wbu["C_web_unclamped"],
        "Webster_clamped_J": round(web_oos, 3),
        "Webster_unclamped_raw_J": round(wbu_oos, 3),
        "DE_oos50_J": round(float(np.mean(de_vals)), 3),
        "PSO_oos50_J": round(float(np.mean(pso_vals)), 3),
        "Delta_J_Web_minus_Swarm": round(web_oos - swarm_best, 3),
    }


def run_regime_map_2d(max_workers: int = 14):
    print("\n[*] Running 2-D Operating Regime Map over (Y demand_scale, L lost_time, G_min)...", flush=True)
    t0 = time.perf_counter()
    cells = []
    l_configs = [
        (12.0, 0.0, 0.0, 0.0),
        (16.0, 1.0, 1.0, 1.0),
        (20.0, 1.0, 2.0, 1.0),
        (24.0, 2.0, 2.0, 1.0),
    ]
    for dsc in [0.80, 0.90, 1.00, 1.15, 1.25, 1.35]:
        cmax = 120.0 if dsc >= 1.15 else 180.0
        for l_val, ar, su, eg in l_configs:
            cells.append((dsc, l_val, ar, su, eg, 10.0, cmax))
    # Also map G_min=15.0 across demand scales at baseline L=16s
    for dsc in [0.80, 1.00, 1.15, 1.35]:
        cmax = 120.0 if dsc >= 1.15 else 180.0
        cells.append((dsc, 16.0, 1.0, 1.0, 1.0, 15.0, cmax))

    rows = []
    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        for r in ex.map(_run_regime_cell, cells):
            rows.append(r)
            print(f"  [Map] d={r['demand_scale']:.2f} (Y={r['Y_flow_ratio']:.3f}) L={r['L_sec']:4.0f}s gmin={r['g_min']:4.1f}s C_max={r['cycle_max']:5.0f} | Web={r['Webster_clamped_J']:6.2f} DE={r['DE_oos50_J']:6.2f} PSO={r['PSO_oos50_J']:6.2f} dJ={r['Delta_J_Web_minus_Swarm']:+.2f}s", flush=True)

    out_path = os.path.join(RESULTS_DIR, "regime_map_2d.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)
    print(f"  -> Saved 2-D Regime Map in {time.perf_counter()-t0:.1f}s to {out_path}", flush=True)
    return rows


if __name__ == "__main__":
    workers = min(14, os.cpu_count() or 8)
    if "--regime-only" not in sys.argv:
        if "--sens-only" not in sys.argv:
            run_coarse_to_fine_grid(max_workers=workers)
        run_sensitivity_analysis(max_workers=workers)
    run_regime_map_2d(max_workers=workers)
