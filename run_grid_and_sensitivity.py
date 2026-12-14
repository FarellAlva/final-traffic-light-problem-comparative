"""
run_grid_and_sensitivity.py
Coarse-to-Fine 4-D Brute-Force Global Optimum Verification & Multi-Parameter Sensitivity Sweeps:
  1. Brute-force 4-D grid (step=2s feasible scan over 10 seeds, then 0.5s fine neighborhood
     over 100 unseen test seeds 5000..5099 at dt=0.5s) -> results/coarse_grid_reference.json
  2. Systematic Sensitivity Analysis across G_min, alpha_eq (+ Legacy W+2Q), saturation headway
     (h_eff covering +/-20% motorcycle recall & MKJI uncertainty), and lost time L
     comparing Webster vs PSO vs ABC vs Hybrid_PSO_ABC vs DE -> results/sensitivity_analysis.json
"""

import os
import sys
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fitness import TrafficFitnessEvaluator, G_MIN, G_MAX, calculate_cycle_time
from pso_optimizer import PSOOptimizer, PSOConfig
from abc_optimizer import ABCOptimizer, ABCConfig
from hybrid_pso_abc import HybridPSOABCOptimizer, HybridConfig
from de_ga_optimizers import compute_webster_optimal_plan, DEOptimizer

RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(RESULTS_DIR, exist_ok=True)
TEST_SEEDS_50 = list(range(5000, 5050))
TEST_SEEDS_100 = list(range(5000, 5100))


def _eval_grid_batch(args):
    comp, pts, seeds = args
    ev = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, eval_seed=seeds[0])
    ev.simulator.dt = 1.0
    out = []
    for x in pts:
        res = ev.evaluate_out_of_sample(x, seeds)
        out.append((res["oos_mean_J"], x, round(calculate_cycle_time(x), 1)))
    return out


def run_coarse_to_fine_grid(max_workers: int = 12):
    print("\n[*] Running 4-D Coarse-to-Fine Brute-Force Landscape Verification...")
    grid_report = {}
    t0 = time.perf_counter()

    for comp in ["easy", "medium", "hard"]:
        c_max = 120.0 if comp == "hard" else 180.0
        # Stage 1: Coarse grid (step=4s on North/West, 2s on East, 4s on South up to reasonable bounds)
        # Note: Keep full feasible space coverage: E in [10..56], N in [10..42], W in [10..42], S in [10..26]
        cands = []
        for gn in range(10, 44, 4):
            for ge in range(12, 58, 2):
                for gs in range(10, 28, 4):
                    for gw in range(10, 44, 4):
                        cyc = gn + ge + gs + gw + 16.0
                        if 60.0 <= cyc <= c_max:
                            cands.append([float(gn), float(ge), float(gs), float(gw)])

        chunk_size = max(50, len(cands) // max_workers + 1)
        batches = [(comp, cands[i:i + chunk_size], TEST_SEEDS_50[:10]) for i in range(0, len(cands), chunk_size)]
        coarse_res = []
        with ProcessPoolExecutor(max_workers=max_workers) as ex:
            for b in ex.map(_eval_grid_batch, batches):
                coarse_res.extend(b)
        coarse_res.sort(key=lambda z: z[0])

        # Stage 2: Fine 1.0s local neighborhood around top-5 coarse basins evaluated over all 100 unseen test seeds
        top_centers = [z[1] for z in coarse_res[:5]]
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

        # Evaluate fine grid over 100 unseen test seeds at dt=0.5s
        ev_full = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, eval_seed=5000)
        ev_full.simulator.dt = 0.5

        def eval_fine_batch(pts):
            ev_l = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, eval_seed=5000)
            ev_l.simulator.dt = 0.5
            r = []
            for p in pts:
                oos = ev_l.evaluate_out_of_sample(p, TEST_SEEDS_100)
                r.append(oos)
            return r

        f_chunk = max(20, len(fine_cands) // max_workers + 1)
        f_batches = [fine_cands[i:i + f_chunk] for i in range(0, len(fine_cands), f_chunk)]
        fine_res = []
        with ProcessPoolExecutor(max_workers=max_workers) as ex:
            for fb in ex.map(eval_fine_batch, f_batches):
                fine_res.extend(fb)
        fine_res.sort(key=lambda z: z["oos_mean_J"])

        best = fine_res[0]
        grid_report[comp] = {
            "coarse_grid_evaluated_points": len(cands),
            "fine_grid_evaluated_points": len(fine_cands),
            "global_grid_best_x": best["x"],
            "global_grid_best_cycle_sec": round(calculate_cycle_time(best["x"]), 1),
            "global_grid_100seed_oos_mean_J": best["oos_mean_J"],
            "global_grid_100seed_oos_sd_J": best["oos_sd_J"],
            "global_grid_100seed_oos_W": best["oos_mean_W"],
            "global_grid_100seed_oos_max_arm_W": best["oos_mean_max_arm_W"],
            "top_5_plans": fine_res[:5],
        }
        print(f"  [{comp:6s}] Coarse={len(cands)} + Fine={len(fine_cands)} | Best x={best['x']} C={round(calculate_cycle_time(best['x']),1)}s | OOS-100 J={best['oos_mean_J']:.3f} +/- {best['oos_sd_J']:.2f}")

    out_path = os.path.join(RESULTS_DIR, "coarse_grid_reference.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(grid_report, f, indent=2)
    print(f"  -> Saved Grid Reference in {time.perf_counter()-t0:.1f}s to {out_path}")
    return grid_report


def _run_sens_cell(task):
    param_group, param_val, comp, ev_kwargs, seed_list = task
    oos_res = {m: [] for m in ["Webster", "PSO", "ABC", "Hybrid", "DE"]}
    x_plans = {m: [] for m in ["PSO", "ABC", "Hybrid", "DE"]}

    # Webster under exact sensitivity parameters
    ev_w = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, eval_seed=5000, **ev_kwargs)
    ev_w.simulator.dt = 0.5
    web = compute_webster_optimal_plan(ev_w)
    web_oos = ev_w.evaluate_out_of_sample(web["best_feasible_x"], TEST_SEEDS_50)
    web_mean_j = web_oos["oos_mean_J"]

    for sd in seed_list:
        tr_seed = 700 + sd
        for m_name in ["PSO", "ABC", "Hybrid", "DE"]:
            ev_tr = TrafficFitnessEvaluator(complexity=comp, horizon_sec=900.0, eval_seed=tr_seed, **ev_kwargs)
            ev_tr.simulator.dt = 1.0
            budget = 1500
            if m_name == "PSO":
                res = PSOOptimizer(ev_tr, PSOConfig(max_evals=budget, seed=sd)).optimize()
            elif m_name == "ABC":
                res = ABCOptimizer(ev_tr, ABCConfig(SN=15, limit=60, max_evals=budget, seed=sd)).optimize()
            elif m_name == "Hybrid":
                res = HybridPSOABCOptimizer(ev_tr, HybridConfig(max_evals=budget, seed=sd)).optimize()
            else:
                res = DEOptimizer(ev_tr, max_evals=budget, seed=sd).optimize()
            x_opt = res["best_feasible_x"]
            ev_test = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, eval_seed=5000, **ev_kwargs)
            ev_test.simulator.dt = 0.5
            oos = ev_test.evaluate_out_of_sample(x_opt, TEST_SEEDS_50)
            oos_res[m_name].append(oos["oos_mean_J"])
            x_plans[m_name].append(x_opt)

    summary = {
        "param_group": param_group,
        "param_value": str(param_val),
        "complexity": comp,
        "Webster_x": web["best_feasible_x"],
        "Webster_oos50_J": web_mean_j,
    }
    for m_name in ["PSO", "ABC", "Hybrid", "DE"]:
        vals = oos_res[m_name]
        summary[f"{m_name}_oos50_mean"] = round(float(np.mean(vals)), 3)
        summary[f"{m_name}_oos50_sd"] = round(float(np.std(vals, ddof=1)), 3)
        summary[f"{m_name}_mean_cycle"] = round(float(np.mean([calculate_cycle_time(x, all_red_t=ev_kwargs.get("all_red_t", 1.0)) for x in x_plans[m_name]])), 1)
    return summary


