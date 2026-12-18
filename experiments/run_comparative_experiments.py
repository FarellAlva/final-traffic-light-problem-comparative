"""
run_comparative_experiments.py
Unbiased Multi-Core Comparative, Dual-Objective & Ablation Runner:
  - Identical Training/Testing Horizon & Timestep (dt = 0.5 s, T = 275.0 s -> ZERO shift!)
  - Common Random Numbers (CRN) R = 5 Replications per candidate evaluation (paired across algorithms)
  - Primary Dataset (results/comparative_experiments.csv, J_eq = W_avg + 0.5*W_max):
      * 6 iterative methods (PSO, ABC, Hybrid_PSO_ABC, DE, GA, RandomSearch) x 3 complexities x 50 seeds = 900 runs
      * 2 ablations (Hybrid_NoScout_Ablation, Hybrid_NoBee_Ablation) x 2 complexities (Med/Hard) x 50 seeds = 200 runs
      Total J_eq stochastic optimizer runs = 1,100
  - Secondary Single-Objective Benchmark (results/comparative_wait_only.csv, J_W = W_avg, aligned with Webster 1958):
      * 5 metaheuristics (PSO, ABC, Hybrid_PSO_ABC, DE, GA) x 3 complexities x 50 seeds = 750 runs
  - R=1 vs R=5 CRN Generalization Check (results/r1_vs_r5_ablation.json):
      * Compares R=1 single-seed vs R=5 CRN on Medium & Hard (30 seeds x PSO, ABC, Hybrid)
  - Deterministic Baselines: Webster_Optimal, CurrentPractice_RealExisting, CurrentPractice_Static25s
    evaluated on identical 50 training CRN blocks & 100 unseen test seeds (5000..5099).
"""

import os
import sys
import time
import json
import csv
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fitness import TrafficFitnessEvaluator
from pso_optimizer import PSOOptimizer, PSOConfig
from abc_optimizer import ABCOptimizer, ABCConfig
from hybrid_pso_abc import HybridPSOABCOptimizer, HybridConfig
from de_ga_optimizers import compute_webster_optimal_plan, run_random_search_benchmark, DEOptimizer, GAOptimizer

RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(RESULTS_DIR, exist_ok=True)
COMP_CSV = os.path.join(RESULTS_DIR, "comparative_experiments.csv")
CONV_JSON = os.path.join(RESULTS_DIR, "comparative_convergence.json")
WAIT_CSV = os.path.join(RESULTS_DIR, "comparative_wait_only.csv")
R1_R5_JSON = os.path.join(RESULTS_DIR, "r1_vs_r5_ablation.json")

TRAIN_HORIZON = 275.0
TRAIN_DT = 0.5
OOS_HORIZON = 275.0
OOS_DT = 0.5
CRN_REPS = 5
TEST_SEEDS_100 = list(range(5000, 5100))

# Field plan reconciled cleanly within observed C=115.1s accounting for Yellow=3s + AllRed=1s + SU=1s + EG=1s (L=16s)
REAL_EXISTING_GREEN = [15.88, 41.32, 11.28, 30.62]


def _train_seeds(run_seed: int, r_reps: int = CRN_REPS) -> list:
    base = 700 + run_seed * 10
    return [base + k for k in range(r_reps)]


def _make_train_evaluator(complexity: str, run_seed: int, objective_mode: str = "equity_delay",
                          r_reps: int = CRN_REPS) -> TrafficFitnessEvaluator:
    return TrafficFitnessEvaluator(
        complexity=complexity,
        horizon_sec=TRAIN_HORIZON,
        dt=TRAIN_DT,
        eval_seeds=_train_seeds(run_seed, r_reps=r_reps),
        objective_mode=objective_mode,
    )


