"""
fitness.py
Mathematical Formulation, Objective Cost Function J(x), Selection Fitness F(x),
and Pre-Optimization 5-Case Fitness Audit grounded in Real 4K Drone Observations.

Supports 3 Complexity Levels:
  - 'easy'   : S1_SIANG_1200_REAL (Observed Real Drone 12:00 WIB, 3,220 veh/h, 60s <= C <= 180s)
  - 'medium' : S2_PAGI_1100_REAL  (Observed Real Drone 11:00 WIB, 3,812 veh/h, 60s <= C <= 180s)
  - 'hard'   : S3_SORE_1700_PROJECTED (MKJI 1.35x PM Peak ~5,146 veh/h + Strict Cycle C <= 120s)
"""

import math
from typing import Dict, List, Tuple
from headless_sim import FastIntersectionSimulator

# Bounds and Parameters (Standard MKJI 1997 / Dishub Urban Intersection)
G_MIN = 10.0       # minimum green duration per phase (seconds)
G_MAX = 60.0       # maximum green duration per phase (seconds)
YELLOW_TIME = 3.0  # transition yellow time per phase (seconds)
CYCLE_MIN = 60.0   # minimum cycle time C (seconds)
CYCLE_MAX = 180.0  # maximum cycle time C (seconds)

# Weights in J(x)
ALPHA_QUEUE = 2.0     # weight converting 1 vehicle queue to 2.0s equivalent waiting penalty
PENALTY_BOUND = 50.0  # quadratic penalty weight for out-of-bound green duration
PENALTY_CYCLE = 25.0  # quadratic penalty weight for cycle time violations


def calculate_cycle_time(x: List[float]) -> float:
    """Cycle time C = sum(g_i) + 4 * yellow_time"""
    return sum(x) + 4.0 * YELLOW_TIME


def check_feasibility(x: List[float]) -> Tuple[bool, List[str]]:
    """Checks whether candidate decision x satisfies standard MKJI hard constraints."""
    violations = []
    for g, direction in zip(x, ["NORTH", "EAST", "SOUTH", "WEST"]):
        if g < G_MIN:
            violations.append(f"{direction} green {g:.1f}s < G_MIN ({G_MIN}s)")
        elif g > G_MAX:
            violations.append(f"{direction} green {g:.1f}s > G_MAX ({G_MAX}s)")

    c = calculate_cycle_time(x)
    if c < CYCLE_MIN:
        violations.append(f"Cycle time {c:.1f}s < CYCLE_MIN ({CYCLE_MIN}s)")
    elif c > CYCLE_MAX:
        violations.append(f"Cycle time {c:.1f}s > CYCLE_MAX ({CYCLE_MAX}s)")

    return (len(violations) == 0), violations


def compute_hard_penalty(x: List[float]) -> float:
    """Quadratic penalty for standard MKJI constraint violations."""
    pen = 0.0
    for g in x:
        if g < G_MIN:
            pen += PENALTY_BOUND * ((G_MIN - g) ** 2)
        elif g > G_MAX:
            pen += PENALTY_BOUND * ((g - G_MAX) ** 2)

    c = calculate_cycle_time(x)
    if c < CYCLE_MIN:
        pen += PENALTY_CYCLE * ((CYCLE_MIN - c) ** 2)
    elif c > CYCLE_MAX:
        pen += PENALTY_CYCLE * ((c - CYCLE_MAX) ** 2)

    return pen


class TrafficFitnessEvaluator:
    """
    Evaluator for traffic light timing x = [g_N, g_E, g_S, g_W] calibrated on real drone data.
    """

    def __init__(self, complexity: str = "medium", horizon_sec: float = 275.0, eval_seed: int = 42,
                 scenario_name: str = None, complexity_level: str = None):
        comp = complexity_level if complexity_level is not None else complexity
        self.complexity = comp.lower() if comp else "medium"
        self.horizon_sec = float(horizon_sec)
        self.eval_seed = eval_seed
        self.eval_count = 0

        if scenario_name is not None:
            self.scenario_name = scenario_name
        elif self.complexity in ("easy", "siang", "siang_real"):
            self.scenario_name = "easy"
        elif self.complexity in ("hard", "sore", "sore_projected", "surge"):
            self.scenario_name = "hard"
        else:
            self.scenario_name = "medium"

        self.simulator = FastIntersectionSimulator(self.scenario_name, horizon_sec=self.horizon_sec)

    def evaluate(self, x: List[float]) -> dict:
        """Evaluates solution x and returns objective cost J(x), feasibility, and metrics."""
        self.eval_count += 1
        x_clean = [float(v) for v in x]
        is_feasible, violations = check_feasibility(x_clean)
        penalty = compute_hard_penalty(x_clean)

        # Level 3 (Hard): enforce strict anti-gridlock cycle limit C <= 120.0s
        if self.complexity == "hard":
            c_val = calculate_cycle_time(x_clean)
            if c_val > 120.0:
                strict_pen = 50.0 * ((c_val - 120.0) ** 2)
                penalty += strict_pen
                is_feasible = False
                violations.append(f"Cycle time {c_val:.1f}s > Strict limit (120.0s)")

        sim_res = self.simulator.run_simulation(x_clean, seed=self.eval_seed)
        avg_wait = sim_res["avg_wait_time_sec"]
        avg_queue = sim_res["avg_queue_veh"]

        j_cost = avg_wait + ALPHA_QUEUE * avg_queue + penalty
        f_fitness = 1.0 / (1.0 + max(0.0, j_cost))

        return {
            "x": x_clean,
            "complexity": self.complexity,
            "cycle_time": sim_res["cycle_time"],
            "avg_wait_sec": avg_wait,
            "avg_queue_veh": avg_queue,
            "avg_queue_per_direction": sim_res["avg_queue_per_direction"],
            "avg_wait_per_direction": sim_res["avg_wait_per_direction"],
            "penalty": round(penalty, 2),
            "objective_cost_J": round(j_cost, 4),
            "selection_fitness_F": round(f_fitness, 6),
            "is_feasible": is_feasible,
            "violations": violations,
            "total_passed": sim_res["total_passed"],
            "total_arrivals": sim_res["total_arrivals"],
            "throughput_ratio": sim_res["throughput_ratio"],
        }


