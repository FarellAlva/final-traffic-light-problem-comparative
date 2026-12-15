"""
pso_optimizer.py
Canonical Particle Swarm Optimization (PSO) for Urban Traffic Signal Control.
Complies with Bio-Inspired Computing Research Project Assignment:
- Canonical continuous Clerc & Kennedy constriction / inertia model
- Position bounds [G_MIN, G_MAX] = [10.0, 60.0] seconds
- Velocity clamping [-v_max, v_max]
- Strict evaluation budget tracking (e.g. 3,000 evaluations)
- Feasibility-priority gbest/pbest preservation
- Convergence history logging for comparative statistics
"""

import math
import random
import time
from typing import Dict, List, Tuple, Optional
from fitness import (
    TrafficFitnessEvaluator, G_MIN, G_MAX, YELLOW_TIME,
    CYCLE_MIN, CYCLE_MAX, check_feasibility, calculate_cycle_time
)


class PSOConfig:
    def __init__(self,
                 num_particles: int = 30,
                 dimension: int = 4,
                 max_evals: int = 3000,
                 w: float = 0.7298,
                 c1: float = 1.49618,
                 c2: float = 1.49618,
                 v_max: float = 10.0,
                 seed: int = 42):
        self.num_particles = num_particles
        self.dimension = dimension
        self.max_evals = max_evals
        self.w = w
        self.c1 = c1
        self.c2 = c2
        self.v_max = v_max
        self.seed = seed


class Particle:
    def __init__(self, position: List[float], velocity: List[float]):
        self.position = list(position)
        self.velocity = list(velocity)
        self.current_cost = float("inf")
        self.is_feasible = False
        self.details: Optional[dict] = None

        # Personal Best (pbest)
        self.pbest_position = list(position)
        self.pbest_cost = float("inf")
        self.pbest_feasible = False
        self.pbest_details: Optional[dict] = None