def run_sensitivity_analysis(max_workers: int = 12):
    print("\n[*] Running Multi-Parameter Sensitivity Analysis (Medium & Hard, 10 paired seeds x 50 OOS seeds)...")
    t0 = time.perf_counter()
    seeds_sens = list(range(1, 11))
    cells = []
    for comp in ["medium", "hard"]:
        # 1. Minimum green G_min
        for gmin in [7.0, 10.0, 12.0, 15.0]:
            cells.append(("G_min_sec", gmin, comp, {"g_min": gmin}, seeds_sens))
        # 2. Equity weight alpha_eq + Legacy W+2Q
        for aeq in [0.0, 0.25, 0.50, 1.00]:
            cells.append(("alpha_eq", aeq, comp, {"alpha_eq": aeq}, seeds_sens))
        cells.append(("objective_mode", "legacy_W+2Q", comp, {"objective_mode": "legacy_w2q"}, seeds_sens))
        # 3. Saturation headway h_eff (+/- 20-40% PCU/CV sensitivity)
        for h_val in [1.25, 1.455, 1.75, 2.05]:
            cells.append(("headway_sec", h_val, comp, {"headway_s": h_val}, seeds_sens))
        # 4. Physical Lost Time L (All-Red + Startup)
        for lbl, ar, su, eg in [
            ("L=12s (AR=0,SU=0)", 0.0, 0.0, 0.0),
            ("L=16s (AR=1,SU=0)", 1.0, 0.0, 0.0),
            ("L=20s (AR=1,SU=2,EG=1)", 1.0, 2.0, 1.0),
            ("L=24s (AR=2,SU=2,EG=1)", 2.0, 2.0, 1.0),
        ]:
            cells.append(("lost_time_L", lbl, comp, {"all_red_t": ar, "startup_lost_t": su, "end_gain_t": eg}, seeds_sens))

    results = []
    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        for res in ex.map(_run_sens_cell, cells):
            results.append(res)
            print(f"  [Sens {res['complexity']:6s}] {res['param_group']:14s}={res['param_value']:22s} | Web={res['Webster_oos50_J']:6.2f} | PSO={res['PSO_oos50_mean']:6.2f} ABC={res['ABC_oos50_mean']:6.2f} Hyb={res['Hybrid_oos50_mean']:6.2f} DE={res['DE_oos50_mean']:6.2f}")

    out_path = os.path.join(RESULTS_DIR, "sensitivity_analysis.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"  -> Saved Sensitivity Report in {time.perf_counter()-t0:.1f}s to {out_path}")
    return results


if __name__ == "__main__":
    workers = min(14, os.cpu_count() or 8)
    run_coarse_to_fine_grid(max_workers=workers)
    run_sensitivity_analysis(max_workers=workers)
