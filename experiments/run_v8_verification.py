"""
run_v8_verification.py
Targeted v8 verification experiments closing every remaining peer-review concern:
  Exp 1: Webster-1D (1-D Cycle Line Search C in [60, C_max], step 1 s, selected on 50 val seeds 4000-4049,
         tested blindly on 100 unseen test seeds 5000-5099) across Easy, Medium, Hard x {J_eq, W_avg}.
  Exp 2: Nelder-Mead 4-D Direct-Search Baselines (equal compute = 3,000 sims/run = 600 R=5 CRN evals,
         N = 50 paired seeds 1-50): Cold Multi-Start AND Webster-Warm-Started across Easy/Med/Hard x {J_eq, W_avg}.
  Exp 3: Multi-Weight alpha_eq Pareto Frontier Sweep on Hard (C <= 120 s) across alpha_eq in {0, 0.25, 0.5, 1.0, 2.0}
         comparing Clamped Webster, Webster-1D, PSO (R=5+ReRank), and Nelder-Mead (WebWarm), N = 30 runs each.
  Exp 4: Long Steady-State Horizon Verification (T = 1,800 s = 30 min + 300 s prepended warm-up, dt = 0.5 s):
         (4a) Cross-horizon transfer of 275 s plans onto 50 unseen 1,800 s test seeds (6000-6049);
         (4b) Direct re-optimization inside T = 1,800 s (Webster-1D, PSO, Hybrid PSO-ABC, Nelder-Mead, N = 20 runs)
              on Medium & Hard (J_eq & W_avg), evaluated blindly on 50 unseen 1,800 s seeds.
"""

import csv
import json
import math
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from scipy import optimize, stats
import sys

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fitness import TrafficFitnessEvaluator, G_MIN, G_MAX, CYCLE_MIN, calculate_cycle_time
from headless_sim import DIRECTIONS
from de_ga_optimizers import compute_webster_optimal_plan
from pso_optimizer import PSOOptimizer, PSOConfig
from hybrid_pso_abc import HybridPSOABCOptimizer, HybridConfig

RESULTS_DIR = BASE / "results"
OUT_JSON = RESULTS_DIR / "v8_verification_experiments.json"

VAL_SEEDS_50 = list(range(4000, 4050))
VAL_SEEDS_20 = list(range(4000, 4020))
TEST_SEEDS_100 = list(range(5000, 5100))
LONG_TEST_SEEDS_50 = list(range(6000, 6050))
MAX_WORKERS = max(1, min(14, (os.cpu_count() or 4) - 2))


def _hl_ci95(diffs: np.ndarray, n_boot: int = 1500, seed: int = 2026):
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


def _wilcoxon_p(diffs: np.ndarray) -> float:
    nz = diffs[np.abs(diffs) > 1e-6]
    if len(nz) == 0:
        return 1.0
    return round(float(stats.wilcoxon(nz).pvalue), 6)


def _tost_rel5_p(diffs: np.ndarray, ref_val: float) -> float:
    margin = 0.05 * abs(ref_val)
    d_lo = diffs + margin
    d_hi = margin - diffs
    nz1 = d_lo[np.abs(d_lo) > 1e-6]
    nz2 = d_hi[np.abs(d_hi) > 1e-6]
    p1 = float(stats.wilcoxon(nz1, alternative="greater").pvalue) if len(nz1) > 0 else 0.0
    p2 = float(stats.wilcoxon(nz2, alternative="greater").pvalue) if len(nz2) > 0 else 0.0
    return round(max(p1, p2), 6)


