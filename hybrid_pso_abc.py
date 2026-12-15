"""
hybrid_pso_abc.py
Operator-Level Interleaved Hybrid PSO-ABC for Urban Traffic Signal Control.
Complies with Bio-Inspired Computing Research Project Assignment:
- Explicit operator-level fusion (Swarm Velocity Update + Bee Nectar Refinement + Scout Stagnation Reset)
- Prevents premature convergence of PSO through ABC's scout diversity injection
- Enhances slow convergence of ABC through PSO's cognitive/social acceleration
- Flag 'enable_scout_reset' directly supports the required Ablation Study (Section 8)
- Strict evaluation budget enforcement (e.g. 3,000 evaluations)
- Standardized tracking for paired statistical comparisons (Wilcoxon Signed-Rank Test)
"""

import math
import random
import time
from typing import Dict, List, Tuple, Optional
from fitness import (
    TrafficFitnessEvaluator, G_MIN, G_MAX, YELLOW_TIME,
    CYCLE_MIN, CYCLE_MAX, check_feasibility, calculate_cycle_time
)


DEFAULT_黄_UNUSED = None
class HybridConfig:
    def __init__(self,
                 population_size: int = 30,
                 dimension: int = 4,
                 max_evals: int = 3000,
                 w: float = 0.7298,
                 c1: float = 1.49618,
                 c2: float = 1.49618,
                 v_max: float = 10.0,
                 stagnation_limit: int = 4,
                 enable_bee_refinement: bool = True,
                 enable_scout_reset: bool = True,
                 bee_refinement_ratio: float = 0.50,
                 seed: int = 42):
        self.population_size = population_size
        self.dimension = dimension
        self.max_evals = max_evals
        self.w = w
        self.c1 = c1
        self.c2 = c2
        self.v_max = v_max
        self.stagnation_limit = stagnation_limit
        self.enable_bee_refinement = enable_bee_refinement
        self.enable_scout_reset = enable_scout_reset
        self.bee_refinement_ratio = bee_refinement_ratio
        self.seed = seed


class HybridIndividual:
    def __init__(self, position: List[float], velocity: List[float]):
        self.position = list(position)
        self.velocity = list(velocity)
        self.current_cost = float("inf")
        self.is_feasible = False
        self.details: Optional[dict] = None
        self.stagnation_counter = 0

        # Personal Best (pbest)
        self.pbest_position = list(position)
        self.pbest_cost = float("inf")
        self.pbest_feasible = False
        self.pbest_details: Optional[dict] = None


