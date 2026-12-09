"""
run_comparative_experiments.py
Automated Multi-Core Comparative Experiment Runner for:
- 3 Methods: PSO, ABC, Hybrid_PSO_ABC
- 3 Complexity Levels: Easy (Normal), Medium (Padat), Hard (Padat Surge + Strict Cycle C <= 120s)
- 30 Independent Runs per configuration with paired seeds (1 to 30) = 270 runs
- 1 Ablation Study: Hybrid without Scout Reset on Medium complexity (30 runs, seeds 1 to 30) = 30 runs
- Total: 300 stochastic runs + Current Practice baselines
- Evaluation Budget: Exact 3,000 evaluations per stochastic run
- Multiprocessing enabled to utilize available CPU cores (16 cores) for ultra-fast execution (~2-3 minutes)
"""

import os
import sys
import time
import json
import csv
from typing import Dict, List, Tuple
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fitness import TrafficFitnessEvaluator
from observation_data import get_existing_signal_plan
from pso_optimizer import PSOOptimizer, PSOConfig
from abc_optimizer import ABCOptimizer, ABCConfig
from hybrid_pso_abc import HybridPSOABCOptimizer, HybridConfig

RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(RESULTS_DIR, exist_ok=True)
COMP_CSV = os.path.join(RESULTS_DIR, "comparative_experiments.csv")
CONV_JSON = os.path.join(RESULTS_DIR, "comparative_convergence.json")


