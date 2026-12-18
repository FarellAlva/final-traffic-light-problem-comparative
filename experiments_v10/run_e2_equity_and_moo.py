"""
experiments_v10/run_e2_equity_and_moo.py
Experiment E2: Equity & Multi-Objective Frontier.

  (E2a) Scalarized alpha_eq sweep:
        - Hard (C <= 120 s), alpha in {0.0, 0.25, 0.50, 1.0, 2.0}:
            ABC, Hybrid_v9, Hybrid_Tuned, CMA_ES (N=30, 600 evals x R=5 = 3,000 sims/run),
            combined with frozen v9 PSO_ReRank, NelderMead_WebWarm, and Webster_1D.
        - Easy & Medium (C <= 180 s), alpha in {0.0, 0.50, 1.0, 2.0}:
            Webster_1D, PSO, ABC, Hybrid_Tuned, CMA_ES (N=30, 3,000 sims/run).
  (E2b) Analytical 2-Parameter Webster-(C, beta):
        g_d proportional to y_d^beta, beta in {0.10, 0.20, ..., 1.50} (15 values) x C in [60, C_max] (1 s step),
        selected strictly on VAL_SEEDS_50 (4000..4049), evaluated blindly on TEST_SEEDS_100 (5000..5099).
        Tests whether Webster-(C, beta) reproduces PSO-RR's worst-arm relief on Hard (50.68 s at alpha=1.0).
  (E2c) Multi-Objective NSGA-II & MOPSO (single-run W_avg vs W_max Pareto front on Hard):
        - NSGA-II (3,000 sims = 600 evals x R=5, N=30 runs)
        - NSGA-II (15,000 sims = 3,000 evals x R=5, matched to 5-weight sweep, N=30 runs)
        - MOPSO   (3,000 sims = 600 evals x R=5, N=30 runs)
        Computes exact 2-D Hypervolume (ref=(40.0, 75.0)), IGD vs pooled non-dominated front,
        simulator-call cost ratios, and saves publication figure fig_e2_pareto_webster_beta_nsga2.png.
"""

import csv
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fitness import TrafficFitnessEvaluator, calculate_cycle_time
from experiments.run_v8_verification import run_webster_1d_search
from experiments_v10.solvers_v10 import (
    ABC_v10,
    CMAES_v10,
    MAX_WORKERS,
    MOPSO_v10,
    NSGA2_v10,
    PSO_v10,
    TEST_SEEDS_100,
    VAL_SEEDS_50,
    TunableHybridPSOABC_v10,
    apply_holm_to_pair_dicts,
    classify_pair,
    hypervolume_2d,
    igd_2d,
    mean_ci95,
    non_dominated_points_2d,
    train_seeds_for_run,
    webster_beta_split,
)

RESULTS_V9 = BASE_DIR / "results"
OUT_DIR = BASE_DIR / "results_v10"
OUT_DIR.mkdir(exist_ok=True)
HV_REF = (40.0, 75.0)
BETAS = [round(0.10 * k, 2) for k in range(1, 16)]  # 0.10 .. 1.50 (15 values)


def _worker_e2a_scalar(args):
    method, comp, alpha_eq, seed, tuned_cfg = args
    c_max = 120.0 if comp == "hard" else 180.0
    obj_mode = "mean_wait_only" if abs(alpha_eq) < 1e-9 else "equity_delay"
    ev = TrafficFitnessEvaluator(
        complexity=comp,
        horizon_sec=275.0,
        dt=0.5,
        eval_seeds=train_seeds_for_run(seed, r_reps=5),
        alpha_eq=alpha_eq,
        objective_mode=obj_mode,
        cycle_max_override=c_max,
    )
    if method == "PSO":
        opt = PSO_v10(ev, population_size=30, dimension=4, max_evals=600, seed=seed)
    elif method == "ABC":
        opt = ABC_v10(ev, SN=15, limit=60, dimension=4, max_evals=600, seed=seed)
    elif method == "Hybrid_v9":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=0.50, stagnation_limit=4, abc_limit=None, seed=seed, method_label="Hybrid_v9",
        )
    elif method == "Hybrid_Tuned":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=tuned_cfg["bee_refinement_ratio"],
            stagnation_limit=tuned_cfg["stagnation_limit"],
            abc_limit=tuned_cfg["abc_limit"],
            seed=seed, method_label="Hybrid_Tuned",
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
        "alpha_eq": alpha_eq,
        "seed": seed,
        "is_feasible": res["is_feasible"],
        "sim_calls": res["sim_calls"],
        "g_north": x[0],
        "g_east": x[1],
        "g_south": x[2],
        "g_west": x[3],
        "cycle_sec": round(calculate_cycle_time(x), 2),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_max_arm_W"],
    }


