"""
de_ga_optimizers.py
Standard Engineering & Evolutionary Benchmarks for Fair Comparative Evaluation:
  1. compute_webster_optimal_plan: Exact Webster (1958) / MKJI (1997) analytical signal timing (L=20s)
  2. run_random_search_benchmark: Pure uniform random search under identical eval_budget=3,000
  3. DEOptimizer: Classic Differential Evolution (DE/rand/1/bin, N=30, F=0.5, CR=0.9)
  4. GAOptimizer: Real-Coded Genetic Algorithm (SBX crossover + Polynomial mutation + Elitism, N=30)
"""

import random
import time
from typing import Dict, List, Optional
from fitness import (
    TrafficFitnessEvaluator, G_MIN, G_MAX, YELLOW_TIME, ALL_RED_TIME,
    STARTUP_LOST_TIME, END_GAIN_TIME, INTERGREEN_PER_PHASE, CYCLE_MIN, calculate_cycle_time
)
from headless_sim import LANES_COUNT, LTOR_BYPASS_FRAC, DIRECTIONS, EMPIRICAL_MIXED_HEADWAY


def compute_webster_optimal_plan(evaluator: TrafficFitnessEvaluator, clamp_cycle: bool = True) -> dict:
    """
    Computes the analytical Webster (1958) / MKJI (1997) minimum-delay signal timing plan:
      y_d = (lambda_d * (1 - ltor_d)) / s_d,  where s_d = lanes_d / headway_s
      Y = sum(y_d)
      C_web = (1.5 * L + 5) / (1 - Y), clamped to [CYCLE_MIN, cycle_max]
      G_d = max(G_MIN, (C_web - L) * (y_d / Y) + (STARTUP_LOST - END_GAIN)), adjusted for G_MIN clamping.
    """
    start_t = time.perf_counter()
    sim = evaluator.simulator
    headway = sim.headway_s
    ltor = sim.ltor_bypass
    intergreen_total = 4.0 * (sim.yellow_t + sim.all_red_t)
    l_lost = 4.0 * max(0.0, sim.yellow_t + sim.all_red_t + sim.startup_lost_t - min(sim.end_gain_t, sim.yellow_t))
    net_startup = sim.startup_lost_t - min(sim.end_gain_t, sim.yellow_t)

    y_vals = {}
    for d in DIRECTIONS:
        lam_eff = (1.0 / max(0.25, sim.arrival_intervals[d])) * (1.0 - ltor[d])
        s_cap = sim.sat_rates_vps[d]
        y_vals[d] = lam_eff / s_cap

    Y_tot = sum(y_vals.values())
    c_raw = (1.5 * l_lost + 5.0) / max(0.05, 1.0 - Y_tot)
    if clamp_cycle:
        c_target = max(CYCLE_MIN, min(evaluator.cycle_max, c_raw))
    else:
        c_target = max(CYCLE_MIN, min(4.0 * evaluator.g_max + intergreen_total, c_raw))
    eff_green_total = max(4.0 * (evaluator.g_min - net_startup), c_target - l_lost)

    # Standard constrained Webster / MKJI allocation:
    # 1. Start from proportional shares under c_target
    # 2. Enforce [g_min, g_max] bounds without starving critical approaches
    total_display_green = c_target - intergreen_total
    fixed = {
        d: round(max(evaluator.g_min, min(evaluator.g_max, total_display_green * (y_vals[d] / Y_tot))), 1)
        for d in DIRECTIONS
    }
    cyc_after = sum(fixed.values()) + intergreen_total
    if clamp_cycle and cyc_after > evaluator.cycle_max:
        # Iteratively shed excess from ALL legs above g_min (including legs at g_max!)
        for _ in range(10):
            cur_cyc = sum(fixed.values()) + intergreen_total
            if cur_cyc <= evaluator.cycle_max + 1e-9:
                break
            excess = cur_cyc - evaluator.cycle_max
            flex = [d for d in DIRECTIONS if fixed[d] > evaluator.g_min + 1e-6]
            flex_headroom = sum(fixed[d] - evaluator.g_min for d in flex)
            if flex_headroom <= 1e-9 or not flex:
                break
            ratio = min(1.0, excess / flex_headroom)
            for d in flex:
                fixed[d] = round(max(evaluator.g_min, fixed[d] - ratio * (fixed[d] - evaluator.g_min)), 1)
        # Remove any residual 0.1s rounding overshoot strictly
        while sum(fixed.values()) + intergreen_total > evaluator.cycle_max + 1e-9:
            flex = [d for d in DIRECTIONS if fixed[d] > evaluator.g_min + 0.05]
            if not flex:
                break
            top_d = max(flex, key=lambda d: fixed[d])
            fixed[top_d] = round(fixed[top_d] - 0.1, 1)

    x_web = [round(fixed[d], 1) for d in DIRECTIONS]
    # Guarantee feasible cycle >= CYCLE_MIN after rounding
    cyc_w = calculate_cycle_time(x_web, sim.yellow_t, sim.all_red_t)
    if cyc_w < CYCLE_MIN:
        x_web[1] = round(x_web[1] + (CYCLE_MIN - cyc_w), 1)

    res = evaluator.evaluate(x_web)
    runtime = round(time.perf_counter() - start_t, 4)
    return {
        "method": "Webster_Optimal",
        "Y_flow_ratio": round(Y_tot, 4),
        "C_web_unclamped": round(c_raw, 2),
        "best_feasible_x": x_web,
        "best_feasible_cost": res["objective_cost_J"],
        "best_feasible_details": res,
        "is_feasible": res["is_feasible"],
        "evaluations": 1,
        "runtime_sec": runtime,
    }