def execute_single_task(task_args: dict) -> dict:
    run_id = task_args["run_id"]
    method = task_args["method"]
    complexity = task_args["complexity"]
    seed = task_args["seed"]
    budget = task_args.get("budget", 600)
    obj_mode = task_args.get("objective_mode", "equity_delay")
    r_reps = task_args.get("r_reps", CRN_REPS)

    train_seeds = _train_seeds(seed, r_reps=r_reps)
    ev = _make_train_evaluator(complexity, seed, objective_mode=obj_mode, r_reps=r_reps)

    start_t = time.perf_counter()
    if method == "PSO":
        res = PSOOptimizer(ev, PSOConfig(num_particles=30, max_evals=budget, seed=seed)).optimize()
        scout_acts, bee_imps = 0, 0
    elif method == "ABC":
        res = ABCOptimizer(ev, ABCConfig(SN=15, limit=60, max_evals=budget, seed=seed)).optimize()
        scout_acts, bee_imps = res.get("scout_activations", 0), 0
    elif method == "Hybrid_PSO_ABC":
        cfg = HybridConfig(population_size=30, max_evals=budget, stagnation_limit=4,
                           enable_bee_refinement=True, enable_scout_reset=True, seed=seed)
        res = HybridPSOABCOptimizer(ev, cfg).optimize()
        scout_acts, bee_imps = res.get("scout_activations", 0), res.get("bee_refinement_improvements", 0)
    elif method == "Hybrid_NoScout_Ablation":
        cfg = HybridConfig(population_size=30, max_evals=budget, stagnation_limit=4,
                           enable_bee_refinement=True, enable_scout_reset=False, seed=seed)
        res = HybridPSOABCOptimizer(ev, cfg).optimize()
        scout_acts, bee_imps = 0, res.get("bee_refinement_improvements", 0)
    elif method == "Hybrid_NoBee_Ablation":
        cfg = HybridConfig(population_size=30, max_evals=budget, stagnation_limit=4,
                           enable_bee_refinement=False, enable_scout_reset=True, seed=seed)
        res = HybridPSOABCOptimizer(ev, cfg).optimize()
        scout_acts, bee_imps = res.get("scout_activations", 0), 0
    elif method == "DE":
        res = DEOptimizer(ev, population_size=30, max_evals=budget, seed=seed).optimize()
        scout_acts, bee_imps = 0, 0
    elif method == "GA":
        res = GAOptimizer(ev, population_size=30, max_evals=budget, seed=seed).optimize()
        scout_acts, bee_imps = 0, 0
    elif method == "RandomSearch":
        res = run_random_search_benchmark(ev, max_evals=budget, seed=seed)
        scout_acts, bee_imps = 0, 0
    else:
        raise ValueError(f"Unknown method: {method}")

    runtime = round(time.perf_counter() - start_t, 3)
    details = res.get("best_feasible_details") or {}
    x_opt = res.get("best_feasible_x") or [10.0, 20.0, 10.0, 10.0]

    # Strict Out-of-Sample Evaluation on 100 unseen 275s test realizations (seeds 5000..5099, dt=0.5s)
    ev_oos = TrafficFitnessEvaluator(complexity=complexity, horizon_sec=OOS_HORIZON, dt=OOS_DT,
                                   eval_seed=5000, objective_mode=obj_mode)
    oos = ev_oos.evaluate_out_of_sample(x_opt, TEST_SEEDS_100)

    hist_evals = res.get("history_evals", [])
    hist_costs = res.get("history_best_cost", [])
    step = max(1, len(hist_evals) // 80)
    sampled_evals = hist_evals[::step]
    sampled_costs = [round(c, 4) for c in hist_costs[::step]]
    if hist_evals and sampled_evals[-1] != hist_evals[-1]:
        sampled_evals.append(hist_evals[-1])
        sampled_costs.append(round(hist_costs[-1], 4))

    row = {
        "run_id": run_id,
        "objective_mode": obj_mode,
        "method": method,
        "complexity": complexity,
        "seed": seed,
        "train_eval_seed": train_seeds[0],
        "r_reps": r_reps,
        "evaluations": res["evaluations"],
        "sim_calls": res["evaluations"] * r_reps,
        "runtime_sec": runtime,
        "is_feasible": res["is_feasible"],
        "best_cost": round(res["best_feasible_cost"], 4),
        "g_north": x_opt[0],
        "g_east": x_opt[1],
        "g_south": x_opt[2],
        "g_west": x_opt[3],
        "cycle_time": details.get("cycle_time"),
        "avg_wait_sec": details.get("avg_wait_sec"),
        "max_arm_wait_sec": details.get("max_arm_wait_sec"),
        "avg_queue_veh": details.get("avg_queue_veh"),
        "max_queue_veh": details.get("max_queue_veh"),
        "penalty": details.get("penalty", 0.0),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_sd_J": oos["oos_sd_J"],
        "oos_median_J": oos["oos_median_J"],
        "oos_iqr_J": oos["oos_iqr_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_max_arm_W": oos["oos_mean_max_arm_W"],
        "oos_mean_Q": oos["oos_mean_Q"],
        "oos_mean_Q_peak": oos["oos_mean_Q_peak"],
        "scout_activations": scout_acts,
        "bee_improvements": bee_imps,
    }
    return {
        "row": row,
        "conv_key": f"{method}_{complexity}_seed_{seed}",
        "conv_data": {"evals": sampled_evals, "costs": sampled_costs},
    }


def _append_deterministic_baselines(all_rows: list, complexities: list, seeds: list, obj_mode: str):
    for comp in complexities:
        ev_tmp = _make_train_evaluator(comp, 1, objective_mode=obj_mode)
        web_info = compute_webster_optimal_plan(ev_tmp, clamp_cycle=True)
        x_web = web_info["best_feasible_x"]
        wbu_info = compute_webster_optimal_plan(ev_tmp, clamp_cycle=False)
        x_wbu = wbu_info["best_feasible_x"]
        ev_oos = TrafficFitnessEvaluator(complexity=comp, horizon_sec=OOS_HORIZON, dt=OOS_DT,
                                       eval_seed=5000, objective_mode=obj_mode)
        ev_oos_unc = TrafficFitnessEvaluator(complexity=comp, horizon_sec=OOS_HORIZON, dt=OOS_DT,
                                           eval_seed=5000, objective_mode=obj_mode, cycle_max_override=300.0)

        for b_name, b_x, oos_eval, tr_override in [
            ("Webster_Optimal", x_web, ev_oos, None),
            ("Webster_Unclamped", x_wbu, ev_oos_unc, 300.0),
            ("CurrentPractice_RealExisting", REAL_EXISTING_GREEN, ev_oos, None),
            ("CurrentPractice_Static25s", [25.0, 25.0, 25.0, 25.0], ev_oos, None),
        ]:
            oos = oos_eval.evaluate_out_of_sample(b_x, TEST_SEEDS_100)
            for seed in seeds:
                ev_tr = TrafficFitnessEvaluator(complexity=comp, horizon_sec=TRAIN_HORIZON, dt=TRAIN_DT,
                                                eval_seeds=_train_seeds(seed, r_reps=CRN_REPS),
                                                objective_mode=obj_mode, cycle_max_override=tr_override)
                res = ev_tr.evaluate(b_x)
                all_rows.append({
                    "run_id": f"RUN-BASE-{obj_mode[:4]}-{b_name[:12]}-{comp.upper()}-S{seed:02d}",
                    "objective_mode": obj_mode,
                    "method": b_name,
                    "complexity": comp,
                    "seed": seed,
                    "train_eval_seed": _train_seeds(seed)[0],
                    "r_reps": CRN_REPS,
                    "evaluations": 1,
                    "sim_calls": CRN_REPS,
                    "runtime_sec": 0.005,
                    "is_feasible": res["is_feasible"],
                    "best_cost": round(res["objective_cost_J"], 4),
                    "g_north": b_x[0],
                    "g_east": b_x[1],
                    "g_south": b_x[2],
                    "g_west": b_x[3],
                    "cycle_time": res["cycle_time"],
                    "avg_wait_sec": res["avg_wait_sec"],
                    "max_arm_wait_sec": res["max_arm_wait_sec"],
                    "avg_queue_veh": res["avg_queue_veh"],
                    "max_queue_veh": res["max_queue_veh"],
                    "penalty": res["penalty"],
                    "oos_mean_J": oos["oos_mean_J"],
                    "oos_sd_J": oos["oos_sd_J"],
                    "oos_median_J": oos["oos_median_J"],
                    "oos_iqr_J": oos["oos_iqr_J"],
                    "oos_mean_W": oos["oos_mean_W"],
                    "oos_mean_max_arm_W": oos["oos_mean_max_arm_W"],
                    "oos_mean_Q": oos["oos_mean_Q"],
                    "oos_mean_Q_peak": oos["oos_mean_Q_peak"],
                    "scout_activations": 0,
                    "bee_improvements": 0,
                })


def run_all_comparative_experiments(max_workers: int = None):
    cpu_cores = os.cpu_count() or 4
    if max_workers is None:
        max_workers = min(14, cpu_cores)

    SEEDS = list(range(1, 51))
    BUDGET = 600
    complexities = ["easy", "medium", "hard"]
    core_methods = ["PSO", "ABC", "Hybrid_PSO_ABC", "DE", "GA", "RandomSearch"]

    # 1. Primary Equity-Delay Experiment Matrix (1,100 Stochastic Runs)
    tasks = []
    run_counter = 1
    for comp in complexities:
        for meth in core_methods:
            for seed in SEEDS:
                tasks.append({
                    "run_id": f"RUN-{run_counter:04d}",
                    "method": meth,
                    "complexity": comp,
                    "seed": seed,
                    "budget": BUDGET,
                    "objective_mode": "equity_delay",
                    "r_reps": CRN_REPS,
                })
                run_counter += 1

    for comp in ["medium", "hard"]:
        for ab_meth in ["Hybrid_NoScout_Ablation", "Hybrid_NoBee_Ablation"]:
            for seed in SEEDS:
                tasks.append({
                    "run_id": f"RUN-{run_counter:04d}",
                    "method": ab_meth,
                    "complexity": comp,
                    "seed": seed,
                    "budget": BUDGET,
                    "objective_mode": "equity_delay",
                    "r_reps": CRN_REPS,
                })
                run_counter += 1

    print("=" * 88)
    print(f" V4 EXPERIMENT PART 1 (J_eq): {len(tasks)} Stochastic Runs | Budget={BUDGET} x R={CRN_REPS} CRN | Workers={max_workers}")
    print("=" * 88)
    start_total_t = time.perf_counter()
    all_rows, all_conv = [], {}
    done_cnt = 0

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(execute_single_task, t): t for t in tasks}
        for fut in as_completed(futures):
            out = fut.result()
            all_rows.append(out["row"])
            all_conv[out["conv_key"]] = out["conv_data"]
            done_cnt += 1
            if done_cnt % 100 == 0 or done_cnt == len(tasks):
                el = time.perf_counter() - start_total_t
                print(f"  [J_eq] {done_cnt:4d}/{len(tasks)} ({done_cnt/len(tasks)*100:5.1f}%) | Elapsed: {el:6.1f}s")

    _append_deterministic_baselines(all_rows, complexities, SEEDS, "equity_delay")
    all_rows.sort(key=lambda r: r["run_id"])
    with open(COMP_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)
    with open(CONV_JSON, "w", encoding="utf-8") as f:
        json.dump(all_conv, f)
    print(f"  -> Saved Part 1 ({len(all_rows)} rows): {COMP_CSV}")

    # 2. Secondary Single-Objective W_avg Benchmark (Webster-Aligned Objective, 750 Stochastic Runs)
    w_tasks = []
    w_cnt = 1
    meta5 = ["PSO", "ABC", "Hybrid_PSO_ABC", "DE", "GA"]
    for comp in complexities:
        for meth in meta5:
            for seed in SEEDS:
                w_tasks.append({
                    "run_id": f"WRUN-{w_cnt:04d}",
                    "method": meth,
                    "complexity": comp,
                    "seed": seed,
                    "budget": BUDGET,
                    "objective_mode": "mean_wait_only",
                    "r_reps": CRN_REPS,
                })
                w_cnt += 1

    print("=" * 88)
    print(f" V4 EXPERIMENT PART 2 (W_avg): {len(w_tasks)} Stochastic Runs | Budget={BUDGET} x R={CRN_REPS} CRN")
    print("=" * 88)
    w_rows = []
    done_w = 0
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(execute_single_task, t): t for t in w_tasks}
        for fut in as_completed(futures):
            w_rows.append(fut.result()["row"])
            done_w += 1
            if done_w % 100 == 0 or done_w == len(w_tasks):
                el = time.perf_counter() - start_total_t
                print(f"  [W_avg] {done_w:4d}/{len(w_tasks)} ({done_w/len(w_tasks)*100:5.1f}%) | Elapsed: {el:6.1f}s")

    _append_deterministic_baselines(w_rows, complexities, SEEDS, "mean_wait_only")
    w_rows.sort(key=lambda r: r["run_id"])
    with open(WAIT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(w_rows[0].keys()))
        writer.writeheader()
        writer.writerows(w_rows)
    print(f"  -> Saved Part 2 ({len(w_rows)} rows): {WAIT_CSV}")

    # 3. Compute-Matched R=1 vs R=5 CRN Ablation Check
    #    R=1 gets 3,000 candidates x 1 sim = 3,000 simulator calls; R=5 gets 600 candidates x 5 sims = 3,000 simulator calls!
    r1_tasks = []
    r1_cnt = 1
    for comp in ["medium", "hard"]:
        for meth in ["PSO", "ABC", "Hybrid_PSO_ABC"]:
            for seed in list(range(1, 31)):
                r1_tasks.append({
                    "run_id": f"R1-{r1_cnt:04d}",
                    "method": meth,
                    "complexity": comp,
                    "seed": seed,
                    "budget": 3000,
                    "objective_mode": "equity_delay",
                    "r_reps": 1,
                })
                r1_cnt += 1
    r1_rows = []
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        for fut in as_completed([executor.submit(execute_single_task, t) for t in r1_tasks]):
            r1_rows.append(fut.result()["row"])

    r1_r5_summary = {}
    for comp in ["medium", "hard"]:
        r1_r5_summary[comp] = {}
        for meth in ["PSO", "ABC", "Hybrid_PSO_ABC"]:
            sub1 = [r["oos_mean_J"] for r in r1_rows if r["complexity"] == comp and r["method"] == meth]
            sub5 = [r["oos_mean_J"] for r in all_rows if r["complexity"] == comp and r["method"] == meth and r["seed"] <= 30]
            tr1 = [r["best_cost"] for r in r1_rows if r["complexity"] == comp and r["method"] == meth]
            tr5 = [r["best_cost"] for r in all_rows if r["complexity"] == comp and r["method"] == meth and r["seed"] <= 30]
            r1_r5_summary[comp][meth] = {
                "sim_calls_each": 3000,
                "R1_budget_evals": 3000,
                "R5_budget_evals": 600,
                "R1_train_mean": round(float(np.mean(tr1)), 3),
                "R1_oos100_mean": round(float(np.mean(sub1)), 3),
                "R1_oos100_sd": round(float(np.std(sub1, ddof=1)), 3),
                "R5_train_mean": round(float(np.mean(tr5)), 3),
                "R5_oos100_mean": round(float(np.mean(sub5)), 3),
                "R5_oos100_sd": round(float(np.std(sub5, ddof=1)), 3),
                "oos_gain_R5_minus_R1": round(float(np.mean(sub5) - np.mean(sub1)), 3),
            }
    with open(R1_R5_JSON, "w", encoding="utf-8") as f:
        json.dump(r1_r5_summary, f, indent=2)
    print(f"  -> Saved R=1 vs R=5 CRN Ablation: {R1_R5_JSON}")
    print(f"[DONE] Complete Comparative Suite finished in {round(time.perf_counter() - start_total_t, 1)}s!")


if __name__ == "__main__":
    run_all_comparative_experiments()