def _worker_webster_beta_chunk(args):
    """Evaluates a single beta across all integer cycles C in [60, C_max] on VAL_SEEDS_50."""
    comp, beta = args
    c_max = 120 if comp == "hard" else 180
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=275.0, dt=0.5,
        eval_seeds=VAL_SEEDS_50[:1], objective_mode="equity_delay", cycle_max_override=float(c_max),
    )
    rows = []
    for c_t in range(60, c_max + 1, 1):
        x = webster_beta_split(ev.simulator, float(c_t), beta=beta)
        res = ev.evaluate_out_of_sample(x, VAL_SEEDS_50)
        rows.append({
            "comp": comp,
            "beta": beta,
            "cycle": float(c_t),
            "x": x,
            "val_W": res["oos_mean_W"],
            "val_W_max": res["oos_mean_max_arm_W"],
        })
    return rows


def _worker_eval_test100(args):
    comp, x = args
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=275.0, dt=0.5,
        eval_seeds=TEST_SEEDS_100[:1], objective_mode="equity_delay", cycle_max_override=c_max,
    )
    ws, wms = [], []
    for sd in TEST_SEEDS_100:
        r = ev.simulator.run_simulation(x, seed=sd)
        ws.append(r["avg_wait_time_sec"])
        wms.append(r["max_arm_wait_sec"])
    return x, ws, wms


def _worker_e2c_moo(args):
    method, max_evals, seed = args
    ev = TrafficFitnessEvaluator(
        complexity="hard",
        horizon_sec=275.0,
        dt=0.5,
        eval_seeds=train_seeds_for_run(seed, r_reps=5),
        objective_mode="equity_delay",
        cycle_max_override=120.0,
    )
    if method.startswith("NSGA_II"):
        opt = NSGA2_v10(ev, population_size=30, dimension=4, max_evals=max_evals, seed=seed)
    elif method.startswith("MOPSO"):
        opt = MOPSO_v10(ev, population_size=30, archive_size=30, dimension=4, max_evals=max_evals, seed=seed)
    else:
        raise ValueError(method)

    res = opt.optimize()
    # Evaluate every non-dominated candidate blindly on 100 unseen test seeds
    oos_front = []
    for sol in res["nd_solutions"]:
        o = ev.evaluate_out_of_sample(sol["x"], TEST_SEEDS_100)
        if o["is_feasible"]:
            oos_front.append({
                "x": sol["x"],
                "cycle_sec": round(calculate_cycle_time(sol["x"]), 2),
                "oos_W": o["oos_mean_W"],
                "oos_W_max": o["oos_mean_max_arm_W"],
            })
    pts = [(p["oos_W"], p["oos_W_max"]) for p in oos_front]
    nd_pts = non_dominated_points_2d(pts)
    hv = hypervolume_2d(nd_pts, ref=HV_REF)
    return {
        "method": method,
        "seed": seed,
        "max_evals": max_evals,
        "sim_calls": res["sim_calls"],
        "runtime_sec": res["runtime_sec"],
        "n_nd_train": len(res["nd_solutions"]),
        "n_nd_oos": len(nd_pts),
        "hv_oos": hv,
        "oos_nd_pts": [[round(a, 3), round(b, 3)] for a, b in nd_pts],
        "oos_front_full": oos_front,
    }