def webster_split_for_cycle(ev: TrafficFitnessEvaluator, c_target: float) -> List[float]:
    """Allocates proportional Webster green splits for an arbitrary target cycle C in [CYCLE_MIN, cycle_max]."""
    sim = ev.simulator
    intergreen = 4.0 * (sim.yellow_t + sim.all_red_t)
    y_vals = {}
    for d in DIRECTIONS:
        lam_eff = (1.0 / max(0.25, sim.arrival_intervals[d])) * (1.0 - sim.ltor_bypass[d])
        y_vals[d] = lam_eff / sim.sat_rates_vps[d]
    Y_tot = sum(y_vals.values())

    total_green = max(4.0 * ev.g_min, c_target - intergreen)
    fixed = {
        d: round(max(ev.g_min, min(ev.g_max, total_green * (y_vals[d] / Y_tot))), 1)
        for d in DIRECTIONS
    }
    # Shed excess proportionally above g_min so sum(g) + intergreen == c_target
    for _ in range(12):
        cur_c = sum(fixed.values()) + intergreen
        if cur_c <= c_target + 1e-9:
            break
        excess = cur_c - c_target
        flex = [d for d in DIRECTIONS if fixed[d] > ev.g_min + 1e-6]
        headroom = sum(fixed[d] - ev.g_min for d in flex)
        if headroom <= 1e-9 or not flex:
            break
        ratio = min(1.0, excess / headroom)
        for d in flex:
            fixed[d] = round(max(ev.g_min, fixed[d] - ratio * (fixed[d] - ev.g_min)), 1)
    while sum(fixed.values()) + intergreen > c_target + 1e-9:
        flex = [d for d in DIRECTIONS if fixed[d] > ev.g_min + 0.05]
        if not flex:
            break
        top_d = max(flex, key=lambda d: fixed[d])
        fixed[top_d] = round(fixed[top_d] - 0.1, 1)

    x = [round(fixed[d], 1) for d in DIRECTIONS]
    cyc = calculate_cycle_time(x, sim.yellow_t, sim.all_red_t)
    if cyc < CYCLE_MIN:
        x[1] = round(x[1] + (CYCLE_MIN - cyc), 1)
    return x


def _eval_webster_1d_candidate(args):
    comp, obj_mode, alpha_eq, c_target, horizon_sec, warmup_sec, val_seeds = args
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=horizon_sec, dt=0.5,
        eval_seeds=val_seeds[:1], alpha_eq=alpha_eq,
        objective_mode=obj_mode, cycle_max_override=c_max,
    )
    ev.simulator.warmup_sec = warmup_sec
    x = webster_split_for_cycle(ev, c_target)
    res = ev.evaluate_out_of_sample(x, val_seeds)
    return c_target, x, res["oos_mean_J"], res["oos_mean_W"], res["oos_mean_max_arm_W"]


def run_webster_1d_search(comp: str, obj_mode: str, alpha_eq: float = 0.50,
                          horizon_sec: float = 275.0, warmup_sec: float = 120.0,
                          val_seeds: List[int] = VAL_SEEDS_50,
                          test_seeds: List[int] = TEST_SEEDS_100) -> dict:
    """1-D cycle line search C in [60, C_max] (1 s step) ranked strictly on validation seeds, tested once on test_seeds."""
    c_max = 120 if comp == "hard" else 180
    c_grid = [float(c) for c in range(60, c_max + 1, 1)]
    tasks = [(comp, obj_mode, alpha_eq, c, horizon_sec, warmup_sec, val_seeds) for c in c_grid]
    rows = []
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for res in ex.map(_eval_webster_1d_candidate, tasks):
            rows.append(res)
    best_c, best_x, val_j, val_w, val_wm = min(rows, key=lambda r: r[2])

    ev_t = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=horizon_sec, dt=0.5,
        eval_seeds=test_seeds[:1], alpha_eq=alpha_eq,
        objective_mode=obj_mode, cycle_max_override=float(c_max),
    )
    ev_t.simulator.warmup_sec = warmup_sec
    oos = ev_t.evaluate_out_of_sample(best_x, test_seeds)
    # Per-seed scores for paired comparison
    per_seed = []
    for sd in test_seeds:
        r = ev_t.simulator.run_simulation(best_x, seed=sd)
        per_seed.append(ev_t._score_single_sim(r, 0.0))
    return {
        "best_cycle_sec": best_c,
        "best_x": best_x,
        "val_mean_J": round(val_j, 4),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_sd_J": oos["oos_sd_J"],
        "oos_median_J": oos["oos_median_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_max_arm_W"],
        "n_val_candidates": len(c_grid),
        "per_seed_J": [round(v, 4) for v in per_seed],
    }


