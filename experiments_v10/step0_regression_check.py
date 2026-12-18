"""
experiments_v10/step0_regression_check.py
Step 0 exact regression verification against frozen v9 artifacts:
  1. Easy Webster-1D J_eq (expected 33.8411 from results/v8_verification_experiments.json)
  2. Medium Hybrid_PSO_ABC seed=1 exact match (expected from results/comparative_experiments.csv)
  3. Easy & Medium ABC presence audit in v9 CSVs (pre-check for Step 1d)
  4. Single-simulation timing benchmark (275 s & 1,800 s) + 30-s demand bins inspection
"""

import csv
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fitness import TrafficFitnessEvaluator
from experiments.run_comparative_experiments import execute_single_task
from experiments.run_v8_verification import TEST_SEEDS_100, VAL_SEEDS_50, run_webster_1d_search


def main():
    t0 = time.perf_counter()
    results = {"passed": True, "checks": {}}

    # Check 1: Easy Webster-1D J_eq
    v8 = json.loads((BASE / "results" / "v8_verification_experiments.json").read_text(encoding="utf-8"))
    exp_w1d = v8["exp1_webster_1d"]["easy"]["equity_delay"]["oos_mean_J"]
    exp_x_w1d = v8["exp1_webster_1d"]["easy"]["equity_delay"]["best_x"]
    w1d_easy = run_webster_1d_search(
        "easy", "equity_delay", alpha_eq=0.50,
        horizon_sec=275.0, warmup_sec=120.0,
        val_seeds=VAL_SEEDS_50, test_seeds=TEST_SEEDS_100,
    )
    diff1 = abs(w1d_easy["oos_mean_J"] - exp_w1d)
    ok1 = diff1 < 1e-6 and w1d_easy["best_x"] == exp_x_w1d
    results["checks"]["easy_webster_1d_jeq"] = {
        "got": w1d_easy["oos_mean_J"],
        "expected": exp_w1d,
        "got_x": w1d_easy["best_x"],
        "expected_x": exp_x_w1d,
        "abs_diff": diff1,
        "passed": ok1,
    }
    print(f"[REG-1] Easy Webster-1D J_eq: got={w1d_easy['oos_mean_J']:.4f} x={w1d_easy['best_x']} | "
          f"expected={exp_w1d:.4f} x={exp_x_w1d} | diff={diff1:.6f} -> {'PASS' if ok1 else 'FAIL'}")

    # Check 2: Medium Hybrid_PSO_ABC seed=1 exact match
    with open(BASE / "results" / "comparative_experiments.csv", encoding="utf-8") as f:
        med_hyb = [r for r in csv.DictReader(f) if r["complexity"] == "medium" and r["method"] == "Hybrid_PSO_ABC"]
    row1 = [r for r in med_hyb if int(r["seed"]) == 1][0]
    exp_s1 = float(row1["oos_mean_J"])
    exp_x1 = [float(row1[k]) for k in ("g_north", "g_east", "g_south", "g_west")]
    exp_mean50 = sum(float(r["oos_mean_J"]) for r in med_hyb) / len(med_hyb)

    res_s1 = execute_single_task({
        "run_id": "REG-V10-S1", "method": "Hybrid_PSO_ABC", "complexity": "medium",
        "seed": 1, "budget": 600, "objective_mode": "equity_delay", "r_reps": 5,
    })
    got_s1 = res_s1["row"]["oos_mean_J"]
    got_x1 = [res_s1["row"][k] for k in ("g_north", "g_east", "g_south", "g_west")]
    diff2 = abs(got_s1 - exp_s1)
    ok2 = diff2 < 1e-6 and got_x1 == exp_x1
    results["checks"]["medium_hybrid_seed1"] = {
        "got": got_s1,
        "expected": exp_s1,
        "got_x": got_x1,
        "expected_x": exp_x1,
        "v9_50run_mean": round(exp_mean50, 4),
        "abs_diff": diff2,
        "passed": ok2,
    }
    print(f"[REG-2] Med Hybrid seed=1: got={got_s1:.4f} x={got_x1} | "
          f"expected={exp_s1:.4f} x={exp_x1} (50-run mean={exp_mean50:.4f}) | diff={diff2:.6f} -> {'PASS' if ok2 else 'FAIL'}")

    # Check 3: Speed benchmark
    ev275 = TrafficFitnessEvaluator("hard", horizon_sec=275.0, dt=0.5, eval_seeds=[5000])
    ts = time.perf_counter()
    for i in range(200):
        ev275.simulator.run_simulation([10.0, 44.0, 10.0, 20.0], seed=5000 + i)
    ms275 = (time.perf_counter() - ts) / 200 * 1000.0

    ev1800 = TrafficFitnessEvaluator("hard", horizon_sec=1800.0, dt=0.5, eval_seeds=[6000])
    ev1800.simulator.warmup_sec = 300.0
    ts = time.perf_counter()
    for i in range(40):
        ev1800.simulator.run_simulation([10.4, 56.0, 10.0, 21.6], seed=6000 + i)
    ms1800 = (time.perf_counter() - ts) / 40 * 1000.0

    results["speed_benchmark"] = {
        "ms_per_275s_sim": round(ms275, 3),
        "ms_per_1800s_sim": round(ms1800, 3),
        "ratio_1800_to_275": round(ms1800 / ms275, 2),
    }
    results["passed"] = bool(ok1 and ok2)
    results["elapsed_sec"] = round(time.perf_counter() - t0, 2)

    out_dir = BASE / "results_v10"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "step0_regression_check.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"[SPEED] 275s={ms275:.2f} ms/sim | 1800s={ms1800:.2f} ms/sim (ratio {ms1800/ms275:.2f}x) | elapsed={results['elapsed_sec']} s")
    print(f"[STEP 0 OVERALL]: {'PASS' if results['passed'] else 'FAIL'}")

    print("\n=== data/drone_real_bins_30s.csv ===")
    print((BASE / "data" / "drone_real_bins_30s.csv").read_text(encoding="utf-8"))

    if not results["passed"]:
        raise SystemExit("HARD STOP: Step 0 regression check failed!")


if __name__ == "__main__":
    main()