def run_random_search_benchmark(evaluator: TrafficFitnessEvaluator, max_evals: int = 3000, seed: int = 42) -> dict:
    """Uniform random search across [G_MIN, G_MAX]^4 under identical evaluation budget."""
    rng = random.Random(seed)
    start_t = time.perf_counter()
    best_cost = float("inf")
    best_x = None
    best_details = None
    best_feasible = False
    history_evals = []
    history_best_cost = []

    for _ in range(max_evals):
        x = [round(rng.uniform(evaluator.g_min, evaluator.g_max), 1) for _ in range(4)]
        res = evaluator.evaluate(x)
        cost = res["objective_cost_J"]
        feas = res["is_feasible"]
        if (feas and not best_feasible) or (feas == best_feasible and cost < best_cost):
            best_cost = cost
            best_x = list(x)
            best_details = dict(res)
            best_feasible = feas
        history_evals.append(evaluator.eval_count)
        history_best_cost.append(best_cost)

    return {
        "method": "RandomSearch",
        "population_size": 1,
        "max_evals": max_evals,
        "seed": seed,
        "evaluations": evaluator.eval_count,
        "runtime_sec": round(time.perf_counter() - start_t, 3),
        "best_feasible_cost": best_cost,
        "best_feasible_x": best_x,
        "best_feasible_details": best_details,
        "is_feasible": best_feasible,
        "history_evals": history_evals,
        "history_best_cost": history_best_cost,
    }