def _run_single_nelder_mead(args):
    (comp, obj_mode, alpha_eq, seed, warm_start, max_evals, r_crn,
     horizon_sec, warmup_sec, test_seeds) = args
    t0 = time.perf_counter()
    c_max = 120.0 if comp == "hard" else 180.0
    train_seeds = [700 + seed * 10 + k for k in range(r_crn)]
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=horizon_sec, dt=0.5,
        eval_seeds=train_seeds, alpha_eq=alpha_eq,
        objective_mode=obj_mode, cycle_max_override=c_max,
    )
    ev.simulator.warmup_sec = warmup_sec
    rng = random.Random(seed)

    # Build 3 starting points (either Webster-warm or purely cold random)
    starts = []
    if warm_start:
        ev_w = TrafficFitnessEvaluator(
            complexity=comp, horizon_sec=horizon_sec, dt=0.5,
            eval_seeds=train_seeds, alpha_eq=alpha_eq,
            objective_mode=obj_mode, cycle_max_override=c_max,
        )
        ev_w.simulator.warmup_sec = warmup_sec
        x_w = compute_webster_optimal_plan(ev_w, clamp_cycle=True)["best_feasible_x"]
        starts.append(list(x_w))
        for _ in range(2):
            pert = [round(max(G_MIN, min(G_MAX, g + rng.uniform(-8.0, 8.0))), 1) for g in x_w]
            starts.append(pert)
    else:
        for _ in range(3):
            starts.append([round(rng.uniform(G_MIN, G_MAX), 1) for _ in range(4)])

    best_x = None
    best_cost = float("inf")
    best_feas = False
    per_start_budget = max_evals // len(starts)

    for s_idx, x0 in enumerate(starts):
        rem = max_evals - ev.eval_count
        if rem <= 5:
            break
        b_this = rem if s_idx == len(starts) - 1 else min(per_start_budget, rem)
        local_evals = [0]

        def obj_fn(vec):
            if ev.eval_count >= max_evals or local_evals[0] >= b_this:
                return 1e9
            xc = [round(float(max(G_MIN, min(G_MAX, v))), 1) for v in vec]
            res = ev.evaluate(xc)
            local_evals[0] += 1
            nonlocal best_x, best_cost, best_feas
            c_v, f_v = res["objective_cost_J"], res["is_feasible"]
            if best_x is None or (f_v and not best_feas) or (f_v == best_feas and c_v < best_cost):
                best_x, best_cost, best_feas = list(xc), c_v, f_v
            return c_v

        # Initial simplex with 4.0 s step per coordinate so Nelder-Mead explores cleanly despite 0.1 s grid
        simplex = np.zeros((5, 4), dtype=float)
        simplex[0] = np.array(x0, dtype=float)
        for d in range(4):
            v = np.array(x0, dtype=float)
            step = 4.5 if v[d] + 4.5 <= G_MAX else -4.5
            v[d] += step
            simplex[d + 1] = v

        optimize.minimize(
            obj_fn, np.array(x0, dtype=float),
            method="Nelder-Mead",
            options={"initial_simplex": simplex, "maxfev": b_this, "xatol": 0.1, "fatol": 0.05},
        )

    oos = ev.evaluate_out_of_sample(best_x, test_seeds)
    return {
        "seed": seed,
        "train_cost": round(best_cost, 4),
        "best_x": best_x,
        "cycle_sec": round(calculate_cycle_time(best_x), 2),
        "is_feasible": best_feas,
        "evals": ev.eval_count,
        "sim_calls": ev.sim_call_count,
        "runtime_sec": round(time.perf_counter() - t0, 3),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_max_arm_W"],
    }


def _run_pso_rerank_worker(args):
    (comp, obj_mode, alpha_eq, seed, max_evals, r_crn, rerank_k, rerank_val_seeds,
     horizon_sec, warmup_sec, test_seeds) = args
    c_max = 120.0 if comp == "hard" else 180.0
    train_seeds = [700 + seed * 10 + k for k in range(r_crn)]
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=horizon_sec, dt=0.5,
        eval_seeds=train_seeds, alpha_eq=alpha_eq,
        objective_mode=obj_mode, cycle_max_override=c_max,
    )
    ev.simulator.warmup_sec = warmup_sec

    seen = {}
    orig_eval = ev.evaluate

    def tracked_eval(x):
        r = orig_eval(x)
        if r["is_feasible"]:
            key = tuple(round(v, 1) for v in r["x"])
            if key not in seen or r["objective_cost_J"] < seen[key]:
                seen[key] = r["objective_cost_J"]
        return r

    ev.evaluate = tracked_eval
    cfg = PSOConfig(num_particles=30, max_evals=max_evals, seed=seed)
    res = PSOOptimizer(ev, cfg).optimize()
    best_x = res["best_feasible_x"]

    if rerank_k > 0 and seen and rerank_val_seeds:
        elites = [list(k) for k, _ in sorted(seen.items(), key=lambda kv: kv[1])[:rerank_k]]
        ev_v = TrafficFitnessEvaluator(
            complexity=comp, horizon_sec=horizon_sec, dt=0.5,
            eval_seeds=rerank_val_seeds[:1], alpha_eq=alpha_eq,
            objective_mode=obj_mode, cycle_max_override=c_max,
        )
        ev_v.simulator.warmup_sec = warmup_sec
        best_val = float("inf")
        for ex_x in elites:
            vr = ev_v.evaluate_out_of_sample(ex_x, rerank_val_seeds)
            if vr["oos_mean_J"] < best_val:
                best_val = vr["oos_mean_J"]
                best_x = ex_x

    ev.evaluate = orig_eval
    oos = ev.evaluate_out_of_sample(best_x, test_seeds)
    return {
        "seed": seed,
        "best_x": best_x,
        "cycle_sec": round(calculate_cycle_time(best_x), 2),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_max_arm_W"],
    }


