"""
fitness.py
Mathematical Formulation, Objective Cost Function J(x), Selection Fitness F(x),
and Pre-Optimization 5-Case Fitness Audit grounded in Real 4K Drone Observations.

Supports 3 Complexity Levels:
  - 'easy'   : S1_SIANG_1200_REAL (Observed Real Drone 12:00 WIB, 3,220 veh/h, 60s <= C <= 180s)
  - 'medium' : S2_PAGI_1100_REAL  (Observed Real Drone 11:00 WIB, 3,812 veh/h, 60s <= C <= 180s)
  - 'hard'   : S3_SORE_1700_PROJECTED (Parametric 1.35x PM Peak Surge ~5,146 veh/h + Strict Cycle C <= 120s)
"""

import math
from typing import Dict, List, Optional, Tuple
from headless_sim import (
    FastIntersectionSimulator,
    DEFAULT_YELLOW_TIME,
    DEFAULT_ALL_RED_TIME,
    DEFAULT_STARTUP_LOST_TIME,
    DEFAULT_END_GAIN_TIME,
)

# Bounds and Parameters (MKJI 1997 / Measured Crosswalk Width We = 10.4-13.4 m -> >= 10 s pedestrian clearance)
G_MIN = 10.0       # minimum green duration per phase (seconds)
G_MAX = 60.0       # maximum green duration per phase (seconds)
YELLOW_TIME = DEFAULT_YELLOW_TIME
ALL_RED_TIME = DEFAULT_ALL_RED_TIME
STARTUP_LOST_TIME = DEFAULT_STARTUP_LOST_TIME
END_GAIN_TIME = DEFAULT_END_GAIN_TIME
INTERGREEN_PER_PHASE = YELLOW_TIME + ALL_RED_TIME  # 4.0s/phase -> 16.0s/cycle
CYCLE_MIN = 60.0   # minimum cycle time C (seconds)
CYCLE_MAX = 180.0  # maximum cycle time C (seconds)

# Dimensionally Uniform Equity-Penalized Delay Weight (pure seconds: W_avg + ALPHA_EQ * max_arm_W)
ALPHA_EQ = 0.50
ALPHA_QUEUE = 2.0     # legacy queue equivalent weight (retained strictly for sensitivity comparison)
PENALTY_BOUND = 50.0  # quadratic penalty weight for out-of-bound green duration
PENALTY_CYCLE = 25.0  # quadratic penalty weight for cycle time violations


def calculate_cycle_time(x: List[float], yellow_t: float = YELLOW_TIME, all_red_t: float = ALL_RED_TIME) -> float:
    """Cycle time C = sum(g_i) + 4 * (yellow_time + all_red_time)"""
    return sum(x) + 4.0 * (yellow_t + all_red_t)


def check_feasibility(x: List[float], g_min: float = G_MIN, g_max: float = G_MAX,
                      cycle_max: float = CYCLE_MAX) -> Tuple[bool, List[str]]:
    """Checks whether candidate decision x satisfies physical & pedestrian constraints."""
    violations = []
    for g, direction in zip(x, ["NORTH", "EAST", "SOUTH", "WEST"]):
        if g < g_min:
            violations.append(f"{direction} green {g:.1f}s < G_MIN ({g_min}s)")
        elif g > g_max:
            violations.append(f"{direction} green {g:.1f}s > G_MAX ({g_max}s)")

    c = calculate_cycle_time(x)
    if c < CYCLE_MIN:
        violations.append(f"Cycle time {c:.1f}s < CYCLE_MIN ({CYCLE_MIN}s)")
    elif c > cycle_max:
        violations.append(f"Cycle time {c:.1f}s > CYCLE_MAX ({cycle_max}s)")

    return (len(violations) == 0), violations


def compute_hard_penalty(x: List[float], g_min: float = G_MIN, g_max: float = G_MAX,
                         cycle_max: float = CYCLE_MAX) -> float:
    """Quadratic penalty for bound and cycle-length violations."""
    pen = 0.0
    for g in x:
        if g < g_min:
            pen += PENALTY_BOUND * ((g_min - g) ** 2)
        elif g > g_max:
            pen += PENALTY_BOUND * ((g - g_max) ** 2)

    c = calculate_cycle_time(x)
    if c < CYCLE_MIN:
        pen += PENALTY_CYCLE * ((CYCLE_MIN - c) ** 2)
    elif c > cycle_max:
        pen += PENALTY_CYCLE * ((c - cycle_max) ** 2)

    return pen