class DEOptimizer:
    """Standard Differential Evolution (DE/rand/1/bin) matched at N=30 and budget=max_evals."""

    def __init__(self, evaluator: TrafficFitnessEvaluator, population_size: int = 30,
                 F: float = 0.5, CR: float = 0.9, max_evals: int = 3000, seed: int = 42):
        self.evaluator = evaluator
        self.N = population_size
        self.D = 4
        self.F = F
        self.CR = CR
        self.max_evals = max_evals
        self.rng = random.Random(seed)
        self.seed = seed

    def _is_better(self, c1, f1, c2, f2) -> bool:
        if f1 and not f2:
            return True
        if f2 and not f1:
            return False
        return c1 < c2

    def optimize(self) -> dict:
        start_t = time.perf_counter()
        pop = []
        costs = []
        feas_list = []
        details = []
        best_idx = 0
        history_evals = []
        history_best_cost = []

        for i in range(self.N):
            if self.evaluator.eval_count >= self.max_evals:
                break
            x = [round(self.rng.uniform(self.evaluator.g_min, self.evaluator.g_max), 1) for _ in range(self.D)]
            res = self.evaluator.evaluate(x)
            pop.append(x)
            costs.append(res["objective_cost_J"])
            feas_list.append(res["is_feasible"])
            details.append(res)
            if i > 0 and self._is_better(costs[i], feas_list[i], costs[best_idx], feas_list[best_idx]):
                best_idx = i
            history_evals.append(self.evaluator.eval_count)
            history_best_cost.append(costs[best_idx])

        while self.evaluator.eval_count < self.max_evals:
            for i in range(len(pop)):
                if self.evaluator.eval_count >= self.max_evals:
                    break
                idxs = [k for k in range(len(pop)) if k != i]
                a, b, c = self.rng.sample(idxs, 3)
                j_rand = self.rng.randrange(self.D)
                trial = []
                for j in range(self.D):
                    if self.rng.random() < self.CR or j == j_rand:
                        val = pop[a][j] + self.F * (pop[b][j] - pop[c][j])
                        val = max(self.evaluator.g_min, min(self.evaluator.g_max, val))
                        trial.append(round(val, 1))
                    else:
                        trial.append(pop[i][j])
                res = self.evaluator.evaluate(trial)
                tc = res["objective_cost_J"]
                tf = res["is_feasible"]
                if self._is_better(tc, tf, costs[i], feas_list[i]) or (tf == feas_list[i] and tc == costs[i]):
                    pop[i] = trial
                    costs[i] = tc
                    feas_list[i] = tf
                    details[i] = res
                    if self._is_better(tc, tf, costs[best_idx], feas_list[best_idx]):
                        best_idx = i
                history_evals.append(self.evaluator.eval_count)
                history_best_cost.append(costs[best_idx])

        return {
            "method": "DE",
            "population_size": self.N,
            "max_evals": self.max_evals,
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "runtime_sec": round(time.perf_counter() - start_t, 3),
            "best_feasible_cost": costs[best_idx],
            "best_feasible_x": list(pop[best_idx]),
            "best_feasible_details": dict(details[best_idx]),
            "is_feasible": feas_list[best_idx],
            "history_evals": history_evals,
            "history_best_cost": history_best_cost,
        }