def _run_hybrid_worker(args):
    (comp, obj_mode, alpha_eq, seed, max_evals, r_crn, horizon_sec, warmup_sec, test_seeds) = args
    c_max = 120.0 if comp == "hard" else 180.0
    train_seeds = [700 + seed * 10 + k for k in range(r_crn)]
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=horizon_sec, dt=0.5,
        eval_seeds=train_seeds, alpha_eq=alpha_eq,
        objective_mode=obj_mode, cycle_max_override=c_max,
    )
    ev.simulator.warmup_sec = warmup_sec
    cfg = HybridConfig(population_size=30, max_evals=max_evals, seed=seed, stagnation_limit=4)
    res = HybridPSOABCOptimizer(ev, cfg).optimize()
    best_x = res["best_feasible_x"]
    oos = ev.evaluate_out_of_sample(best_x, test_seeds)
    return {
        "seed": seed,
        "best_x": best_x,
        "cycle_sec": round(calculate_cycle_time(best_x), 2),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_max_arm_W"],
    }


def summarize_runs(rows: List[dict]) -> dict:
    js = np.array([r["oos_mean_J"] for r in rows], dtype=float)
    ws = np.array([r["oos_mean_W"] for r in rows], dtype=float)
    wms = np.array([r["oos_mean_W_max"] for r in rows], dtype=float)
    cs = np.array([r["cycle_sec"] for r in rows], dtype=float)
    q25, q50, q75 = np.percentile(js, [25, 50, 75])
    # Median representative plan
    med_idx = int(np.argmin(np.abs(js - q50)))
    return {
        "n_runs": len(rows),
        "oos_mean_J": round(float(js.mean()), 4),
        "oos_sd_J": round(float(js.std(ddof=1)), 4) if len(js) > 1 else 0.0,
        "oos_median_J": round(float(q50), 4),
        "oos_iqr_J": round(float(q75 - q25), 4),
        "oos_mean_W": round(float(ws.mean()), 3),
        "oos_mean_W_max": round(float(wms.mean()), 3),
        "mean_cycle_sec": round(float(cs.mean()), 2),
        "rep_median_x": rows[med_idx]["best_x"],
        "per_run_J": [round(float(v), 4) for v in js],
    }


def load_v5_per_run_oos(csv_path: Path) -> Dict[Tuple[str, str], np.ndarray]:
    out = {}
    with open(csv_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["complexity"], row["method"])
            out.setdefault(key, []).append((int(row["seed"]), float(row["oos_mean_J"])))
    return {k: np.array([v for _, v in sorted(vals)], dtype=float) for k, vals in out.items()}


