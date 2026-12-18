"""
run_v6_diagnostics.py
Targeted v6 methodological diagnostics resolving all remaining peer-review items:
  1. Principled local sensitivity |dJ/dg| for +/-0.5s and +/-1.0s green quantization
     across Easy, Medium, and Hard (100 unseen test seeds) -> grounds relative +/-3% & +/-5% TOST margins.
  2. Paired 100-seed Wilcoxon + Hodges-Lehmann [95% CI] comparing Leakage-Free Val->Test Grid
     against Clamped & Unclamped Webster on Easy, Medium, and Hard.
  3. Equal-Compute (3,000 simulator calls/run) Residual Overfitting Resolution (N=50 paired runs):
       (a) Baseline R=5 @ 600 evals (3,000 sims)
       (b) Elite Validation Re-Ranking: R=5 @ 560 evals + Top-10 distinct elites re-scored on 20 val seeds (3,000 sims)
       (c) Higher CRN: R=15 @ 200 evals (3,000 sims)
     for PSO, DE, and Hybrid_PSO_ABC across Easy, Medium, and Hard, tested blindly on 100 unseen seeds.
  4. Dual 2-D Operating Regime Map (BOTH J_eq AND W_avg, N=20 paired seeds/cell, 95% bootstrap CIs,
     paired Wilcoxon p-values, raw C_web, and explicit cycle-clamping flags) separating cycle-cap effects
     from delay-equity trade-offs.
"""

import csv
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import List, Tuple

import numpy as np
from scipy import stats
import sys

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fitness import TrafficFitnessEvaluator, G_MIN, G_MAX, calculate_cycle_time
from pso_optimizer import PSOOptimizer, PSOConfig
from hybrid_pso_abc import HybridPSOABCOptimizer, HybridConfig
from de_ga_optimizers import DEOptimizer, compute_webster_optimal_plan

RESULTS_DIR = BASE / "results"
TEST_SEEDS_100 = list(range(5000, 5100))
VAL_SEEDS_20 = list(range(4000, 4020))
TEST_SEEDS_50 = list(range(5000, 5050))
MAX_WORKERS = max(1, min(14, (os.cpu_count() or 4) - 2))


def _hl_ci95(diffs: np.ndarray, n_boot: int = 2000, seed: int = 2026):
    n = len(diffs)
    walsh = [0.5 * (diffs[i] + diffs[j]) for i in range(n) for j in range(i, n)]
    hl = float(np.median(walsh))
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        sub = diffs[rng.integers(0, n, size=n)]
        boots.append(float(np.median([0.5 * (sub[i] + sub[j]) for i in range(n) for j in range(i, n)])))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return round(hl, 4), [round(float(lo), 4), round(float(hi), 4)]


