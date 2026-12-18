"""
test_sanity.py
Smoke test for comparative optimization suite:
Tests PSO, ABC, and Hybrid PSO-ABC across Easy, Medium, and Hard complexities.
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fitness import TrafficFitnessEvaluator
from pso_optimizer import PSOOptimizer, PSOConfig
from abc_optimizer import ABCOptimizer, ABCConfig
from hybrid_pso_abc import HybridPSOABCOptimizer, HybridConfig


def test_quick_smoke():
    print("=== SMOKE TEST: PSO, ABC, HYBRID ACROSS 3 COMPLEXITY LEVELS ===")

    # Small test budget for quick smoke test
    TEST_BUDGET = 150
    SEED = 42

    for complexity in ["easy", "medium", "hard"]:
        print(f"\n--- Testing Complexity: {complexity.upper()} ---")
        ev_pso = TrafficFitnessEvaluator(complexity=complexity, eval_seed=SEED)
        ev_abc = TrafficFitnessEvaluator(complexity=complexity, eval_seed=SEED)
        ev_hyb = TrafficFitnessEvaluator(complexity=complexity, eval_seed=SEED)

        # 1. PSO
        cfg_pso = PSOConfig(num_particles=15, max_evals=TEST_BUDGET, seed=SEED)
        pso = PSOOptimizer(ev_pso, cfg_pso)
        res_pso = pso.optimize()
        print(f"  [PSO]    Best Cost: {res_pso['best_feasible_cost']:.2f}, Evals: {res_pso['evaluations']}, Feasible: {res_pso['is_feasible']}, Solution: {res_pso['best_feasible_x']}")

        # 2. ABC
        cfg_abc = ABCConfig(SN=8, max_evals=TEST_BUDGET, seed=SEED)
        abc = ABCOptimizer(ev_abc, cfg_abc)
        res_abc = abc.optimize()
        print(f"  [ABC]    Best Cost: {res_abc['best_feasible_cost']:.2f}, Evals: {res_abc['evaluations']}, Feasible: {res_abc['is_feasible']}, Solution: {res_abc['best_feasible_x']}")

        # 3. Hybrid PSO-ABC
        cfg_hyb = HybridConfig(population_size=15, max_evals=TEST_BUDGET, seed=SEED)
        hyb = HybridPSOABCOptimizer(ev_hyb, cfg_hyb)
        res_hyb = hyb.optimize()
        print(f"  [Hybrid] Best Cost: {res_hyb['best_feasible_cost']:.2f}, Evals: {res_hyb['evaluations']}, Feasible: {res_hyb['is_feasible']}, Solution: {res_hyb['best_feasible_x']}")

    print("\n[SUCCESS] All 3 optimizers ran successfully across Easy, Medium, and Hard!")


if __name__ == "__main__":
    test_quick_smoke()

