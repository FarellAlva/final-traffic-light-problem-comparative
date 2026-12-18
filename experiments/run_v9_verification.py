"""
run_v9_verification.py
Targeted v9 pre-committed verification suite addressing all final referee checks:
  1. Hard T = 1,800 s (+ 300 s warm-up) Expanded-Budget Sensitivity Study (600 evals x R=2 = 1,200 long sims/run,
     2.16M eval-sim-seconds / 2.52M total sim-seconds, ~2.6x the 275 s main budget):
     - PSO (N = 20 paired seeds 1..20, 600 evals x R=2 = 1,200 long sims)
     - Hybrid PSO-ABC (N = 20 paired seeds 1..20, 600 evals x R=2 = 1,200 long sims)
     - Nelder-Mead Web-Warm (N = 20 paired seeds 1..20, 600 evals x R=2 = 1,200 long sims)
     - Webster-1D matched (61 cycles x 20 val seeds 4000..4019 = 1,220 long sims)
     Evaluated on the same 50 unseen test seeds (6000..6049) for BOTH J_eq and W_avg,
     with identical paired Wilcoxon + Hodges-Lehmann 95% CI + +/-5% TOST procedure as 275 s.
  2. RealExisting 1,800 s Paired Significance Audit across Easy, Medium, and Hard (50 unseen test seeds):
     - Exact per-seed paired comparisons of Webster-1D & Clamped Webster vs. RealExisting at 1,800 s.
  3. Hard Multi-Weight alpha_eq Pareto Sweep with Full 95% CIs & Paired Policy Tests (N = 30, 100 unseen test seeds):
     - Captures per-run W_avg, W_max, and J_alpha for PSO-RR (N=30) & NM-Warm (N=30),
       plus 100-seed 95% CIs for deterministic Webster-1D and Clamped Webster,
       and paired Wilcoxon + HL 95% CI across policies (PSO-RR vs Web-1D, NM-Warm vs Web-1D, PSO-RR vs NM-Warm).

Output: results/v9_verification_experiments.json
"""

import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import sys

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from experiments.run_v8_verification import (
    LONG_TEST_SEEDS_50,
    TEST_SEEDS_100,
    VAL_SEEDS_20,
    VAL_SEEDS_50,
    _hl_ci95,
    _run_hybrid_worker,
    _run_pso_rerank_worker,
    _run_single_nelder_mead,
    _tost_rel5_p,
    _wilcoxon_p,
    run_webster_1d_search,
)
from fitness import TrafficFitnessEvaluator, calculate_cycle_time
from de_ga_optimizers import compute_webster_optimal_plan

RESULTS_DIR = BASE / "results"
OUT_JSON = RESULTS_DIR / "v9_verification_experiments.json"
MAX_WORKERS = min(14, max(1, (os.cpu_count() or 4) - 2))


def mean_ci95(arr: np.ndarray, n_boot: int = 2000, seed: int = 2026) -> Tuple[float, float, List[float]]:
    a = np.asarray(arr, dtype=float)
    m = float(a.mean())
    sd = float(a.std(ddof=1)) if len(a) > 1 else 0.0
    if len(a) <= 1 or sd == 0.0:
        return round(m, 4), round(sd, 4), [round(m, 4), round(m, 4)]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    bm = a[idx].mean(axis=1)
    lo, hi = np.percentile(bm, [2.5, 97.5])
    return round(m, 4), round(sd, 4), [round(float(lo), 4), round(float(hi), 4)]


def paired_summary(a: np.ndarray, b: np.ndarray, ref_val: float, name_a: str = "A", name_b: str = "B") -> dict:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    d = a - b  # negative favors A (lower cost)
    hl, ci = _hl_ci95(d)
    wins = int(np.sum(d < -1e-6))
    ties = int(np.sum(np.abs(d) <= 1e-6))
    losses = int(np.sum(d > 1e-6))
    return {
        "pair": f"{name_a}_minus_{name_b}",
        "mean_diff": round(float(d.mean()), 4),
        "hl_shift": hl,
        "hl_ci95": ci,
        "hl_pct": round(100.0 * hl / float(ref_val), 2) if ref_val > 0 else 0.0,
        "p_wilcoxon": _wilcoxon_p(d),
        "p_tost_rel5": _tost_rel5_p(d, float(ref_val)),
        "w_t_l": [wins, ties, losses],
    }


