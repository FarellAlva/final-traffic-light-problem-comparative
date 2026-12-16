"""
experiments_v10/run_e6_horizon_1800s.py
Experiment E6: Steady-State Horizon Verification (T = 1,800 s + 300 s warm-up, seeds 6000..6049).

Re-evaluates the top-3 plans/methods per scenario from E1-E4 at T = 1,800 s (N=30 for stochastic
solvers, 50 unseen steady-state test seeds 6000..6049), flags every rank reversal relative to 275 s,
and runs direct 1,800 s optimization (600 evals x R=2 = 1,200 long sims/run, N=30) for Hybrid_Tuned
and CMA_ES to pair cleanly against Step 1f's N=30 PSO, Hybrid_v9, Nelder-Mead, and Webster-1D.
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
    LONG_TEST_SEEDS_50,
    MAX_WORKERS,
    ConstrainedFOVTrafficEvaluator,
    MultiPeriodTrafficEvaluator,
    PerturbedScenarioEvaluator,
    TunableHybridPSOABC_v10,
    apply_holm_to_pair_dicts,
    classify_pair,
    mean_ci95,
    train_seeds_for_run,
)

OUT_DIR = BASE_DIR / "results_v10"
OUT_DIR.mkdir(exist_ok=True)


def _worker_eval_1800s_plan(args):
    tag, comp, obj_mode, alpha_eq, seed, x = args
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=1800.0, dt=0.5,
        eval_seeds=LONG_TEST_SEEDS_50[:1], alpha_eq=alpha_eq,
        objective_mode=obj_mode, cycle_max_override=c_max,
    )
    ev.simulator.warmup_sec = 300.0
    o = ev.evaluate_out_of_sample(x, LONG_TEST_SEEDS_50)
    return {
        "tag": tag, "comp": comp, "obj_mode": obj_mode, "alpha_eq": alpha_eq, "seed": seed,
        "x": x, "oos1800_J": o["oos_mean_J"], "oos1800_sd_seed": o["oos_sd_J"],
        "oos1800_W": o["oos_mean_W"], "oos1800_W_max": o["oos_mean_max_arm_W"],
    }


def _worker_eval_1800s_e3b(args):
    tag, seed, x, test_50 = args
    ev = PerturbedScenarioEvaluator(test_50, base_complexity="hard", agg_mode="mean", horizon_sec=1800.0, warmup_sec=300.0)
    r = ev.evaluate(x)
    return {
        "tag": tag, "seed": seed, "x": x,
        "oos1800_mean_J": r["mean_J"], "oos1800_cvar85_J": r["cvar85_J"], "oos1800_p90_J": r["p90_J"],
    }


def _worker_eval_1800s_e4a(args):
    tag, seed, x12 = args
    ev = MultiPeriodTrafficEvaluator(eval_seeds=LONG_TEST_SEEDS_50[:1], period_sec=600.0, warmup_sec=300.0)
    o = ev.evaluate_out_of_sample(x12, LONG_TEST_SEEDS_50)
    return {
        "tag": tag, "seed": seed, "oos1800_J": o["oos_mean_J"],
        "oos1800_W": o["oos_mean_W"], "oos1800_W_max": o["oos_mean_W_max"],
    }


def _worker_eval_1800s_e4b(args):
    tag, seed, x = args
    ev = ConstrainedFOVTrafficEvaluator(eval_seeds=LONG_TEST_SEEDS_50[:1], complexity="hard", horizon_sec=1800.0, warmup_sec=300.0)
    o = ev.evaluate_out_of_sample(x, LONG_TEST_SEEDS_50)
    return {
        "tag": tag, "seed": seed, "x": x,
        "oos1800_feasible": o["is_feasible"],
        "oos1800_J_raw": o["oos_mean_J_raw"],
        "oos1800_J_pen": o["oos_mean_J_pen"],
        "oos1800_Q_east": o["oos_mean_Q_east"],
        "oos1800_Q_west": o["oos_mean_Q_west"],
        "oos1800_seed_viol_rate": o["seed_cap_violation_rate"],
    }


def _worker_direct_1800s_opt(args):
    method, obj_mode, seed, tuned_cfg = args
    ev = TrafficFitnessEvaluator(
        complexity="hard", horizon_sec=1800.0, dt=0.5,
        eval_seeds=train_seeds_for_run(seed, r_reps=2), alpha_eq=0.50,
        objective_mode=obj_mode, cycle_max_override=120.0,
    )
    ev.simulator.warmup_sec = 300.0
    if method == "Hybrid_Tuned":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=tuned_cfg["bee_refinement_ratio"],
            stagnation_limit=tuned_cfg["stagnation_limit"],
            abc_limit=tuned_cfg["abc_limit"], seed=seed, method_label="Hybrid_Tuned",
        )
    elif method == "CMA_ES":
        opt = CMAES_v10(ev, dimension=4, max_evals=600, sigma0=10.0, seed=seed)
    else:
        raise ValueError(method)
    res = opt.optimize()
    x = res["best_feasible_x"]
    oos = ev.evaluate_out_of_sample(x, LONG_TEST_SEEDS_50)
    return {
        "method": method, "objective_mode": obj_mode, "seed": seed,
        "sim_calls": res["sim_calls"], "runtime_sec": res["runtime_sec"],
        "g_north": x[0], "g_east": x[1], "g_south": x[2], "g_west": x[3],
        "cycle_sec": round(calculate_cycle_time(x), 2),
        "oos1800_mean_J": oos["oos_mean_J"], "oos1800_mean_W": oos["oos_mean_W"],
        "oos1800_mean_W_max": oos["oos_mean_max_arm_W"],
    }


def _load_csv(path: Path) -> List[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _rank_reversal(short_ranking: List[str], long_ranking: List[str]) -> bool:
    return short_ranking != long_ranking


def main():
    t0 = time.perf_counter()
    tuned_cfg = json.loads((OUT_DIR / "e5_hybrid_tuned_config.json").read_text(encoding="utf-8"))
    e1_sum = json.loads((OUT_DIR / "e1_summary.json").read_text(encoding="utf-8"))
    e2_sum = json.loads((OUT_DIR / "e2_summary.json").read_text(encoding="utf-8"))
    e3_sum = json.loads((OUT_DIR / "e3_summary.json").read_text(encoding="utf-8"))
    e4_sum = json.loads((OUT_DIR / "e4_summary.json").read_text(encoding="utf-8"))
    step1_sum = json.loads((OUT_DIR / "step1_audit_summary.json").read_text(encoding="utf-8"))
    step1_csv = _load_csv(OUT_DIR / "step1f_1800s_n30_runs.csv")
    e1_rows = _load_csv(OUT_DIR / "e1_webster_informed_runs.csv")
    e2a_rows = _load_csv(OUT_DIR / "e2a_alpha_sweep_runs.csv")
    e3a_rows = _load_csv(OUT_DIR / "e3a_cross_session_transfer.csv")
    e3b_rows = _load_csv(OUT_DIR / "e3b_robustness_runs.csv")
    e4a_rows = _load_csv(OUT_DIR / "e4a_multiperiod_12d_runs.csv")
    e4b_rows = _load_csv(OUT_DIR / "e4b_constrained_fov_runs.csv")
    e5b_rows = _load_csv(OUT_DIR / "e5b_hybrid_tuned_and_cmaes_runs.csv")
    v9_comp_rows = _load_csv(BASE_DIR / "results" / "comparative_experiments.csv")
    v9_wait_rows = _load_csv(BASE_DIR / "results" / "comparative_wait_only.csv")

    print(f"=== [E6] STEADY-STATE T=1,800 s (+300 s WARM-UP) VERIFICATION (N=30, 50 seeds, {MAX_WORKERS} workers) ===")

    # Helper to fetch 30 plans for any (method, domain, comp, obj) from E1/E5/v9
    def get_e1_plans(method: str, domain: str, comp: str, obj: str) -> List[Tuple[int, List[float]]]:
        if domain != "Random_4D":
            sub = [r for r in e1_rows if r["method"] == method and r["domain"] == domain and r["complexity"] == comp and r["objective_mode"] == obj]
            return sorted([(int(r["seed"]), [float(r["g_north"]), float(r["g_east"]), float(r["g_south"]), float(r["g_west"])]) for r in sub])
        if method in ("Hybrid_Tuned", "CMA_ES"):
            sub = [r for r in e5b_rows if r["method"] == method and r["complexity"] == comp and r["objective_mode"] == obj]
            return sorted([(int(r["seed"]), [float(r["g_north"]), float(r["g_east"]), float(r["g_south"]), float(r["g_west"])]) for r in sub])
        src_rows = v9_comp_rows if obj == "equity_delay" else v9_wait_rows
        v9_name = "Hybrid_PSO_ABC" if method == "Hybrid_v9" else method
        sub = [r for r in src_rows if r["method"] == v9_name and r["complexity"] == comp and 1 <= int(r["seed"]) <= 30]
        return sorted([(int(r["seed"]), [float(r["g_north"]), float(r["g_east"]), float(r["g_south"]), float(r["g_west"])]) for r in sub])

    # ── 1. E1 Top-3 plans per scenario (Easy/Med/Hard J_eq + Hard W_avg) -> 1,800 s ──
    print("\n  [E6-E1] Re-evaluating top-3 E1 methods per scenario on T = 1,800 s (N=30)...")
    e6_e1_tasks = []
    e6_e1_meta = {}
    for comp, obj in (("easy", "equity_delay"), ("medium", "equity_delay"), ("hard", "equity_delay"), ("hard", "mean_wait_only")):
        key = f"{comp}__{obj}"
        w1_info = e1_sum["matrix"][obj][comp]["Webster_1D"]
        # Gather all (method, domain) cells ranked by 275 s mean
        cands = []
        for dom, d_dict in e1_sum["matrix"][obj][comp]["cells"].items():
            for m, m_dict in d_dict.items():
                cands.append((f"{m}@{dom}", m, dom, m_dict["oos_mean_J"]))
        cands.sort(key=lambda t: t[3])
        # Pick top-2 distinct methods alongside Webster-1D
        top2 = []
        seen_m = set()
        for lbl, m, dom, val in cands:
            if m not in seen_m:
                seen_m.add(m)
                top2.append((lbl, m, dom, val))
            if len(top2) == 2:
                break
        e6_e1_meta[key] = {"Webster_1D": (w1_info["oos_mean_J"], w1_info["best_x"]), "top2": top2}
        e6_e1_tasks.append((f"E1|{key}|Webster_1D", comp, obj, 0.50, 0, w1_info["best_x"]))
        for lbl, m, dom, _ in top2:
            for sd, xp in get_e1_plans(m, dom, comp, obj):
                e6_e1_tasks.append((f"E1|{key}|{lbl}", comp, obj, 0.50, sd, xp))

    # ── 2. E2 Hard Equity (alpha=1.0 & alpha=2.0) Top-3 -> 1,800 s ──
    e6_e2_meta = {}
    for ak in ("1.00", "2.00"):
        a_val = float(ak)
        pt = e2_sum["e2a_scalar_sweep"]["hard"][ak]
        solvers_sorted = sorted([(m, d["oos_mean_J"]) for m, d in pt["solvers"].items()], key=lambda t: t[1])
        top1_m = solvers_sorted[0][0]
        e6_e2_meta[ak] = {
            "Webster_1D": pt["Webster_1D"]["oos_mean_J"],
            "Webster_C_beta": pt["Webster_C_beta"]["oos_mean_J"],
            "top_meta": (top1_m, solvers_sorted[0][1]),
        }
        e6_e1_tasks.append((f"E2|{ak}|Webster_1D", "hard", "equity_delay", a_val, 0, pt["Webster_1D"]["x"]))
        e6_e1_tasks.append((f"E2|{ak}|Webster_C_beta", "hard", "equity_delay", a_val, 0, pt["Webster_C_beta"]["x"]))
        sub = [r for r in e2a_rows if r["complexity"] == "hard" and abs(float(r["alpha_eq"]) - a_val) < 1e-6 and r["method"] == top1_m]
        for r in sub:
            e6_e1_tasks.append((f"E2|{ak}|{top1_m}", "hard", "equity_delay", a_val, int(r["seed"]),
                                [float(r["g_north"]), float(r["g_east"]), float(r["g_south"]), float(r["g_west"])]))

    # ── 3. E3a Cross-Session Transfer Top-3 -> 1,800 s ──
    e6_e3a_meta = {}
    for dkey, tgt_comp in (("medium_to_easy", "easy"), ("easy_to_medium", "medium")):
        ms = e3_sum["e3a_cross_session_transfer"][dkey]["methods"]
        stoch_sorted = sorted([(m, d["transfer_mean_J"]) for m, d in ms.items() if d["type"] == "stochastic"], key=lambda t: t[1])
        top2_s = stoch_sorted[:2]
        e6_e3a_meta[dkey] = {"Webster_1D": ms["Webster_1D"]["transfer_mean_J"], "top2": top2_s}
        e6_e1_tasks.append((f"E3a|{dkey}|Webster_1D", tgt_comp, "equity_delay", 0.50, 0, ms["Webster_1D"]["x"]))
        for m, _ in top2_s:
            sub = [r for r in e3a_rows if r["direction"] == dkey and r["method"] == m]
            for r in sub:
                e6_e1_tasks.append((f"E3a|{dkey}|{m}", tgt_comp, "equity_delay", 0.50, int(r["seed"]),
                                    [float(r["g_north"]), float(r["g_east"]), float(r["g_south"]), float(r["g_west"])]))

    t1 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        res_4d_1800 = list(ex.map(_worker_eval_1800s_plan, e6_e1_tasks))
    print(f"  [E6-E1/E2/E3a] Completed {len(res_4d_1800)} long-horizon plan evaluations in {time.perf_counter() - t1:.1f} s!")

    # ── 4. E3b Perturbation Top-3 (Mean & CVaR85) -> 1,800 s on 50 unseen perturbed scenarios ──
    print("  [E6-E3b] Re-evaluating top-3 E3b robust methods on 50 perturbed scenarios at T = 1,800 s...")
    t2 = time.perf_counter()
    scenarios = json.loads((OUT_DIR / "e3b_perturbed_scenarios_100.json").read_text(encoding="utf-8"))
    test_50 = [s for s in scenarios if s["split"] == "test"]
    e6_e3b_tasks = []
    e6_e3b_meta = {}
    for agg_mode in ("mean", "cvar85"):
        w1_k = "Robust_Webster_1D_Mean" if agg_mode == "mean" else "Robust_Webster_1D_CVaR85"
        wb_k = "Robust_WebsterBeta_Mean" if agg_mode == "mean" else "Robust_WebsterBeta_CVaR85"
        met_k = "test_mean_J" if agg_mode == "mean" else "test_cvar85_J"
        w1_d = e3_sum["e3b_input_perturbation"]["deterministic_baselines"][w1_k]
        wb_d = e3_sum["e3b_input_perturbation"]["deterministic_baselines"][wb_k]
        solv_sorted = sorted([(m, d[met_k]) for m, d in e3_sum["e3b_input_perturbation"]["robust_solvers"][agg_mode].items()], key=lambda t: t[1])
        top_m = solv_sorted[0][0]
        e6_e3b_meta[agg_mode] = {w1_k: w1_d[met_k], wb_k: wb_d[met_k], top_m: solv_sorted[0][1]}
        e6_e3b_tasks.append((f"E3b|{agg_mode}|{w1_k}", 0, w1_d["x"], test_50))
        e6_e3b_tasks.append((f"E3b|{agg_mode}|{wb_k}", 0, wb_d["x"], test_50))
        for r in [rr for rr in e3b_rows if rr["agg_mode"] == agg_mode and rr["method"] == top_m]:
            e6_e3b_tasks.append((f"E3b|{agg_mode}|Rob_{top_m}", int(r["seed"]),
                                 [float(r["g_north"]), float(r["g_east"]), float(r["g_south"]), float(r["g_west"])], test_50))
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        res_e3b_1800 = list(ex.map(_worker_eval_1800s_e3b, e6_e3b_tasks))
    print(f"  [E6-E3b] Completed {len(res_e3b_1800)} long-horizon perturbation checks in {time.perf_counter() - t2:.1f} s!")

    # ── 5. E4a Multi-Period 12-D (K=3 x 600 s = 1,800 s + 300 s warm-up) Top-3 ──
    print("  [E6-E4a] Re-evaluating top-3 E4a 12-D multi-period plans at K=3 x 600 s = 1,800 s...")
    t3 = time.perf_counter()
    e4a_s = e4_sum["e4a_multiperiod_12d"]
    e4a_solv_sorted = sorted([(k, d["oos_mean_J"], d["method"], d["max_evals"]) for k, d in e4a_s["solvers"].items()], key=lambda t: t[1])
    top_e4a = e4a_solv_sorted[0]
    e6_e4a_tasks = [
        ("E4a|PerPeriod_Webster_1D", 0, e4a_s["PerPeriod_Webster_1D"]["x12"]),
        ("E4a|Carryover_Webster_3D", 0, e4a_s["Carryover_Webster_3D"]["x12"]),
    ]
    for r in [rr for rr in e4a_rows if rr["method"] == top_e4a[2] and int(rr["max_evals"]) == top_e4a[3]]:
        e6_e4a_tasks.append((f"E4a|{top_e4a[0]}", int(r["seed"]), json.loads(r["x12_json"])))
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        res_e4a_1800 = list(ex.map(_worker_eval_1800s_e4a, e6_e4a_tasks))
    print(f"  [E6-E4a] Completed {len(res_e4a_1800)} 12-D long-horizon checks in {time.perf_counter() - t3:.1f} s!")

    # ── 6. E4b Tightly Constrained (High G_min + FOV Queue Caps) Top-3 -> 1,800 s ──
    print("  [E6-E4b] Re-evaluating top-3 E4b tightly constrained plans at T = 1,800 s...")
    t4 = time.perf_counter()
    e4b_s = e4_sum["e4b_constrained_fov"]
    e4b_solv_sorted = sorted([(m, d["oos_mean_J_pen"]) for m, d in e4b_s["solvers"].items()], key=lambda t: t[1])
    top_e4b_m = e4b_solv_sorted[0][0]
    e6_e4b_tasks = [
        ("E4b|Constrained_Webster_1D", 0, e4b_s["Constrained_Webster_1D"]["x"]),
        ("E4b|Constrained_4D_Grid", 0, e4b_s["Constrained_4D_Grid"]["x"]),
    ]
    for r in [rr for rr in e4b_rows if rr["method"] == top_e4b_m]:
        e6_e4b_tasks.append((f"E4b|{top_e4b_m}", int(r["seed"]),
                             [float(r["g_north"]), float(r["g_east"]), float(r["g_south"]), float(r["g_west"])]))
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        res_e4b_1800 = list(ex.map(_worker_eval_1800s_e4b, e6_e4b_tasks))
    print(f"  [E6-E4b] Completed {len(res_e4b_1800)} constrained long-horizon checks in {time.perf_counter() - t4:.1f} s!")

    # ── 7. Direct 1,800 s Hard Optimization (600x2, N=30) for Hybrid_Tuned & CMA_ES ──
    dir_csv = OUT_DIR / "e6_direct_1800s_hybrid_tuned_cmaes.csv"
    if "--reuse-direct" in sys.argv and dir_csv.exists():
        print("  [E6-Direct] Reusing existing 120 direct 1,800 s runs from e6_direct_1800s_hybrid_tuned_cmaes.csv...")
        dir_rows = []
        for r in _load_csv(dir_csv):
            dir_rows.append({
                "method": r["method"], "objective_mode": r["objective_mode"], "seed": int(r["seed"]),
                "sim_calls": int(r["sim_calls"]), "runtime_sec": float(r["runtime_sec"]),
                "g_north": float(r["g_north"]), "g_east": float(r["g_east"]),
                "g_south": float(r["g_south"]), "g_west": float(r["g_west"]),
                "cycle_sec": float(r["cycle_sec"]),
                "oos1800_mean_J": float(r["oos1800_mean_J"]), "oos1800_mean_W": float(r["oos1800_mean_W"]),
                "oos1800_mean_W_max": float(r["oos1800_mean_W_max"]),
            })
    else:
        print("  [E6-Direct] Running direct 1,800 s Hard optimization (600x2, N=30) for Hybrid_Tuned & CMA_ES...")
        t5 = time.perf_counter()
        dir_tasks = [
            (m, obj, sd, tuned_cfg)
            for m in ("Hybrid_Tuned", "CMA_ES")
            for obj in ("equity_delay", "mean_wait_only")
            for sd in range(1, 31)
        ]
        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
            dir_rows = list(ex.map(_worker_direct_1800s_opt, dir_tasks))
        print(f"  [E6-Direct] Completed {len(dir_rows)} direct 1,800 s runs in {time.perf_counter() - t5:.1f} s!")

        with open(dir_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(dir_rows[0].keys()))
            w.writeheader()
            w.writerows(dir_rows)

    # Save flat transfer CSV for all E6 1,800 s evaluations
    flat_rows = []
    for r in res_4d_1800:
        flat_rows.append({"block": r["tag"].split("|")[0], "scenario": r["tag"].split("|")[1], "method": r["tag"].split("|")[2],
                          "seed": r["seed"], "oos1800_metric": r["oos1800_J"], "extra": f"W={r['oos1800_W']},Wmax={r['oos1800_W_max']}"})
    for r in res_e3b_1800:
        flat_rows.append({"block": "E3b", "scenario": r["tag"].split("|")[1], "method": r["tag"].split("|")[2],
                          "seed": r["seed"], "oos1800_metric": r["oos1800_mean_J"], "extra": f"CVaR85={r['oos1800_cvar85_J']},P90={r['oos1800_p90_J']}"})
    for r in res_e4a_1800:
        flat_rows.append({"block": "E4a", "scenario": "12D_carryover", "method": r["tag"].split("|")[1],
                          "seed": r["seed"], "oos1800_metric": r["oos1800_J"], "extra": f"W={r['oos1800_W']},Wmax={r['oos1800_W_max']}"})
    for r in res_e4b_1800:
        flat_rows.append({"block": "E4b", "scenario": "constrained_fov", "method": r["tag"].split("|")[1],
                          "seed": r["seed"], "oos1800_metric": r["oos1800_J_raw"],
                          "extra": f"feas={r['oos1800_feasible']},Q_E={r['oos1800_Q_east']},Q_W={r['oos1800_Q_west']}"})
    with open(OUT_DIR / "e6_transfer_1800s_runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(flat_rows[0].keys()))
        w.writeheader()
        w.writerows(flat_rows)

    # Aggregate E6 summary & detect rank reversals cleanly
    def agg_tag(rows, tag, val_key="oos1800_J"):
        sub = [r for r in rows if r["tag"] == tag]
        vals = np.array([r[val_key] for r in sub], dtype=float)
        m, sd, ci = mean_ci95(vals)
        return {"n": len(sub), "mean": m, "sd": sd, "ci95": ci, "arr": vals}

    e6_summary = {"e1_transfer": {}, "e2_transfer": {}, "e3a_transfer": {}, "e3b_transfer": {}, "e4a_transfer": {}, "e4b_transfer": {}, "direct_1800s_hard_600x2": {}}
    holm_e6 = []

    # E1
    for key, meta in e6_e1_meta.items():
        w1_a = agg_tag(res_4d_1800, f"E1|{key}|Webster_1D")
        short_scores = {"Webster_1D": meta["Webster_1D"][0]}
        long_scores = {"Webster_1D": w1_a["mean"]}
        methods_out = {"Webster_1D": {"short_275s": meta["Webster_1D"][0], "long_1800s": w1_a["mean"], "x": meta["Webster_1D"][1]}}
        for lbl, _, _, s_val in meta["top2"]:
            a = agg_tag(res_4d_1800, f"E1|{key}|{lbl}")
            short_scores[lbl] = s_val
            long_scores[lbl] = a["mean"]
            pt = classify_pair(a["arr"], np.full(a["n"], w1_a["mean"]), w1_a["mean"], name_a=lbl, name_b="Webster_1D_1800s")
            holm_e6.append(pt)
            methods_out[lbl] = {"short_275s": s_val, "long_1800s_mean": a["mean"], "long_1800s_sd": a["sd"], "long_1800s_ci95": a["ci95"], "vs_Webster_1D": pt}
        s_rk = sorted(short_scores, key=lambda k: short_scores[k])
        l_rk = sorted(long_scores, key=lambda k: long_scores[k])
        e6_summary["e1_transfer"][key] = {"methods": methods_out, "short_rank": s_rk, "long_rank": l_rk, "rank_reversal": _rank_reversal(s_rk, l_rk)}

    # E2
    for ak, meta in e6_e2_meta.items():
        w1 = agg_tag(res_4d_1800, f"E2|{ak}|Webster_1D")
        wb = agg_tag(res_4d_1800, f"E2|{ak}|Webster_C_beta")
        tm_name, tm_s = meta["top_meta"]
        tm = agg_tag(res_4d_1800, f"E2|{ak}|{tm_name}")
        pt_wb = classify_pair(tm["arr"], np.full(tm["n"], wb["mean"]), wb["mean"], name_a=tm_name, name_b="WebBeta_1800s")
        holm_e6.append(pt_wb)
        short_scores = {"Webster_1D": meta["Webster_1D"], "Webster_C_beta": meta["Webster_C_beta"], tm_name: tm_s}
        long_scores = {"Webster_1D": w1["mean"], "Webster_C_beta": wb["mean"], tm_name: tm["mean"]}
        s_rk = sorted(short_scores, key=lambda k: short_scores[k])
        l_rk = sorted(long_scores, key=lambda k: long_scores[k])
        e6_summary["e2_transfer"][ak] = {
            "Webster_1D": {"short_275s": meta["Webster_1D"], "long_1800s": w1["mean"]},
            "Webster_C_beta": {"short_275s": meta["Webster_C_beta"], "long_1800s": wb["mean"]},
            tm_name: {"short_275s": tm_s, "long_1800s_mean": tm["mean"], "long_1800s_sd": tm["sd"], "long_1800s_ci95": tm["ci95"], "vs_WebBeta": pt_wb},
            "short_rank": s_rk, "long_rank": l_rk, "rank_reversal": _rank_reversal(s_rk, l_rk),
        }

    # E3a
    for dkey, meta in e6_e3a_meta.items():
        w1 = agg_tag(res_4d_1800, f"E3a|{dkey}|Webster_1D")
        short_scores = {"Webster_1D": meta["Webster_1D"]}
        long_scores = {"Webster_1D": w1["mean"]}
        methods_out = {"Webster_1D": {"short_275s": meta["Webster_1D"], "long_1800s": w1["mean"]}}
        for m, s_val in meta["top2"]:
            a = agg_tag(res_4d_1800, f"E3a|{dkey}|{m}")
            short_scores[m] = s_val
            long_scores[m] = a["mean"]
            pt = classify_pair(a["arr"], np.full(a["n"], w1["mean"]), w1["mean"], name_a=m, name_b="Webster_1D_1800s")
            holm_e6.append(pt)
            methods_out[m] = {"short_275s": s_val, "long_1800s_mean": a["mean"], "long_1800s_sd": a["sd"], "long_1800s_ci95": a["ci95"], "vs_Webster_1D": pt}
        s_rk = sorted(short_scores, key=lambda k: short_scores[k])
        l_rk = sorted(long_scores, key=lambda k: long_scores[k])
        e6_summary["e3a_transfer"][dkey] = {"methods": methods_out, "short_rank": s_rk, "long_rank": l_rk, "rank_reversal": _rank_reversal(s_rk, l_rk)}

    # E3b
    for agg_mode, meta in e6_e3b_meta.items():
        vk = "oos1800_mean_J" if agg_mode == "mean" else "oos1800_cvar85_J"
        w1_k = "Robust_Webster_1D_Mean" if agg_mode == "mean" else "Robust_Webster_1D_CVaR85"
        wb_k = "Robust_WebsterBeta_Mean" if agg_mode == "mean" else "Robust_WebsterBeta_CVaR85"
        top_m = [k for k in meta if k not in (w1_k, wb_k)][0]
        w1 = agg_tag(res_e3b_1800, f"E3b|{agg_mode}|{w1_k}", val_key=vk)
        wb = agg_tag(res_e3b_1800, f"E3b|{agg_mode}|{wb_k}", val_key=vk)
        tm = agg_tag(res_e3b_1800, f"E3b|{agg_mode}|Rob_{top_m}", val_key=vk)
        pt = classify_pair(tm["arr"], np.full(tm["n"], wb["mean"]), wb["mean"], name_a=f"Rob_{top_m}", name_b=wb_k)
        holm_e6.append(pt)
        short_scores = {w1_k: meta[w1_k], wb_k: meta[wb_k], f"Rob_{top_m}": meta[top_m]}
        long_scores = {w1_k: w1["mean"], wb_k: wb["mean"], f"Rob_{top_m}": tm["mean"]}
        s_rk = sorted(short_scores, key=lambda k: short_scores[k])
        l_rk = sorted(long_scores, key=lambda k: long_scores[k])
        e6_summary["e3b_transfer"][agg_mode] = {
            w1_k: {"short_275s": meta[w1_k], "long_1800s": w1["mean"]},
            wb_k: {"short_275s": meta[wb_k], "long_1800s": wb["mean"]},
            f"Rob_{top_m}": {"short_275s": meta[top_m], "long_1800s_mean": tm["mean"], "long_1800s_sd": tm["sd"], "long_1800s_ci95": tm["ci95"], "vs_RobWebBeta": pt},
            "short_rank": s_rk, "long_rank": l_rk, "rank_reversal": _rank_reversal(s_rk, l_rk),
        }

    # E4a
    pp = agg_tag(res_e4a_1800, "E4a|PerPeriod_Webster_1D")
    w3 = agg_tag(res_e4a_1800, "E4a|Carryover_Webster_3D")
    tm4a = agg_tag(res_e4a_1800, f"E4a|{top_e4a[0]}")
    pt4a = classify_pair(tm4a["arr"], np.full(tm4a["n"], w3["mean"]), w3["mean"], name_a=top_e4a[0], name_b="Carryover_Web3D_1800s")
    holm_e6.append(pt4a)
    s4a = {"PerPeriod_Web1D": e4a_s["PerPeriod_Webster_1D"]["oos_mean_J"], "Carryover_Web3D": e4a_s["Carryover_Webster_3D"]["oos_mean_J"], top_e4a[0]: top_e4a[1]}
    l4a = {"PerPeriod_Web1D": pp["mean"], "Carryover_Web3D": w3["mean"], top_e4a[0]: tm4a["mean"]}
    e6_summary["e4a_transfer"] = {
        "PerPeriod_Web1D": {"short_825s": s4a["PerPeriod_Web1D"], "long_1800s": pp["mean"]},
        "Carryover_Web3D": {"short_825s": s4a["Carryover_Web3D"], "long_1800s": w3["mean"]},
        top_e4a[0]: {"short_825s": top_e4a[1], "long_1800s_mean": tm4a["mean"], "long_1800s_sd": tm4a["sd"], "long_1800s_ci95": tm4a["ci95"], "vs_Web3D": pt4a},
        "short_rank": sorted(s4a, key=lambda k: s4a[k]), "long_rank": sorted(l4a, key=lambda k: l4a[k]),
        "rank_reversal": _rank_reversal(sorted(s4a, key=lambda k: s4a[k]), sorted(l4a, key=lambda k: l4a[k])),
    }

    # E4b
    cw = next(r for r in res_e4b_1800 if r["tag"] == "E4b|Constrained_Webster_1D")
    cg = next(r for r in res_e4b_1800 if r["tag"] == "E4b|Constrained_4D_Grid")
    tm4b_rows = [r for r in res_e4b_1800 if r["tag"] == f"E4b|{top_e4b_m}"]
    tm4b_pen = np.array([r["oos1800_J_pen"] for r in tm4b_rows], dtype=float)
    tm4b_raw = np.array([r["oos1800_J_raw"] for r in tm4b_rows], dtype=float)
    m4b, sd4b, ci4b = mean_ci95(tm4b_raw)
    pt4b = classify_pair(tm4b_pen, np.full(len(tm4b_pen), cw["oos1800_J_pen"]), cw["oos1800_J_pen"], name_a=top_e4b_m, name_b="Constr_Web1D_1800s")
    holm_e6.append(pt4b)
    e6_summary["e4b_transfer"] = {
        "Constrained_Webster_1D": {"short_275s_J": e4b_s["Constrained_Webster_1D"]["oos_mean_J_raw"], "long_1800s_J_raw": cw["oos1800_J_raw"], "long_1800s_feasible": cw["oos1800_feasible"], "Q_E": cw["oos1800_Q_east"], "Q_W": cw["oos1800_Q_west"]},
        "Constrained_4D_Grid": {"short_275s_J": e4b_s["Constrained_4D_Grid"]["oos_mean_J_raw"], "long_1800s_J_raw": cg["oos1800_J_raw"], "long_1800s_feasible": cg["oos1800_feasible"], "Q_E": cg["oos1800_Q_east"], "Q_W": cg["oos1800_Q_west"]},
        top_e4b_m: {"short_275s_J": e4b_s["solvers"][top_e4b_m]["oos_mean_J_raw_all"], "long_1800s_J_raw_mean": m4b, "long_1800s_J_raw_sd": sd4b, "long_1800s_ci95": ci4b,
                    "long_1800s_feasible_rate": round(float(np.mean([r["oos1800_feasible"] for r in tm4b_rows])), 4),
                    "Q_E_mean": round(float(np.mean([r["oos1800_Q_east"] for r in tm4b_rows])), 3),
                    "Q_W_mean": round(float(np.mean([r["oos1800_Q_west"] for r in tm4b_rows])), 3),
                    "vs_Constr_Web1D": pt4b},
    }

    # Direct 1,800 s Hard 600x2 comparison (combining Step 1f N=30 PSO/Hybrid_v9/NM + E6 Hybrid_Tuned/CMA_ES + Webster_1D)
    for obj in ("equity_delay", "mean_wait_only"):
        s1_key = f"600x2_hard_{obj}"
        w1_val = step1_sum["step1f_1800s_n30" if "step1f_1800s_n30" in step1_sum else "step1f_1800s_n20_vs_n30"][s1_key]["webster_1d_oos_J"]
        arrays = {}
        for m in ("PSO", "Hybrid_PSO_ABC", "NelderMead_WebWarm"):
            sub = sorted([r for r in step1_csv if r["budget_label"] == "600x2" and r["complexity"] == "hard" and r["objective_mode"] == obj and r["method"] == m], key=lambda r: int(r["seed"]))
            arrays[m] = np.array([float(r["oos_mean_J"]) for r in sub], dtype=float)
        for m in ("Hybrid_Tuned", "CMA_ES"):
            sub = sorted([r for r in dir_rows if r["objective_mode"] == obj and r["method"] == m], key=lambda r: r["seed"])
            arrays[m] = np.array([r["oos1800_mean_J"] for r in sub], dtype=float)

        m_stats = {"Webster_1D_1220": {"oos1800_mean_J": w1_val, "sim_calls": 1220}}
        for m, arr in arrays.items():
            jm, jsd, jci = mean_ci95(arr)
            m_stats[m] = {"n_runs": len(arr), "oos1800_mean_J": jm, "oos1800_sd_run": jsd, "oos1800_ci95": jci, "oos1800_median": round(float(np.median(arr)), 4), "sim_calls": 1200}

        pairs = {}
        for a_m, b_m, ref_v in (
            ("Hybrid_Tuned", "PSO", float(arrays["PSO"].mean())),
            ("Hybrid_Tuned", "Hybrid_PSO_ABC", float(arrays["Hybrid_PSO_ABC"].mean())),
            ("Hybrid_Tuned", "Webster_1D_1220", w1_val),
            ("CMA_ES", "PSO", float(arrays["PSO"].mean())),
            ("CMA_ES", "Webster_1D_1220", w1_val),
        ):
            b_arr = np.full(30, w1_val) if b_m == "Webster_1D_1220" else arrays[b_m]
            pt = classify_pair(arrays[a_m], b_arr, ref_v, name_a=a_m, name_b=b_m)
            pairs[f"{a_m}_vs_{b_m}"] = pt
            holm_e6.append(pt)
        e6_summary["direct_1800s_hard_600x2"][obj] = {"methods": m_stats, "paired_tests": pairs}

    apply_holm_to_pair_dicts(holm_e6)

    print("\n=== [E6] STEADY-STATE 1,800 s DIRECT HARD (600x2, N=30) OVERVIEW ===")
    for obj in ("equity_delay", "mean_wait_only"):
        d = e6_summary["direct_1800s_hard_600x2"][obj]["methods"]
        print(f"  {obj:14s}: Web1D={d['Webster_1D_1220']['oos1800_mean_J']:.2f} | NM={d['NelderMead_WebWarm']['oos1800_mean_J']:.2f} | "
              f"PSO={d['PSO']['oos1800_mean_J']:.2f} | HybV9={d['Hybrid_PSO_ABC']['oos1800_mean_J']:.2f} | "
              f"HybTuned={d['Hybrid_Tuned']['oos1800_mean_J']:.2f}±{d['Hybrid_Tuned']['oos1800_sd_run']:.2f} | "
              f"CMA-ES={d['CMA_ES']['oos1800_mean_J']:.2f}±{d['CMA_ES']['oos1800_sd_run']:.2f}")

    e6_summary["meta"] = {"elapsed_sec": round(time.perf_counter() - t0, 2), "workers": MAX_WORKERS}
    (OUT_DIR / "e6_summary.json").write_text(json.dumps(e6_summary, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] E6 complete in {e6_summary['meta']['elapsed_sec']} s -> {OUT_DIR / 'e6_summary.json'}")


if __name__ == "__main__":
    main()