class HybridPSOABCOptimizer:
    def __init__(self, evaluator: TrafficFitnessEvaluator, config: HybridConfig):
        self.evaluator = evaluator
        self.config = config
        self.rng = random.Random(config.seed)

        self.population: List[HybridIndividual] = []

        # Global Best (gbest)
        self.gbest_position: Optional[List[float]] = None
        self.gbest_cost: float = float("inf")
        self.gbest_details: Optional[dict] = None
        self.gbest_feasible: bool = False

        # Best overall fallback
        self.best_overall_position: Optional[List[float]] = None
        self.best_overall_cost: float = float("inf")

        # History and metrics
        self.history_evals: List[int] = []
        self.history_best_cost: List[float] = []
        self.scout_activations = 0
        self.bee_refinement_improvements = 0

    def _sample_random_position(self) -> List[float]:
        g_min, g_max = self.evaluator.g_min, self.evaluator.g_max
        return [round(self.rng.uniform(g_min, g_max), 1) for _ in range(self.config.dimension)]

    def _sample_random_velocity(self) -> List[float]:
        v_max = self.config.v_max
        return [round(self.rng.uniform(-v_max, v_max), 2) for _ in range(self.config.dimension)]

    def _update_global_best(self, ind: HybridIndividual, res: dict):
        cost = res["objective_cost_J"]
        pos = list(ind.position)

        if cost < self.best_overall_cost:
            self.best_overall_cost = cost
            self.best_overall_position = pos

        if res["is_feasible"]:
            if not self.gbest_feasible or cost < self.gbest_cost:
                self.gbest_cost = cost
                self.gbest_position = pos
                self.gbest_details = dict(res)
                self.gbest_feasible = True
        elif not self.gbest_feasible:
            if cost < self.gbest_cost:
                self.gbest_cost = cost
                self.gbest_position = pos
                self.gbest_details = dict(res)

    def _update_personal_best(self, ind: HybridIndividual, res: dict) -> bool:
        cost = res["objective_cost_J"]
        is_feas = res["is_feasible"]
        improved = False

        if is_feas:
            if not ind.pbest_feasible or cost < ind.pbest_cost:
                ind.pbest_cost = cost
                ind.pbest_position = list(ind.position)
                ind.pbest_details = dict(res)
                ind.pbest_feasible = True
                improved = True
        elif not ind.pbest_feasible:
            if cost < ind.pbest_cost:
                ind.pbest_cost = cost
                ind.pbest_position = list(ind.position)
                ind.pbest_details = dict(res)
                improved = True

        return improved

    def initialize_population(self):
        """Initializes the hybrid population."""
        self.population = []
        self.gbest_position = None
        self.gbest_cost = float("inf")
        self.gbest_details = None
        self.gbest_feasible = False
        self.scout_activations = 0
        self.bee_refinement_improvements = 0

        for _ in range(self.config.population_size):
            if self.evaluator.eval_count >= self.config.max_evals:
                break
            pos = self._sample_random_position()
            vel = self._sample_random_velocity()
            ind = HybridIndividual(pos, vel)

            res = self.evaluator.evaluate(pos)
            ind.current_cost = res["objective_cost_J"]
            ind.is_feasible = res["is_feasible"]
            ind.details = dict(res)

            self._update_personal_best(ind, res)
            self._update_global_best(ind, res)

            self.population.append(ind)
            self.history_evals.append(self.evaluator.eval_count)
            self.history_best_cost.append(self.gbest_cost if self.gbest_feasible else self.best_overall_cost)

    def phase1_pso_velocity_update(self):
        """Phase 1: Global trajectory acceleration via PSO velocity operator."""
        w = self.config.w
        c1 = self.config.c1
        c2 = self.config.c2
        v_max = self.config.v_max
        D = self.config.dimension
        guide_gbest = self.gbest_position if self.gbest_position is not None else self.best_overall_position

        for ind in self.population:
            if self.evaluator.eval_count >= self.config.max_evals:
                break

            for d in range(D):
                r1 = self.rng.random()
                r2 = self.rng.random()
                cog = c1 * r1 * (ind.pbest_position[d] - ind.position[d])
                soc = c2 * r2 * (guide_gbest[d] - ind.position[d])
                v_new = w * ind.velocity[d] + cog + soc

                v_new = max(-v_max, min(v_max, v_new))
                ind.velocity[d] = round(v_new, 2)

                x_new = ind.position[d] + ind.velocity[d]
                x_new = max(self.evaluator.g_min, min(self.evaluator.g_max, x_new))
                ind.position[d] = round(x_new, 1)

            res = self.evaluator.evaluate(ind.position)
            ind.current_cost = res["objective_cost_J"]
            ind.is_feasible = res["is_feasible"]
            ind.details = dict(res)

            improved = self._update_personal_best(ind, res)
            self._update_global_best(ind, res)

            if improved:
                ind.stagnation_counter = 0
            else:
                ind.stagnation_counter += 1

            self.history_evals.append(self.evaluator.eval_count)
            self.history_best_cost.append(self.gbest_cost if self.gbest_feasible else self.best_overall_cost)

    def phase2_abc_bee_refinement(self):
        """Phase 2: Local nectar perturbation via ABC operator on elite individuals."""
        if not self.config.enable_bee_refinement:
            return
        D = self.config.dimension
        pop_len = len(self.population)
        if pop_len < 2:
            return

        # Select top-performing individuals for fine nectar refinement
        num_refine = max(1, int(pop_len * self.config.bee_refinement_ratio))
        # Sort indices by current cost ascending
        sorted_indices = sorted(range(pop_len), key=lambda i: self.population[i].current_cost)[:num_refine]

        for i in sorted_indices:
            if self.evaluator.eval_count >= self.config.max_evals:
                break

            ind = self.population[i]

            # Choose random partner k != i
            partner_candidates = [k for k in range(pop_len) if k != i]
            k = self.rng.choice(partner_candidates)
            j = self.rng.randint(0, D - 1)
            phi = self.rng.uniform(-1.0, 1.0)

            v_candidate = list(ind.position)
            v_val = v_candidate[j] + phi * (v_candidate[j] - self.population[k].position[j])
            v_val = max(self.evaluator.g_min, min(self.evaluator.g_max, v_val))
            v_candidate[j] = round(v_val, 1)

            res_v = self.evaluator.evaluate(v_candidate)
            v_cost = res_v["objective_cost_J"]

            # Greedy acceptance
            if v_cost <= ind.current_cost:
                ind.position = v_candidate
                ind.current_cost = v_cost
                ind.is_feasible = res_v["is_feasible"]
                ind.details = dict(res_v)
                self.bee_refinement_improvements += 1

                improved = self._update_personal_best(ind, res_v)
                self._update_global_best(ind, res_v)

                if improved:
                    ind.stagnation_counter = 0

            self.history_evals.append(self.evaluator.eval_count)
            self.history_best_cost.append(self.gbest_cost if self.gbest_feasible else self.best_overall_cost)

    def phase3_abc_scout_reset(self):
        """Phase 3: Scout diversity injection when a particle is trapped in local optima."""
        if not self.config.enable_scout_reset:
            return

        if self.evaluator.eval_count >= self.config.max_evals:
            return

        # Find individual with maximum stagnation
        max_stag = max(ind.stagnation_counter for ind in self.population)
        if max_stag >= self.config.stagnation_limit:
            idx = next(i for i, ind in enumerate(self.population) if ind.stagnation_counter == max_stag)
            ind = self.population[idx]

            # Scout random re-initialization
            new_pos = self._sample_random_position()
            new_vel = self._sample_random_velocity()

            ind.position = new_pos
            ind.velocity = new_vel
            ind.stagnation_counter = 0

            res = self.evaluator.evaluate(new_pos)
            ind.current_cost = res["objective_cost_J"]
            ind.is_feasible = res["is_feasible"]
            ind.details = dict(res)

            self._update_personal_best(ind, res)
            self._update_global_best(ind, res)
            self.scout_activations += 1

            self.history_evals.append(self.evaluator.eval_count)
            self.history_best_cost.append(self.gbest_cost if self.gbest_feasible else self.best_overall_cost)

    def optimize(self) -> dict:
        """Runs the interleaved Hybrid PSO-ABC optimization until budget is exhausted."""
        start_t = time.perf_counter()
        self.initialize_population()

        cycles = 0
        while self.evaluator.eval_count < self.config.max_evals:
            cycles += 1
            self.phase1_pso_velocity_update()
            self.phase2_abc_bee_refinement()
            self.phase3_abc_scout_reset()

        runtime = round(time.perf_counter() - start_t, 3)

        effective_best_x = self.gbest_position if self.gbest_feasible else self.best_overall_position
        effective_best_cost = self.gbest_cost if self.gbest_feasible else self.best_overall_cost

        if self.config.enable_bee_refinement and self.config.enable_scout_reset:
            method_name = "Hybrid_PSO_ABC"
        elif not self.config.enable_scout_reset and self.config.enable_bee_refinement:
            method_name = "Hybrid_NoScout_Ablation"
        elif not self.config.enable_bee_refinement and self.config.enable_scout_reset:
            method_name = "Hybrid_NoBee_Ablation"
        else:
            method_name = "Hybrid_PSO_Only"

        return {
            "method": method_name,
            "population_size": self.config.population_size,
            "max_evals": self.config.max_evals,
            "seed": self.config.seed,
            "evaluations": self.evaluator.eval_count,
            "cycles_completed": cycles,
            "runtime_sec": runtime,
            "best_feasible_cost": effective_best_cost,
            "best_feasible_x": effective_best_x,
            "best_feasible_details": self.gbest_details,
            "is_feasible": self.gbest_feasible,
            "scout_activations": self.scout_activations,
            "bee_refinement_improvements": self.bee_refinement_improvements,
            "history_evals": self.history_evals,
            "history_best_cost": self.history_best_cost
        }