def compute_selection_probabilities(fitness_values: List[float]) -> List[float]:
    total_f = sum(fitness_values)
    if total_f <= 0.0 or math.isnan(total_f):
        n = len(fitness_values)
        return [1.0 / n] * n
    probs = [f / total_f for f in fitness_values]
    s_probs = sum(probs)
    return [p / s_probs for p in probs]


# ─── Pre-Optimization 5-Case Fitness Audit (Calibrated to Real Drone Intersection) ─
FITNESS_AUDIT_CASES = [
    {
        "id": "CASE-1",
        "name": "Eksisting Riil Drone (C=115.1s)",
        "x": [16.5, 43.0, 11.7, 31.9],
        "expected_trait": "Layak, siklus panjang (tundaan Barat/Selatan tinggi)",
        "expected_rank": 2,
    },
    {
        "id": "CASE-2",
        "name": "Peningkatan Masuk Akal (Prioritas Timur)",
        "x": [13.0, 26.0, 10.0, 12.0],
        "expected_trait": "Layak, siklus responsif memprioritaskan arteri Timur & kolektor Utara",
        "expected_rank": 1,
    },
    {
        "id": "CASE-3",
        "name": "Keputusan Buruk (Terbalik: Selatan 48s)",
        "x": [12.0, 10.0, 48.0, 12.0],
        "expected_trait": "Layak tapi memacetkan arteri Timur (2.091 veh/h) demi Selatan sepi",
        "expected_rank": 3,
    },
    {
        "id": "CASE-4",
        "name": "Kasus Batas (C=52s < 60s)",
        "x": [10.0, 10.0, 10.0, 10.0],
        "expected_trait": "Melanggar batas siklus minimum C < 60s, terkena penalti",
        "expected_rank": 4,
    },
    {
        "id": "CASE-5",
        "name": "Kasus Tidak Layak (Violasi Bounds)",
        "x": [5.0, 70.0, 5.0, 75.0],
        "expected_trait": "Melanggar batas bawah (5s < 10s) & atas (70-75s > 60s), penalti masif",
        "expected_rank": 5,
    },
]


def run_fitness_audit(complexity: str = "medium") -> List[dict]:
    evaluator = TrafficFitnessEvaluator(complexity=complexity, horizon_sec=275.0, eval_seed=42)
    audit_results = []
    for c in FITNESS_AUDIT_CASES:
        res = evaluator.evaluate(c["x"])
        audit_results.append({
            "case_id": c["id"],
            "name": c["name"],
            "x": c["x"],
            "cycle_time": res["cycle_time"],
            "avg_wait_sec": res["avg_wait_sec"],
            "avg_queue_veh": res["avg_queue_veh"],
            "penalty": res["penalty"],
            "cost_J": res["objective_cost_J"],
            "fitness_F": res["selection_fitness_F"],
            "is_feasible": res["is_feasible"],
            "violations": res["violations"],
            "expected_rank": c["expected_rank"],
        })
    audit_results.sort(key=lambda r: r["cost_J"])
    for rank, r in enumerate(audit_results, start=1):
        r["computed_rank"] = rank
        r["rank_match"] = (r["computed_rank"] == r["expected_rank"])
    return audit_results


if __name__ == "__main__":
    print("=== RUNNING PRE-OPTIMIZATION FITNESS AUDIT ON REAL DRONE DATA (MEDIUM / PAGI 11:00) ===")
    results = run_fitness_audit(complexity="medium")
    print(f"{'Rank':<5} {'Case ID':<8} {'Name':<40} {'Cycle':<6} {'Wait(s)':<8} {'Queue':<7} {'Pen':<8} {'J(x)':<10} {'Feas':<5} {'Match'}")
    print("-" * 115)
    for r in results:
        feas_str = "YES" if r["is_feasible"] else "NO"
        match_str = "OK" if r["rank_match"] else f"MISMATCH(Exp:{r['expected_rank']})"
        print(f"{r['computed_rank']:<5} {r['case_id']:<8} {r['name']:<40} {r['cycle_time']:<6.1f} "
              f"{r['avg_wait_sec']:<8.2f} {r['avg_queue_veh']:<7.2f} {r['penalty']:<8.1f} {r['cost_J']:<10.4f} {feas_str:<5} {match_str}")