def _boot_mean_ci95(vals: np.ndarray, n_boot: int = 2000, seed: int = 2026):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(vals), size=(n_boot, len(vals)))
    means = vals[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return [round(float(lo), 3), round(float(hi), 3)]


def _tost_p(diffs: np.ndarray, margin: float) -> float:
    d_lo = diffs + margin
    d_hi = margin - diffs
    nz1 = d_lo[np.abs(d_lo) > 1e-6]
    nz2 = d_hi[np.abs(d_hi) > 1e-6]
    p1 = float(stats.wilcoxon(nz1, alternative="greater").pvalue) if len(nz1) > 0 else 0.0
    p2 = float(stats.wilcoxon(nz2, alternative="greater").pvalue) if len(nz2) > 0 else 0.0
    return round(max(p1, p2), 6)


# ==============================================================================
# 1. PRINCIPLED EQUIVALENCE MARGIN DERIVATION FROM LOCAL SIMULATOR dJ/dg
# ==============================================================================
def run_margin_derivation():
    grid_ref = json.loads((RESULTS_DIR / "coarse_grid_reference.json").read_text(encoding="utf-8"))
    out = {}
    for comp in ["easy", "medium", "hard"]:
        c_max = 120.0 if comp == "hard" else 180.0
        out[comp] = {}
        for obj_mode in ["equity_delay", "mean_wait_only"]:
            ev = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5,
                                         eval_seeds=TEST_SEEDS_100, objective_mode=obj_mode,
                                         cycle_max_override=c_max)
            x_web = compute_webster_optimal_plan(ev, clamp_cycle=True)["best_feasible_x"]
            x_opt = list(grid_ref[comp]["validation_selected_best_x"]) if obj_mode == "equity_delay" else x_web
            base_res = ev.evaluate_out_of_sample(x_opt, TEST_SEEDS_100)
            base_j = base_res["oos_mean_J"]

            coord_sens_05 = {}
            coord_sens_10 = {}
            max_05, max_10 = 0.0, 0.0
            for idx, arm in enumerate(["NORTH", "EAST", "SOUTH", "WEST"]):
                diffs_05, diffs_10 = [], []
                for step, acc in [(0.5, diffs_05), (1.0, diffs_10)]:
                    for sgn in (-1.0, 1.0):
                        xp = list(x_opt)
                        nv = round(xp[idx] + sgn * step, 1)
                        if nv < G_MIN or nv > G_MAX:
                            continue
                        xp[idx] = nv
                        if calculate_cycle_time(xp) < 60.0 or calculate_cycle_time(xp) > c_max:
                            continue
                        rj = ev.evaluate_out_of_sample(xp, TEST_SEEDS_100)["oos_mean_J"]
                        acc.append(abs(rj - base_j))
                m05 = round(max(diffs_05), 4) if diffs_05 else 0.0
                m10 = round(max(diffs_10), 4) if diffs_10 else 0.0
                coord_sens_05[arm] = {"max_abs_dJ_sec": m05, "max_pct": round(100.0 * m05 / base_j, 2),
                                      "slope_dJ_per_dg": round(m05 / 0.5, 4)}
                coord_sens_10[arm] = {"max_abs_dJ_sec": m10, "max_pct": round(100.0 * m10 / base_j, 2),
                                      "slope_dJ_per_dg": round(m10 / 1.0, 4)}
                max_05 = max(max_05, m05)
                max_10 = max(max_10, m10)

            # Worst feasible joint +/-0.5s rounding corner (all 4 coords simultaneously shifted +/-0.5s)
            corner_diffs = []
            for s0 in (-0.5, 0.5):
                for s1 in (-0.5, 0.5):
                    for s2 in (-0.5, 0.5):
                        for s3 in (-0.5, 0.5):
                            xp = [round(max(G_MIN, min(G_MAX, x_opt[i] + s)), 1) for i, s in enumerate((s0, s1, s2, s3))]
                            if 60.0 <= calculate_cycle_time(xp) <= c_max:
                                rj = ev.evaluate_out_of_sample(xp, TEST_SEEDS_100)["oos_mean_J"]
                                corner_diffs.append(abs(rj - base_j))

            out[comp][obj_mode] = {
                "reference_x": x_opt,
                "reference_oos100_J": base_j,
                "single_arm_0_5s_perturbation": coord_sens_05,
                "single_arm_1_0s_perturbation": coord_sens_10,
                "max_single_arm_0_5s_dJ_sec": round(max_05, 4),
                "max_single_arm_0_5s_pct": round(100.0 * max_05 / base_j, 2),
                "max_single_arm_1_0s_dJ_sec": round(max_10, 4),
                "max_single_arm_1_0s_pct": round(100.0 * max_10 / base_j, 2),
                "joint_0_5s_corner_max_dJ_sec": round(max(corner_diffs), 4) if corner_diffs else 0.0,
                "joint_0_5s_corner_max_pct": round(100.0 * max(corner_diffs) / base_j, 2) if corner_diffs else 0.0,
                "joint_0_5s_corner_median_dJ_sec": round(float(np.median(corner_diffs)), 4) if corner_diffs else 0.0,
                "joint_0_5s_corner_median_pct": round(100.0 * float(np.median(corner_diffs)) / base_j, 2) if corner_diffs else 0.0,
                "derived_3pct_margin_sec": round(0.03 * base_j, 3),
                "derived_5pct_margin_sec": round(0.05 * base_j, 3),
            }
    (RESULTS_DIR / "equivalence_margin_derivation.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


# ==============================================================================
# 2. PAIRED 100-SEED TEST: LEAKAGE-FREE VAL->TEST GRID VS WEBSTER
# ==============================================================================
def run_grid_vs_webster_paired():
    grid_ref = json.loads((RESULTS_DIR / "coarse_grid_reference.json").read_text(encoding="utf-8"))
    out = {}
    for comp in ["easy", "medium", "hard"]:
        c_max = 120.0 if comp == "hard" else 180.0
        ev = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5,
                                     eval_seeds=[42], objective_mode="equity_delay",
                                     cycle_max_override=c_max)
        x_grid = list(grid_ref[comp]["validation_selected_best_x"])
        x_web = compute_webster_optimal_plan(ev, clamp_cycle=True)["best_feasible_x"]
        x_web_u = compute_webster_optimal_plan(ev, clamp_cycle=False)["best_feasible_x"]

        j_grid, w_grid, wm_grid = [], [], []
        j_web, w_web, wm_web = [], [], []
        j_webu = []
        for sd in TEST_SEEDS_100:
            rg = ev.simulator.run_simulation(x_grid, seed=sd)
            rw = ev.simulator.run_simulation(x_web, seed=sd)
            rwu = ev.simulator.run_simulation(x_web_u, seed=sd)
            j_grid.append(ev._score_single_sim(rg, 0.0))
            w_grid.append(rg["avg_wait_time_sec"]); wm_grid.append(rg["max_arm_wait_sec"])
            j_web.append(ev._score_single_sim(rw, 0.0))
            w_web.append(rw["avg_wait_time_sec"]); wm_web.append(rw["max_arm_wait_sec"])
            j_webu.append(ev._score_single_sim(rwu, 0.0))

        diffs_j = np.array(j_grid) - np.array(j_web)
        diffs_w = np.array(w_grid) - np.array(w_web)
        hl_j, ci_j = _hl_ci95(diffs_j)
        hl_w, ci_w = _hl_ci95(diffs_w)
        p_j = float(stats.wilcoxon(diffs_j, alternative="two-sided").pvalue)
        p_w = float(stats.wilcoxon(diffs_w, alternative="two-sided").pvalue)
        ref_j = float(np.mean(j_web))
        out[comp] = {
            "x_grid": x_grid,
            "x_web_clamped": x_web,
            "x_web_unclamped": x_web_u,
            "grid_mean_J": round(float(np.mean(j_grid)), 4),
            "web_clamped_mean_J": round(ref_j, 4),
            "web_unclamped_mean_J": round(float(np.mean(j_webu)), 4),
            "grid_mean_W": round(float(np.mean(w_grid)), 3),
            "web_mean_W": round(float(np.mean(w_web)), 3),
            "grid_mean_Wmax": round(float(np.mean(wm_grid)), 3),
            "web_mean_Wmax": round(float(np.mean(wm_web)), 3),
            "grid_wins_on_100_seeds_J": int(np.sum(diffs_j < -1e-6)),
            "hl_shift_J_grid_minus_web": hl_j,
            "hl_ci95_J": ci_j,
            "hl_pct_J": round(100.0 * hl_j / ref_j, 2),
            "wilcoxon_p_J": round(p_j, 6),
            "p_tost_3pct_J": _tost_p(diffs_j, 0.03 * ref_j),
            "p_tost_5pct_J": _tost_p(diffs_j, 0.05 * ref_j),
            "hl_shift_W_grid_minus_web": hl_w,
            "hl_ci95_W": ci_w,
            "wilcoxon_p_W": round(p_w, 6),
        }
    (RESULTS_DIR / "grid_vs_webster_paired.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


# ==============================================================================
# 3. EQUAL-COMPUTE ELITE VALIDATION RE-RANKING & HIGHER-R OVERFIT ABLATION
# ==============================================================================
class ArchivingEvaluator(TrafficFitnessEvaluator):
    """Records all feasible candidate plans explored during optimization for post-search validation re-ranking."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.feasible_archive = {}

    def evaluate(self, x: List[float]) -> dict:
        res = super().evaluate(x)
        if res["is_feasible"]:
            key = tuple(round(float(v), 1) for v in res["x"])
            prev = self.feasible_archive.get(key)
            if prev is None or res["objective_cost_J"] < prev:
                self.feasible_archive[key] = res["objective_cost_J"]
        return res

    def select_top_k_distinct(self, k: int = 10, min_l1: float = 1.5) -> List[List[float]]:
        ranked = sorted(self.feasible_archive.items(), key=lambda kv: kv[1])
        chosen = []
        for x_tup, _ in ranked:
            if all(sum(abs(x_tup[i] - c[i]) for i in range(4)) >= min_l1 for c in chosen):
                chosen.append(list(x_tup))
                if len(chosen) >= k:
                    break
        if len(chosen) < k:
            for x_tup, _ in ranked:
                lx = list(x_tup)
                if lx not in chosen:
                    chosen.append(lx)
                    if len(chosen) >= k:
                        break
        return chosen


def _run_overfit_task(task: Tuple[str, str, str, int]) -> dict:
    variant, method, comp, seed = task
    c_max = 120.0 if comp == "hard" else 180.0
    if variant == "R5_rerank10x20":
        # Exact same CRN seeds as main comparative_experiments.csv (700 + seed*10 + 0..4), 560*5 + 10*20 = 3,000 sims!
        crn_seeds = [700 + seed * 10 + r for r in range(5)]
        budget = 560
        do_rerank = True
    elif variant == "R15_200":
        # 200 * 15 = 3,000 exact simulator calls parity!
        crn_seeds = [2000 + seed * 20 + r for r in range(15)]
        budget = 200
        do_rerank = False
    else:
        raise ValueError(variant)

    ev = ArchivingEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5,
                            eval_seeds=crn_seeds, objective_mode="equity_delay",
                            cycle_max_override=c_max)
    if method == "PSO":
        res = PSOOptimizer(ev, PSOConfig(num_particles=30, max_evals=budget, seed=seed)).optimize()
    elif method == "DE":
        res = DEOptimizer(ev, population_size=30, max_evals=budget, seed=seed).optimize()
    elif method == "Hybrid_PSO_ABC":
        res = HybridPSOABCOptimizer(ev, HybridConfig(population_size=30, max_evals=budget, stagnation_limit=4, seed=seed)).optimize()
    else:
        raise ValueError(method)

    raw_x = list(res["best_feasible_x"])
    train_j = float(res["best_feasible_cost"])

    if do_rerank:
        elites = ev.select_top_k_distinct(k=10, min_l1=1.5)
        if raw_x not in elites:
            elites = [raw_x] + elites[:9]
        val_ev = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5,
                                         eval_seeds=VAL_SEEDS_20, objective_mode="equity_delay",
                                         cycle_max_override=c_max)
        best_val_j, chosen_x = float("inf"), raw_x
        for cand in elites:
            vj = val_ev.evaluate(cand)["objective_cost_J"]
            if vj < best_val_j:
                best_val_j = vj
                chosen_x = cand
        final_x = chosen_x
        val_j = best_val_j
    else:
        final_x = raw_x
        val_j = train_j

    oos = ev.evaluate_out_of_sample(final_x, TEST_SEEDS_100)
    return {
        "variant": variant,
        "method": method,
        "complexity": comp,
        "seed": seed,
        "train_J": round(train_j, 4),
        "val_selected_J": round(val_j, 4),
        "oos100_J": oos["oos_mean_J"],
        "oos100_W": oos["oos_mean_W"],
        "oos100_Wmax": oos["oos_mean_max_arm_W"],
        "cycle_sec": round(calculate_cycle_time(final_x), 2),
        "gap_oos_minus_train": round(oos["oos_mean_J"] - train_j, 4),
    }


def run_overfit_reranking_ablation():
    # Load baseline R5_base_600 directly from main comparative_experiments.csv for exact paired seeds 1..50
    rows = []
    with open(RESULTS_DIR / "comparative_experiments.csv", "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["method"] in ("PSO", "DE", "Hybrid_PSO_ABC") and r["complexity"] in ("easy", "medium", "hard"):
                tr_j = float(r["best_cost"])
                oos_j = float(r["oos_mean_J"])
                rows.append({
                    "variant": "R5_base_600",
                    "method": r["method"],
                    "complexity": r["complexity"],
                    "seed": int(r["seed"]),
                    "train_J": round(tr_j, 4),
                    "val_selected_J": round(tr_j, 4),
                    "oos100_J": oos_j,
                    "oos100_W": float(r["oos_mean_W"]),
                    "oos100_Wmax": float(r["oos_mean_max_arm_W"]),
                    "cycle_sec": float(r["cycle_time"]),
                    "gap_oos_minus_train": round(oos_j - tr_j, 4),
                })

    tasks = []
    for variant in ["R5_rerank10x20", "R15_200"]:
        for comp in ["easy", "medium", "hard"]:
            for method in ["PSO", "DE", "Hybrid_PSO_ABC"]:
                for sd in range(1, 51):
                    tasks.append((variant, method, comp, sd))
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = [ex.submit(_run_overfit_task, t) for t in tasks]
        for f in as_completed(futs):
            rows.append(f.result())

    # Aggregate & paired tests vs R5_base_600 and vs Webster
    web_oos = {}
    for comp in ["easy", "medium", "hard"]:
        c_max = 120.0 if comp == "hard" else 180.0
        ev = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seeds=[42], cycle_max_override=c_max)
        xw = compute_webster_optimal_plan(ev, clamp_cycle=True)["best_feasible_x"]
        web_oos[comp] = ev.evaluate_out_of_sample(xw, TEST_SEEDS_100)["oos_mean_J"]

    by_key = {}
    for r in rows:
        by_key.setdefault((r["variant"], r["complexity"], r["method"]), []).append(r)

    summary = {"webster_oos100_J": web_oos, "sim_calls_each": 3000, "n_runs": 50, "cells": {}}
    for comp in ["easy", "medium", "hard"]:
        summary["cells"][comp] = {}
        for method in ["PSO", "DE", "Hybrid_PSO_ABC"]:
            base_rows = sorted(by_key[("R5_base_600", comp, method)], key=lambda x: x["seed"])
            base_arr = np.array([x["oos100_J"] for x in base_rows])
            m_out = {}
            for variant in ["R5_base_600", "R5_rerank10x20", "R15_200"]:
                v_rows = sorted(by_key[(variant, comp, method)], key=lambda x: x["seed"])
                arr = np.array([x["oos100_J"] for x in v_rows])
                tr_arr = np.array([x["train_J"] for x in v_rows])
                gap_arr = np.array([x["gap_oos_minus_train"] for x in v_rows])
                cell = {
                    "train_mean": round(float(np.mean(tr_arr)), 3),
                    "oos100_mean": round(float(np.mean(arr)), 3),
                    "oos100_sd": round(float(np.std(arr, ddof=1)), 3),
                    "oos100_median": round(float(np.median(arr)), 3),
                    "oos100_iqr": round(float(np.percentile(arr, 75) - np.percentile(arr, 25)), 3),
                    "mean_overfit_gap": round(float(np.mean(gap_arr)), 3),
                    "vs_webster_mean_diff": round(float(np.mean(arr) - web_oos[comp]), 3),
                    "wins_vs_webster_of_50": int(np.sum(arr < web_oos[comp] - 1e-4)),
                }
                if variant != "R5_base_600":
                    d = arr - base_arr
                    hl, ci = _hl_ci95(d)
                    nz = d[np.abs(d) > 1e-4]
                    p = float(stats.wilcoxon(nz, alternative="two-sided").pvalue) if len(nz) > 0 else 1.0
                    cell["hl_vs_R5_base"] = hl
                    cell["hl_ci95_vs_R5_base"] = ci
                    cell["p_vs_R5_base"] = round(p, 6)
                m_out[variant] = cell
            summary["cells"][comp][method] = m_out

    (RESULTS_DIR / "overfit_reranking_ablation.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


# ==============================================================================
# 4. DUAL 2-D OPERATING REGIME MAP (J_eq AND W_avg, N=20, 95% BOOTSTRAP CIs)
# ==============================================================================
def _run_dual_regime_cell(args: Tuple[float, float, float, float, str]) -> dict:
    demand_scale, lost_L, g_min, cycle_max, obj_mode = args
    # Map L -> (ar, su, eg) cleanly with y = 3.0s
    l_map = {12.0: (0.0, 0.0, 0.0), 16.0: (1.0, 1.0, 1.0), 20.0: (1.0, 2.0, 1.0), 24.0: (2.0, 2.0, 1.0)}
    ar, su, eg = l_map[lost_L]
    ev_ref = TrafficFitnessEvaluator(
        complexity="medium", horizon_sec=275.0, dt=0.5, eval_seeds=[42],
        objective_mode=obj_mode, g_min=g_min, cycle_max_override=cycle_max,
        all_red_t=ar, startup_lost_t=su, end_gain_t=eg, demand_scale=demand_scale,
    )
    web_c = compute_webster_optimal_plan(ev_ref, clamp_cycle=True)
    web_u = compute_webster_optimal_plan(ev_ref, clamp_cycle=False)
    web_c_oos = ev_ref.evaluate_out_of_sample(web_c["best_feasible_x"], TEST_SEEDS_50)
    web_u_oos = ev_ref.evaluate_out_of_sample(web_u["best_feasible_x"], TEST_SEEDS_50)

    pso_vals = []
    pso_w = []
    pso_wmax = []
    for sd in range(1, 21):
        crn = [7000 + sd * 50 + r for r in range(5)]
        ev_t = TrafficFitnessEvaluator(
            complexity="medium", horizon_sec=275.0, dt=0.5, eval_seeds=crn,
            objective_mode=obj_mode, g_min=g_min, cycle_max_override=cycle_max,
            all_red_t=ar, startup_lost_t=su, end_gain_t=eg, demand_scale=demand_scale,
        )
        r_pso = PSOOptimizer(ev_t, PSOConfig(num_particles=30, max_evals=600, seed=sd)).optimize()
        oos = ev_t.evaluate_out_of_sample(r_pso["best_feasible_x"], TEST_SEEDS_50)
        pso_vals.append(oos["oos_mean_J"])
        pso_w.append(oos["oos_mean_W"])
        pso_wmax.append(oos["oos_mean_max_arm_W"])

    pso_arr = np.array(pso_vals, dtype=float)
    wc_j = web_c_oos["oos_mean_J"]
    diffs = wc_j - pso_arr  # positive = Swarm outperforms Clamped Webster
    ci_diff = _boot_mean_ci95(diffs, seed=int(demand_scale * 100 + lost_L))
    nz = diffs[np.abs(diffs) > 1e-4]
    p_val = float(stats.wilcoxon(nz, alternative="two-sided").pvalue) if len(nz) > 0 else 1.0
    is_clamped = web_c["C_web_unclamped"] > cycle_max + 1e-6

    return {
        "objective_mode": obj_mode,
        "demand_scale": demand_scale,
        "Y_flow_ratio": web_c["Y_flow_ratio"],
        "L_sec": lost_L,
        "g_min": g_min,
        "cycle_max": cycle_max,
        "Webster_C_raw": web_c["C_web_unclamped"],
        "is_cycle_clamped": is_clamped,
        "Webster_clamped_J": round(wc_j, 3),
        "Webster_unclamped_J": round(web_u_oos["oos_mean_J"], 3),
        "Webster_W_avg": web_c_oos["oos_mean_W"],
        "Webster_W_max": web_c_oos["oos_mean_max_arm_W"],
        "PSO_n_runs": 20,
        "PSO_mean_J": round(float(np.mean(pso_arr)), 3),
        "PSO_sd_J": round(float(np.std(pso_arr, ddof=1)), 3),
        "PSO_mean_W_avg": round(float(np.mean(pso_w)), 3),
        "PSO_mean_W_max": round(float(np.mean(pso_wmax)), 3),
        "Delta_Web_minus_PSO_mean": round(float(np.mean(diffs)), 3),
        "Delta_Web_minus_PSO_ci95": ci_diff,
        "Delta_pct_of_Web": round(100.0 * float(np.mean(diffs)) / max(1e-6, wc_j), 2),
        "wilcoxon_p": round(p_val, 6),
    }


def run_dual_regime_map():
    specs = []
    for obj_mode in ["equity_delay", "mean_wait_only"]:
        for sc in [0.80, 0.90, 1.00, 1.15, 1.25, 1.35]:
            c_max = 120.0 if sc >= 1.15 else 180.0
            for L in [12.0, 16.0, 20.0, 24.0]:
                specs.append((sc, L, 10.0, c_max, obj_mode))
        for sc in [0.80, 1.00, 1.15, 1.35]:
            c_max = 120.0 if sc >= 1.15 else 180.0
            specs.append((sc, 16.0, 15.0, c_max, obj_mode))

    cells = []
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = [ex.submit(_run_dual_regime_cell, s) for s in specs]
        for f in as_completed(futs):
            cells.append(f.result())

    cells.sort(key=lambda c: (c["objective_mode"], c["g_min"], c["demand_scale"], c["L_sec"]))
    (RESULTS_DIR / "regime_map_2d.json").write_text(json.dumps(cells, indent=2), encoding="utf-8")
    return cells


def main():
    import sys
    skip_12 = "--skip-12" in sys.argv
    t0 = time.perf_counter()
    print(f"[INFO] Running v6 diagnostics across {MAX_WORKERS} CPU workers...")

    if not skip_12:
        m_out = run_margin_derivation()
        print(f"[1/4] Local dJ/dg margin derivation done ({time.perf_counter()-t0:.1f}s)")
        for comp in ["easy", "medium", "hard"]:
            je = m_out[comp]["equity_delay"]
            wa = m_out[comp]["mean_wait_only"]
            print(f"  {comp:6s} J_eq={je['reference_oos100_J']:.2f}: 1-arm +/-0.5s={je['max_single_arm_0_5s_dJ_sec']:.3f}s ({je['max_single_arm_0_5s_pct']}%), joint +/-0.5s max={je['joint_0_5s_corner_max_dJ_sec']:.3f}s ({je['joint_0_5s_corner_max_pct']}%), 3%={je['derived_3pct_margin_sec']}s, 5%={je['derived_5pct_margin_sec']}s")
            print(f"  {comp:6s} Wavg={wa['reference_oos100_J']:.2f}: 1-arm +/-0.5s={wa['max_single_arm_0_5s_dJ_sec']:.3f}s ({wa['max_single_arm_0_5s_pct']}%), joint +/-0.5s max={wa['joint_0_5s_corner_max_dJ_sec']:.3f}s ({wa['joint_0_5s_corner_max_pct']}%), 3%={wa['derived_3pct_margin_sec']}s, 5%={wa['derived_5pct_margin_sec']}s")

        g_out = run_grid_vs_webster_paired()
        print(f"\n[2/4] Paired 100-seed Grid vs Webster done ({time.perf_counter()-t0:.1f}s)")
        for comp, d in g_out.items():
            print(f"  {comp:6s}: Grid={d['grid_mean_J']:.2f} vs Web={d['web_clamped_mean_J']:.2f} | wins={d['grid_wins_on_100_seeds_J']}/100 | HL={d['hl_shift_J_grid_minus_web']:+.3f}s ({d['hl_pct_J']:+.2f}%) CI={d['hl_ci95_J']} p={d['wilcoxon_p_J']:.6f} | W_avg HL={d['hl_shift_W_grid_minus_web']:+.3f}s p={d['wilcoxon_p_W']:.6f}")

    o_out = run_overfit_reranking_ablation()
    print(f"\n[3/4] Equal-compute Overfit Re-Ranking & R=15 ablation done ({time.perf_counter()-t0:.1f}s)")
    for comp in ["easy", "medium", "hard"]:
        print(f"  -- {comp.upper()} (Webster OOS={o_out['webster_oos100_J'][comp]:.2f}) --")
        for m in ["PSO", "DE", "Hybrid_PSO_ABC"]:
            c = o_out["cells"][comp][m]
            print(f"    {m:15s}: Base={c['R5_base_600']['oos100_mean']:.2f}+/-{c['R5_base_600']['oos100_sd']:.2f} (gap={c['R5_base_600']['mean_overfit_gap']:+.2f}) | ReRank={c['R5_rerank10x20']['oos100_mean']:.2f}+/-{c['R5_rerank10x20']['oos100_sd']:.2f} (HL={c['R5_rerank10x20']['hl_vs_R5_base']:+.2f}s, p={c['R5_rerank10x20']['p_vs_R5_base']:.4f}, winsWeb={c['R5_rerank10x20']['wins_vs_webster_of_50']}/50) | R15={c['R15_200']['oos100_mean']:.2f}+/-{c['R15_200']['oos100_sd']:.2f} (gap={c['R15_200']['mean_overfit_gap']:+.2f}, p={c['R15_200']['p_vs_R5_base']:.4f})")

    r_out = run_dual_regime_map()
    print(f"\n[4/4] Dual 2-D Regime Map ({len(r_out)} cells x N=20 runs) done in {time.perf_counter()-t0:.1f}s total!")
    for obj in ["equity_delay", "mean_wait_only"]:
        print(f"  === {obj} (g_min=10s) ===")
        for c in r_out:
            if c["objective_mode"] == obj and c["g_min"] == 10.0:
                cl = "CLAMP" if c["is_cycle_clamped"] else "free "
                print(f"    Y={c['Y_flow_ratio']:.3f} L={int(c['L_sec']):2d} ({cl} C={c['Webster_C_raw']:5.1f}): Web={c['Webster_clamped_J']:5.2f} PSO={c['PSO_mean_J']:5.2f} d={c['Delta_Web_minus_PSO_mean']:+.2f} {c['Delta_Web_minus_PSO_ci95']} ({c['Delta_pct_of_Web']:+.1f}%) p={c['wilcoxon_p']:.4f}")


if __name__ == "__main__":
    main()