def summarize_full_runs(rows: List[dict]) -> dict:
    js = np.array([r["oos_mean_J"] for r in rows], dtype=float)
    ws = np.array([r["oos_mean_W"] for r in rows], dtype=float)
    wms = np.array([r["oos_mean_W_max"] for r in rows], dtype=float)
    cs = np.array([r["cycle_sec"] for r in rows], dtype=float)
    q25, q50, q75 = np.percentile(js, [25, 50, 75])
    med_idx = int(np.argmin(np.abs(js - q50)))
    jm, jsd, jci = mean_ci95(js, seed=101)
    wm, wsd, wci = mean_ci95(ws, seed=102)
    wmm, wmsd, wmci = mean_ci95(wms, seed=103)
    return {
        "n_runs": len(rows),
        "oos_mean_J": jm,
        "oos_sd_J": jsd,
        "oos_ci95_J": jci,
        "oos_median_J": round(float(q50), 4),
        "oos_iqr_J": round(float(q75 - q25), 4),
        "oos_mean_W": round(wm, 3),
        "oos_sd_W": round(wsd, 3),
        "oos_ci95_W": [round(wci[0], 3), round(wci[1], 3)],
        "oos_mean_W_max": round(wmm, 3),
        "oos_sd_W_max": round(wmsd, 3),
        "oos_ci95_W_max": [round(wmci[0], 3), round(wmci[1], 3)],
        "mean_cycle_sec": round(float(cs.mean()), 2),
        "rep_median_x": rows[med_idx]["best_x"],
        "_arrays": {"J": js, "W": ws, "W_max": wms},
    }


def eval_deterministic_per_seed(comp: str, x: List[float], horizon: float, warmup: float,
                                seeds: List[int], obj_mode: str = "equity_delay", alpha_eq: float = 0.50) -> dict:
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=horizon, dt=0.5,
        eval_seeds=seeds[:1], alpha_eq=alpha_eq,
        objective_mode=obj_mode, cycle_max_override=c_max,
    )
    ev.simulator.warmup_sec = warmup
    js, ws, wms = [], [], []
    for sd in seeds:
        r = ev.simulator.run_simulation(x, seed=sd)
        js.append(ev._score_single_sim(r, 0.0))
        ws.append(r["avg_wait_time_sec"])
        wms.append(r["max_arm_wait_sec"])
    js_a, ws_a, wms_a = np.array(js), np.array(ws), np.array(wms)
    jm, jsd, jci = mean_ci95(js_a, seed=201)
    wm, wsd, wci = mean_ci95(ws_a, seed=202)
    wmm, wmsd, wmci = mean_ci95(wms_a, seed=203)
    return {
        "x": x,
        "cycle_sec": round(calculate_cycle_time(x), 2),
        "oos_mean_J": jm,
        "oos_sd_seed_J": jsd,
        "oos_ci95_J": jci,
        "oos_median_J": round(float(np.median(js_a)), 4),
        "oos_mean_W": round(wm, 3),
        "oos_sd_seed_W": round(wsd, 3),
        "oos_ci95_W": [round(wci[0], 3), round(wci[1], 3)],
        "oos_mean_W_max": round(wmm, 3),
        "oos_sd_seed_W_max": round(wmsd, 3),
        "oos_ci95_W_max": [round(wmci[0], 3), round(wmci[1], 3)],
        "_arrays": {"J": js_a, "W": ws_a, "W_max": wms_a},
    }


def strip_arrays(d: dict) -> dict:
    return {k: v for k, v in d.items() if k != "_arrays"}


