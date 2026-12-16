"""
experiments_v10/run_e1_webster_informed.py
Experiment E1: Webster-Informed Search (Factorial).

Factors:
  - Methods (7): PSO, ABC, Hybrid_v9, Hybrid_Tuned (frozen E5), DE, CMA_ES, RandomSearch
  - Search domains (5):
      1. Random_4D      (reused from frozen v9 CSVs + E5b; RandomSearch W_avg run fresh if missing)
      2. W_seeded       (exact Webster-1D + N(0, 3.0 s) init on full [10, 60]^4)
      3. W_box_pm5      (uniform init inside [Webster-1D - 5, Webster-1D + 5] cap [10, 60]^4)
      4. W_box_pm10     (uniform init inside [Webster-1D - 10, Webster-1D + 10] cap [10, 60]^4)
      5. W_box_pm15     (uniform init inside [Webster-1D - 15, Webster-1D + 15] cap [10, 60]^4)
  - Regimes (3): easy, medium, hard
  - Objectives (2): equity_delay (J_eq, alpha=0.5) and mean_wait_only (W_avg)

Equal budget: 600 evals x R=5 CRN = 3,000 sims/run (0.825M eval-s) across all search methods,
evaluated strictly out-of-sample on 100 unseen test seeds (5000..5099).
"""

import argparse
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

from fitness import G_MAX, G_MIN, TrafficFitnessEvaluator, calculate_cycle_time
from experiments_v10.solvers_v10 import (
    ABC_v10,
    CMAES_v10,
    DE_v10,
    MAX_WORKERS,
    PSO_v10,
    TEST_SEEDS_100,
    RandomSearch_v10,
    TunableHybridPSOABC_v10,
    apply_holm_to_pair_dicts,
    classify_pair,
    make_webster_box,
    mean_ci95,
    train_seeds_for_run,
)

RESULTS_V9 = BASE_DIR / "results"
OUT_DIR = BASE_DIR / "results_v10"
OUT_DIR.mkdir(exist_ok=True)


def _worker_e1(args):
    method, domain, comp, obj_mode, seed, anchor_x, tuned_cfg = args
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp,
        horizon_sec=275.0,
        dt=0.5,
        eval_seeds=train_seeds_for_run(seed, r_reps=5),
        objective_mode=obj_mode,
        cycle_max_override=c_max,
    )

    if domain == "Random_4D":
        bounds = [(G_MIN, G_MAX)] * 4
        init_mode = "random"
    elif domain == "W_seeded":
        bounds = [(G_MIN, G_MAX)] * 4
        init_mode = "w_seeded"
    elif domain == "W_box_pm5":
        bounds = make_webster_box(anchor_x, 5.0)
        init_mode = "random"
    elif domain == "W_box_pm10":
        bounds = make_webster_box(anchor_x, 10.0)
        init_mode = "random"
    elif domain == "W_box_pm15":
        bounds = make_webster_box(anchor_x, 15.0)
        init_mode = "random"
    else:
        raise ValueError(domain)

    if method == "PSO":
        opt = PSO_v10(ev, population_size=30, dimension=4, max_evals=600, bounds=bounds, init_mode=init_mode, anchor_x=anchor_x, seed=seed)
    elif method == "ABC":
        opt = ABC_v10(ev, SN=15, limit=60, dimension=4, max_evals=600, bounds=bounds, init_mode=init_mode, anchor_x=anchor_x, seed=seed)
    elif method == "Hybrid_v9":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=0.50, stagnation_limit=4, abc_limit=None,
            bounds=bounds, init_mode=init_mode, anchor_x=anchor_x, seed=seed, method_label="Hybrid_v9",
        )
    elif method == "Hybrid_Tuned":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=tuned_cfg["bee_refinement_ratio"],
            stagnation_limit=tuned_cfg["stagnation_limit"],
            abc_limit=tuned_cfg["abc_limit"],
            bounds=bounds, init_mode=init_mode, anchor_x=anchor_x, seed=seed, method_label="Hybrid_Tuned",
        )
    elif method == "DE":
        opt = DE_v10(ev, population_size=30, dimension=4, max_evals=600, bounds=bounds, init_mode=init_mode, anchor_x=anchor_x, seed=seed)
    elif method == "CMA_ES":
        opt = CMAES_v10(ev, dimension=4, max_evals=600, bounds=bounds, init_mode=init_mode, anchor_x=anchor_x, seed=seed)
    elif method == "RandomSearch":
        opt = RandomSearch_v10(ev, dimension=4, max_evals=600, bounds=bounds, init_mode=init_mode, anchor_x=anchor_x, seed=seed)
    else:
        raise ValueError(method)

    res = opt.optimize()
    x = res["best_feasible_x"]
    oos = ev.evaluate_out_of_sample(x, TEST_SEEDS_100)
    return {
        "method": method,
        "domain": domain,
        "complexity": comp,
        "objective_mode": obj_mode,
        "seed": seed,
        "is_feasible": res["is_feasible"],
        "evaluations": res["evaluations"],
        "sim_calls": res["sim_calls"],
        "runtime_sec": res["runtime_sec"],
        "g_north": x[0],
        "g_east": x[1],
        "g_south": x[2],
        "g_west": x[3],
        "cycle_sec": round(calculate_cycle_time(x), 2),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_max_arm_W"],
    }