def main():
    t0 = time.perf_counter()
    tuned_cfg = json.loads((OUT_DIR / "e5_hybrid_tuned_config.json").read_text(encoding="utf-8"))
    v9_json = json.loads((RESULTS_V9 / "v9_verification_experiments.json").read_text(encoding="utf-8"))
    print(f"=== [E2] EQUITY SWEEP, WEBSTER-(C, beta) & MULTI-OBJECTIVE FRONTIER ({MAX_WORKERS} workers) ===")

    # ── E2b: Analytical Webster-(C, beta) across Easy, Medium, Hard ──
    print("\n  [E2b] Evaluating Webster-(C, beta) across 15 beta values x full C grid on VAL_SEEDS_50...")
    tb = time.perf_counter()
    wb_tasks = [(comp, b) for comp in ("easy", "medium", "hard") for b in BETAS]
    wb_grid: Dict[str, List[dict]] = {"easy": [], "medium": [], "hard": []}
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for chunk in ex.map(_worker_webster_beta_chunk, wb_tasks):
            wb_grid[chunk[0]["comp"]].extend(chunk)
    print(f"  [E2b] Completed validation grid ({sum(len(v) for v in wb_grid.values())} (C,beta) plans) in {time.perf_counter() - tb:.1f} s")

    alphas_by_comp = {
        "hard": [0.0, 0.25, 0.50, 1.0, 2.0],
        "medium": [0.0, 0.50, 1.0, 2.0],
        "easy": [0.0, 0.50, 1.0, 2.0],
    }

    # Select optimal (C*, beta*) on VAL_SEEDS_50 for each (comp, alpha_eq), plus validation ND front on Hard
    wb_selected = {}
    unique_test_plans = []
    seen_test_keys = set()

    for comp, a_list in alphas_by_comp.items():
        wb_selected[comp] = {}
        c_max = 120 if comp == "hard" else 180
        val_sims = len(BETAS) * (c_max - 60 + 1) * len(VAL_SEEDS_50)
        for a_eq in a_list:
            best_row = min(wb_grid[comp], key=lambda r: r["val_W"] + a_eq * r["val_W_max"])
            # Also record best beta=1.0 (Webster-1D) from exact same grid for instant parity check
            best_w1d = min((r for r in wb_grid[comp] if abs(r["beta"] - 1.0) < 1e-6), key=lambda r: r["val_W"] + a_eq * r["val_W_max"])
            wb_selected[comp][f"{a_eq:.2f}"] = {
                "alpha_eq": a_eq,
                "best_beta": best_row["beta"],
                "best_cycle": best_row["cycle"],
                "best_x": best_row["x"],
                "val_sims_full_grid": val_sims,
                "w1d_cycle": best_w1d["cycle"],
                "w1d_x": best_w1d["x"],
            }
            for x_use in (best_row["x"], best_w1d["x"]):
                k = (comp, tuple(x_use))
                if k not in seen_test_keys:
                    seen_test_keys.add(k)
                    unique_test_plans.append((comp, x_use))

    # Extract Hard validation non-dominated set of Webster-(C, beta) & Webster-1D to compute HV/IGD fairly
    hard_val_pts = [(r["val_W"], r["val_W_max"]) for r in wb_grid["hard"]]
    hard_nd_set = set(non_dominated_points_2d(hard_val_pts))
    wb_hard_nd_rows = []
    seen_wb_x = set()
    for r in wb_grid["hard"]:
        if (r["val_W"], r["val_W_max"]) in hard_nd_set:
            tx = tuple(r["x"])
            if tx not in seen_wb_x:
                seen_wb_x.add(tx)
                wb_hard_nd_rows.append(r)
                if ("hard", tx) not in seen_test_keys:
                    seen_test_keys.add(("hard", tx))
                    unique_test_plans.append(("hard", r["x"]))

    w1d_hard_rows = [r for r in wb_grid["hard"] if abs(r["beta"] - 1.0) < 1e-6]
    w1d_nd_set = set(non_dominated_points_2d([(r["val_W"], r["val_W_max"]) for r in w1d_hard_rows]))
    w1d_hard_nd_rows = []
    seen_w1_x = set()
    for r in w1d_hard_rows:
        if (r["val_W"], r["val_W_max"]) in w1d_nd_set:
            tx = tuple(r["x"])
            if tx not in seen_w1_x:
                seen_w1_x.add(tx)
                w1d_hard_nd_rows.append(r)
                if ("hard", tx) not in seen_test_keys:
                    seen_test_keys.add(("hard", tx))
                    unique_test_plans.append(("hard", r["x"]))

    # Blindly evaluate all selected Webster-(C, beta) & Webster-1D plans on TEST_SEEDS_100
    test_cache: Dict[Tuple[str, Tuple[float, ...]], Tuple[List[float], List[float]]] = {}
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for (comp, _), (x_ret, ws, wms) in zip(unique_test_plans, ex.map(_worker_eval_test100, unique_test_plans)):
            test_cache[(comp, tuple(x_ret))] = (ws, wms)

    for comp, a_list in alphas_by_comp.items():
        for a_eq in a_list:
            entry = wb_selected[comp][f"{a_eq:.2f}"]
            ws, wms = test_cache[(comp, tuple(entry["best_x"]))]
            js = [w + a_eq * wm for w, wm in zip(ws, wms)]
            jm, jsd, jci = mean_ci95(js)
            wm_m, _, w_ci = mean_ci95(ws)
            wmax_m, _, wmax_ci = mean_ci95(wms)

            ws1, wms1 = test_cache[(comp, tuple(entry["w1d_x"]))]
            js1 = [w + a_eq * wm for w, wm in zip(ws1, wms1)]
            j1m, j1sd, j1ci = mean_ci95(js1)

            entry.update({
                "oos_mean_J": jm,
                "oos_sd_seed_J": jsd,
                "oos_ci95_J": jci,
                "oos_mean_W": round(wm_m, 3),
                "oos_ci95_W": [round(w_ci[0], 3), round(w_ci[1], 3)],
                "oos_mean_W_max": round(wmax_m, 3),
                "oos_ci95_W_max": [round(wmax_ci[0], 3), round(wmax_ci[1], 3)],
                "w1d_oos_mean_J": j1m,
                "w1d_oos_mean_W": round(float(np.mean(ws1)), 3),
                "w1d_oos_mean_W_max": round(float(np.mean(wms1)), 3),
                "vs_Webster_1D_100seed_J": classify_pair(js, js1, j1m, name_a="WebBeta", name_b="Web1D"),
                "vs_Webster_1D_100seed_Wmax": classify_pair(wms, wms1, float(np.mean(wms1)), name_a="WebBeta", name_b="Web1D"),
            })
            print(
                f"  [E2b {comp:6s} a={a_eq:4.2f}] Web1D: J={j1m:.2f} (W={entry['w1d_oos_mean_W']:.2f}, Wmax={entry['w1d_oos_mean_W_max']:.2f}, C={entry['w1d_cycle']:.0f}) | "
                f"Web(C,b): b*={entry['best_beta']:.2f}, C*={entry['best_cycle']:.0f}, J={jm:.2f} (W={entry['oos_mean_W']:.2f}, Wmax={entry['oos_mean_W_max']:.2f}, x={entry['best_x']})"
            )

    # ── E2a: Scalarized alpha_eq sweep for ABC, Hybrid_v9, Hybrid_Tuned, CMA_ES (+ PSO on Easy/Med) ──
    e2a_tasks = []
    # Hard: 5 alphas x 4 methods x 30 seeds = 600 runs
    for a_eq in alphas_by_comp["hard"]:
        for m in ("ABC", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES"):
            for sd in range(1, 31):
                e2a_tasks.append((m, "hard", a_eq, sd, tuned_cfg))
    # Easy & Medium: alpha in {0.0, 0.50, 1.0, 2.0} x 4 methods (PSO, ABC, Hybrid_Tuned, CMA_ES) x 30 seeds
    for comp in ("easy", "medium"):
        for a_eq in alphas_by_comp[comp]:
            for m in ("PSO", "ABC", "Hybrid_Tuned", "CMA_ES"):
                for sd in range(1, 31):
                    e2a_tasks.append((m, comp, a_eq, sd, tuned_cfg))

    print(f"\n  [E2a] Launching {len(e2a_tasks)} scalarized alpha_eq runs across Hard/Medium/Easy...")
    ta = time.perf_counter()
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        e2a_rows = list(ex.map(_worker_e2a_scalar, e2a_tasks))
    print(f"  [E2a] Completed {len(e2a_rows)} runs in {time.perf_counter() - ta:.1f} s!")

    e2a_csv = OUT_DIR / "e2a_alpha_sweep_runs.csv"
    with open(e2a_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(e2a_rows[0].keys()))
        w.writeheader()
        w.writerows(e2a_rows)

    # Aggregate E2a & compare against Webster-(C, beta) and Webster-1D
    e2a_summary = {}
    holm_e2a = []
    for comp, a_list in alphas_by_comp.items():
        e2a_summary[comp] = {}
        m_list = ("ABC", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES") if comp == "hard" else ("PSO", "ABC", "Hybrid_Tuned", "CMA_ES")
        for a_eq in a_list:
            ak = f"{a_eq:.2f}"
            wb_e = wb_selected[comp][ak]
            w1_j = wb_e["w1d_oos_mean_J"]
            wb_j = wb_e["oos_mean_J"]
            wb_wmax = wb_e["oos_mean_W_max"]
            e2a_summary[comp][ak] = {
                "Webster_1D": {
                    "oos_mean_J": w1_j, "oos_mean_W": wb_e["w1d_oos_mean_W"],
                    "oos_mean_W_max": wb_e["w1d_oos_mean_W_max"], "cycle_sec": wb_e["w1d_cycle"], "x": wb_e["w1d_x"],
                },
                "Webster_C_beta": {
                    "beta": wb_e["best_beta"], "cycle_sec": wb_e["best_cycle"], "x": wb_e["best_x"],
                    "oos_mean_J": wb_j, "oos_ci95_J": wb_e["oos_ci95_J"],
                    "oos_mean_W": wb_e["oos_mean_W"], "oos_mean_W_max": wb_wmax,
                },
                "solvers": {},
            }
            if comp == "hard":
                # Include frozen v9 PSO_ReRank & NelderMead_WebWarm summary verbatim
                v9_pt = v9_json["part3_alpha_pareto_ci_and_tests"]["points"][ak]
                e2a_summary[comp][ak]["v9_PSO_ReRank"] = v9_pt["PSO_ReRank"]
                e2a_summary[comp][ak]["v9_NelderMead_WebWarm"] = v9_pt["NelderMead_WebWarm"]

            for m in m_list:
                sub = sorted([r for r in e2a_rows if r["complexity"] == comp and abs(r["alpha_eq"] - a_eq) < 1e-9 and r["method"] == m], key=lambda r: r["seed"])
                js = np.array([r["oos_mean_J"] for r in sub], dtype=float)
                ws = np.array([r["oos_mean_W"] for r in sub], dtype=float)
                wms = np.array([r["oos_mean_W_max"] for r in sub], dtype=float)
                jm, jsd, jci = mean_ci95(js)
                wm_m, wsd, wci = mean_ci95(ws)
                wmm, wmsd, wmci = mean_ci95(wms)
                vs_wb_j = classify_pair(js, np.full(len(js), wb_j), wb_j, name_a=m, name_b="WebBeta")
                vs_w1_j = classify_pair(js, np.full(len(js), w1_j), w1_j, name_a=m, name_b="Web1D")
                vs_wb_wmax = classify_pair(wms, np.full(len(wms), wb_wmax), wb_wmax, name_a=m, name_b="WebBeta_Wmax")
                holm_e2a.extend([vs_wb_j, vs_w1_j])
                med_idx = int(np.argmin(np.abs(js - np.median(js))))
                e2a_summary[comp][ak]["solvers"][m] = {
                    "n_runs": len(sub),
                    "oos_mean_J": jm,
                    "oos_sd_run_J": jsd,
                    "oos_ci95_J": jci,
                    "oos_mean_W": round(wm_m, 3),
                    "oos_ci95_W": [round(wci[0], 3), round(wci[1], 3)],
                    "oos_mean_W_max": round(wmm, 3),
                    "oos_ci95_W_max": [round(wmci[0], 3), round(wmci[1], 3)],
                    "mean_cycle_sec": round(float(np.mean([r["cycle_sec"] for r in sub])), 2),
                    "rep_median_x": [sub[med_idx]["g_north"], sub[med_idx]["g_east"], sub[med_idx]["g_south"], sub[med_idx]["g_west"]],
                    "vs_Webster_C_beta_J": vs_wb_j,
                    "vs_Webster_1D_J": vs_w1_j,
                    "vs_Webster_C_beta_Wmax": vs_wb_wmax,
                }
    apply_holm_to_pair_dicts(holm_e2a)

    # ── E2c: Multi-Objective NSGA-II (3k & 15k) and MOPSO (3k) on Hard ──
    moo_tasks = []
    for method, mevals in (("NSGA_II_3k", 600), ("NSGA_II_15k", 3000), ("MOPSO_3k", 600)):
        for sd in range(1, 31):
            moo_tasks.append((method, mevals, sd))

    print(f"\n  [E2c] Launching {len(moo_tasks)} multi-objective runs on Hard (NSGA-II 3k/15k + MOPSO 3k, N=30)...")
    tc = time.perf_counter()
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        moo_rows = list(ex.map(_worker_e2c_moo, moo_tasks))
    print(f"  [E2c] Completed {len(moo_rows)} MOO runs in {time.perf_counter() - tc:.1f} s!")

    # Build pooled reference front across ALL Hard E2 methods (MOO + scalarized + Webster-(C,beta) + Webster-1D)
    pooled_pts = []
    for r in moo_rows:
        pooled_pts.extend([(p[0], p[1]) for p in r["oos_nd_pts"]])
    wb_hard_oos_pts = []
    for r in wb_hard_nd_rows:
        ws, wms = test_cache[("hard", tuple(r["x"]))]
        pt = (round(float(np.mean(ws)), 3), round(float(np.mean(wms)), 3))
        wb_hard_oos_pts.append(pt)
        pooled_pts.append(pt)
    w1d_hard_oos_pts = []
    for r in w1d_hard_nd_rows:
        ws, wms = test_cache[("hard", tuple(r["x"]))]
        pt = (round(float(np.mean(ws)), 3), round(float(np.mean(wms)), 3))
        w1d_hard_oos_pts.append(pt)
        pooled_pts.append(pt)
    for r in e2a_rows:
        if r["complexity"] == "hard":
            pooled_pts.append((r["oos_mean_W"], r["oos_mean_W_max"]))
    # Include v9 PSO-RR & NM-Warm Hard points
    v9_pso_pts, v9_nm_pts = [], []
    for ak, pt_d in v9_json["part3_alpha_pareto_ci_and_tests"]["points"].items():
        p_pt = (pt_d["PSO_ReRank"]["oos_mean_W"], pt_d["PSO_ReRank"]["oos_mean_W_max"])
        n_pt = (pt_d["NelderMead_WebWarm"]["oos_mean_W"], pt_d["NelderMead_WebWarm"]["oos_mean_W_max"])
        v9_pso_pts.append(p_pt)
        v9_nm_pts.append(n_pt)
        pooled_pts.extend([p_pt, n_pt])

    ref_front = non_dominated_points_2d(pooled_pts)
    ref_hv = hypervolume_2d(ref_front, ref=HV_REF)

    # Compute per-run IGD for MOO runs and save raw CSV
    moo_csv_rows = []
    for r in moo_rows:
        pts = [(p[0], p[1]) for p in r["oos_nd_pts"]]
        r["igd_oos"] = igd_2d(pts, ref_front)
        moo_csv_rows.append({
            "method": r["method"],
            "seed": r["seed"],
            "max_evals": r["max_evals"],
            "sim_calls": r["sim_calls"],
            "runtime_sec": r["runtime_sec"],
            "n_nd_train": r["n_nd_train"],
            "n_nd_oos": r["n_nd_oos"],
            "hv_oos": r["hv_oos"],
            "igd_oos": r["igd_oos"],
        })
    with open(OUT_DIR / "e2c_moo_runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(moo_csv_rows[0].keys()))
        w.writeheader()
        w.writerows(moo_csv_rows)

    # Also compute per-run HV and IGD for 5-weight scalarized sweeps (per seed s=1..30, union of 5 alpha runs = 15,000 sims!)
    scalar_hv_summary = {}
    for m in ("ABC", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES"):
        hvs, igds = [], []
        for sd in range(1, 31):
            pts = [
                (r["oos_mean_W"], r["oos_mean_W_max"])
                for r in e2a_rows
                if r["complexity"] == "hard" and r["method"] == m and r["seed"] == sd
            ]
            nd = non_dominated_points_2d(pts)
            hvs.append(hypervolume_2d(nd, ref=HV_REF))
            igds.append(igd_2d(nd, ref_front))
        hm, hsd, hci = mean_ci95(hvs)
        im, isd, ici = mean_ci95(igds)
        scalar_hv_summary[f"Scalar5_{m}"] = {
            "n_runs": 30,
            "total_sim_calls": 15000,
            "hv_mean": hm, "hv_sd": hsd, "hv_ci95": hci,
            "igd_mean": im, "igd_sd": isd, "igd_ci95": ici,
            "_hv_arr": hvs,
        }

    # Summarize MOO methods & deterministic analytical fronts
    wb_nd = non_dominated_points_2d(wb_hard_oos_pts)
    w1d_nd = non_dominated_points_2d(w1d_hard_oos_pts)
    wb_hv = hypervolume_2d(wb_nd, ref=HV_REF)
    w1d_hv = hypervolume_2d(w1d_nd, ref=HV_REF)
    wb_igd = igd_2d(wb_nd, ref_front)
    w1d_igd = igd_2d(w1d_nd, ref_front)

    moo_summary = {
        "hv_reference_point": list(HV_REF),
        "pooled_reference_front_size": len(ref_front),
        "pooled_reference_front_hv": ref_hv,
        "pooled_reference_front": [[round(a, 3), round(b, 3)] for a, b in ref_front],
        "Webster_1D_Front": {
            "total_sim_calls": 61 * 50,
            "n_nd_oos": len(w1d_nd),
            "hv_oos": w1d_hv,
            "igd_oos": w1d_igd,
            "front": [[round(a, 3), round(b, 3)] for a, b in w1d_nd],
        },
        "Webster_C_beta_Front": {
            "total_sim_calls": len(BETAS) * 61 * 50,
            "n_nd_oos": len(wb_nd),
            "hv_oos": wb_hv,
            "igd_oos": wb_igd,
            "front": [[round(a, 3), round(b, 3)] for a, b in wb_nd],
        },
        "v9_Scalar5_PSO_RR_MeanFront": {
            "total_sim_calls": 15000,
            "hv_oos": hypervolume_2d(non_dominated_points_2d(v9_pso_pts), ref=HV_REF),
            "igd_oos": igd_2d(non_dominated_points_2d(v9_pso_pts), ref_front),
        },
        "v9_Scalar5_NM_Warm_MeanFront": {
            "total_sim_calls": 15000,
            "hv_oos": hypervolume_2d(non_dominated_points_2d(v9_nm_pts), ref=HV_REF),
            "igd_oos": igd_2d(non_dominated_points_2d(v9_nm_pts), ref_front),
        },
        "moo_methods": {},
        "scalar5_per_run": {},
        "paired_hv_tests": {},
    }

    moo_hv_arrays = {}
    for m in ("NSGA_II_3k", "NSGA_II_15k", "MOPSO_3k"):
        sub = sorted([r for r in moo_rows if r["method"] == m], key=lambda r: r["seed"])
        hvs = np.array([r["hv_oos"] for r in sub], dtype=float)
        igds = np.array([r["igd_oos"] for r in sub], dtype=float)
        moo_hv_arrays[m] = hvs
        hm, hsd, hci = mean_ci95(hvs)
        im, isd, ici = mean_ci95(igds)
        med_idx = int(np.argmin(np.abs(hvs - np.median(hvs))))
        moo_summary["moo_methods"][m] = {
            "n_runs": len(sub),
            "total_sim_calls": sub[0]["sim_calls"],
            "mean_n_nd_oos": round(float(np.mean([r["n_nd_oos"] for r in sub])), 2),
            "hv_mean": hm, "hv_sd": hsd, "hv_ci95": hci,
            "igd_mean": im, "igd_sd": isd, "igd_ci95": ici,
            "rep_median_front": sub[med_idx]["oos_nd_pts"],
            "rep_median_solutions": sub[med_idx]["oos_front_full"],
        }

    # Paired HV tests (higher is better!)
    holm_hv = []
    hv_pairs = [
        ("NSGA_II_3k", moo_hv_arrays["NSGA_II_3k"], "Webster_C_beta", np.full(30, wb_hv), wb_hv),
        ("NSGA_II_15k", moo_hv_arrays["NSGA_II_15k"], "Webster_C_beta", np.full(30, wb_hv), wb_hv),
        ("MOPSO_3k", moo_hv_arrays["MOPSO_3k"], "Webster_C_beta", np.full(30, wb_hv), wb_hv),
        ("NSGA_II_3k", moo_hv_arrays["NSGA_II_3k"], "Webster_1D", np.full(30, w1d_hv), w1d_hv),
        ("NSGA_II_15k", moo_hv_arrays["NSGA_II_15k"], "Webster_1D", np.full(30, w1d_hv), w1d_hv),
        ("NSGA_II_15k", moo_hv_arrays["NSGA_II_15k"], "NSGA_II_3k", moo_hv_arrays["NSGA_II_3k"], float(moo_hv_arrays["NSGA_II_3k"].mean())),
        ("NSGA_II_3k", moo_hv_arrays["NSGA_II_3k"], "MOPSO_3k", moo_hv_arrays["MOPSO_3k"], float(moo_hv_arrays["MOPSO_3k"].mean())),
        ("NSGA_II_15k", moo_hv_arrays["NSGA_II_15k"], "Scalar5_CMA_ES", np.array(scalar_hv_summary["Scalar5_CMA_ES"]["_hv_arr"]), scalar_hv_summary["Scalar5_CMA_ES"]["hv_mean"]),
        ("NSGA_II_15k", moo_hv_arrays["NSGA_II_15k"], "Scalar5_Hybrid_Tuned", np.array(scalar_hv_summary["Scalar5_Hybrid_Tuned"]["_hv_arr"]), scalar_hv_summary["Scalar5_Hybrid_Tuned"]["hv_mean"]),
        ("Scalar5_CMA_ES", np.array(scalar_hv_summary["Scalar5_CMA_ES"]["_hv_arr"]), "Webster_C_beta", np.full(30, wb_hv), wb_hv),
    ]
    for na, arr_a, nb, arr_b, ref_v in hv_pairs:
        pd = classify_pair(arr_a, arr_b, ref_v, name_a=na, name_b=nb, higher_is_better=True)
        moo_summary["paired_hv_tests"][f"{na}_vs_{nb}"] = pd
        holm_hv.append(pd)
    apply_holm_to_pair_dicts(holm_hv, higher_is_better=True)

    for k, v in scalar_hv_summary.items():
        moo_summary["scalar5_per_run"][k] = {kk: vv for kk, vv in v.items() if kk != "_hv_arr"}

    # Plot Pareto frontier comparison figure
    fig, ax = plt.subplots(figsize=(8.2, 5.4), dpi=220)
    rf_x = [p[0] for p in ref_front]
    rf_y = [p[1] for p in ref_front]
    ax.plot(rf_x, rf_y, "k--", alpha=0.35, lw=1.2, label=f"Pooled Reference Front (HV={ref_hv:.1f})")

    w1_x = [p[0] for p in w1d_nd]
    w1_y = [p[1] for p in w1d_nd]
    ax.plot(w1_x, w1_y, "s-", color="#1b9e77", lw=2.0, ms=5.5, label=f"Webster-1D (HV={w1d_hv:.1f}, 3,050 sims)")

    wb_x = [p[0] for p in wb_nd]
    wb_y = [p[1] for p in wb_nd]
    ax.plot(wb_x, wb_y, "o-", color="#2b8cbe", lw=2.2, ms=5.0, label=f"Webster-(C,β) (HV={wb_hv:.1f}, 45,750 sims)")

    for m, col, mk in (("NSGA_II_3k", "#e66101", "^"), ("NSGA_II_15k", "#b2182b", "D"), ("MOPSO_3k", "#7570b3", "v")):
        info = moo_summary["moo_methods"][m]
        pts = info["rep_median_front"]
        ax.plot(
            [p[0] for p in pts], [p[1] for p in pts], f"{mk}-", color=col, lw=1.6, ms=4.5, alpha=0.88,
            label=f"{m} (HV={info['hv_mean']:.1f}±{info['hv_sd']:.1f}, {info['total_sim_calls']:,} sims)",
        )

    # Overlay v9 PSO-RR 5-weight points
    ax.scatter([p[0] for p in v9_pso_pts], [p[1] for p in v9_pso_pts], marker="*", s=110, color="#111111", zorder=6, label="v9 PSO-RR 5-α sweep (15,000 sims)")

    ax.set_xlabel("Out-of-Sample Mean Network Wait $W_{\\mathrm{avg}}$ (s/veh)", fontsize=10)
    ax.set_ylabel("Out-of-Sample Worst-Arm Wait $W_{\\max}$ (s/veh)", fontsize=10)
    ax.set_title("Hard Regime (C ≤ 120 s): Out-of-Sample $W_{\\mathrm{avg}}$ vs. $W_{\\max}$ Pareto Frontier", fontsize=11)
    ax.grid(True, ls=":", alpha=0.5)
    ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_e2_pareto_webster_beta_nsga2.png", dpi=220)
    plt.close(fig)

    print("\n=== [E2c] MULTI-OBJECTIVE HYPERVOLUME & IGD SUMMARY (Hard, ref=(40, 75)) ===")
    print(f"  Pooled Reference Front: HV={ref_hv:.2f} ({len(ref_front)} pts)")
    print(f"  Webster-1D            : HV={w1d_hv:.2f}, IGD={w1d_igd:.3f} (3,050 sims)")
    print(f"  Webster-(C, beta)     : HV={wb_hv:.2f}, IGD={wb_igd:.3f} (45,750 sims)")
    for m in ("NSGA_II_3k", "NSGA_II_15k", "MOPSO_3k"):
        d = moo_summary["moo_methods"][m]
        print(f"  {m:22s}: HV={d['hv_mean']:.2f}±{d['hv_sd']:.2f} CI={d['hv_ci95']}, IGD={d['igd_mean']:.3f} ({d['total_sim_calls']:,} sims)")
    for k, d in moo_summary["scalar5_per_run"].items():
        print(f"  {k:22s}: HV={d['hv_mean']:.2f}±{d['hv_sd']:.2f} CI={d['hv_ci95']}, IGD={d['igd_mean']:.3f} ({d['total_sim_calls']:,} sims)")

    out_summary = {
        "meta": {
            "elapsed_sec": round(time.perf_counter() - t0, 2),
            "workers": MAX_WORKERS,
            "hv_ref": list(HV_REF),
            "betas": BETAS,
        },
        "e2b_webster_c_beta": wb_selected,
        "e2a_scalar_sweep": e2a_summary,
        "e2c_multi_objective": moo_summary,
    }
    (OUT_DIR / "e2_summary.json").write_text(json.dumps(out_summary, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] E2 complete in {out_summary['meta']['elapsed_sec']} s -> {OUT_DIR / 'e2_summary.json'}")


if __name__ == "__main__":
    main()