def main():
    t_start = time.perf_counter()
    print(f"=== STARTING V8 VERIFICATION SUITE ({MAX_WORKERS} workers) ===")
    results = {"meta": {"workers": MAX_WORKERS}}

    # Load existing 50-run arrays for paired comparisons
    jeq_runs = load_v5_per_run_oos(RESULTS_DIR / "comparative_experiments.csv")
    wavg_runs = load_v5_per_run_oos(RESULTS_DIR / "comparative_wait_only.csv")
    grid_ref = json.loads((RESULTS_DIR / "coarse_grid_reference.json").read_text(encoding="utf-8"))
    stat_sum = json.loads((RESULTS_DIR / "statistical_summary.json").read_text(encoding="utf-8"))
    wait_sum = json.loads((RESULTS_DIR / "wait_only_statistical_summary.json").read_text(encoding="utf-8"))

    # --------------------------------------------------------------------------
    # EXP 1: WEBSTER-1D (1-D Cycle Line Search C in [60, C_max])
    # --------------------------------------------------------------------------
    print("\n[EXP 1] Running Webster-1D Cycle Line Search (50 val -> 100 test seeds)...")
    exp1 = {}
    for comp in ["easy", "medium", "hard"]:
        exp1[comp] = {}
        c_max = 120.0 if comp == "hard" else 180.0
        for obj_mode in ["equity_delay", "mean_wait_only"]:
            w1d = run_webster_1d_search(comp, obj_mode, alpha_eq=0.50,
                                        horizon_sec=275.0, warmup_sec=120.0,
                                        val_seeds=VAL_SEEDS_50, test_seeds=TEST_SEEDS_100)
            # Paired 100-seed test vs Clamped Webster
            ev_c = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5,
                                           eval_seeds=TEST_SEEDS_100[:1], objective_mode=obj_mode,
                                           cycle_max_override=c_max)
            x_wc = compute_webster_optimal_plan(ev_c, clamp_cycle=True)["best_feasible_x"]
            wc_per = [ev_c._score_single_sim(ev_c.simulator.run_simulation(x_wc, seed=sd), 0.0) for sd in TEST_SEEDS_100]
            diffs_wc = np.array(w1d["per_seed_J"]) - np.array(wc_per)
            hl_wc, ci_wc = _hl_ci95(diffs_wc)
            p_wc = _wilcoxon_p(diffs_wc)

            # Paired 50-run test vs PSO, Hybrid, ABC
            ref_dict = jeq_runs if obj_mode == "equity_delay" else wavg_runs
            vs_meta = {}
            for m in ["PSO", "ABC", "DE", "Hybrid_PSO_ABC"]:
                arr = ref_dict.get((comp, m))
                if arr is not None and len(arr) == 50:
                    d_m = arr - w1d["oos_mean_J"]
                    hl_m, ci_m = _hl_ci95(d_m)
                    vs_meta[m] = {
                        "mean_diff_meta_minus_web1d": round(float(d_m.mean()), 4),
                        "hl_shift": hl_m,
                        "hl_ci95": ci_m,
                        "hl_pct": round(100.0 * hl_m / w1d["oos_mean_J"], 2),
                        "p_wilcoxon": _wilcoxon_p(d_m),
                        "p_tost_rel5": _tost_rel5_p(d_m, w1d["oos_mean_J"]),
                        "meta_wins_of_50": int(np.sum(arr < w1d["oos_mean_J"] - 1e-6)),
                    }
            w1d_clean = {k: v for k, v in w1d.items() if k != "per_seed_J"}
            w1d_clean["clamped_webster_oos_J"] = round(float(np.mean(wc_per)), 4)
            w1d_clean["vs_clamped_webster"] = {"hl_shift": hl_wc, "hl_ci95": ci_wc, "p_wilcoxon": p_wc}
            w1d_clean["vs_metaheuristics_50runs"] = vs_meta
            exp1[comp][obj_mode] = w1d_clean
            print(f"  {comp:6s} {obj_mode:14s}: ClampedWeb={w1d_clean['clamped_webster_oos_J']:.2f} | "
                  f"Web-1D={w1d_clean['oos_mean_J']:.2f} (C*={w1d_clean['best_cycle_sec']:.0f}s, "
                  f"W={w1d_clean['oos_mean_W']:.2f}, Wmax={w1d_clean['oos_mean_W_max']:.2f}, x={w1d_clean['best_x']})")
    results["exp1_webster_1d"] = exp1
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # --------------------------------------------------------------------------
    # EXP 2: NELDER-MEAD DIRECT SEARCH (Cold & Webster-Warm, N=50, 3,000 sims/run)
    # --------------------------------------------------------------------------
    print("\n[EXP 2] Running Nelder-Mead Cold & Webster-Warm (N=50 runs, 600 CRN5 = 3,000 sims/run)...")
    exp2 = {}
    for comp in ["easy", "medium", "hard"]:
        exp2[comp] = {}
        for obj_mode in ["equity_delay", "mean_wait_only"]:
            exp2[comp][obj_mode] = {}
            ref_dict = jeq_runs if obj_mode == "equity_delay" else wavg_runs
            for variant, warm in [("NelderMead_Cold", False), ("NelderMead_WebWarm", True)]:
                tasks = [
                    (comp, obj_mode, 0.50, sd, warm, 600, 5, 275.0, 120.0, TEST_SEEDS_100)
                    for sd in range(1, 51)
                ]
                run_rows = []
                with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
                    for r in ex.map(_run_single_nelder_mead, tasks):
                        run_rows.append(r)
                run_rows.sort(key=lambda r: r["seed"])
                summ = summarize_runs(run_rows)
                nm_arr = np.array(summ["per_run_J"], dtype=float)
                vs_other = {}
                for m in ["PSO", "ABC", "Hybrid_PSO_ABC"]:
                    m_arr = ref_dict.get((comp, m))
                    if m_arr is not None and len(m_arr) == 50:
                        d = nm_arr - m_arr
                        hl, ci = _hl_ci95(d)
                        vs_other[m] = {
                            "hl_nm_minus_m": hl,
                            "hl_ci95": ci,
                            "hl_pct": round(100.0 * hl / float(m_arr.mean()), 2),
                            "p_wilcoxon": _wilcoxon_p(d),
                            "p_tost_rel5": _tost_rel5_p(d, float(m_arr.mean())),
                            "nm_wins_of_50": int(np.sum(nm_arr < m_arr - 1e-6)),
                        }
                w1d_j = exp1[comp][obj_mode]["oos_mean_J"]
                d_w1d = nm_arr - w1d_j
                hl_w1, ci_w1 = _hl_ci95(d_w1d)
                vs_other["Webster_1D"] = {
                    "hl_nm_minus_web1d": hl_w1, "hl_ci95": ci_w1,
                    "p_wilcoxon": _wilcoxon_p(d_w1d),
                    "p_tost_rel5": _tost_rel5_p(d_w1d, w1d_j),
                    "nm_wins_of_50": int(np.sum(nm_arr < w1d_j - 1e-6)),
                }
                summ_clean = {k: v for k, v in summ.items() if k != "per_run_J"}
                summ_clean["vs_baselines"] = vs_other
                exp2[comp][obj_mode][variant] = summ_clean
                print(f"  {comp:6s} {obj_mode:14s} {variant:18s}: Mean={summ_clean['oos_mean_J']:.2f}±{summ_clean['oos_sd_J']:.2f} "
                      f"Med={summ_clean['oos_median_J']:.2f} (W={summ_clean['oos_mean_W']:.2f}, Wmax={summ_clean['oos_mean_W_max']:.2f}, C={summ_clean['mean_cycle_sec']:.1f}s)")
    results["exp2_nelder_mead"] = exp2
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # --------------------------------------------------------------------------
    # EXP 3: MULTI-WEIGHT alpha_eq PARETO FRONTIER SWEEP ON HARD (C <= 120 s)
    # --------------------------------------------------------------------------
    print("\n[EXP 3] Running Multi-Weight alpha_eq Pareto Sweep on Hard (alpha in {0, 0.25, 0.5, 1.0, 2.0})...")
    alphas = [0.0, 0.25, 0.50, 1.0, 2.0]
    exp3 = {"alphas": alphas, "points": {}}
    # Fixed Clamped Webster reference on Hard
    ev_hw = TrafficFitnessEvaluator(complexity="hard", horizon_sec=275.0, dt=0.5,
                                    eval_seeds=TEST_SEEDS_100[:1], alpha_eq=0.50, cycle_max_override=120.0)
    x_hw = compute_webster_optimal_plan(ev_hw, clamp_cycle=True)["best_feasible_x"]
    oos_hw = ev_hw.evaluate_out_of_sample(x_hw, TEST_SEEDS_100)
    exp3["clamped_webster_fixed"] = {
        "x": x_hw, "cycle_sec": 120.0,
        "oos_mean_W": oos_hw["oos_mean_W"], "oos_mean_W_max": oos_hw["oos_mean_max_arm_W"],
    }

    for a_eq in alphas:
        a_key = f"{a_eq:.2f}"
        obj_m = "mean_wait_only" if a_eq == 0.0 else "equity_delay"
        w1d_a = run_webster_1d_search("hard", obj_m, alpha_eq=a_eq,
                                      horizon_sec=275.0, warmup_sec=120.0,
                                      val_seeds=VAL_SEEDS_50, test_seeds=TEST_SEEDS_100)
        # PSO R=5 @ 560 + Top-10 Validation Re-Ranking (N=30 runs, 3,000 sims/run)
        pso_tasks = [
            ("hard", obj_m, a_eq, sd, 560, 5, 10, VAL_SEEDS_20, 275.0, 120.0, TEST_SEEDS_100)
            for sd in range(1, 31)
        ]
        nm_tasks = [
            ("hard", obj_m, a_eq, sd, True, 600, 5, 275.0, 120.0, TEST_SEEDS_100)
            for sd in range(1, 31)
        ]
        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
            pso_rows = list(ex.map(_run_pso_rerank_worker, pso_tasks))
            nm_rows = list(ex.map(_run_single_nelder_mead, nm_tasks))
        pso_s = {k: v for k, v in summarize_runs(pso_rows).items() if k != "per_run_J"}
        nm_s = {k: v for k, v in summarize_runs(nm_rows).items() if k != "per_run_J"}
        w1d_clean = {k: v for k, v in w1d_a.items() if k != "per_seed_J"}
        exp3["points"][a_key] = {
            "alpha_eq": a_eq,
            "Webster_1D": w1d_clean,
            "PSO_ReRank": pso_s,
            "NelderMead_WebWarm": nm_s,
        }
        print(f"  alpha={a_eq:4.2f} | Web-1D: W={w1d_clean['oos_mean_W']:.2f}, Wmax={w1d_clean['oos_mean_W_max']:.2f} (C={w1d_clean['best_cycle_sec']:.0f}s) | "
              f"PSO-RR: W={pso_s['oos_mean_W']:.2f}, Wmax={pso_s['oos_mean_W_max']:.2f} (C={pso_s['mean_cycle_sec']:.1f}s) | "
              f"NM-Warm: W={nm_s['oos_mean_W']:.2f}, Wmax={nm_s['oos_mean_W_max']:.2f} (C={nm_s['mean_cycle_sec']:.1f}s)")
    results["exp3_alpha_pareto_hard"] = exp3
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # --------------------------------------------------------------------------
    # EXP 4: LONG STEADY-STATE HORIZON (T = 1,800 s + 300 s warm-up, 50 seeds)
    # --------------------------------------------------------------------------
    print("\n[EXP 4] Running Long Steady-State Horizon Verification (T = 1,800 s + 300 s warm-up, 50 unseen seeds)...")
    exp4 = {"horizon_sec": 1800.0, "warmup_sec": 300.0, "n_test_seeds": 50, "cross_horizon_transfer": {}, "direct_1800s_opt": {}}

    # 4a. Cross-Horizon Evaluation of 275 s plans on T = 1,800 s
    for comp in ["easy", "medium", "hard"]:
        c_max = 120.0 if comp == "hard" else 180.0
        exp4["cross_horizon_transfer"][comp] = {}
        ev_l = TrafficFitnessEvaluator(complexity=comp, horizon_sec=1800.0, dt=0.5,
                                       eval_seeds=LONG_TEST_SEEDS_50[:1], alpha_eq=0.50,
                                       objective_mode="equity_delay", cycle_max_override=c_max)
        ev_l.simulator.warmup_sec = 300.0

        # Gather exact representative 275 s plans
        plans = {
            "RealExisting": [15.88, 41.32, 11.28, 30.62],
            "Webster_Clamped": compute_webster_optimal_plan(ev_l, clamp_cycle=True)["best_feasible_x"],
            "Webster_1D_275s_Jeq": exp1[comp]["equity_delay"]["best_x"],
            "Webster_1D_275s_Wavg": exp1[comp]["mean_wait_only"]["best_x"],
            "ValTest_Grid_275s": list(grid_ref[comp]["validation_selected_best_x"]),
            "PSO_275s_MeanPlan": [
                round(stat_sum[f"PSO_{comp}"]["mean_g_north"], 1),
                round(stat_sum[f"PSO_{comp}"]["mean_g_east"], 1),
                round(stat_sum[f"PSO_{comp}"]["mean_g_south"], 1),
                round(stat_sum[f"PSO_{comp}"]["mean_g_west"], 1),
            ],
            "Hybrid_275s_MeanPlan": [
                round(stat_sum[f"Hybrid_PSO_ABC_{comp}"]["mean_g_north"], 1),
                round(stat_sum[f"Hybrid_PSO_ABC_{comp}"]["mean_g_east"], 1),
                round(stat_sum[f"Hybrid_PSO_ABC_{comp}"]["mean_g_south"], 1),
                round(stat_sum[f"Hybrid_PSO_ABC_{comp}"]["mean_g_west"], 1),
            ],
            "NM_WebWarm_275s_Jeq": exp2[comp]["equity_delay"]["NelderMead_WebWarm"]["rep_median_x"],
            "NM_WebWarm_275s_Wavg": exp2[comp]["mean_wait_only"]["NelderMead_WebWarm"]["rep_median_x"],
        }
        if comp == "hard":
            plans["Webster_NoCap_G60"] = compute_webster_optimal_plan(ev_l, clamp_cycle=False)["best_feasible_x"]
            plans["ABC_275s_Wavg"] = [10.1, 51.7, 10.0, 19.3]

        for pname, px in plans.items():
            o = ev_l.evaluate_out_of_sample(px, LONG_TEST_SEEDS_50)
            exp4["cross_horizon_transfer"][comp][pname] = {
                "x": px, "cycle_sec": round(calculate_cycle_time(px), 2),
                "oos1800_J_eq": o["oos_mean_J"], "oos1800_sd_J": o["oos_sd_J"],
                "oos1800_W_avg": o["oos_mean_W"], "oos1800_W_max": o["oos_mean_max_arm_W"],
            }
            print(f"  [1800s Transfer {comp:6s}] {pname:22s}: J_eq={o['oos_mean_J']:.2f}±{o['oos_sd_J']:.2f} | "
                  f"W_avg={o['oos_mean_W']:.2f} | W_max={o['oos_mean_max_arm_W']:.2f} (C={calculate_cycle_time(px):.1f}s)")

    # 4b. Direct Optimization INSIDE T = 1,800 s (Medium & Hard, J_eq & W_avg)
    print("\n[EXP 4b] Direct Optimization inside T = 1,800 s (Webster-1D, PSO, Hybrid, Nelder-Mead; N=20 runs)...")
    for comp in ["medium", "hard"]:
        exp4["direct_1800s_opt"][comp] = {}
        for obj_mode in ["equity_delay", "mean_wait_only"]:
            w1d_l = run_webster_1d_search(comp, obj_mode, alpha_eq=0.50,
                                          horizon_sec=1800.0, warmup_sec=300.0,
                                          val_seeds=VAL_SEEDS_20[:10], test_seeds=LONG_TEST_SEEDS_50)
            # N=20 runs x 240 evals (R=2 CRN = 480 long 1800s sims/run)
            pso_l_tasks = [(comp, obj_mode, 0.50, sd, 240, 2, 0, None, 1800.0, 300.0, LONG_TEST_SEEDS_50) for sd in range(1, 21)]
            hyb_l_tasks = [(comp, obj_mode, 0.50, sd, 240, 2, 1800.0, 300.0, LONG_TEST_SEEDS_50) for sd in range(1, 21)]
            nm_l_tasks  = [(comp, obj_mode, 0.50, sd, True, 240, 2, 1800.0, 300.0, LONG_TEST_SEEDS_50) for sd in range(1, 21)]
            with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
                p_r = list(ex.map(_run_pso_rerank_worker, pso_l_tasks))
                h_r = list(ex.map(_run_hybrid_worker, hyb_l_tasks))
                n_r = list(ex.map(_run_single_nelder_mead, nm_l_tasks))
            ps = summarize_runs(p_r)
            hs = summarize_runs(h_r)
            ns = summarize_runs(n_r)
            # Paired PSO vs Hybrid TOST +-5% at 1800s
            d_hp = np.array(hs["per_run_J"]) - np.array(ps["per_run_J"])
            hl_hp, ci_hp = _hl_ci95(d_hp)
            exp4["direct_1800s_opt"][comp][obj_mode] = {
                "Webster_1D_1800s": {k: v for k, v in w1d_l.items() if k != "per_seed_J"},
                "PSO_1800s": {k: v for k, v in ps.items() if k != "per_run_J"},
                "Hybrid_1800s": {k: v for k, v in hs.items() if k != "per_run_J"},
                "NelderMead_WebWarm_1800s": {k: v for k, v in ns.items() if k != "per_run_J"},
                "Hybrid_vs_PSO_1800s": {
                    "hl_shift": hl_hp, "hl_ci95": ci_hp,
                    "p_wilcoxon": _wilcoxon_p(d_hp),
                    "p_tost_rel5": _tost_rel5_p(d_hp, ps["oos_mean_J"]),
                },
            }
            print(f"  [1800s Direct {comp:6s} {obj_mode:14s}] Web1D={w1d_l['oos_mean_J']:.2f}(C={w1d_l['best_cycle_sec']:.0f}) | "
                  f"PSO={ps['oos_mean_J']:.2f}±{ps['oos_sd_J']:.2f} | Hyb={hs['oos_mean_J']:.2f}±{hs['oos_sd_J']:.2f} "
                  f"(TOST5 p={_tost_rel5_p(d_hp, ps['oos_mean_J']):.4f}) | NM={ns['oos_mean_J']:.2f}±{ns['oos_sd_J']:.2f}")

    results["exp4_long_horizon_1800s"] = exp4
    results["meta"]["elapsed_sec"] = round(time.perf_counter() - t_start, 2)
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] Saved complete v8 verification results to {OUT_JSON} in {results['meta']['elapsed_sec']} s")


if __name__ == "__main__":
    main()