class TrafficFitnessEvaluator:
    """
    Evaluator for traffic light timing x = [g_N, g_E, g_S, g_W] using the Drone-Calibrated Simulator.
    Computes dimensionally pure Equity-Penalized Delay J(x) = W_avg + alpha_eq * max_d(W_d) + P(x).
    """

    def __init__(
        self,
        complexity: str = "medium",
        horizon_sec: float = 275.0,
        dt: float = 0.5,
        eval_seed: int = 42,
        eval_seeds: Optional[List[int]] = None,
        scenario_name: str = None,
        complexity_level: str = None,
        alpha_eq: float = ALPHA_EQ,
        objective_mode: str = "equity_delay",
        g_min: float = G_MIN,
        g_max: float = G_MAX,
        sat_scale: float = 1.0,
        headway_s: Optional[float] = None,
        all_red_t: float = ALL_RED_TIME,
        startup_lost_t: float = STARTUP_LOST_TIME,
        end_gain_t: float = END_GAIN_TIME,
        ltor_bypass_frac: Optional[dict] = None,
        arrival_mode: str = "cyclostationary",
        demand_scale: float = 1.0,
        cycle_max_override: Optional[float] = None,
    ):
        comp = complexity_level if complexity_level is not None else complexity
        self.complexity = comp.lower() if comp else "medium"
        self.horizon_sec = float(horizon_sec)
        self.dt = float(dt)
        self.eval_seeds = list(eval_seeds) if eval_seeds is not None else [int(eval_seed)]
        self.eval_seed = self.eval_seeds[0]
        self.eval_count = 0
        self.sim_call_count = 0
        self.alpha_eq = float(alpha_eq)
        self.objective_mode = objective_mode
        self.g_min = float(g_min)
        self.g_max = float(g_max)
        if cycle_max_override is not None:
            self.cycle_max = float(cycle_max_override)
        else:
            self.cycle_max = 120.0 if self.complexity == "hard" else CYCLE_MAX

        if scenario_name is not None:
            self.scenario_name = scenario_name
        elif self.complexity in ("easy", "siang", "siang_real"):
            self.scenario_name = "easy"
        elif self.complexity in ("hard", "sore", "sore_projected", "surge"):
            self.scenario_name = "hard"
        else:
            self.scenario_name = "medium"

        self.simulator = FastIntersectionSimulator(
            self.scenario_name,
            horizon_sec=self.horizon_sec,
            dt=self.dt,
            headway_s=headway_s,
            sat_scale=sat_scale,
            all_red_t=all_red_t,
            startup_lost_t=startup_lost_t,
            end_gain_t=end_gain_t,
            ltor_bypass_frac=ltor_bypass_frac,
            arrival_mode=arrival_mode,
            demand_scale=demand_scale,
        )

    def _score_single_sim(self, sim_res: dict, penalty: float) -> float:
        if self.objective_mode == "legacy_w2q":
            return sim_res["avg_wait_time_sec"] + ALPHA_QUEUE * sim_res["avg_queue_veh"] + penalty
        if self.objective_mode == "mean_wait_only":
            return sim_res["avg_wait_time_sec"] + penalty
        return sim_res["avg_wait_time_sec"] + self.alpha_eq * sim_res["max_arm_wait_sec"] + penalty

    def evaluate(self, x: List[float]) -> dict:
        """Evaluates solution x over configured CRN training seed(s) and returns mean cost & metrics."""
        self.eval_count += 1
        x_clean = [float(v) for v in x]
        is_feasible, violations = check_feasibility(x_clean, g_min=self.g_min, g_max=self.g_max, cycle_max=self.cycle_max)
        penalty = compute_hard_penalty(x_clean, g_min=self.g_min, g_max=self.g_max, cycle_max=self.cycle_max)

        sim_runs = []
        for sd in self.eval_seeds:
            self.sim_call_count += 1
            sim_runs.append(self.simulator.run_simulation(x_clean, seed=sd))

        k = float(len(sim_runs))
        avg_wait = sum(r["avg_wait_time_sec"] for r in sim_runs) / k
        max_arm_wait = sum(r["max_arm_wait_sec"] for r in sim_runs) / k
        avg_queue = sum(r["avg_queue_veh"] for r in sim_runs) / k
        max_queue = sum(r["max_queue_length_veh"] for r in sim_runs) / k
        total_arr = sum(r["total_arrivals"] for r in sim_runs) / k
        total_pass = sum(r["total_passed"] for r in sim_runs) / k
        throughput = sum(r["throughput_ratio"] for r in sim_runs) / k

        avg_q_dir = {
            d: round(sum(r["avg_queue_per_direction"][d] for r in sim_runs) / k, 2)
            for d in ["NORTH", "EAST", "SOUTH", "WEST"]
        }
        avg_w_dir = {
            d: round(sum(r["avg_wait_per_direction"][d] for r in sim_runs) / k, 2)
            for d in ["NORTH", "EAST", "SOUTH", "WEST"]
        }

        if self.objective_mode == "legacy_w2q":
            j_cost = avg_wait + ALPHA_QUEUE * avg_queue + penalty
        elif self.objective_mode == "mean_wait_only":
            j_cost = avg_wait + penalty
        else:
            j_cost = avg_wait + self.alpha_eq * max_arm_wait + penalty

        f_fitness = 1.0 / (1.0 + max(0.0, j_cost))

        return {
            "x": x_clean,
            "complexity": self.complexity,
            "cycle_time": round(calculate_cycle_time(x_clean, self.simulator.yellow_t, self.simulator.all_red_t), 2),
            "avg_wait_sec": round(avg_wait, 3),
            "max_arm_wait_sec": round(max_arm_wait, 3),
            "avg_queue_veh": round(avg_queue, 3),
            "max_queue_veh": round(max_queue, 2),
            "avg_queue_per_direction": avg_q_dir,
            "avg_wait_per_direction": avg_w_dir,
            "penalty": round(penalty, 2),
            "objective_cost_J": round(j_cost, 4),
            "selection_fitness_F": round(f_fitness, 6),
            "is_feasible": is_feasible,
            "violations": violations,
            "total_passed": round(total_pass, 1),
            "total_arrivals": round(total_arr, 1),
            "throughput_ratio": round(throughput, 4),
        }

    def evaluate_out_of_sample(self, x: List[float], test_seeds: List[int]) -> dict:
        """Evaluates fixed plan x strictly out-of-sample over unseen test seeds without incrementing eval_count."""
        x_clean = [float(v) for v in x]
        is_feasible, violations = check_feasibility(x_clean, g_min=self.g_min, g_max=self.g_max, cycle_max=self.cycle_max)
        penalty = compute_hard_penalty(x_clean, g_min=self.g_min, g_max=self.g_max, cycle_max=self.cycle_max)

        j_vals, w_vals, maw_vals, q_vals, pk_vals = [], [], [], [], []
        for sd in test_seeds:
            r = self.simulator.run_simulation(x_clean, seed=sd)
            j_vals.append(self._score_single_sim(r, penalty))
            w_vals.append(r["avg_wait_time_sec"])
            maw_vals.append(r["max_arm_wait_sec"])
            q_vals.append(r["avg_queue_veh"])
            pk_vals.append(r["max_queue_length_veh"])

        n = len(j_vals)
        mean_j = sum(j_vals) / n
        sd_j = math.sqrt(sum((v - mean_j) ** 2 for v in j_vals) / max(1, n - 1))
        sorted_j = sorted(j_vals)
        med_j = sorted_j[n // 2] if n % 2 == 1 else 0.5 * (sorted_j[n // 2 - 1] + sorted_j[n // 2])
        q25, q75 = sorted_j[n // 4], sorted_j[(3 * n) // 4]
        return {
            "x": x_clean,
            "is_feasible": is_feasible,
            "n_test_seeds": n,
            "oos_mean_J": round(mean_j, 4),
            "oos_sd_J": round(sd_j, 4),
            "oos_median_J": round(med_j, 4),
            "oos_iqr_J": round(q75 - q25, 4),
            "oos_mean_W": round(sum(w_vals) / n, 3),
            "oos_mean_max_arm_W": round(sum(maw_vals) / n, 3),
            "oos_mean_Q": round(sum(q_vals) / n, 3),
            "oos_mean_Q_peak": round(sum(pk_vals) / n, 2),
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
        "name": "Eksisting Riil Drone (C=115.1s, AR=1s)",
        "x": [15.88, 41.32, 11.28, 30.62],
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
        "name": "Kasus Batas (C=56s < 60s)",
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


def run_fitness_audit(complexity: str = "medium", eval_seeds: Optional[List[int]] = None) -> List[dict]:
    seeds_use = eval_seeds if eval_seeds is not None else [42, 43, 44, 45, 46]
    evaluator = TrafficFitnessEvaluator(complexity=complexity, horizon_sec=275.0, eval_seeds=seeds_use)
    audit_results = []
    for c in FITNESS_AUDIT_CASES:
        res = evaluator.evaluate(c["x"])
        audit_results.append({
            "case_id": c["id"],
            "name": c["name"],
            "x": c["x"],
            "cycle_time": res["cycle_time"],
            "avg_wait_sec": res["avg_wait_sec"],
            "max_arm_wait_sec": res["max_arm_wait_sec"],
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
    print("=== RUNNING PRE-OPTIMIZATION FITNESS AUDIT ON REAL DRONE DATA (MEDIUM / PAGI 11:00, T=275s, dt=0.5s, R=5 CRN) ===")
    results = run_fitness_audit(complexity="medium")
    print(f"{'Rank':<5} {'Case ID':<8} {'Name':<38} {'C':<6} {'W_avg':<7} {'W_max':<7} {'Q_avg':<7} {'Pen':<8} {'J_eq':<10} {'Feas':<5} {'Match'}")
    print("-" * 120)
    for r in results:
        feas_str = "YES" if r["is_feasible"] else "NO"
        match_str = "OK" if r["rank_match"] else f"MISMATCH(Exp:{r['expected_rank']})"
        print(f"{r['computed_rank']:<5} {r['case_id']:<8} {r['name']:<38} {r['cycle_time']:<6.1f} "
              f"{r['avg_wait_sec']:<7.2f} {r['max_arm_wait_sec']:<7.2f} {r['avg_queue_veh']:<7.2f} {r['penalty']:<8.1f} {r['cost_J']:<10.4f} {feas_str:<5} {match_str}")