class PSOOptimizer:
    def __init__(self, evaluator: TrafficFitnessEvaluator, config: PSOConfig):
        self.evaluator = evaluator
        self.config = config
        self.rng = random.Random(config.seed)

        self.swarm: List[Particle] = []

        # Global Best (gbest)
        self.gbest_position: Optional[List[float]] = None
        self.gbest_cost: float = float("inf")
        self.gbest_details: Optional[dict] = None
        self.gbest_feasible: bool = False

        # Best overall (in case no feasible solution is found early on)
        self.best_overall_position: Optional[List[float]] = None
        self.best_overall_cost: float = float("inf")

        # History tracking for convergence curves
        self.history_evals: List[int] = []
        self.history_best_cost: List[float] = []

    def _sample_random_position(self) -> List[float]:
        """Uniform sampling within [evaluator.g_min, evaluator.g_max]^D."""
        g_min, g_max = self.evaluator.g_min, self.evaluator.g_max
        return [round(self.rng.uniform(g_min, g_max), 1) for _ in range(self.config.dimension)]

    def _sample_random_velocity(self) -> List[float]:
        """Initial velocity within [-v_max, v_max]^D."""
        v_max = self.config.v_max
        return [round(self.rng.uniform(-v_max, v_max), 2) for _ in range(self.config.dimension)]

    def _update_global_best(self, particle: Particle, res: dict):
        cost = res["objective_cost_J"]
        pos = list(particle.position)

        # Track best overall
        if cost < self.best_overall_cost:
            self.best_overall_cost = cost
            self.best_overall_position = pos

        # Priority to feasible solutions
        if res["is_feasible"]:
            if not self.gbest_feasible or cost < self.gbest_cost:
                self.gbest_cost = cost
                self.gbest_position = pos
                self.gbest_details = dict(res)
                self.gbest_feasible = True
        elif not self.gbest_feasible:
            # Fallback if no feasible exists yet
            if cost < self.gbest_cost:
                self.gbest_cost = cost
                self.gbest_position = pos
                self.gbest_details = dict(res)

    def _update_personal_best(self, particle: Particle, res: dict):
        cost = res["objective_cost_J"]
        is_feas = res["is_feasible"]

        # Feasibility-priority rule for pbest
        if is_feas:
            if not particle.pbest_feasible or cost < particle.pbest_cost:
                particle.pbest_cost = cost
                particle.pbest_position = list(particle.position)
                particle.pbest_details = dict(res)
                particle.pbest_feasible = True
        elif not particle.pbest_feasible:
            if cost < particle.pbest_cost:
                particle.pbest_cost = cost
                particle.pbest_position = list(particle.position)
                particle.pbest_details = dict(res)

    def initialize_swarm(self):
        """Initializes all particles and evaluates initial positions."""
        self.swarm = []
        self.gbest_position = None
        self.gbest_cost = float("inf")
        self.gbest_details = None
        self.gbest_feasible = False

        for _ in range(self.config.num_particles):
            if self.evaluator.eval_count >= self.config.max_evals:
                break
            pos = self._sample_random_position()
            vel = self._sample_random_velocity()
            particle = Particle(pos, vel)

            res = self.evaluator.evaluate(pos)
            particle.current_cost = res["objective_cost_J"]
            particle.is_feasible = res["is_feasible"]
            particle.details = dict(res)

            self._update_personal_best(particle, res)
            self._update_global_best(particle, res)

            self.swarm.append(particle)
            self.history_evals.append(self.evaluator.eval_count)
            self.history_best_cost.append(self.gbest_cost if self.gbest_feasible else self.best_overall_cost)

    def step(self):
        """Executes one iteration of velocity and position updates for the swarm."""
        w = self.config.w
        c1 = self.config.c1
        c2 = self.config.c2
        v_max = self.config.v_max
        D = self.config.dimension

        guide_gbest = self.gbest_position if self.gbest_position is not None else self.best_overall_position

        for particle in self.swarm:
            if self.evaluator.eval_count >= self.config.max_evals:
                break

            # Velocity update
            for d in range(D):
                r1 = self.rng.random()
                r2 = self.rng.random()
                cog = c1 * r1 * (particle.pbest_position[d] - particle.position[d])
                soc = c2 * r2 * (guide_gbest[d] - particle.position[d])
                v_new = w * particle.velocity[d] + cog + soc

                # Velocity clamping
                v_new = max(-v_max, min(v_max, v_new))
                particle.velocity[d] = round(v_new, 2)

                # Position update & Boundary clamping
                x_new = particle.position[d] + particle.velocity[d]
                x_new = max(self.evaluator.g_min, min(self.evaluator.g_max, x_new))
                particle.position[d] = round(x_new, 1)

            # Evaluate new position
            res = self.evaluator.evaluate(particle.position)
            particle.current_cost = res["objective_cost_J"]
            particle.is_feasible = res["is_feasible"]
            particle.details = dict(res)

            self._update_personal_best(particle, res)
            self._update_global_best(particle, res)

            self.history_evals.append(self.evaluator.eval_count)
            self.history_best_cost.append(self.gbest_cost if self.gbest_feasible else self.best_overall_cost)

    def optimize(self) -> dict:
        """Runs the PSO optimization until the evaluation budget is exhausted."""
        start_t = time.perf_counter()
        self.initialize_swarm()

        iterations = 0
        while self.evaluator.eval_count < self.config.max_evals:
            iterations += 1
            self.step()

        runtime = round(time.perf_counter() - start_t, 3)

        effective_best_x = self.gbest_position if self.gbest_feasible else self.best_overall_position
        effective_best_cost = self.gbest_cost if self.gbest_feasible else self.best_overall_cost

        return {
            "method": "PSO",
            "num_particles": self.config.num_particles,
            "max_evals": self.config.max_evals,
            "seed": self.config.seed,
            "evaluations": self.evaluator.eval_count,
            "iterations_completed": iterations,
            "runtime_sec": runtime,
            "best_feasible_cost": effective_best_cost,
            "best_feasible_x": effective_best_x,
            "best_feasible_details": self.gbest_details,
            "is_feasible": self.gbest_feasible,
            "history_evals": self.history_evals,
            "history_best_cost": self.history_best_cost
        }

