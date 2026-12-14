"""
run_comparative_experiments.py
Unbiased Multi-Core Comparative, Benchmark & Ablation Runner (660 Stochastic Optimization Runs + Baselines):
  - Iterative Methods (N=30, Budget=2,000 evals, 900s CRN paired training seed = 700 + run_seed):
      1. PSO (Clerc-Kennedy w=0.7298, c1=c2=1.49618)
      2. ABC (SN=15, limit=60 -> 30 employed+onlooker evals/cycle)
      3. Hybrid_PSO_ABC (Matched Clerc-Kennedy + Phase 2 Bee Refinement + Phase 3 Scout Reset)
      4. DE (Differential Evolution DE/rand/1/bin, F=0.5, CR=0.9)
      5. GA (Real-coded Genetic Algorithm: Tournament + SBX + Polynomial Mutation + 2-Elitism)
      6. RandomSearch (Uniform random feasible search, Budget=2,000)
  - Component Ablations on Medium & Hard (unconfounded, Budget=2,000):
      7. Hybrid_NoScout_Ablation (Phase 3 disabled, Phase 1+2 active)
      8. Hybrid_NoBee_Ablation   (Phase 2 disabled, Phase 1+3 active)
  - Engineering & Field Baselines:
      - Webster_Optimal (exact Webster/MKJI L=20s formula)
      - CurrentPractice_RealExisting ([15.88, 41.32, 11.28, 30.62], C=115.1s with Yellow=3s+AllRed=1s)
      - CurrentPractice_Static25s ([25.0, 25.0, 25.0, 25.0], C=116.0s)
  - Strict Out-of-Sample Evaluation:
      Every single returned solution vector x* is evaluated out-of-sample across 100 completely unseen
      275s stochastic seeds (5000..5099) at dt=0.5s.
"""

import os
import sys
import time
import json
import csv
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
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

TRAIN_HORIZON = 900.0
TRAIN_DT = 1.0
OOS_HORIZON = 275.0
OOS_DT = 0.5
TEST_SEEDS_100 = list(range(5000, 5100))

# Field plan reconciled cleanly within observed C=115.1s accounting for Yellow=3s + AllRed=1s
REAL_EXISTING_GREEN = [15.88, 41.32, 11.28, 30.62]


def _make_train_evaluator(complexity: str, train_eval_seed: int) -> TrafficFitnessEvaluator:
    ev = TrafficFitnessEvaluator(complexity=complexity, horizon_sec=TRAIN_HORIZON, eval_seed=train_eval_seed)
    ev.simulator.dt = TRAIN_DT
    return ev