def load_random4d_baselines(n_runs: int) -> Dict[Tuple[str, str, str], List[dict]]:
    """Loads frozen v9 Random-4D runs + E5b Random-4D runs (Hybrid_Tuned & CMA_ES)."""
    out: Dict[Tuple[str, str, str], List[dict]] = {}
    method_map = {"Hybrid_PSO_ABC": "Hybrid_v9"}

    for obj_mode, fname in (("equity_delay", "comparative_experiments.csv"), ("mean_wait_only", "comparative_wait_only.csv")):
        path = RESULTS_V9 / fname
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                sd = int(row["seed"])
                if not (1 <= sd <= n_runs):
                    continue
                m = method_map.get(row["method"], row["method"])
                if m not in ("PSO", "ABC", "Hybrid_v9", "DE", "RandomSearch"):
                    continue
                key = (m, row["complexity"], obj_mode)
                out.setdefault(key, []).append({
                    "method": m,
                    "domain": "Random_4D",
                    "complexity": row["complexity"],
                    "objective_mode": obj_mode,
                    "seed": sd,
                    "is_feasible": row["is_feasible"] in ("True", "true", "1", True),
                    "evaluations": int(row["evaluations"]),
                    "sim_calls": int(row["sim_calls"]),
                    "runtime_sec": float(row["runtime_sec"]),
                    "g_north": float(row["g_north"]),
                    "g_east": float(row["g_east"]),
                    "g_south": float(row["g_south"]),
                    "g_west": float(row["g_west"]),
                    "cycle_sec": float(row["cycle_time"]),
                    "oos_mean_J": float(row["oos_mean_J"]),
                    "oos_mean_W": float(row["oos_mean_W"]),
                    "oos_mean_W_max": float(row["oos_mean_max_arm_W"]),
                })

    e5b_path = OUT_DIR / "e5b_hybrid_tuned_and_cmaes_runs.csv"
    if e5b_path.exists():
        with open(e5b_path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                sd = int(row["seed"])
                if not (1 <= sd <= n_runs):
                    continue
                key = (row["method"], row["complexity"], row["objective_mode"])
                out.setdefault(key, []).append({
                    "method": row["method"],
                    "domain": "Random_4D",
                    "complexity": row["complexity"],
                    "objective_mode": row["objective_mode"],
                    "seed": sd,
                    "is_feasible": row["is_feasible"] in ("True", "true", "1", True),
                    "evaluations": int(row["evaluations"]),
                    "sim_calls": int(row["sim_calls"]),
                    "runtime_sec": float(row["runtime_sec"]),
                    "g_north": float(row["g_north"]),
                    "g_east": float(row["g_east"]),
                    "g_south": float(row["g_south"]),
                    "g_west": float(row["g_west"]),
                    "cycle_sec": float(row["cycle_sec"]),
                    "oos_mean_J": float(row["oos_mean_J"]),
                    "oos_mean_W": float(row["oos_mean_W"]),
                    "oos_mean_W_max": float(row["oos_mean_W_max"]),
                })
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-runs", type=int, default=30)
    args = parser.parse_args()
    n_runs = args.n_runs

    t0 = time.perf_counter()
    tuned_cfg = json.loads((OUT_DIR / "e5_hybrid_tuned_config.json").read_text(encoding="utf-8"))
    v8_json = json.loads((RESULTS_V9 / "v8_verification_experiments.json").read_text(encoding="utf-8"))

    methods = ["PSO", "ABC", "Hybrid_v9", "Hybrid_Tuned", "DE", "CMA_ES", "RandomSearch"]
    new_domains = ["W_seeded", "W_box_pm5", "W_box_pm10", "W_box_pm15"]
    all_domains = ["Random_4D"] + new_domains
    regimes = ["easy", "medium", "hard"]
    objs = ["equity_delay", "mean_wait_only"]

    reused_r4d = load_random4d_baselines(n_runs)

    # Order tasks by complexity first so worker CRN arrival caches stay 100% hot!
    tasks = []
    for comp in regimes:
        for obj in objs:
            anchor_x = v8_json["exp1_webster_1d"][comp][obj]["best_x"]
            # Check if Random_4D is missing (e.g., RandomSearch on mean_wait_only)
            for m in methods:
                if len(reused_r4d.get((m, comp, obj), [])) < n_runs:
                    for sd in range(1, n_runs + 1):
                        tasks.append((m, "Random_4D", comp, obj, sd, anchor_x, tuned_cfg))
            for dom in new_domains:
                for m in methods:
                    for sd in range(1, n_runs + 1):
                        tasks.append((m, dom, comp, obj, sd, anchor_x, tuned_cfg))

    print(f"=== [E1] WEBSTER-INFORMED FACTORIAL ({len(tasks)} new runs, N={n_runs}, {MAX_WORKERS} workers) ===")
    new_rows = []
    # Execute regime-by-regime so progress prints cleanly and partial outputs stay safe
    for comp in regimes:
        sub_tasks = [t for t in tasks if t[2] == comp]
        tc = time.perf_counter()
        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
            comp_rows = list(ex.map(_worker_e1, sub_tasks))
        new_rows.extend(comp_rows)
        print(f"  [E1] Finished complexity={comp:6s} ({len(comp_rows)} runs) in {time.perf_counter() - tc:.1f} s")

    # Save raw CSV of all newly run E1 rows
    raw_csv = OUT_DIR / "e1_webster_informed_runs.csv"
    with open(raw_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(new_rows[0].keys()))
        w.writeheader()
        w.writerows(new_rows)

    # Merge reused Random_4D + new rows into lookup
    all_cells: Dict[Tuple[str, str, str, str], List[dict]] = {}
    for (m, comp, obj), rows in reused_r4d.items():
        if len(rows) >= n_runs:
            all_cells[(m, "Random_4D", comp, obj)] = sorted(rows, key=lambda r: r["seed"])[:n_runs]
    for r in new_rows:
        all_cells.setdefault((r["method"], r["domain"], r["complexity"], r["objective_mode"]), []).append(r)
    for k in list(all_cells.keys()):
        all_cells[k].sort(key=lambda r: r["seed"])

    # Compute factorial summary matrix + Holm-adjusted paired tests vs Webster-1D and vs Random-4D
    matrix = {}
    holm_vs_w1d = []
    holm_vs_r4d = []

    for obj in objs:
        matrix[obj] = {}
        for comp in regimes:
            w1d_info = v8_json["exp1_webster_1d"][comp][obj]
            w1d_val = w1d_info["oos_mean_J"]
            w1d_vec = np.full(n_runs, w1d_val, dtype=float)
            w1d_sims = 61 * 50 if comp == "hard" else 121 * 50

            matrix[obj][comp] = {
                "Webster_1D": {
                    "oos_mean_J": w1d_val,
                    "oos_sd_seed_J": w1d_info["oos_sd_J"],
                    "oos_mean_W": w1d_info["oos_mean_W"],
                    "oos_mean_W_max": w1d_info["oos_mean_W_max"],
                    "best_cycle_sec": w1d_info["best_cycle_sec"],
                    "best_x": w1d_info["best_x"],
                    "sim_calls": w1d_sims,
                },
                "cells": {},
            }
            for dom in all_domains:
                matrix[obj][comp]["cells"][dom] = {}
                for m in methods:
                    rows = all_cells[(m, dom, comp, obj)]
                    arr = np.array([r["oos_mean_J"] for r in rows], dtype=float)
                    jm, jsd, jci = mean_ci95(arr)
                    vs_w1 = classify_pair(arr, w1d_vec, w1d_val, name_a=m, name_b="Webster_1D")
                    holm_vs_w1d.append(vs_w1)

                    vs_r4 = None
                    if dom != "Random_4D":
                        r4_arr = np.array([r["oos_mean_J"] for r in all_cells[(m, "Random_4D", comp, obj)]], dtype=float)
                        vs_r4 = classify_pair(arr, r4_arr, float(r4_arr.mean()), name_a=f"{m}_{dom}", name_b=f"{m}_Random4D")
                        holm_vs_r4d.append(vs_r4)

                    matrix[obj][comp]["cells"][dom][m] = {
                        "n_runs": len(rows),
                        "oos_mean_J": jm,
                        "oos_sd_run_J": jsd,
                        "oos_ci95_J": jci,
                        "oos_median_J": round(float(np.median(arr)), 4),
                        "oos_mean_W": round(float(np.mean([r["oos_mean_W"] for r in rows])), 3),
                        "oos_mean_W_max": round(float(np.mean([r["oos_mean_W_max"] for r in rows])), 3),
                        "mean_cycle_sec": round(float(np.mean([r["cycle_sec"] for r in rows])), 2),
                        "rep_median_x": rows[int(np.argmin(np.abs(arr - np.median(arr))))],
                        "sim_calls_per_run": 3000,
                        "vs_Webster_1D": vs_w1,
                        "vs_Random_4D": vs_r4,
                    }
                    # Keep rep_median_x compact
                    rep = matrix[obj][comp]["cells"][dom][m]["rep_median_x"]
                    matrix[obj][comp]["cells"][dom][m]["rep_median_x"] = [
                        rep["g_north"], rep["g_east"], rep["g_south"], rep["g_west"]
                    ]

    apply_holm_to_pair_dicts(holm_vs_w1d)
    apply_holm_to_pair_dicts(holm_vs_r4d)

    # Print crisp overview
    print("\n=== [E1] FACTORIAL OVERVIEW (Mean OOS Cost & Best Domain per Regime) ===")
    for obj in objs:
        for comp in regimes:
            w1v = matrix[obj][comp]["Webster_1D"]["oos_mean_J"]
            best_cell = None
            for dom in all_domains:
                for m in methods:
                    cell = matrix[obj][comp]["cells"][dom][m]
                    if best_cell is None or cell["oos_mean_J"] < best_cell[2]["oos_mean_J"]:
                        best_cell = (dom, m, cell)
            dom_b, m_b, cb = best_cell
            v_w = cb["vs_Webster_1D"]
            print(
                f"  {obj:14s} {comp:6s} | Web1D={w1v:.2f} | Best={m_b}@{dom_b}: {cb['oos_mean_J']:.2f}±{cb['oos_sd_run_J']:.2f} "
                f"(HL={v_w['hl_pct']:+.2f}%, p_Holm={v_w['p_holm']:.4f}, p_TOST5={v_w['p_tost_rel5']:.4f}, {v_w['verdict']})"
            )

    out_summary = {
        "meta": {
            "elapsed_sec": round(time.perf_counter() - t0, 2),
            "n_runs": n_runs,
            "new_runs_executed": len(new_rows),
            "total_new_sims": len(new_rows) * 3100,
            "workers": MAX_WORKERS,
            "frozen_hybrid_tuned_cfg": tuned_cfg,
        },
        "matrix": matrix,
    }
    (OUT_DIR / "e1_summary.json").write_text(json.dumps(out_summary, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] E1 complete in {out_summary['meta']['elapsed_sec']} s -> {OUT_DIR / 'e1_summary.json'}")


if __name__ == "__main__":
    main()