def execute_single_task(task_args: dict) -> dict:
    """Worker task executed in parallel process."""
    run_id = task_args["run_id"]
    method = task_args["method"]
    complexity = task_args["complexity"]
    seed = task_args["seed"]
    budget = task_args.get("budget", 3000)

    # Initialize evaluator calibrated to real drone clip horizon (275s)
    ev = TrafficFitnessEvaluator(complexity=complexity, horizon_sec=275.0, eval_seed=seed)

    start_t = time.perf_counter()

    if method == "PSO":
        cfg = PSOConfig(num_particles=30, max_evals=budget, seed=seed)
        optimizer = PSOOptimizer(ev, cfg)
        res = optimizer.optimize()
        scout_acts = 0
        bee_imps = 0

    elif method == "ABC":
        # SN=15 food sources -> 15 employed + 15 onlooker = 30 bees per cycle (matches swarm size N=30)
        cfg = ABCConfig(SN=15, limit=60, max_evals=budget, seed=seed)
        optimizer = ABCOptimizer(ev, cfg)
        res = optimizer.optimize()
        scout_acts = res.get("scout_activations", 0)
        bee_imps = 0

    elif method == "Hybrid_PSO_ABC":
        cfg = HybridConfig(population_size=30, max_evals=budget, enable_scout_reset=True, seed=seed)
        optimizer = HybridPSOABCOptimizer(ev, cfg)
        res = optimizer.optimize()
        scout_acts = res.get("scout_activations", 0)
        bee_imps = res.get("bee_refinement_improvements", 0)

    elif method == "Hybrid_NoScout_Ablation":
        # Ablation study: Hybrid with Scout Reset disabled
        cfg = HybridConfig(population_size=30, max_evals=budget, enable_scout_reset=False, seed=seed)
        optimizer = HybridPSOABCOptimizer(ev, cfg)
        res = optimizer.optimize()
        scout_acts = 0
        bee_imps = res.get("bee_refinement_improvements", 0)

    else:
        raise ValueError(f"Unknown method: {method}")

    runtime = round(time.perf_counter() - start_t, 3)
    details = res.get("best_feasible_details") or {}
    x_opt = res.get("best_feasible_x") or [0.0, 0.0, 0.0, 0.0]

    # Sample convergence history every 25 evaluations to keep JSON compact
    hist_evals = res.get("history_evals", [])
    hist_costs = res.get("history_best_cost", [])
    downsample_step = max(1, len(hist_evals) // 120)
    sampled_evals = hist_evals[::downsample_step]
    sampled_costs = hist_costs[::downsample_step]

    # Ensure last point is included
    if hist_evals and sampled_evals[-1] != hist_evals[-1]:
        sampled_evals.append(hist_evals[-1])
        sampled_costs.append(hist_costs[-1])

    result_row = {
        "run_id": run_id,
        "method": method,
        "complexity": complexity,
        "seed": seed,
        "evaluations": res["evaluations"],
        "runtime_sec": runtime,
        "is_feasible": res["is_feasible"],
        "best_cost": round(res["best_feasible_cost"], 4) if res["best_feasible_cost"] is not None else None,
        "g_north": x_opt[0],
        "g_east":  x_opt[1],
        "g_south": x_opt[2],
        "g_west":  x_opt[3],
        "cycle_time": details.get("cycle_time"),
        "avg_wait_sec": details.get("avg_wait_sec"),
        "avg_queue_veh": details.get("avg_queue_veh"),
        "penalty": details.get("penalty", 0.0),
        "scout_activations": scout_acts,
        "bee_improvements": bee_imps
    }

    conv_key = f"{method}_{complexity}_seed_{seed}"

    return {
        "row": result_row,
        "conv_key": conv_key,
        "conv_data": {
            "evals": sampled_evals,
            "costs": sampled_costs
        }
    }


def run_all_comparative_experiments(max_workers: int = None):
    print("================================================================================")
    print("   STARTING COMPARATIVE & HYBRID EXPERIMENT MATRIX (300 RUNS, BUDGET 3,000)   ")
    print("================================================================================")

    # Cores
    cpu_cores = os.cpu_count() or 4
    if max_workers is None:
        max_workers = min(12, cpu_cores)
    print(f"[*] Available CPU cores: {cpu_cores} | Parallel Worker Processes: {max_workers}")

    SEEDS = list(range(1, 31))  # 30 seeds: 1 to 30
    BUDGET = 3000

    tasks = []
    run_counter = 1

    # 1. Main 3x3 Matrix: (PSO, ABC, Hybrid) x (Easy, Medium, Hard) x 30 seeds = 270 runs
    methods = ["PSO", "ABC", "Hybrid_PSO_ABC"]
    complexities = ["easy", "medium", "hard"]

    for comp in complexities:
        for meth in methods:
            for seed in SEEDS:
                task = {
                    "run_id": f"RUN-{run_counter:04d}",
                    "method": meth,
                    "complexity": comp,
                    "seed": seed,
                    "budget": BUDGET
                }
                tasks.append(task)
                run_counter += 1

    # 2. Ablation Study: Hybrid without Scout Reset on Medium complexity (30 runs, seeds 1 to 30)
    for seed in SEEDS:
        task = {
            "run_id": f"RUN-{run_counter:04d}",
            "method": "Hybrid_NoScout_Ablation",
            "complexity": "medium",
            "seed": seed,
            "budget": BUDGET
        }
        tasks.append(task)
        run_counter += 1

    print(f"[*] Total Stochastic Experiment Tasks Queued: {len(tasks)}")
    start_total_t = time.perf_counter()

    all_rows = []
    all_conv = {}
    completed_count = 0

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        future_to_task = {executor.submit(execute_single_task, t): t for t in tasks}

        for future in as_completed(future_to_task):
            task_info = future_to_task[future]
            try:
                out = future.result()
                all_rows.append(out["row"])
                all_conv[out["conv_key"]] = out["conv_data"]
                completed_count += 1
                if completed_count % 30 == 0 or completed_count == len(tasks):
                    pct = (completed_count / len(tasks)) * 100.0
                    elapsed = time.perf_counter() - start_total_t
                    print(f"  [Progress] {completed_count}/{len(tasks)} runs completed ({pct:.1f}%) | Elapsed: {elapsed:.1f}s")
            except Exception as exc:
                print(f"  [ERROR] Task {task_info['run_id']} ({task_info['method']}, {task_info['complexity']}, seed {task_info['seed']}) failed: {exc}")

    # 3. Add Real Drone-Inferred Existing Signal Baselines + Uniform Static 25s Baselines (30 paired seeds)
    print("[*] Evaluating Real Existing Drone Signal Plan & Static 25s baselines across Easy, Medium, Hard...")
    sig_plan = get_existing_signal_plan()
    g_map = sig_plan["green_durations_sec"]
    x_real_existing = [g_map["NORTH"], g_map["EAST"], g_map["SOUTH"], g_map["WEST"]]

    for comp in complexities:
        for base_name, base_x in [
            ("CurrentPractice_RealExisting", x_real_existing),
            ("CurrentPractice_Static25s", [25.0, 25.0, 25.0, 25.0]),
        ]:
            for seed in SEEDS:
                ev = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, eval_seed=seed)
                res = ev.evaluate(base_x)
                all_rows.append({
                    "run_id": f"RUN-BASE-{base_name[:12]}-{comp.upper()}-S{seed:02d}",
                    "method": base_name,
                    "complexity": comp,
                    "seed": seed,
                    "evaluations": 1,
                    "runtime_sec": 0.005,
                    "is_feasible": res["is_feasible"],
                    "best_cost": round(res["objective_cost_J"], 4),
                    "g_north": base_x[0],
                    "g_east":  base_x[1],
                    "g_south": base_x[2],
                    "g_west":  base_x[3],
                    "cycle_time": res["cycle_time"],
                    "avg_wait_sec": res["avg_wait_sec"],
                    "avg_queue_veh": res["avg_queue_veh"],
                    "penalty": res["penalty"],
                    "scout_activations": 0,
                    "bee_improvements": 0
                })

    total_time = round(time.perf_counter() - start_total_t, 2)
    print(f"\n[DONE] Finished {len(all_rows)} total runs in {total_time}s ({total_time / 60.0:.2f} minutes)!")

    # Sort rows by run_id
    all_rows.sort(key=lambda r: r["run_id"])

    # Write CSV
    if all_rows:
        fieldnames = list(all_rows[0].keys())
        with open(COMP_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in all_rows:
                writer.writerow(r)
        print(f"  -> Saved CSV to: {COMP_CSV}")

    # Write Convergence JSON
    with open(CONV_JSON, "w", encoding="utf-8") as f:
        json.dump(all_conv, f)
    print(f"  -> Saved Convergence JSON to: {CONV_JSON}")

    return all_rows, all_conv


if __name__ == "__main__":
    run_all_comparative_experiments()