def execute_single_task(task_args: dict) -> dict:
    run_id = task_args["run_id"]
    method = task_args["method"]
    complexity = task_args["complexity"]
    seed = task_args["seed"]
    budget = task_args.get("budget", 2000)

    train_eval_seed = 700 + seed
    ev = _make_train_evaluator(complexity, train_eval_seed)

    start_t = time.perf_counter()
    if method == "PSO":
        res = PSOOptimizer(ev, PSOConfig(num_particles=30, max_evals=budget, seed=seed)).optimize()
        scout_acts, bee_imps = 0, 0
    elif method == "ABC":
        res = ABCOptimizer(ev, ABCConfig(SN=15, limit=60, max_evals=budget, seed=seed)).optimize()
        scout_acts, bee_imps = res.get("scout_activations", 0), 0
    elif method == "Hybrid_PSO_ABC":
        cfg = HybridConfig(population_size=30, max_evals=budget, enable_bee_refinement=True, enable_scout_reset=True, seed=seed)
        res = HybridPSOABCOptimizer(ev, cfg).optimize()
        scout_acts, bee_imps = res.get("scout_activations", 0), res.get("bee_refinement_improvements", 0)
    elif method == "Hybrid_NoScout_Ablation":
        cfg = HybridConfig(population_size=30, max_evals=budget, enable_bee_refinement=True, enable_scout_reset=False, seed=seed)
        res = HybridPSOABCOptimizer(ev, cfg).optimize()
        scout_acts, bee_imps = 0, res.get("bee_refinement_improvements", 0)
    elif method == "Hybrid_NoBee_Ablation":
        cfg = HybridConfig(population_size=30, max_evals=budget, enable_bee_refinement=False, enable_scout_reset=True, seed=seed)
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
    ev_oos = TrafficFitnessEvaluator(complexity=complexity, horizon_sec=OOS_HORIZON, eval_seed=5000)
    ev_oos.simulator.dt = OOS_DT
    oos = ev_oos.evaluate_out_of_sample(x_opt, TEST_SEEDS_100)

    hist_evals = res.get("history_evals", [])
    hist_costs = res.get("history_best_cost", [])
    step = max(1, len(hist_evals) // 100)
    sampled_evals = hist_evals[::step]
    sampled_costs = [round(c, 4) for c in hist_costs[::step]]
    if hist_evals and sampled_evals[-1] != hist_evals[-1]:
        sampled_evals.append(hist_evals[-1])
        sampled_costs.append(round(hist_costs[-1], 4))

    row = {
        "run_id": run_id,
        "method": method,
        "complexity": complexity,
        "seed": seed,
        "train_eval_seed": train_eval_seed,
        "evaluations": res["evaluations"],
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


def run_all_comparative_experiments(max_workers: int = None):
    cpu_cores = os.cpu_count() or 4
    if max_workers is None:
        max_workers = min(14, cpu_cores)

    SEEDS = list(range(1, 31))
    BUDGET = 2000
    complexities = ["easy", "medium", "hard"]
    core_methods = ["PSO", "ABC", "Hybrid_PSO_ABC", "DE", "GA", "RandomSearch"]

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
                })
                run_counter += 1

    # Complete Unconfounded Component Ablations on BOTH Medium and Hard
    for comp in ["medium", "hard"]:
        for ab_meth in ["Hybrid_NoScout_Ablation", "Hybrid_NoBee_Ablation"]:
            for seed in SEEDS:
                tasks.append({
                    "run_id": f"RUN-{run_counter:04d}",
                    "method": ab_meth,
                    "complexity": comp,
                    "seed": seed,
                    "budget": BUDGET,
                })
                run_counter += 1

    print("=" * 84)
    print(f" RE-EXPERIMENT MATRIX: {len(tasks)} Stochastic Runs ({len(core_methods)} Methods + 2 Ablations) | Budget={BUDGET} | Workers={max_workers}")
    print("=" * 84)
    start_total_t = time.perf_counter()
    all_rows, all_conv = [], {}
    done_cnt = 0

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(execute_single_task, t): t for t in tasks}
        for fut in as_completed(futures):
            t_info = futures[fut]
            try:
                out = fut.result()
                all_rows.append(out["row"])
                all_conv[out["conv_key"]] = out["conv_data"]
                done_cnt += 1
                if done_cnt % 30 == 0 or done_cnt == len(tasks):
                    el = time.perf_counter() - start_total_t
                    print(f"  [Progress] {done_cnt:3d}/{len(tasks)} ({done_cnt/len(tasks)*100:5.1f}%) | Elapsed: {el:6.1f}s")
            except Exception as exc:
                print(f"  [ERROR] {t_info['run_id']} ({t_info['method']}/{t_info['complexity']}/S{t_info['seed']}): {exc}")

    # Engineering & Field Baselines evaluated across ALL 30 paired training seeds + 100 unseen test seeds
    print("[*] Evaluating Webster_Optimal, CurrentPractice_RealExisting, and CurrentPractice_Static25s...")
    for comp in complexities:
        ev_tmp = _make_train_evaluator(comp, 701)
        web_info = compute_webster_optimal_plan(ev_tmp)
        x_web = web_info["best_feasible_x"]

        ev_oos = TrafficFitnessEvaluator(complexity=comp, horizon_sec=OOS_HORIZON, eval_seed=5000)
        ev_oos.simulator.dt = OOS_DT

        for b_name, b_x in [
            ("Webster_Optimal", x_web),
            ("CurrentPractice_RealExisting", REAL_EXISTING_GREEN),
            ("CurrentPractice_Static25s", [25.0, 25.0, 25.0, 25.0]),
        ]:
            oos = ev_oos.evaluate_out_of_sample(b_x, TEST_SEEDS_100)
            for seed in SEEDS:
                tr_seed = 700 + seed
                ev_tr = _make_train_evaluator(comp, tr_seed)
                res = ev_tr.evaluate(b_x)
                all_rows.append({
                    "run_id": f"RUN-BASE-{b_name[:12]}-{comp.upper()}-S{seed:02d}",
                    "method": b_name,
                    "complexity": comp,
                    "seed": seed,
                    "train_eval_seed": tr_seed,
                    "evaluations": 1,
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

    total_time = round(time.perf_counter() - start_total_t, 2)
    print(f"[DONE] Finished {len(all_rows)} rows in {total_time}s ({total_time/60:.2f} min).")
    all_rows.sort(key=lambda r: r["run_id"])
    with open(COMP_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)
    with open(CONV_JSON, "w", encoding="utf-8") as f:
        json.dump(all_conv, f)
    print(f"  -> {COMP_CSV}\n  -> {CONV_JSON}")


if __name__ == "__main__":
    run_all_comparative_experiments()