def main():
    t0 = time.perf_counter()
    v8 = json.loads((RESULTS_DIR / "v8_verification_experiments.json").read_text(encoding="utf-8"))
    out = {
        "meta": {
            "workers": MAX_WORKERS,
            "sim_second_accounting": {
                "main_275s_3000sims": {"eval_sim_sec": 3000 * 275, "total_sim_sec_incl_warmup": 3000 * 395},
                "long_1800s_240x2_480sims": {"eval_sim_sec": 480 * 1800, "total_sim_sec_incl_warmup": 480 * 2100},
                "long_1800s_600x2_1200sims": {"eval_sim_sec": 1200 * 1800, "total_sim_sec_incl_warmup": 1200 * 2100},
                "webster1d_hard_275s_50val": {"sims": 61 * 50, "eval_sim_sec": 3050 * 275},
                "webster1d_hard_1800s_10val": {"sims": 61 * 10, "eval_sim_sec": 610 * 1800},
                "webster1d_hard_1800s_20val": {"sims": 61 * 20, "eval_sim_sec": 1220 * 1800},
            },
        }
    }

    # --------------------------------------------------------------------------
    # PART 1: REAL EXISTING PAIRED AUDIT ON T = 1,800 s (50 unseen seeds)
    # --------------------------------------------------------------------------
    print("=== [PART 1] RealExisting 1,800 s Paired Audit (Easy, Medium, Hard) ===")
    p1 = {}
    x_real = [15.88, 41.32, 11.28, 30.62]
    for comp in ["easy", "medium", "hard"]:
        c_max = 120.0 if comp == "hard" else 180.0
        ev_w = TrafficFitnessEvaluator(complexity=comp, horizon_sec=1800.0, dt=0.5,
                                       eval_seeds=LONG_TEST_SEEDS_50[:1], cycle_max_override=c_max)
        x_wc = compute_webster_optimal_plan(ev_w, clamp_cycle=True)["best_feasible_x"]
        if comp in v8["exp4_long_horizon_1800s"]["direct_1800s_opt"]:
            x_w1d = v8["exp4_long_horizon_1800s"]["direct_1800s_opt"][comp]["equity_delay"]["Webster_1D_1800s"]["best_x"]
            w1d_label = "Webster_1D_1800s"
        else:
            x_w1d = v8["exp1_webster_1d"][comp]["equity_delay"]["best_x"]
            w1d_label = "Webster_1D_275s_transfer"

        r_re = eval_deterministic_per_seed(comp, x_real, 1800.0, 300.0, LONG_TEST_SEEDS_50)
        r_wc = eval_deterministic_per_seed(comp, x_wc, 1800.0, 300.0, LONG_TEST_SEEDS_50)
        r_w1 = eval_deterministic_per_seed(comp, x_w1d, 1800.0, 300.0, LONG_TEST_SEEDS_50)
        pct_wc = round(100.0 * (r_wc["oos_mean_J"] - r_re["oos_mean_J"]) / r_re["oos_mean_J"], 2)
        pct_w1 = round(100.0 * (r_w1["oos_mean_J"] - r_re["oos_mean_J"]) / r_re["oos_mean_J"], 2)
        p1[comp] = {
            "RealExisting": strip_arrays(r_re),
            "Webster_Clamped": strip_arrays(r_wc),
            w1d_label: strip_arrays(r_w1),
            "pct_change_ClampedWeb_vs_Real": pct_wc,
            "pct_change_Web1D_vs_Real": pct_w1,
            "paired_Web1D_vs_Real": paired_summary(
                r_w1["_arrays"]["J"], r_re["_arrays"]["J"], r_re["oos_mean_J"], "Web1D", "RealExisting"
            ),
            "paired_ClampedWeb_vs_Real": paired_summary(
                r_wc["_arrays"]["J"], r_re["_arrays"]["J"], r_re["oos_mean_J"], "ClampedWeb", "RealExisting"
            ),
        }
        print(f"  {comp:6s}: Real={r_re['oos_mean_J']:.2f}+/-{r_re['oos_sd_seed_J']:.2f} "
              f"(CI {r_re['oos_ci95_J']}) | ClampWeb={r_wc['oos_mean_J']:.2f} ({pct_wc:+.1f}%) | "
              f"{w1d_label}={r_w1['oos_mean_J']:.2f} ({pct_w1:+.1f}%, p={p1[comp]['paired_Web1D_vs_Real']['p_wilcoxon']:.6f})")
    out["part1_real_existing_1800s"] = p1
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")

    # --------------------------------------------------------------------------
    # PART 2: HARD T = 1,800 s EXPANDED 600-EVAL BUDGET SENSITIVITY (1,200 sims)
    # --------------------------------------------------------------------------
    print("\n=== [PART 2] Hard T = 1,800 s Expanded Budget Sensitivity (600 evals x R=2 = 1,200 long sims/run) ===")
    p2 = {}
    for obj_mode in ["equity_delay", "mean_wait_only"]:
        print(f"\n  -- Objective: {obj_mode} --")
        # Webster-1D matched to ~1,200 long sims: 61 cycles x 20 val seeds = 1,220 long sims
        w1d_1220 = run_webster_1d_search(
            "hard", obj_mode, alpha_eq=0.50,
            horizon_sec=1800.0, warmup_sec=300.0,
            val_seeds=VAL_SEEDS_20, test_seeds=LONG_TEST_SEEDS_50,
        )
        w1d_det = eval_deterministic_per_seed(
            "hard", w1d_1220["best_x"], 1800.0, 300.0, LONG_TEST_SEEDS_50,
            obj_mode=obj_mode, alpha_eq=0.50,
        )
        w1d_clean = {
            "best_cycle_sec": w1d_1220["best_cycle_sec"],
            "best_x": w1d_1220["best_x"],
            "val_mean_J": w1d_1220["val_mean_J"],
            "n_val_sims": 61 * 20,
            **strip_arrays(w1d_det),
        }

        pso_tasks = [("hard", obj_mode, 0.50, sd, 600, 2, 0, None, 1800.0, 300.0, LONG_TEST_SEEDS_50) for sd in range(1, 21)]
        hyb_tasks = [("hard", obj_mode, 0.50, sd, 600, 2, 1800.0, 300.0, LONG_TEST_SEEDS_50) for sd in range(1, 21)]
        nm_tasks  = [("hard", obj_mode, 0.50, sd, True, 600, 2, 1800.0, 300.0, LONG_TEST_SEEDS_50) for sd in range(1, 21)]

        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
            p_rows = list(ex.map(_run_pso_rerank_worker, pso_tasks))
            h_rows = list(ex.map(_run_hybrid_worker, hyb_tasks))
            n_rows = list(ex.map(_run_single_nelder_mead, nm_tasks))

        ps = summarize_full_runs(p_rows)
        hs = summarize_full_runs(h_rows)
        ns = summarize_full_runs(n_rows)

        w1d_const = np.full(20, w1d_clean["oos_mean_J"], dtype=float)
        tests = {
            "Hybrid_vs_PSO_600eval": paired_summary(hs["_arrays"]["J"], ps["_arrays"]["J"], ps["oos_mean_J"], "Hybrid", "PSO"),
            "NM_vs_PSO_600eval": paired_summary(ns["_arrays"]["J"], ps["_arrays"]["J"], ps["oos_mean_J"], "NM_Warm", "PSO"),
            "PSO_vs_Web1D_1220": paired_summary(ps["_arrays"]["J"], w1d_const, w1d_clean["oos_mean_J"], "PSO", "Web1D_1220"),
            "Hybrid_vs_Web1D_1220": paired_summary(hs["_arrays"]["J"], w1d_const, w1d_clean["oos_mean_J"], "Hybrid", "Web1D_1220"),
            "NM_vs_Web1D_1220": paired_summary(ns["_arrays"]["J"], w1d_const, w1d_clean["oos_mean_J"], "NM_Warm", "Web1D_1220"),
        }

        p2[obj_mode] = {
            "budget_note": "600 candidate evals x R=2 CRN = 1,200 long sims/run (2.16M eval-sim-s; 2.52M total sim-s incl. 300 s warm-up); Webster-1D matched at 61 x 20 = 1,220 long sims.",
            "compressed_240eval_reference": v8["exp4_long_horizon_1800s"]["direct_1800s_opt"]["hard"][obj_mode],
            "Webster_1D_1220sims": w1d_clean,
            "PSO_600x2": strip_arrays(ps),
            "Hybrid_600x2": strip_arrays(hs),
            "NelderMead_WebWarm_600x2": strip_arrays(ns),
            "paired_tests": tests,
        }
        print(f"    Web1D(1220)={w1d_clean['oos_mean_J']:.2f}+/-{w1d_clean['oos_sd_seed_J']:.2f} (C*={w1d_clean['best_cycle_sec']:.0f}s)")
        print(f"    NM-Warm    ={ns['oos_mean_J']:.2f}+/-{ns['oos_sd_J']:.2f} (CI {ns['oos_ci95_J']}, C={ns['mean_cycle_sec']:.1f}s)")
        print(f"    PSO(600x2) ={ps['oos_mean_J']:.2f}+/-{ps['oos_sd_J']:.2f} (CI {ps['oos_ci95_J']}, C={ps['mean_cycle_sec']:.1f}s)")
        print(f"    Hyb(600x2) ={hs['oos_mean_J']:.2f}+/-{hs['oos_sd_J']:.2f} (CI {hs['oos_ci95_J']}, C={hs['mean_cycle_sec']:.1f}s)")
        t_hp = tests["Hybrid_vs_PSO_600eval"]
        print(f"    Hybrid vs PSO (600x2): HL={t_hp['hl_shift']:+.3f}s ({t_hp['hl_pct']:+.2f}%) CI={t_hp['hl_ci95']} "
              f"p={t_hp['p_wilcoxon']:.4f} p_TOST5={t_hp['p_tost_rel5']:.4f} W/T/L={t_hp['w_t_l']}")

    out["part2_hard_1800s_600eval_sensitivity"] = p2
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")

    # --------------------------------------------------------------------------
    # PART 3: HARD MULTI-WEIGHT alpha_eq PARETO SWEEP WITH FULL 95% CIs & PAIRED TESTS
    # --------------------------------------------------------------------------
    print("\n=== [PART 3] Hard alpha_eq Pareto Sweep with 95% CIs & Paired Policy Tests (N = 30) ===")
    alphas = [0.0, 0.25, 0.50, 1.0, 2.0]
    p3 = {"alphas": alphas, "n_runs": 30, "n_test_seeds": 100, "points": {}}

    ev_hw = TrafficFitnessEvaluator(complexity="hard", horizon_sec=275.0, dt=0.5,
                                    eval_seeds=TEST_SEEDS_100[:1], alpha_eq=0.50, cycle_max_override=120.0)
    x_hw = compute_webster_optimal_plan(ev_hw, clamp_cycle=True)["best_feasible_x"]
    cw_det = eval_deterministic_per_seed("hard", x_hw, 275.0, 120.0, TEST_SEEDS_100)
    p3["clamped_webster_fixed"] = strip_arrays(cw_det)

    for a_eq in alphas:
        a_key = f"{a_eq:.2f}"
        obj_m = "mean_wait_only" if a_eq == 0.0 else "equity_delay"
        w1d_a = run_webster_1d_search("hard", obj_m, alpha_eq=a_eq,
                                      horizon_sec=275.0, warmup_sec=120.0,
                                      val_seeds=VAL_SEEDS_50, test_seeds=TEST_SEEDS_100)
        w1d_det = eval_deterministic_per_seed("hard", w1d_a["best_x"], 275.0, 120.0, TEST_SEEDS_100,
                                              obj_mode=obj_m, alpha_eq=a_eq)
        pso_tasks = [("hard", obj_m, a_eq, sd, 560, 5, 10, VAL_SEEDS_20, 275.0, 120.0, TEST_SEEDS_100) for sd in range(1, 31)]
        nm_tasks  = [("hard", obj_m, a_eq, sd, True, 600, 5, 275.0, 120.0, TEST_SEEDS_100) for sd in range(1, 31)]
        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
            pso_rows = list(ex.map(_run_pso_rerank_worker, pso_tasks))
            nm_rows  = list(ex.map(_run_single_nelder_mead, nm_tasks))
        ps = summarize_full_runs(pso_rows)
        ns = summarize_full_runs(nm_rows)

        w1_W = np.full(30, w1d_det["oos_mean_W"], dtype=float)
        w1_Wm = np.full(30, w1d_det["oos_mean_W_max"], dtype=float)
        w1_J = np.full(30, w1d_det["oos_mean_J"], dtype=float)

        paired = {
            "PSO_RR_vs_Web1D_J": paired_summary(ps["_arrays"]["J"], w1_J, w1d_det["oos_mean_J"], "PSO_RR", "Web1D"),
            "PSO_RR_vs_Web1D_W": paired_summary(ps["_arrays"]["W"], w1_W, w1d_det["oos_mean_W"], "PSO_RR", "Web1D"),
            "PSO_RR_vs_Web1D_Wmax": paired_summary(ps["_arrays"]["W_max"], w1_Wm, w1d_det["oos_mean_W_max"], "PSO_RR", "Web1D"),
            "NM_Warm_vs_Web1D_J": paired_summary(ns["_arrays"]["J"], w1_J, w1d_det["oos_mean_J"], "NM_Warm", "Web1D"),
            "NM_Warm_vs_Web1D_W": paired_summary(ns["_arrays"]["W"], w1_W, w1d_det["oos_mean_W"], "NM_Warm", "Web1D"),
            "NM_Warm_vs_Web1D_Wmax": paired_summary(ns["_arrays"]["W_max"], w1_Wm, w1d_det["oos_mean_W_max"], "NM_Warm", "Web1D"),
            "PSO_RR_vs_NM_Warm_J": paired_summary(ps["_arrays"]["J"], ns["_arrays"]["J"], ns["oos_mean_J"], "PSO_RR", "NM_Warm"),
            "PSO_RR_vs_NM_Warm_Wmax": paired_summary(ps["_arrays"]["W_max"], ns["_arrays"]["W_max"], ns["oos_mean_W_max"], "PSO_RR", "NM_Warm"),
        }
        p3["points"][a_key] = {
            "alpha_eq": a_eq,
            "Webster_1D": {"best_cycle_sec": w1d_a["best_cycle_sec"], **strip_arrays(w1d_det)},
            "PSO_ReRank": strip_arrays(ps),
            "NelderMead_WebWarm": strip_arrays(ns),
            "paired_tests": paired,
        }
        pw = paired["PSO_RR_vs_Web1D_Wmax"]
        nw = paired["NM_Warm_vs_Web1D_Wmax"]
        pn = paired["PSO_RR_vs_NM_Warm_Wmax"]
        print(f"  alpha={a_key}: Web1D Wmax={w1d_det['oos_mean_W_max']:.2f} {w1d_det['oos_ci95_W_max']} | "
              f"PSO-RR Wmax={ps['oos_mean_W_max']:.2f} {ps['oos_ci95_W_max']} (vs Web1D HL={pw['hl_shift']:+.2f}s p={pw['p_wilcoxon']:.4f}) | "
              f"NM Wmax={ns['oos_mean_W_max']:.2f} {ns['oos_ci95_W_max']} (vs Web1D HL={nw['hl_shift']:+.2f}s p={nw['p_wilcoxon']:.4f}) | "
              f"PSO vs NM Wmax p={pn['p_wilcoxon']:.4f}")

    out["part3_alpha_pareto_ci_and_tests"] = p3
    out["meta"]["elapsed_sec"] = round(time.perf_counter() - t0, 2)
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] Saved complete v9 verification results to {OUT_JSON} in {out['meta']['elapsed_sec']} s")


if __name__ == "__main__":
    main()