class GAOptimizer:
    """Real-Coded Genetic Algorithm (Tournament + SBX Crossover + Polynomial Mutation + 2-Elitism)."""

    def __init__(self, evaluator: TrafficFitnessEvaluator, population_size: int = 30,
                 pc: float = 0.9, pm: float = 0.25, eta_c: float = 15.0, eta_m: float = 20.0,
                 max_evals: int = 3000, seed: int = 42):
        self.evaluator = evaluator
        self.N = population_size
        self.D = 4
        self.pc = pc
        self.pm = pm
        self.eta_c = eta_c
        self.eta_m = eta_m
        self.max_evals = max_evals
        self.rng = random.Random(seed)
        self.seed = seed

    def _sbx(self, p1: List[float], p2: List[float]):
        if self.rng.random() > self.pc:
            return list(p1), list(p2)
        c1, c2 = list(p1), list(p2)
        for j in range(self.D):
            if self.rng.random() <= 0.5 and abs(p1[j] - p2[j]) > 1e-6:
                u = self.rng.random()
                beta = (2.0 * u) ** (1.0 / (self.eta_c + 1.0)) if u <= 0.5 else (1.0 / (2.0 * (1.0 - u))) ** (1.0 / (self.eta_c + 1.0))
                v1 = 0.5 * ((1.0 + beta) * p1[j] + (1.0 - beta) * p2[j])
                v2 = 0.5 * ((1.0 - beta) * p1[j] + (1.0 + beta) * p2[j])
                c1[j] = round(max(self.evaluator.g_min, min(self.evaluator.g_max, v1)), 1)
                c2[j] = round(max(self.evaluator.g_min, min(self.evaluator.g_max, v2)), 1)
        return c1, c2

    def _poly_mut(self, x: List[float]) -> List[float]:
        out = list(x)
        g_min, g_max = self.evaluator.g_min, self.evaluator.g_max
        span = g_max - g_min
        for j in range(self.D):
            if self.rng.random() < self.pm:
                u = self.rng.random()
                if u < 0.5:
                    delta = (2.0 * u) ** (1.0 / (self.eta_m + 1.0)) - 1.0
                else:
                    delta = 1.0 - (2.0 * (1.0 - u)) ** (1.0 / (self.eta_m + 1.0))
                out[j] = round(max(g_min, min(g_max, out[j] + delta * span)), 1)
        return out

    def _tourney(self, costs: List[float], feas: List[bool], k: int = 3) -> int:
        cand = self.rng.sample(range(len(costs)), min(k, len(costs)))
        best = cand[0]
        for idx in cand[1:]:
            if (feas[idx] and not feas[best]) or (feas[idx] == feas[best] and costs[idx] < costs[best]):
                best = idx
        return best

    def optimize(self) -> dict:
        start_t = time.perf_counter()
        pop, costs, feas_list, details = [], [], [], []
        best_x, best_cost, best_feas, best_det = None, float("inf"), False, None
        history_evals, history_best_cost = [], []

        def track_best(x, res):
            nonlocal best_x, best_cost, best_feas, best_det
            c, f = res["objective_cost_J"], res["is_feasible"]
            if best_x is None or (f and not best_feas) or (f == best_feas and c < best_cost):
                best_x, best_cost, best_feas, best_det = list(x), c, f, dict(res)

        for _ in range(self.N):
            if self.evaluator.eval_count >= self.max_evals:
                break
            x = [round(self.rng.uniform(self.evaluator.g_min, self.evaluator.g_max), 1) for _ in range(self.D)]
            res = self.evaluator.evaluate(x)
            pop.append(x); costs.append(res["objective_cost_J"]); feas_list.append(res["is_feasible"]); details.append(res)
            track_best(x, res)
            history_evals.append(self.evaluator.eval_count)
            history_best_cost.append(best_cost)

        while self.evaluator.eval_count < self.max_evals:
            # Preserve top 2 elite
            order = sorted(range(len(pop)), key=lambda idx: (0 if feas_list[idx] else 1, costs[idx]))
            next_pop = [list(pop[order[0]]), list(pop[order[1]])]
            next_costs = [costs[order[0]], costs[order[1]]]
            next_feas = [feas_list[order[0]], feas_list[order[1]]]
            next_det = [details[order[0]], details[order[1]]]

            while len(next_pop) < self.N and self.evaluator.eval_count < self.max_evals:
                p1 = pop[self._tourney(costs, feas_list)]
                p2 = pop[self._tourney(costs, feas_list)]
                c1, c2 = self._sbx(p1, p2)
                for child in (self._poly_mut(c1), self._poly_mut(c2)):
                    if len(next_pop) >= self.N or self.evaluator.eval_count >= self.max_evals:
                        break
                    res = self.evaluator.evaluate(child)
                    next_pop.append(child)
                    next_costs.append(res["objective_cost_J"])
                    next_feas.append(res["is_feasible"])
                    next_det.append(res)
                    track_best(child, res)
                    history_evals.append(self.evaluator.eval_count)
                    history_best_cost.append(best_cost)

            pop, costs, feas_list, details = next_pop, next_costs, next_feas, next_det

        return {
            "method": "GA",
            "population_size": self.N,
            "max_evals": self.max_evals,
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "runtime_sec": round(time.perf_counter() - start_t, 3),
            "best_feasible_cost": best_cost,
            "best_feasible_x": best_x,
            "best_feasible_details": best_det,
            "is_feasible": best_feas,
            "history_evals": history_evals,
            "history_best_cost": history_best_cost,
        }
