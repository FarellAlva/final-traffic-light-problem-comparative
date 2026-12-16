"""
experiments_v10/solvers_v10.py
Modular, config-driven, seeded v10 optimization library, analytical Webster extensions,
multi-objective (NSGA-II / MOPSO), CMA-ES, and extended-regime evaluators (E1-E6).

Strictly additive over frozen v9 (zero modifications to headless_sim.py / fitness.py / results/*).
"""

import csv
import math
import os
import random
import sys
import time
from collections import OrderedDict
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy import optimize, stats

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fitness import (
    ALPHA_EQ,
    CYCLE_MAX,
    CYCLE_MIN,
    G_MAX,
    G_MIN,
    PENALTY_BOUND,
    PENALTY_CYCLE,
    TrafficFitnessEvaluator,
    calculate_cycle_time,
    check_feasibility,
    compute_hard_penalty,
    compute_selection_probabilities,
)
from headless_sim import (
    DEFAULT_ALL_RED_TIME,
    DEFAULT_END_GAIN_TIME,
    DEFAULT_STARTUP_LOST_TIME,
    DEFAULT_WARMUP_SEC,
    DEFAULT_YELLOW_TIME,
    DIRECTIONS,
    LTOR_BYPASS_FRAC,
    MKJI_SAT_RATES_VPS,
    MORNING_CYCLO_PROFILES,
    REAL_PHASE_ORDER,
    UPSTREAM_CLOCK_C,
    UPSTREAM_CLOCK_G0,
    FastIntersectionSimulator,
)

# ─── Frozen v9 / v10 Disjoint Seed Partitions ─────────────────────────────────
VAL_SEEDS_50 = list(range(4000, 4050))
VAL_SEEDS_20 = list(range(4000, 4020))
TEST_SEEDS_100 = list(range(5000, 5100))
LONG_TEST_SEEDS_50 = list(range(6000, 6050))
MAX_WORKERS = min(14, max(1, (os.cpu_count() or 4) - 2))
REAL_EXISTING_GREEN = [15.88, 41.32, 11.28, 30.62]

# Dedicated v10 arrival cache for perturbed / multi-period sims (never touches v9 cache)
_V10_ARRIVAL_CACHE: OrderedDict = OrderedDict()
_V10_MAX_CACHE = 4096


def train_seeds_for_run(run_seed: int, r_reps: int = 5) -> List[int]:
    base = 700 + int(run_seed) * 10
    return [base + k for k in range(int(r_reps))]


# ─── Statistical Testing & Preregistered Classification ──────────────────────
def mean_ci95(arr: Sequence[float], n_boot: int = 2000, seed: int = 2026) -> Tuple[float, float, List[float]]:
    a = np.asarray(arr, dtype=float)
    m = float(a.mean()) if len(a) > 0 else float("nan")
    sd = float(a.std(ddof=1)) if len(a) > 1 else 0.0
    if len(a) <= 1 or sd == 0.0:
        return round(m, 4), round(sd, 4), [round(m, 4), round(m, 4)]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    bm = a[idx].mean(axis=1)
    lo, hi = np.percentile(bm, [2.5, 97.5])
    return round(m, 4), round(sd, 4), [round(float(lo), 4), round(float(hi), 4)]


def hl_ci95(diffs: Sequence[float], n_boot: int = 1500, seed: int = 2026) -> Tuple[float, List[float]]:
    d = np.asarray(diffs, dtype=float)
    n = len(d)
    if n == 0:
        return 0.0, [0.0, 0.0]
    iu = np.triu_indices(n)
    hl = float(np.median(0.5 * (d[iu[0]] + d[iu[1]])))
    if float(np.std(d)) < 1e-12:
        return round(hl, 4), [round(hl, 4), round(hl, 4)]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    sub = d[idx]
    # Fast vectorized Walsh medians for n <= 120
    if n <= 120:
        pair_avgs = 0.5 * (sub[:, iu[0]] + sub[:, iu[1]])
        boots = np.median(pair_avgs, axis=1)
    else:
        boots = np.array([float(np.median(0.5 * (s[iu[0]] + s[iu[1]]))) for s in sub])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return round(hl, 4), [round(float(lo), 4), round(float(hi), 4)]


def wilcoxon_p(diffs: Sequence[float]) -> float:
    d = np.asarray(diffs, dtype=float)
    nz = d[np.abs(d) > 1e-6]
    if len(nz) == 0:
        return 1.0
    return round(float(stats.wilcoxon(nz).pvalue), 6)


def tost_rel_p(diffs: Sequence[float], ref_val: float, rel_margin: float = 0.05) -> float:
    d = np.asarray(diffs, dtype=float)
    margin = rel_margin * abs(float(ref_val))
    d_lo = d + margin
    d_hi = margin - d
    nz1 = d_lo[np.abs(d_lo) > 1e-6]
    nz2 = d_hi[np.abs(d_hi) > 1e-6]
    p1 = float(stats.wilcoxon(nz1, alternative="greater").pvalue) if len(nz1) > 0 else 0.0
    p2 = float(stats.wilcoxon(nz2, alternative="greater").pvalue) if len(nz2) > 0 else 0.0
    return round(max(p1, p2), 6)


def holm_adjust(p_values: Sequence[float]) -> List[float]:
    m = len(p_values)
    if m == 0:
        return []
    order = np.argsort(p_values)
    adj = np.empty(m, dtype=float)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, float(p_values[idx]) * (m - rank))
        running_max = max(running_max, val)
        adj[idx] = running_max
    return [round(float(v), 6) for v in adj]


def classify_pair(
    a: Sequence[float],
    b: Sequence[float],
    ref_val: float,
    name_a: str = "A",
    name_b: str = "B",
    p_holm: Optional[float] = None,
    higher_is_better: bool = False,
    rel_margin: float = 0.05,
) -> dict:
    """
    Preregistered paired classification (PREREGISTRATION_v10.md Section 2):
      - d = a - b (negative favors A for minimization; positive favors A if higher_is_better)
      - WIN: |hl_pct| >= 5.0%, 95% CI excludes 0, and p_eff < 0.05
      - MINOR_LEAD: CI excludes 0 and p_eff < 0.05, but |hl_pct| < 5.0%
      - EQUIVALENT: p_tost_rel5 <= 0.05
      - INCONCLUSIVE: otherwise
    """
    aa = np.asarray(a, dtype=float)
    bb = np.asarray(b, dtype=float)
    d = aa - bb
    hl, ci = hl_ci95(d)
    p_raw = wilcoxon_p(d)
    p_eff = p_raw if p_holm is None else float(p_holm)
    p_tost = tost_rel_p(d, ref_val, rel_margin=rel_margin)
    hl_pct = round(100.0 * hl / abs(float(ref_val)), 2) if abs(float(ref_val)) > 1e-9 else 0.0
    is_equiv = bool(p_tost <= 0.05)

    if higher_is_better:
        wins_a = int(np.sum(d > 1e-6))
        losses_a = int(np.sum(d < -1e-6))
        a_better_ci = ci[0] > 0.0
        b_better_ci = ci[1] < 0.0
        rel_gain_a = hl_pct
        rel_gain_b = -hl_pct
    else:
        wins_a = int(np.sum(d < -1e-6))
        losses_a = int(np.sum(d > 1e-6))
        a_better_ci = ci[1] < 0.0
        b_better_ci = ci[0] > 0.0
        rel_gain_a = -hl_pct
        rel_gain_b = hl_pct
    ties = int(len(d) - wins_a - losses_a)

    if p_eff < 0.05 and a_better_ci and rel_gain_a >= 100.0 * rel_margin:
        verdict = f"WIN_{name_a}"
    elif p_eff < 0.05 and b_better_ci and rel_gain_b >= 100.0 * rel_margin:
        verdict = f"WIN_{name_b}"
    elif p_eff < 0.05 and a_better_ci:
        verdict = f"MINOR_LEAD_{name_a}" + ("+EQUIV" if is_equiv else "")
    elif p_eff < 0.05 and b_better_ci:
        verdict = f"MINOR_LEAD_{name_b}" + ("+EQUIV" if is_equiv else "")
    elif is_equiv:
        verdict = "EQUIVALENT"
    else:
        verdict = "INCONCLUSIVE"

    return {
        "pair": f"{name_a}_minus_{name_b}",
        "n": int(len(d)),
        "mean_diff": round(float(d.mean()), 4),
        "hl_shift": hl,
        "hl_ci95": ci,
        "hl_pct": hl_pct,
        "p_wilcoxon": p_raw,
        "p_holm": round(p_eff, 6),
        "p_tost_rel5": p_tost,
        "is_equivalent": is_equiv,
        "w_t_l": [wins_a, ties, losses_a],
        "verdict": verdict,
    }


def apply_holm_to_pair_dicts(pair_dicts: List[dict], rel_margin: float = 0.05, higher_is_better: bool = False) -> None:
    """In-place Holm-Bonferroni adjustment and verdict re-evaluation over a family of pair dicts."""
    p_adj = holm_adjust([d["p_wilcoxon"] for d in pair_dicts])
    for d, ph in zip(pair_dicts, p_adj):
        d["p_holm"] = ph
        ci = d["hl_ci95"]
        hl_pct = d["hl_pct"]
        is_equiv = d["is_equivalent"]
        parts = d["pair"].split("_minus_")
        name_a, name_b = parts[0], parts[1] if len(parts) > 1 else "B"
        if higher_is_better:
            a_better_ci = ci[0] > 0.0
            b_better_ci = ci[1] < 0.0
            rel_gain_a, rel_gain_b = hl_pct, -hl_pct
        else:
            a_better_ci = ci[1] < 0.0
            b_better_ci = ci[0] > 0.0
            rel_gain_a, rel_gain_b = -hl_pct, hl_pct
        if ph < 0.05 and a_better_ci and rel_gain_a >= 100.0 * rel_margin:
            d["verdict"] = f"WIN_{name_a}"
        elif ph < 0.05 and b_better_ci and rel_gain_b >= 100.0 * rel_margin:
            d["verdict"] = f"WIN_{name_b}"
        elif ph < 0.05 and a_better_ci:
            d["verdict"] = f"MINOR_LEAD_{name_a}" + ("+EQUIV" if is_equiv else "")
        elif ph < 0.05 and b_better_ci:
            d["verdict"] = f"MINOR_LEAD_{name_b}" + ("+EQUIV" if is_equiv else "")
        elif is_equiv:
            d["verdict"] = "EQUIVALENT"
        else:
            d["verdict"] = "INCONCLUSIVE"


# ─── Bounds & Initialization Utilities ────────────────────────────────────────
def default_bounds(evaluator, dim: int = 4) -> List[Tuple[float, float]]:
    if hasattr(evaluator, "bounds") and evaluator.bounds is not None:
        return [(float(lo), float(hi)) for lo, hi in evaluator.bounds]
    return [(float(evaluator.g_min), float(evaluator.g_max)) for _ in range(dim)]


def make_webster_box(
    anchor_x: Sequence[float],
    half_width: float,
    base_bounds: Optional[List[Tuple[float, float]]] = None,
) -> List[Tuple[float, float]]:
    out = []
    for i, g in enumerate(anchor_x):
        b_lo, b_hi = base_bounds[i] if base_bounds is not None else (G_MIN, G_MAX)
        lo = round(max(b_lo, float(g) - float(half_width)), 1)
        hi = round(min(b_hi, float(g) + float(half_width)), 1)
        if hi < lo:
            hi = lo
        out.append((lo, hi))
    return out


def clamp_vec(x: Sequence[float], bounds: List[Tuple[float, float]]) -> List[float]:
    return [round(max(lo, min(hi, float(v))), 1) for v, (lo, hi) in zip(x, bounds)]


def sample_initial_population(
    n: int,
    bounds: List[Tuple[float, float]],
    rng: random.Random,
    init_mode: str = "random",
    anchor_x: Optional[Sequence[float]] = None,
    seed_sigma: float = 3.0,
) -> List[List[float]]:
    pop = []
    if init_mode == "w_seeded" and anchor_x is not None:
        pop.append(clamp_vec(anchor_x, bounds))
        for _ in range(n - 1):
            vec = [
                round(max(lo, min(hi, float(a) + rng.gauss(0.0, seed_sigma))), 1)
                for a, (lo, hi) in zip(anchor_x, bounds)
            ]
            pop.append(vec)
    else:
        for _ in range(n):
            pop.append([round(rng.uniform(lo, hi), 1) for lo, hi in bounds])
    return pop


def is_better_feasible_first(c1: float, f1: bool, c2: float, f2: bool) -> bool:
    if f1 and not f2:
        return True
    if f2 and not f1:
        return False
    return c1 < c2


# ─── Generalized Continuous Solvers (E1, E2a, E3b, E4, E5) ───────────────────
class PSO_v10:
    """Clerc-Kennedy PSO (w=0.7298, c1=c2=1.49618) with arbitrary D, per-dim bounds, and w_seeded init."""

    def __init__(
        self,
        evaluator,
        population_size: int = 30,
        dimension: int = 4,
        max_evals: int = 600,
        w: float = 0.7298,
        c1: float = 1.49618,
        c2: float = 1.49618,
        v_max: float = 10.0,
        bounds: Optional[List[Tuple[float, float]]] = None,
        init_mode: str = "random",
        anchor_x: Optional[Sequence[float]] = None,
        seed_sigma: float = 3.0,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.N = population_size
        self.D = dimension
        self.max_evals = max_evals
        self.w = w
        self.c1 = c1
        self.c2 = c2
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.v_max_vec = [min(v_max, max(1.0, 0.5 * (hi - lo))) for lo, hi in self.bounds]
        self.init_mode = init_mode
        self.anchor_x = list(anchor_x) if anchor_x is not None else None
        self.seed_sigma = seed_sigma
        self.seed = seed
        self.rng = random.Random(seed)

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        init_pos = sample_initial_population(
            self.N, self.bounds, self.rng, self.init_mode, self.anchor_x, self.seed_sigma
        )
        pos, vel = [], []
        pbest_pos, pbest_cost, pbest_feas = [], [], []
        gbest_pos, gbest_cost, gbest_feas, gbest_det = None, float("inf"), False, None

        for p in init_pos:
            if self.evaluator.eval_count >= self.max_evals:
                break
            v = [round(self.rng.uniform(-vm, vm), 2) for vm in self.v_max_vec]
            res = self.evaluator.evaluate(p)
            c, f = res["objective_cost_J"], res["is_feasible"]
            pos.append(list(p))
            vel.append(v)
            pbest_pos.append(list(p))
            pbest_cost.append(c)
            pbest_feas.append(f)
            if gbest_pos is None or is_better_feasible_first(c, f, gbest_cost, gbest_feas):
                gbest_pos, gbest_cost, gbest_feas, gbest_det = list(p), c, f, dict(res)

        while self.evaluator.eval_count < self.max_evals:
            for i in range(len(pos)):
                if self.evaluator.eval_count >= self.max_evals:
                    break
                for d in range(self.D):
                    r1, r2 = self.rng.random(), self.rng.random()
                    vn = (
                        self.w * vel[i][d]
                        + self.c1 * r1 * (pbest_pos[i][d] - pos[i][d])
                        + self.c2 * r2 * (gbest_pos[d] - pos[i][d])
                    )
                    vm = self.v_max_vec[d]
                    vn = round(max(-vm, min(vm, vn)), 2)
                    vel[i][d] = vn
                    lo, hi = self.bounds[d]
                    pos[i][d] = round(max(lo, min(hi, pos[i][d] + vn)), 1)
                res = self.evaluator.evaluate(pos[i])
                c, f = res["objective_cost_J"], res["is_feasible"]
                if is_better_feasible_first(c, f, pbest_cost[i], pbest_feas[i]):
                    pbest_pos[i], pbest_cost[i], pbest_feas[i] = list(pos[i]), c, f
                if is_better_feasible_first(c, f, gbest_cost, gbest_feas):
                    gbest_pos, gbest_cost, gbest_feas, gbest_det = list(pos[i]), c, f, dict(res)

        return {
            "method": "PSO",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "best_feasible_cost": gbest_cost,
            "best_feasible_x": gbest_pos,
            "best_feasible_details": gbest_det,
            "is_feasible": gbest_feas,
        }


class ABC_v10:
    """Canonical Karaboga ABC (SN=15, limit=60) with arbitrary D, per-dim bounds, feasibility-first, w_seeded."""

    def __init__(
        self,
        evaluator,
        SN: int = 15,
        limit: int = 60,
        dimension: int = 4,
        max_evals: int = 600,
        bounds: Optional[List[Tuple[float, float]]] = None,
        init_mode: str = "random",
        anchor_x: Optional[Sequence[float]] = None,
        seed_sigma: float = 3.0,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.SN = SN
        self.limit = limit
        self.D = dimension
        self.max_evals = max_evals
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.init_mode = init_mode
        self.anchor_x = list(anchor_x) if anchor_x is not None else None
        self.seed_sigma = seed_sigma
        self.seed = seed
        self.rng = random.Random(seed)

    def _neighbor(self, pop: List[List[float]], i: int) -> List[float]:
        k = self.rng.choice([idx for idx in range(len(pop)) if idx != i])
        j = self.rng.randrange(self.D)
        phi = self.rng.uniform(-1.0, 1.0)
        v = list(pop[i])
        lo, hi = self.bounds[j]
        v[j] = round(max(lo, min(hi, v[j] + phi * (v[j] - pop[k][j]))), 1)
        return v

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        init_pos = sample_initial_population(
            self.SN, self.bounds, self.rng, self.init_mode, self.anchor_x, self.seed_sigma
        )
        pop, costs, fits, feas, trials = [], [], [], [], []
        best_x, best_cost, best_feas, best_det = None, float("inf"), False, None
        scouts = 0

        for x in init_pos:
            if self.evaluator.eval_count >= self.max_evals:
                break
            res = self.evaluator.evaluate(x)
            c, f = res["objective_cost_J"], res["is_feasible"]
            pop.append(list(x))
            costs.append(c)
            fits.append(res["selection_fitness_F"])
            feas.append(f)
            trials.append(0)
            if best_x is None or is_better_feasible_first(c, f, best_cost, best_feas):
                best_x, best_cost, best_feas, best_det = list(x), c, f, dict(res)

        while self.evaluator.eval_count < self.max_evals:
            # Employed
            for i in range(len(pop)):
                if self.evaluator.eval_count >= self.max_evals:
                    break
                v = self._neighbor(pop, i)
                res = self.evaluator.evaluate(v)
                c, f = res["objective_cost_J"], res["is_feasible"]
                if is_better_feasible_first(c, f, costs[i], feas[i]) or (f == feas[i] and c == costs[i]):
                    pop[i], costs[i], fits[i], feas[i], trials[i] = v, c, res["selection_fitness_F"], f, 0
                    if is_better_feasible_first(c, f, best_cost, best_feas):
                        best_x, best_cost, best_feas, best_det = list(v), c, f, dict(res)
                else:
                    trials[i] += 1

            # Onlooker
            if self.evaluator.eval_count < self.max_evals:
                probs = compute_selection_probabilities(fits)
                for _ in range(len(pop)):
                    if self.evaluator.eval_count >= self.max_evals:
                        break
                    r = self.rng.random()
                    cumul, chosen = 0.0, 0
                    for idx, pr in enumerate(probs):
                        cumul += pr
                        if r <= cumul:
                            chosen = idx
                            break
                    v = self._neighbor(pop, chosen)
                    res = self.evaluator.evaluate(v)
                    c, f = res["objective_cost_J"], res["is_feasible"]
                    if is_better_feasible_first(c, f, costs[chosen], feas[chosen]) or (
                        f == feas[chosen] and c == costs[chosen]
                    ):
                        pop[chosen], costs[chosen], fits[chosen], feas[chosen], trials[chosen] = (
                            v, c, res["selection_fitness_F"], f, 0
                        )
                        if is_better_feasible_first(c, f, best_cost, best_feas):
                            best_x, best_cost, best_feas, best_det = list(v), c, f, dict(res)
                    else:
                        trials[chosen] += 1

            # Scout
            if self.evaluator.eval_count < self.max_evals:
                max_t = max(trials)
                if max_t >= self.limit:
                    idx = trials.index(max_t)
                    nx = [round(self.rng.uniform(lo, hi), 1) for lo, hi in self.bounds]
                    res = self.evaluator.evaluate(nx)
                    c, f = res["objective_cost_J"], res["is_feasible"]
                    pop[idx], costs[idx], fits[idx], feas[idx], trials[idx] = (
                        nx, c, res["selection_fitness_F"], f, 0
                    )
                    scouts += 1
                    if is_better_feasible_first(c, f, best_cost, best_feas):
                        best_x, best_cost, best_feas, best_det = list(nx), c, f, dict(res)

        return {
            "method": "ABC",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "best_feasible_cost": best_cost,
            "best_feasible_x": best_x,
            "best_feasible_details": best_det,
            "is_feasible": best_feas,
            "scout_activations": scouts,
        }


class DE_v10:
    """DE/rand/1/bin (N=30, F=0.5, CR=0.9) with arbitrary D, per-dim bounds, feasibility-first, w_seeded."""

    def __init__(
        self,
        evaluator,
        population_size: int = 30,
        dimension: int = 4,
        F: float = 0.5,
        CR: float = 0.9,
        max_evals: int = 600,
        bounds: Optional[List[Tuple[float, float]]] = None,
        init_mode: str = "random",
        anchor_x: Optional[Sequence[float]] = None,
        seed_sigma: float = 3.0,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.N = population_size
        self.D = dimension
        self.F = F
        self.CR = CR
        self.max_evals = max_evals
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.init_mode = init_mode
        self.anchor_x = list(anchor_x) if anchor_x is not None else None
        self.seed_sigma = seed_sigma
        self.seed = seed
        self.rng = random.Random(seed)

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        init_pos = sample_initial_population(
            self.N, self.bounds, self.rng, self.init_mode, self.anchor_x, self.seed_sigma
        )
        pop, costs, feas, dets = [], [], [], []
        best_idx = 0

        for i, x in enumerate(init_pos):
            if self.evaluator.eval_count >= self.max_evals:
                break
            res = self.evaluator.evaluate(x)
            pop.append(list(x))
            costs.append(res["objective_cost_J"])
            feas.append(res["is_feasible"])
            dets.append(dict(res))
            if i > 0 and is_better_feasible_first(costs[i], feas[i], costs[best_idx], feas[best_idx]):
                best_idx = i

        while self.evaluator.eval_count < self.max_evals:
            for i in range(len(pop)):
                if self.evaluator.eval_count >= self.max_evals:
                    break
                a, b, c_i = self.rng.sample([k for k in range(len(pop)) if k != i], 3)
                j_rand = self.rng.randrange(self.D)
                trial = []
                for j in range(self.D):
                    if self.rng.random() < self.CR or j == j_rand:
                        lo, hi = self.bounds[j]
                        val = pop[a][j] + self.F * (pop[b][j] - pop[c_i][j])
                        trial.append(round(max(lo, min(hi, val)), 1))
                    else:
                        trial.append(pop[i][j])
                res = self.evaluator.evaluate(trial)
                tc, tf = res["objective_cost_J"], res["is_feasible"]
                if is_better_feasible_first(tc, tf, costs[i], feas[i]) or (tf == feas[i] and tc == costs[i]):
                    pop[i], costs[i], feas[i], dets[i] = trial, tc, tf, dict(res)
                    if is_better_feasible_first(tc, tf, costs[best_idx], feas[best_idx]):
                        best_idx = i

        return {
            "method": "DE",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "best_feasible_cost": costs[best_idx],
            "best_feasible_x": list(pop[best_idx]),
            "best_feasible_details": dict(dets[best_idx]),
            "is_feasible": feas[best_idx],
        }


class TunableHybridPSOABC_v10:
    """
    Interleaved Hybrid PSO-ABC with frozen Clerc-Kennedy coefficients (w=0.7298, c1=c2=1.49618)
    and tunable hybrid hyperparameters (E5):
      - bee_refinement_ratio in {0.25, 0.50, 0.75}
      - stagnation_limit in {2, 4, 8} (per-individual Phase-3 scout trigger)
      - abc_limit in {30, 60, 120} (swarm global-stagnation eval counter triggering colony diversification
        of the worst 20% non-elite individuals; set None/999999 to match frozen v9 Hybrid behavior).
    """

    def __init__(
        self,
        evaluator,
        population_size: int = 30,
        dimension: int = 4,
        max_evals: int = 600,
        w: float = 0.7298,
        c1: float = 1.49618,
        c2: float = 1.49618,
        v_max: float = 10.0,
        bee_refinement_ratio: float = 0.50,
        stagnation_limit: int = 4,
        abc_limit: Optional[int] = None,
        bounds: Optional[List[Tuple[float, float]]] = None,
        init_mode: str = "random",
        anchor_x: Optional[Sequence[float]] = None,
        seed_sigma: float = 3.0,
        seed: int = 42,
        method_label: str = "Hybrid_PSO_ABC",
    ):
        self.evaluator = evaluator
        self.N = population_size
        self.D = dimension
        self.max_evals = max_evals
        self.w = w
        self.c1 = c1
        self.c2 = c2
        self.bee_refinement_ratio = float(bee_refinement_ratio)
        self.stagnation_limit = int(stagnation_limit)
        self.abc_limit = int(abc_limit) if abc_limit is not None else None
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.v_max_vec = [min(v_max, max(1.0, 0.5 * (hi - lo))) for lo, hi in self.bounds]
        self.init_mode = init_mode
        self.anchor_x = list(anchor_x) if anchor_x is not None else None
        self.seed_sigma = seed_sigma
        self.seed = seed
        self.method_label = method_label
        self.rng = random.Random(seed)

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        init_pos = sample_initial_population(
            self.N, self.bounds, self.rng, self.init_mode, self.anchor_x, self.seed_sigma
        )
        pos, vel, cur_cost, cur_feas, stag = [], [], [], [], []
        pbest_pos, pbest_cost, pbest_feas = [], [], []
        gbest_pos, gbest_cost, gbest_feas, gbest_det = None, float("inf"), False, None
        gbest_no_imp_evals = 0
        scout_acts = 0
        bee_imps = 0
        colony_restarts = 0

        def _check_gbest(p_vec, res):
            nonlocal gbest_pos, gbest_cost, gbest_feas, gbest_det, gbest_no_imp_evals
            c, f = res["objective_cost_J"], res["is_feasible"]
            if gbest_pos is None or is_better_feasible_first(c, f, gbest_cost, gbest_feas):
                gbest_pos, gbest_cost, gbest_feas, gbest_det = list(p_vec), c, f, dict(res)
                gbest_no_imp_evals = 0
                return True
            gbest_no_imp_evals += 1
            return False

        for p in init_pos:
            if self.evaluator.eval_count >= self.max_evals:
                break
            v = [round(self.rng.uniform(-vm, vm), 2) for vm in self.v_max_vec]
            res = self.evaluator.evaluate(p)
            c, f = res["objective_cost_J"], res["is_feasible"]
            pos.append(list(p))
            vel.append(v)
            cur_cost.append(c)
            cur_feas.append(f)
            stag.append(0)
            pbest_pos.append(list(p))
            pbest_cost.append(c)
            pbest_feas.append(f)
            _check_gbest(p, res)

        n_pop = len(pos)
        while self.evaluator.eval_count < self.max_evals:
            # Phase 1: PSO velocity/position update
            for i in range(n_pop):
                if self.evaluator.eval_count >= self.max_evals:
                    break
                for d in range(self.D):
                    r1, r2 = self.rng.random(), self.rng.random()
                    vn = (
                        self.w * vel[i][d]
                        + self.c1 * r1 * (pbest_pos[i][d] - pos[i][d])
                        + self.c2 * r2 * (gbest_pos[d] - pos[i][d])
                    )
                    vm = self.v_max_vec[d]
                    vn = round(max(-vm, min(vm, vn)), 2)
                    vel[i][d] = vn
                    lo, hi = self.bounds[d]
                    pos[i][d] = round(max(lo, min(hi, pos[i][d] + vn)), 1)
                res = self.evaluator.evaluate(pos[i])
                c, f = res["objective_cost_J"], res["is_feasible"]
                cur_cost[i], cur_feas[i] = c, f
                if is_better_feasible_first(c, f, pbest_cost[i], pbest_feas[i]):
                    pbest_pos[i], pbest_cost[i], pbest_feas[i] = list(pos[i]), c, f
                    stag[i] = 0
                else:
                    stag[i] += 1
                _check_gbest(pos[i], res)

            # Phase 2: ABC elite nectar refinement
            num_refine = max(1, int(n_pop * self.bee_refinement_ratio))
            elite_order = sorted(range(n_pop), key=lambda idx: (0 if cur_feas[idx] else 1, cur_cost[idx]))[:num_refine]
            for i in elite_order:
                if self.evaluator.eval_count >= self.max_evals:
                    break
                k = self.rng.choice([idx for idx in range(n_pop) if idx != i])
                j = self.rng.randrange(self.D)
                phi = self.rng.uniform(-1.0, 1.0)
                cand = list(pos[i])
                lo, hi = self.bounds[j]
                cand[j] = round(max(lo, min(hi, cand[j] + phi * (cand[j] - pos[k][j]))), 1)
                res = self.evaluator.evaluate(cand)
                c, f = res["objective_cost_J"], res["is_feasible"]
                if is_better_feasible_first(c, f, cur_cost[i], cur_feas[i]) or (f == cur_feas[i] and c == cur_cost[i]):
                    pos[i], cur_cost[i], cur_feas[i] = cand, c, f
                    bee_imps += 1
                    if is_better_feasible_first(c, f, pbest_cost[i], pbest_feas[i]):
                        pbest_pos[i], pbest_cost[i], pbest_feas[i] = list(cand), c, f
                        stag[i] = 0
                _check_gbest(cand, res)

            # Phase 3a: Per-individual scout reset
            if self.evaluator.eval_count < self.max_evals and stag:
                max_s = max(stag)
                if max_s >= self.stagnation_limit:
                    idx = stag.index(max_s)
                    pos[idx] = [round(self.rng.uniform(lo, hi), 1) for lo, hi in self.bounds]
                    vel[idx] = [round(self.rng.uniform(-vm, vm), 2) for vm in self.v_max_vec]
                    stag[idx] = 0
                    res = self.evaluator.evaluate(pos[idx])
                    cur_cost[idx], cur_feas[idx] = res["objective_cost_J"], res["is_feasible"]
                    if is_better_feasible_first(cur_cost[idx], cur_feas[idx], pbest_cost[idx], pbest_feas[idx]):
                        pbest_pos[idx], pbest_cost[idx], pbest_feas[idx] = list(pos[idx]), cur_cost[idx], cur_feas[idx]
                    _check_gbest(pos[idx], res)
                    scout_acts += 1

            # Phase 3b: Colony-wide ABC abandonment burst when gbest stagnates for abc_limit evals
            if (
                self.abc_limit is not None
                and gbest_no_imp_evals >= self.abc_limit
                and self.evaluator.eval_count < self.max_evals
            ):
                worst_k = max(1, int(0.20 * n_pop))
                worst_indices = sorted(
                    range(n_pop), key=lambda idx: (0 if cur_feas[idx] else 1, cur_cost[idx]), reverse=True
                )[:worst_k]
                gbest_no_imp_evals = 0
                colony_restarts += 1
                for idx in worst_indices:
                    if self.evaluator.eval_count >= self.max_evals:
                        break
                    pos[idx] = [round(self.rng.uniform(lo, hi), 1) for lo, hi in self.bounds]
                    vel[idx] = [round(self.rng.uniform(-vm, vm), 2) for vm in self.v_max_vec]
                    stag[idx] = 0
                    res = self.evaluator.evaluate(pos[idx])
                    cur_cost[idx], cur_feas[idx] = res["objective_cost_J"], res["is_feasible"]
                    if is_better_feasible_first(cur_cost[idx], cur_feas[idx], pbest_cost[idx], pbest_feas[idx]):
                        pbest_pos[idx], pbest_cost[idx], pbest_feas[idx] = list(pos[idx]), cur_cost[idx], cur_feas[idx]
                    _check_gbest(pos[idx], res)
                    scout_acts += 1

        return {
            "method": self.method_label,
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "best_feasible_cost": gbest_cost,
            "best_feasible_x": gbest_pos,
            "best_feasible_details": gbest_det,
            "is_feasible": gbest_feas,
            "scout_activations": scout_acts,
            "bee_refinement_improvements": bee_imps,
            "colony_restarts": colony_restarts,
        }


class CMAES_v10:
    """
    Canonical Hansen (2016) (mu/mu_w, lambda)-CMA-ES implemented in pure NumPy.
    Supports arbitrary D (4-D and 12-D), per-dimension box constraints, feasibility-first ranking,
    and Webster-seeded initialization.
    """

    def __init__(
        self,
        evaluator,
        dimension: int = 4,
        max_evals: int = 600,
        sigma0: Optional[float] = None,
        bounds: Optional[List[Tuple[float, float]]] = None,
        init_mode: str = "random",
        anchor_x: Optional[Sequence[float]] = None,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.D = int(dimension)
        self.max_evals = int(max_evals)
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.init_mode = init_mode
        self.anchor_x = list(anchor_x) if anchor_x is not None else None
        self.seed = int(seed)
        self.rng = np.random.default_rng(self.seed)

        widths = np.array([max(1.0, hi - lo) for lo, hi in self.bounds], dtype=float)
        self.lo = np.array([lo for lo, _ in self.bounds], dtype=float)
        self.hi = np.array([hi for _, hi in self.bounds], dtype=float)
        self.widths = widths
        if sigma0 is not None:
            self.sigma0 = float(sigma0)
        elif init_mode == "w_seeded":
            self.sigma0 = min(5.0, 0.25 * float(np.mean(widths)))
        else:
            self.sigma0 = min(10.0, 0.30 * float(np.mean(widths)))

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        D = self.D
        lam = max(8, 4 + int(3.0 * math.log(D)))
        mu = lam // 2
        raw_w = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1, dtype=float))
        weights = raw_w / np.sum(raw_w)
        mu_eff = 1.0 / float(np.sum(weights ** 2))

        c_sigma = (mu_eff + 2.0) / (D + mu_eff + 5.0)
        d_sigma = 1.0 + 2.0 * max(0.0, math.sqrt((mu_eff - 1.0) / (D + 1.0)) - 1.0) + c_sigma
        c_c = (4.0 + mu_eff / D) / (D + 4.0 + 2.0 * mu_eff / D)
        c_1 = 2.0 / (((D + 1.3) ** 2) + mu_eff)
        c_mu = min(1.0 - c_1, 2.0 * (mu_eff - 2.0 + 1.0 / mu_eff) / (((D + 2.0) ** 2) + mu_eff))
        chi_n = math.sqrt(D) * (1.0 - 1.0 / (4.0 * D) + 1.0 / (21.0 * D * D))

        best_x, best_cost, best_feas, best_det = None, float("inf"), False, None

        if self.init_mode == "w_seeded" and self.anchor_x is not None:
            mean = np.clip(np.array(self.anchor_x, dtype=float), self.lo, self.hi)
            # Evaluate exact anchor as eval 1 for strict information parity
            x0 = [round(float(v), 1) for v in mean]
            res0 = self.evaluator.evaluate(x0)
            best_x, best_cost, best_feas, best_det = x0, res0["objective_cost_J"], res0["is_feasible"], dict(res0)
        else:
            # Random initial mean inside inner 60% of box for unbiased exploration
            mean = self.lo + self.rng.uniform(0.2, 0.8, size=D) * self.widths

        sigma = float(self.sigma0)
        p_sigma = np.zeros(D, dtype=float)
        p_c = np.zeros(D, dtype=float)
        C = np.eye(D, dtype=float)
        B = np.eye(D, dtype=float)
        D_eig = np.ones(D, dtype=float)
        invsqrt_C = np.eye(D, dtype=float)
        gen = 0

        while self.evaluator.eval_count < self.max_evals:
            gen += 1
            arz = self.rng.standard_normal((lam, D))
            pop_x = []
            pop_y = []
            pop_keys = []

            for k in range(lam):
                if self.evaluator.eval_count >= self.max_evals:
                    break
                y_k = B @ (D_eig * arz[k])
                x_raw = mean + sigma * y_k
                x_clamped = np.clip(x_raw, self.lo, self.hi)
                x_list = [round(float(v), 1) for v in x_clamped]
                res = self.evaluator.evaluate(x_list)
                c_val, f_val = res["objective_cost_J"], res["is_feasible"]
                if best_x is None or is_better_feasible_first(c_val, f_val, best_cost, best_feas):
                    best_x, best_cost, best_feas, best_det = list(x_list), c_val, f_val, dict(res)
                pop_x.append(x_clamped)
                # Use clamped displacement so box boundaries don't explode covariance
                pop_y.append((x_clamped - mean) / max(1e-8, sigma))
                pop_keys.append((0 if f_val else 1, c_val))

            if len(pop_x) < mu:
                break

            order = sorted(range(len(pop_x)), key=lambda idx: pop_keys[idx])
            sel_y = np.array([pop_y[i] for i in order[:mu]], dtype=float)
            y_w = np.sum(weights[:, None] * sel_y, axis=0)

            mean = np.clip(mean + sigma * y_w, self.lo, self.hi)
            p_sigma = (1.0 - c_sigma) * p_sigma + math.sqrt(c_sigma * (2.0 - c_sigma) * mu_eff) * (invsqrt_C @ y_w)
            norm_ps = float(np.linalg.norm(p_sigma))
            h_sig = 1.0 if (norm_ps / math.sqrt(1.0 - (1.0 - c_sigma) ** (2 * gen))) < (1.4 + 2.0 / (D + 1.0)) * chi_n else 0.0
            p_c = (1.0 - c_c) * p_c + h_sig * math.sqrt(c_c * (2.0 - c_c) * mu_eff) * y_w

            delta_h = (1.0 - h_sig) * c_c * (2.0 - c_c)
            rank_mu = sum(float(weights[i]) * np.outer(sel_y[i], sel_y[i]) for i in range(mu))
            C = (1.0 - c_1 - c_mu + c_1 * delta_h) * C + c_1 * np.outer(p_c, p_c) + c_mu * rank_mu
            C = 0.5 * (C + C.T)

            sigma *= math.exp((c_sigma / d_sigma) * (norm_ps / chi_n - 1.0))
            sigma = max(0.05, min(float(np.max(self.widths)), sigma))

            try:
                eigvals, eigvecs = np.linalg.eigh(C)
                eigvals = np.clip(eigvals, 1e-10, 1e6)
                D_eig = np.sqrt(eigvals)
                B = eigvecs
                invsqrt_C = B @ np.diag(1.0 / D_eig) @ B.T
            except np.linalg.LinAlgError:
                C = np.eye(D, dtype=float)
                B = np.eye(D, dtype=float)
                D_eig = np.ones(D, dtype=float)
                invsqrt_C = np.eye(D, dtype=float)

        return {
            "method": "CMA_ES",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "best_feasible_cost": best_cost,
            "best_feasible_x": best_x,
            "best_feasible_details": best_det,
            "is_feasible": best_feas,
        }


class RandomSearch_v10:
    """Random Search supporting arbitrary D, per-dim bounds, and w_seeded init."""

    def __init__(
        self,
        evaluator,
        dimension: int = 4,
        max_evals: int = 600,
        bounds: Optional[List[Tuple[float, float]]] = None,
        init_mode: str = "random",
        anchor_x: Optional[Sequence[float]] = None,
        seed_sigma: float = 3.0,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.D = int(dimension)
        self.max_evals = int(max_evals)
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.init_mode = init_mode
        self.anchor_x = list(anchor_x) if anchor_x is not None else None
        self.seed_sigma = seed_sigma
        self.seed = int(seed)
        self.rng = random.Random(seed)

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        best_x, best_cost, best_feas, best_det = None, float("inf"), False, None
        # For w_seeded, first 30 samples match the exact W-seeded initial pop, remaining are uniform over bounds
        initial_batch = []
        if self.init_mode == "w_seeded" and self.anchor_x is not None:
            initial_batch = sample_initial_population(
                min(30, self.max_evals), self.bounds, self.rng, "w_seeded", self.anchor_x, self.seed_sigma
            )
        idx = 0
        while self.evaluator.eval_count < self.max_evals:
            if idx < len(initial_batch):
                x = initial_batch[idx]
                idx += 1
            else:
                x = [round(self.rng.uniform(lo, hi), 1) for lo, hi in self.bounds]
            res = self.evaluator.evaluate(x)
            c, f = res["objective_cost_J"], res["is_feasible"]
            if best_x is None or is_better_feasible_first(c, f, best_cost, best_feas):
                best_x, best_cost, best_feas, best_det = list(x), c, f, dict(res)

        return {
            "method": "RandomSearch",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "best_feasible_cost": best_cost,
            "best_feasible_x": best_x,
            "best_feasible_details": best_det,
            "is_feasible": best_feas,
        }


class NelderMead_v10:
    """Multi-start Nelder-Mead with arbitrary D, per-dim bounds, and feasibility-first tracking."""

    def __init__(
        self,
        evaluator,
        dimension: int = 4,
        max_evals: int = 600,
        bounds: Optional[List[Tuple[float, float]]] = None,
        anchor_x: Optional[Sequence[float]] = None,
        n_starts: int = 3,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.D = int(dimension)
        self.max_evals = int(max_evals)
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.anchor_x = list(anchor_x) if anchor_x is not None else None
        self.n_starts = int(n_starts)
        self.seed = int(seed)
        self.rng = random.Random(seed)

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        starts = []
        if self.anchor_x is not None:
            starts.append(clamp_vec(self.anchor_x, self.bounds))
            for _ in range(self.n_starts - 1):
                starts.append(
                    [
                        round(max(lo, min(hi, float(a) + self.rng.uniform(-6.0, 6.0))), 1)
                        for a, (lo, hi) in zip(self.anchor_x, self.bounds)
                    ]
                )
        else:
            for _ in range(self.n_starts):
                starts.append([round(self.rng.uniform(lo, hi), 1) for lo, hi in self.bounds])

        best_x, best_cost, best_feas, best_det = None, float("inf"), False, None
        per_start = self.max_evals // len(starts)

        for s_idx, x0 in enumerate(starts):
            rem = self.max_evals - self.evaluator.eval_count
            if rem <= self.D + 1:
                break
            b_this = rem if s_idx == len(starts) - 1 else min(per_start, rem)
            local_evals = [0]

            def obj_fn(vec):
                if self.evaluator.eval_count >= self.max_evals or local_evals[0] >= b_this:
                    return 1e9
                xc = clamp_vec(vec, self.bounds)
                res = self.evaluator.evaluate(xc)
                local_evals[0] += 1
                nonlocal best_x, best_cost, best_feas, best_det
                c_v, f_v = res["objective_cost_J"], res["is_feasible"]
                if best_x is None or is_better_feasible_first(c_v, f_v, best_cost, best_feas):
                    best_x, best_cost, best_feas, best_det = list(xc), c_v, f_v, dict(res)
                return c_v

            simplex = np.zeros((self.D + 1, self.D), dtype=float)
            simplex[0] = np.array(x0, dtype=float)
            for d in range(self.D):
                v = np.array(x0, dtype=float)
                lo, hi = self.bounds[d]
                step = min(4.0, 0.25 * max(1.0, hi - lo))
                v[d] = v[d] + step if v[d] + step <= hi else max(lo, v[d] - step)
                simplex[d + 1] = v

            optimize.minimize(
                obj_fn,
                np.array(x0, dtype=float),
                method="Nelder-Mead",
                options={"initial_simplex": simplex, "maxfev": b_this, "xatol": 0.1, "fatol": 0.05},
            )

        return {
            "method": "NelderMead",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "best_feasible_cost": best_cost,
            "best_feasible_x": best_x,
            "best_feasible_details": best_det,
            "is_feasible": best_feas,
        }


# ─── E2b Analytical 2-Parameter Webster-(C, beta) Power-Law Baseline ──────────
def webster_beta_split(
    sim: FastIntersectionSimulator,
    c_target: float,
    beta: float = 1.0,
    g_min_vec: Optional[Sequence[float]] = None,
    g_max_vec: Optional[Sequence[float]] = None,
) -> List[float]:
    """
    Power-law generalized Webster split: g_d proportional to (y_d)^beta,
    clamped to per-arm [g_min_d, g_max_d] with proportional shedding so sum(g) + intergreen == c_target.
    beta = 1.0 recovers standard proportional Webster-1D exactly; beta < 1 shifts green toward minor arms.
    """
    g_mins = list(g_min_vec) if g_min_vec is not None else [G_MIN] * 4
    g_maxs = list(g_max_vec) if g_max_vec is not None else [G_MAX] * 4
    intergreen = 4.0 * (sim.yellow_t + sim.all_red_t)

    weights = {}
    for d in DIRECTIONS:
        lam_eff = (1.0 / max(0.25, sim.arrival_intervals[d])) * (1.0 - sim.ltor_bypass[d])
        y_d = max(1e-6, lam_eff / sim.sat_rates_vps[d])
        weights[d] = y_d ** float(beta)
    w_tot = sum(weights.values())

    min_sum = sum(g_mins)
    total_green = max(min_sum, float(c_target) - intergreen)
    fixed = {}
    for i, d in enumerate(DIRECTIONS):
        raw_g = total_green * (weights[d] / w_tot)
        fixed[d] = round(max(g_mins[i], min(g_maxs[i], raw_g)), 1)

    # Shed excess proportionally above g_min_d so cycle <= c_target
    for _ in range(15):
        cur_c = sum(fixed.values()) + intergreen
        if cur_c <= c_target + 1e-9:
            break
        excess = cur_c - c_target
        flex = [(i, d) for i, d in enumerate(DIRECTIONS) if fixed[d] > g_mins[i] + 1e-6]
        headroom = sum(fixed[d] - g_mins[i] for i, d in flex)
        if headroom <= 1e-9 or not flex:
            break
        ratio = min(1.0, excess / headroom)
        for i, d in flex:
            fixed[d] = round(max(g_mins[i], fixed[d] - ratio * (fixed[d] - g_mins[i])), 1)
    while sum(fixed.values()) + intergreen > c_target + 1e-9:
        flex = [(i, d) for i, d in enumerate(DIRECTIONS) if fixed[d] > g_mins[i] + 0.05]
        if not flex:
            break
        _, top_d = max(flex, key=lambda pair: fixed[pair[1]])
        fixed[top_d] = round(fixed[top_d] - 0.1, 1)

    # If sum(g) + intergreen < c_target (e.g. an arm hit g_max), redistribute deficit to arms below g_max
    for _ in range(15):
        cur_c = sum(fixed.values()) + intergreen
        if cur_c >= max(CYCLE_MIN, c_target) - 0.15:
            break
        deficit = max(CYCLE_MIN, c_target) - cur_c
        flex = [(i, d) for i, d in enumerate(DIRECTIONS) if fixed[d] < g_maxs[i] - 0.05]
        if not flex:
            break
        w_flex = sum(weights[d] for _, d in flex)
        for i, d in flex:
            add = deficit * (weights[d] / max(1e-9, w_flex))
            fixed[d] = round(min(g_maxs[i], fixed[d] + add), 1)

    x = [round(fixed[d], 1) for d in DIRECTIONS]
    cyc = calculate_cycle_time(x, sim.yellow_t, sim.all_red_t)
    if cyc < CYCLE_MIN:
        x[1] = round(min(g_maxs[1], x[1] + (CYCLE_MIN - cyc)), 1)
    return x


# ─── E2c Multi-Objective (NSGA-II, MOPSO, Exact 2-D Hypervolume, IGD) ────────
def _dominates_2d(a: Tuple[float, float, bool, float], b: Tuple[float, float, bool, float]) -> bool:
    """Feasibility-first Pareto dominance for minimization of (f1, f2)."""
    f1a, f2a, fa, pa = a
    f1b, f2b, fb, pb = b
    if fa and not fb:
        return True
    if fb and not fa:
        return False
    if not fa and not fb:
        return pa < pb
    return (f1a <= f1b and f2a <= f2b) and (f1a < f1b or f2a < f2b)


def non_dominated_points_2d(pts: Sequence[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Returns sorted non-dominated points (ascending f1, strictly descending f2) for 2-D minimization."""
    if not pts:
        return []
    sorted_pts = sorted((float(p[0]), float(p[1])) for p in pts)
    nd = []
    best_f2 = float("inf")
    for f1, f2 in sorted_pts:
        if f2 < best_f2 - 1e-12:
            if nd and abs(f1 - nd[-1][0]) <= 1e-12:
                nd[-1] = (f1, f2)
            else:
                nd.append((f1, f2))
            best_f2 = f2
    return nd


def hypervolume_2d(pts: Sequence[Tuple[float, float]], ref: Tuple[float, float] = (40.0, 75.0)) -> float:
    """Exact 2-D Hypervolume dominated by pts within bounding box below ref=(r1, r2)."""
    r1, r2 = float(ref[0]), float(ref[1])
    valid = [(float(p[0]), float(p[1])) for p in pts if float(p[0]) < r1 and float(p[1]) < r2]
    nd = non_dominated_points_2d(valid)
    if not nd:
        return 0.0
    hv = 0.0
    prev_f2 = r2
    for f1, f2 in nd:
        width = r1 - f1
        height = prev_f2 - f2
        if width > 0.0 and height > 0.0:
            hv += width * height
        prev_f2 = f2
    return round(float(hv), 4)


def igd_2d(pts: Sequence[Tuple[float, float]], ref_front: Sequence[Tuple[float, float]]) -> float:
    """Inverted Generational Distance (mean Euclidean distance from each ref_front point to nearest pts point)."""
    if not pts or not ref_front:
        return float("inf")
    a = np.asarray(pts, dtype=float)
    r = np.asarray(ref_front, dtype=float)
    diff = r[:, None, :] - a[None, :, :]
    dists = np.sqrt(np.sum(diff ** 2, axis=2))
    return round(float(np.mean(np.min(dists, axis=1))), 4)


def _fast_nondominated_sort(objs: List[Tuple[float, float, bool, float]]) -> List[List[int]]:
    n = len(objs)
    S = [[] for _ in range(n)]
    n_dom = [0] * n
    fronts = [[]]
    for p in range(n):
        for q in range(n):
            if p == q:
                continue
            if _dominates_2d(objs[p], objs[q]):
                S[p].append(q)
            elif _dominates_2d(objs[q], objs[p]):
                n_dom[p] += 1
        if n_dom[p] == 0:
            fronts[0].append(p)
    i = 0
    while fronts[i]:
        nxt = []
        for p in fronts[i]:
            for q in S[p]:
                n_dom[q] -= 1
                if n_dom[q] == 0:
                    nxt.append(q)
        i += 1
        if nxt:
            fronts.append(nxt)
        else:
            break
    return fronts


def _crowding_distance(front: List[int], objs: List[Tuple[float, float, bool, float]]) -> Dict[int, float]:
    dist = {i: 0.0 for i in front}
    if len(front) <= 2:
        for i in front:
            dist[i] = float("inf")
        return dist
    for m in (0, 1):
        order = sorted(front, key=lambda idx: objs[idx][m])
        dist[order[0]] = float("inf")
        dist[order[-1]] = float("inf")
        f_min = objs[order[0]][m]
        f_max = objs[order[-1]][m]
        span = max(1e-9, f_max - f_min)
        for k in range(1, len(order) - 1):
            dist[order[k]] += (objs[order[k + 1]][m] - objs[order[k - 1]][m]) / span
    return dist


class NSGA2_v10:
    """Canonical Deb et al. (2002) NSGA-II minimizing (W_avg, W_max) with feasibility-first dominance."""

    def __init__(
        self,
        evaluator: TrafficFitnessEvaluator,
        population_size: int = 30,
        dimension: int = 4,
        max_evals: int = 600,
        pc: float = 0.9,
        pm: float = 0.25,
        eta_c: float = 15.0,
        eta_m: float = 20.0,
        bounds: Optional[List[Tuple[float, float]]] = None,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.N = population_size
        self.D = dimension
        self.max_evals = max_evals
        self.pc = pc
        self.pm = pm
        self.eta_c = eta_c
        self.eta_m = eta_m
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.seed = seed
        self.rng = random.Random(seed)

    def _eval_mo(self, x: List[float]) -> Tuple[float, float, bool, float]:
        res = self.evaluator.evaluate(x)
        return (float(res["avg_wait_sec"]), float(res["max_arm_wait_sec"]), bool(res["is_feasible"]), float(res["penalty"]))

    def _sbx(self, p1: List[float], p2: List[float]):
        if self.rng.random() > self.pc:
            return list(p1), list(p2)
        c1, c2 = list(p1), list(p2)
        for j in range(self.D):
            if self.rng.random() <= 0.5 and abs(p1[j] - p2[j]) > 1e-6:
                u = self.rng.random()
                beta = (2.0 * u) ** (1.0 / (self.eta_c + 1.0)) if u <= 0.5 else (1.0 / (2.0 * (1.0 - u))) ** (1.0 / (self.eta_c + 1.0))
                lo, hi = self.bounds[j]
                c1[j] = round(max(lo, min(hi, 0.5 * ((1.0 + beta) * p1[j] + (1.0 - beta) * p2[j]))), 1)
                c2[j] = round(max(lo, min(hi, 0.5 * ((1.0 - beta) * p1[j] + (1.0 + beta) * p2[j]))), 1)
        return c1, c2

    def _poly_mut(self, x: List[float]) -> List[float]:
        out = list(x)
        for j in range(self.D):
            if self.rng.random() < self.pm:
                lo, hi = self.bounds[j]
                u = self.rng.random()
                delta = (2.0 * u) ** (1.0 / (self.eta_m + 1.0)) - 1.0 if u < 0.5 else 1.0 - (2.0 * (1.0 - u)) ** (1.0 / (self.eta_m + 1.0))
                out[j] = round(max(lo, min(hi, out[j] + delta * (hi - lo))), 1)
        return out

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        pop = []
        objs = []
        for _ in range(self.N):
            if self.evaluator.eval_count >= self.max_evals:
                break
            x = [round(self.rng.uniform(lo, hi), 1) for lo, hi in self.bounds]
            pop.append(x)
            objs.append(self._eval_mo(x))

        while self.evaluator.eval_count < self.max_evals:
            fronts = _fast_nondominated_sort(objs)
            rank_map = {}
            cd_map = {}
            for r_idx, fr in enumerate(fronts):
                cd = _crowding_distance(fr, objs)
                for idx in fr:
                    rank_map[idx] = r_idx
                    cd_map[idx] = cd[idx]

            def tourney():
                i1, i2 = self.rng.sample(range(len(pop)), 2)
                if rank_map[i1] < rank_map[i2]:
                    return pop[i1]
                if rank_map[i2] < rank_map[i1]:
                    return pop[i2]
                return pop[i1] if cd_map[i1] >= cd_map[i2] else pop[i2]

            off_pop, off_objs = [], []
            while len(off_pop) < self.N and self.evaluator.eval_count < self.max_evals:
                c1, c2 = self._sbx(tourney(), tourney())
                for ch in (self._poly_mut(c1), self._poly_mut(c2)):
                    if len(off_pop) >= self.N or self.evaluator.eval_count >= self.max_evals:
                        break
                    off_pop.append(ch)
                    off_objs.append(self._eval_mo(ch))

            comb_pop = pop + off_pop
            comb_objs = objs + off_objs
            comb_fronts = _fast_nondominated_sort(comb_objs)
            new_pop, new_objs = [], []
            for fr in comb_fronts:
                if len(new_pop) + len(fr) <= self.N:
                    for idx in fr:
                        new_pop.append(comb_pop[idx])
                        new_objs.append(comb_objs[idx])
                else:
                    cd = _crowding_distance(fr, comb_objs)
                    ordered = sorted(fr, key=lambda idx: cd[idx], reverse=True)
                    for idx in ordered[: self.N - len(new_pop)]:
                        new_pop.append(comb_pop[idx])
                        new_objs.append(comb_objs[idx])
                    break
            pop, objs = new_pop, new_objs

        # Extract deduplicated feasible non-dominated front
        fronts = _fast_nondominated_sort(objs)
        nd_solutions = []
        seen = set()
        for idx in fronts[0]:
            if objs[idx][2]:
                key = tuple(pop[idx])
                if key not in seen:
                    seen.add(key)
                    nd_solutions.append({"x": list(pop[idx]), "train_W_avg": objs[idx][0], "train_W_max": objs[idx][1]})

        return {
            "method": "NSGA_II",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "nd_solutions": nd_solutions,
        }


class MOPSO_v10:
    """Multi-Objective PSO with Clerc-Kennedy velocity update and crowding-pruned external archive."""

    def __init__(
        self,
        evaluator: TrafficFitnessEvaluator,
        population_size: int = 30,
        archive_size: int = 30,
        dimension: int = 4,
        max_evals: int = 600,
        w: float = 0.7298,
        c1: float = 1.49618,
        c2: float = 1.49618,
        v_max: float = 10.0,
        bounds: Optional[List[Tuple[float, float]]] = None,
        seed: int = 42,
    ):
        self.evaluator = evaluator
        self.N = population_size
        self.archive_size = archive_size
        self.D = dimension
        self.max_evals = max_evals
        self.w = w
        self.c1 = c1
        self.c2 = c2
        self.bounds = bounds if bounds is not None else default_bounds(evaluator, dimension)
        self.v_max_vec = [min(v_max, max(1.0, 0.5 * (hi - lo))) for lo, hi in self.bounds]
        self.seed = seed
        self.rng = random.Random(seed)

    def _eval_mo(self, x: List[float]) -> Tuple[float, float, bool, float]:
        res = self.evaluator.evaluate(x)
        return (float(res["avg_wait_sec"]), float(res["max_arm_wait_sec"]), bool(res["is_feasible"]), float(res["penalty"]))

    def _update_archive(self, archive: List[Tuple[List[float], Tuple[float, float, bool, float]]], x, obj):
        if not obj[2]:
            return archive
        # Skip duplicates or dominated
        new_arch = []
        for ax, aobj in archive:
            if tuple(ax) == tuple(x):
                return archive
            if _dominates_2d(aobj, obj):
                return archive
            if not _dominates_2d(obj, aobj):
                new_arch.append((ax, aobj))
        new_arch.append((list(x), obj))
        if len(new_arch) > self.archive_size:
            a_objs = [o for _, o in new_arch]
            cd = _crowding_distance(list(range(len(new_arch))), a_objs)
            keep = sorted(range(len(new_arch)), key=lambda i: cd[i], reverse=True)[: self.archive_size]
            new_arch = [new_arch[i] for i in keep]
        return new_arch

    def optimize(self) -> dict:
        t0 = time.perf_counter()
        pos, vel, pb_pos, pb_obj = [], [], [], []
        archive: List[Tuple[List[float], Tuple[float, float, bool, float]]] = []

        for _ in range(self.N):
            if self.evaluator.eval_count >= self.max_evals:
                break
            x = [round(self.rng.uniform(lo, hi), 1) for lo, hi in self.bounds]
            v = [round(self.rng.uniform(-vm, vm), 2) for vm in self.v_max_vec]
            obj = self._eval_mo(x)
            pos.append(x)
            vel.append(v)
            pb_pos.append(list(x))
            pb_obj.append(obj)
            archive = self._update_archive(archive, x, obj)

        while self.evaluator.eval_count < self.max_evals:
            # Compute archive crowding distances for leader tournament
            if archive:
                a_objs = [o for _, o in archive]
                a_cd = _crowding_distance(list(range(len(archive))), a_objs)
            else:
                a_cd = {}

            for i in range(len(pos)):
                if self.evaluator.eval_count >= self.max_evals:
                    break
                if len(archive) >= 2:
                    i1, i2 = self.rng.sample(range(len(archive)), 2)
                    leader = archive[i1][0] if a_cd[i1] >= a_cd[i2] else archive[i2][0]
                elif len(archive) == 1:
                    leader = archive[0][0]
                else:
                    leader = pb_pos[i]

                for d in range(self.D):
                    r1, r2 = self.rng.random(), self.rng.random()
                    vn = self.w * vel[i][d] + self.c1 * r1 * (pb_pos[i][d] - pos[i][d]) + self.c2 * r2 * (leader[d] - pos[i][d])
                    vm = self.v_max_vec[d]
                    vn = round(max(-vm, min(vm, vn)), 2)
                    vel[i][d] = vn
                    lo, hi = self.bounds[d]
                    pos[i][d] = round(max(lo, min(hi, pos[i][d] + vn)), 1)

                obj = self._eval_mo(pos[i])
                if _dominates_2d(obj, pb_obj[i]) or (not _dominates_2d(pb_obj[i], obj) and self.rng.random() < 0.5):
                    pb_pos[i], pb_obj[i] = list(pos[i]), obj
                archive = self._update_archive(archive, pos[i], obj)
                if archive:
                    a_objs = [o for _, o in archive]
                    a_cd = _crowding_distance(list(range(len(archive))), a_objs)

        nd_solutions = [{"x": list(ax), "train_W_avg": aobj[0], "train_W_max": aobj[1]} for ax, aobj in archive]
        return {
            "method": "MOPSO",
            "seed": self.seed,
            "evaluations": self.evaluator.eval_count,
            "sim_calls": getattr(self.evaluator, "sim_call_count", self.evaluator.eval_count),
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "nd_solutions": nd_solutions,
        }


# ─── E3b Perturbed Scenario Simulator & Evaluator ─────────────────────────────
class PerturbedIntersectionSimulator(FastIntersectionSimulator):
    """Subclass supporting independent per-arm saturation and arrival multipliers without altering frozen v9."""

    def __init__(
        self,
        scenario_name: str = "hard",
        sat_mult: Optional[Dict[str, float]] = None,
        arr_mult: Optional[Dict[str, float]] = None,
        horizon_sec: float = 275.0,
        warmup_sec: float = DEFAULT_WARMUP_SEC,
        dt: float = 0.5,
    ):
        super().__init__(scenario_name=scenario_name, horizon_sec=horizon_sec, dt=dt, warmup_sec=warmup_sec)
        self.sat_mult = {d: float(sat_mult[d]) for d in DIRECTIONS} if sat_mult else {d: 1.0 for d in DIRECTIONS}
        self.arr_mult = {d: float(arr_mult[d]) for d in DIRECTIONS} if arr_mult else {d: 1.0 for d in DIRECTIONS}
        # Scale arrival interval inversely with arrival rate multiplier; scale saturation directly
        self.arrival_intervals = {
            d: self.profile["arrival_intervals_sec"][d] / max(1e-6, self.arr_mult[d])
            for d in DIRECTIONS
        }
        self.sat_rates_vps = {d: MKJI_SAT_RATES_VPS[d] * self.sat_mult[d] for d in DIRECTIONS}

    def _get_arrival_stream(self, seed: int, n_steps: int) -> tuple:
        key = (
            "v10_pert",
            self.scenario_name,
            self.dt,
            self.horizon_sec,
            self.warmup_sec,
            tuple(round(self.arr_mult[d], 4) for d in DIRECTIONS),
            int(seed),
        )
        cached = _V10_ARRIVAL_CACHE.get(key)
        if cached is not None and len(cached[0]) >= n_steps:
            return cached

        rng = random.Random(int(seed))
        rand_fn = rng.random
        dt = self.dt
        exp_q_bins, exp_ltor_bins = [], []
        use_cyclo = (self.arrival_mode == "cyclostationary")
        for d in DIRECTIONS:
            rate = 1.0 / max(0.25, self.arrival_intervals[d])
            lf = self.ltor_bypass[d]
            if use_cyclo and d in MORNING_CYCLO_PROFILES:
                prof = MORNING_CYCLO_PROFILES[d]
                exp_q_bins.append([math.exp(-rate * mult * (1.0 - lf) * dt) for mult in prof])
                exp_ltor_bins.append([math.exp(-rate * mult * lf * dt) if lf > 0.0 else 1.0 for mult in prof])
            else:
                eq_v = math.exp(-rate * (1.0 - lf) * dt)
                el_v = math.exp(-rate * lf * dt) if lf > 0.0 else 1.0
                exp_q_bins.append([eq_v] * 10)
                exp_ltor_bins.append([el_v] * 10)

        eq0_b, eq1_b, eq2_b, eq3_b = exp_q_bins
        el0_b, el1_b, el2_b, el3_b = exp_ltor_bins
        g0_e, g0_w = UPSTREAM_CLOCK_G0["EAST"], UPSTREAM_CLOCK_G0["WEST"]
        inv_cup10 = 10.0 / UPSTREAM_CLOCK_C
        k0_l, k1_l, k2_l, k3_l = [], [], [], []
        b0_l, b1_l, b2_l, b3_l = [], [], [], []
        for s_i in range(n_steps):
            t_cur = s_i * dt
            be = min(9, int(((t_cur - g0_e) % UPSTREAM_CLOCK_C) * inv_cup10))
            bw = min(9, int(((t_cur - g0_w) % UPSTREAM_CLOCK_C) * inv_cup10))
            for kl, bl, eq_v, el_v in (
                (k0_l, b0_l, eq0_b[0], el0_b[0]),
                (k1_l, b1_l, eq1_b[be], el1_b[be]),
                (k2_l, b2_l, eq2_b[0], el2_b[0]),
                (k3_l, b3_l, eq3_b[bw], el3_b[bw]),
            ):
                k = 0
                pr = 1.0
                while True:
                    pr *= rand_fn()
                    if pr <= eq_v:
                        break
                    k += 1
                byp = 0
                if el_v < 1.0:
                    pr2 = 1.0
                    while True:
                        pr2 *= rand_fn()
                        if pr2 <= el_v:
                            break
                        byp += 1
                kl.append(k)
                bl.append(byp)
        stream = (k0_l, k1_l, k2_l, k3_l, b0_l, b1_l, b2_l, b3_l)
        _V10_ARRIVAL_CACHE[key] = stream
        if len(_V10_ARRIVAL_CACHE) > _V10_MAX_CACHE:
            _V10_ARRIVAL_CACHE.popitem(last=False)
        return stream


def exact_cvar(values: Sequence[float], alpha: float = 0.85) -> float:
    """Exact Rockafellar-Uryasev empirical CVaR_alpha (upper tail mean of top (1-alpha) probability mass)."""
    vals = sorted(float(v) for v in values)
    n = len(vals)
    if n == 0:
        return 0.0
    tail_mass = max(1e-9, 1.0 - float(alpha))
    p_atom = 1.0 / n
    rem = tail_mass
    acc = 0.0
    for v in reversed(vals):
        take = min(rem, p_atom)
        acc += v * take
        rem -= take
        if rem <= 1e-12:
            break
    return acc / tail_mass


class PerturbedScenarioEvaluator:
    """Evaluates x over a fixed set of perturbed scenarios under 'mean' or 'cvar85' aggregation."""

    def __init__(
        self,
        scenarios: List[dict],
        base_complexity: str = "hard",
        agg_mode: str = "mean",
        alpha_eq: float = ALPHA_EQ,
        horizon_sec: float = 275.0,
        warmup_sec: float = DEFAULT_WARMUP_SEC,
        g_min: float = G_MIN,
        g_max: float = G_MAX,
        cycle_max: Optional[float] = None,
    ):
        self.scenarios = scenarios
        self.base_complexity = base_complexity
        self.agg_mode = agg_mode
        self.alpha_eq = float(alpha_eq)
        self.g_min = float(g_min)
        self.g_max = float(g_max)
        self.cycle_max = float(cycle_max) if cycle_max is not None else (120.0 if base_complexity == "hard" else 180.0)
        self.eval_count = 0
        self.sim_call_count = 0
        self.sims = [
            (
                PerturbedIntersectionSimulator(
                    scenario_name=base_complexity,
                    sat_mult=sc["sat_mult"],
                    arr_mult=sc["arr_mult"],
                    horizon_sec=horizon_sec,
                    warmup_sec=warmup_sec,
                ),
                int(sc["seed"]),
            )
            for sc in scenarios
        ]

    def evaluate(self, x: List[float]) -> dict:
        self.eval_count += 1
        xc = [float(v) for v in x]
        is_feas, viols = check_feasibility(xc, g_min=self.g_min, g_max=self.g_max, cycle_max=self.cycle_max)
        pen = compute_hard_penalty(xc, g_min=self.g_min, g_max=self.g_max, cycle_max=self.cycle_max)
        j_list, w_list, wm_list = [], [], []
        for sim, sd in self.sims:
            self.sim_call_count += 1
            r = sim.run_simulation(xc, seed=sd)
            j_list.append(r["avg_wait_time_sec"] + self.alpha_eq * r["max_arm_wait_sec"] + pen)
            w_list.append(r["avg_wait_time_sec"])
            wm_list.append(r["max_arm_wait_sec"])
        agg_j = exact_cvar(j_list, alpha=0.85) if self.agg_mode == "cvar85" else float(np.mean(j_list))
        return {
            "x": xc,
            "cycle_time": round(calculate_cycle_time(xc), 2),
            "avg_wait_sec": round(float(np.mean(w_list)), 3),
            "max_arm_wait_sec": round(float(np.mean(wm_list)), 3),
            "mean_J": round(float(np.mean(j_list)), 4),
            "cvar85_J": round(exact_cvar(j_list, alpha=0.85), 4),
            "p90_J": round(float(np.percentile(j_list, 90)), 4),
            "objective_cost_J": round(agg_j, 4),
            "selection_fitness_F": round(1.0 / (1.0 + max(0.0, agg_j)), 6),
            "is_feasible": is_feas,
            "violations": viols,
            "penalty": round(pen, 2),
            "per_scenario_J": [round(v, 4) for v in j_list],
        }


# ─── E4a Synthetic 12-D Multi-Period Continuous-Carryover Evaluator ──────────
def load_30s_period_arrival_rates() -> List[Dict[str, float]]:
    """
    Derives K=3 sequential period arrival rates (veh/s per arm) from data/drone_real_bins_30s.csv:
      Period 1: Midday (siang_1200 bins 1..9 empirical rates)
      Period 2: Morning (pagi_1100 bins 1..9 empirical rates)
      Period 3: Synthetic Surge (1.35x pagi_1100 empirical rates, matching v9 Hard)
    Returns list of 3 dicts of per-arm total arrival rate (veh/s).
    """
    bins_path = BASE_DIR / "data" / "drone_real_bins_30s.csv"
    agg = {"siang_1200": {d: 0.0 for d in DIRECTIONS}, "pagi_1100": {d: 0.0 for d in DIRECTIONS}}
    dur = {"siang_1200": 0.0, "pagi_1100": 0.0}
    with open(bins_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            seg = row["segment"]
            if seg not in agg:
                continue
            dur[seg] += float(row["duration_sec"])
            agg[seg]["NORTH"] += float(row["north_total_veh"])
            agg[seg]["EAST"] += float(row["east_total_veh"])
            agg[seg]["SOUTH"] += float(row["south_total_veh"])
            agg[seg]["WEST"] += float(row["west_total_veh"])
    p1 = {d: agg["siang_1200"][d] / max(1.0, dur["siang_1200"]) for d in DIRECTIONS}
    p2 = {d: agg["pagi_1100"][d] / max(1.0, dur["pagi_1100"]) for d in DIRECTIONS}
    p3 = {d: 1.35 * p2[d] for d in DIRECTIONS}
    return [p1, p2, p3]


class MultiPeriodCarryoverSimulator:
    """
    SYNTHETIC K=3 multi-period sequential simulator with CONTINUOUS queue carryover across periods.
    Decision vector: 12-D x = [g1_N, g1_E, g1_S, g1_W, g2_N, g2_E, g2_S, g2_W, g3_N, g3_E, g3_S, g3_W].
    Queues carry over unbroken from warm-up -> P1 (Midday) -> P2 (Morning) -> P3 (1.35x Surge).
    """

    def __init__(self, period_sec: float = 275.0, warmup_sec: float = 120.0, dt: float = 0.5):
        self.period_sec = float(period_sec)
        self.warmup_sec = float(warmup_sec)
        self.dt = float(dt)
        self.period_rates = load_30s_period_arrival_rates()
        self.yellow_t = DEFAULT_YELLOW_TIME
        self.all_red_t = DEFAULT_ALL_RED_TIME
        self.startup_lost_t = DEFAULT_STARTUP_LOST_TIME
        self.end_gain_t = DEFAULT_END_GAIN_TIME
        self.sat_rates_vps = dict(MKJI_SAT_RATES_VPS)
        self.ltor_bypass = dict(LTOR_BYPASS_FRAC)

    def _get_stream(self, seed: int) -> tuple:
        key = ("v10_mp3", self.period_sec, self.warmup_sec, self.dt, int(seed))
        cached = _V10_ARRIVAL_CACHE.get(key)
        if cached is not None:
            return cached

        dt = self.dt
        w_steps = int(round(self.warmup_sec / dt))
        p_steps = int(round(self.period_sec / dt))
        total_steps = w_steps + 3 * p_steps
        rng = random.Random(int(seed))
        rand_fn = rng.random
        g0_e, g0_w = UPSTREAM_CLOCK_G0["EAST"], UPSTREAM_CLOCK_G0["WEST"]
        inv_cup10 = 10.0 / UPSTREAM_CLOCK_C

        # Precompute per-period Poisson exp thresholds
        per_eq = []
        per_el = []
        for p_idx in range(3):
            eq_d, el_d = [], []
            for d in DIRECTIONS:
                rate = self.period_rates[p_idx][d]
                lf = self.ltor_bypass[d]
                if d in MORNING_CYCLO_PROFILES:
                    prof = MORNING_CYCLO_PROFILES[d]
                    eq_d.append([math.exp(-rate * mult * (1.0 - lf) * dt) for mult in prof])
                    el_d.append([math.exp(-rate * mult * lf * dt) if lf > 0.0 else 1.0 for mult in prof])
                else:
                    eq_d.append([math.exp(-rate * (1.0 - lf) * dt)] * 10)
                    el_d.append([math.exp(-rate * lf * dt) if lf > 0.0 else 1.0] * 10)
            per_eq.append(eq_d)
            per_el.append(el_d)

        k0_l, k1_l, k2_l, k3_l = [], [], [], []
        b0_l, b1_l, b2_l, b3_l = [], [], [], []
        for s_i in range(total_steps):
            if s_i < w_steps:
                p_idx = 0
            else:
                p_idx = min(2, (s_i - w_steps) // p_steps)
            t_cur = s_i * dt
            be = min(9, int(((t_cur - g0_e) % UPSTREAM_CLOCK_C) * inv_cup10))
            bw = min(9, int(((t_cur - g0_w) % UPSTREAM_CLOCK_C) * inv_cup10))
            eq_p, el_p = per_eq[p_idx], per_el[p_idx]
            for kl, bl, eq_v, el_v in (
                (k0_l, b0_l, eq_p[0][0], el_p[0][0]),
                (k1_l, b1_l, eq_p[1][be], el_p[1][be]),
                (k2_l, b2_l, eq_p[2][0], el_p[2][0]),
                (k3_l, b3_l, eq_p[3][bw], el_p[3][bw]),
            ):
                k = 0
                pr = 1.0
                while True:
                    pr *= rand_fn()
                    if pr <= eq_v:
                        break
                    k += 1
                byp = 0
                if el_v < 1.0:
                    pr2 = 1.0
                    while True:
                        pr2 *= rand_fn()
                        if pr2 <= el_v:
                            break
                        byp += 1
                kl.append(k)
                bl.append(byp)

        stream = (k0_l, k1_l, k2_l, k3_l, b0_l, b1_l, b2_l, b3_l, w_steps, p_steps)
        _V10_ARRIVAL_CACHE[key] = stream
        if len(_V10_ARRIVAL_CACHE) > _V10_MAX_CACHE:
            _V10_ARRIVAL_CACHE.popitem(last=False)
        return stream

    def _build_windows(self, greens_4: Sequence[float]) -> Tuple[List[tuple], float]:
        g_map = {d: float(greens_4[i]) for i, d in enumerate(DIRECTIONS)}
        dir_to_idx = {"NORTH": 0, "EAST": 1, "SOUTH": 2, "WEST": 3}
        cursor = 0.0
        eg_usable = min(self.end_gain_t, self.yellow_t)
        windows = []
        for arm in REAL_PHASE_ORDER:
            gd = g_map[arm]
            ws = cursor + self.startup_lost_t
            we = cursor + gd + eg_usable
            if we > ws:
                windows.append((dir_to_idx[arm], ws, we, self.sat_rates_vps[arm]))
            cursor += gd + self.yellow_t + self.all_red_t
        return windows, cursor

    def run_simulation(self, x12: Sequence[float], seed: int = 42) -> dict:
        dt = self.dt
        k0_l, k1_l, k2_l, k3_l, b0_l, b1_l, b2_l, b3_l, w_steps, p_steps = self._get_stream(seed)
        win_cycles = [
            self._build_windows(x12[0:4]),
            self._build_windows(x12[4:8]),
            self._build_windows(x12[8:12]),
        ]
        total_steps = w_steps + 3 * p_steps
        q0 = q1 = q2 = q3 = 0.0
        w0 = w1 = w2 = w3 = 0.0
        a0 = a1 = a2 = a3 = 0
        qs0 = qs1 = qs2 = qs3 = 0.0
        n_rec = 0

        for step_idx in range(total_steps):
            recording = step_idx >= w_steps
            p_idx = 0 if not recording else min(2, (step_idx - w_steps) // p_steps)
            eff_windows, cycle_time = win_cycles[p_idx]

            k0, k1, k2, k3 = k0_l[step_idx], k1_l[step_idx], k2_l[step_idx], k3_l[step_idx]
            q0 += k0; q1 += k1; q2 += k2; q3 += k3
            if recording:
                a0 += k0 + b0_l[step_idx]; a1 += k1 + b1_l[step_idx]
                a2 += k2 + b2_l[step_idx]; a3 += k3 + b3_l[step_idx]

            t_local = (step_idx * dt) if not recording else ((step_idx - w_steps - p_idx * p_steps) * dt)
            c0 = t_local % cycle_time
            c1 = c0 + dt
            segs = ((c0, c1),) if c1 <= cycle_time else ((c0, cycle_time), (0.0, c1 - cycle_time))
            for sa, sb in segs:
                for arm_i, ws, we, cap_rate in eff_windows:
                    ov = (sb if sb < we else we) - (sa if sa > ws else ws)
                    if ov > 0.0:
                        cap = cap_rate * ov
                        if arm_i == 0:
                            q0 -= q0 if q0 < cap else cap
                        elif arm_i == 1:
                            q1 -= q1 if q1 < cap else cap
                        elif arm_i == 2:
                            q2 -= q2 if q2 < cap else cap
                        else:
                            q3 -= q3 if q3 < cap else cap

            if recording:
                w0 += q0 * dt; w1 += q1 * dt; w2 += q2 * dt; w3 += q3 * dt
                qs0 += q0; qs1 += q1; qs2 += q2; qs3 += q3
                n_rec += 1

        sum_arr = a0 + a1 + a2 + a3
        avg_wait = (w0 + w1 + w2 + w3) / max(1.0, float(sum_arr))
        avg_w_dir = {
            "NORTH": w0 / max(1.0, float(a0)),
            "EAST": w1 / max(1.0, float(a1)),
            "SOUTH": w2 / max(1.0, float(a2)),
            "WEST": w3 / max(1.0, float(a3)),
        }
        max_arm_w = max(avg_w_dir.values())
        return {
            "avg_wait_time_sec": round(avg_wait, 3),
            "max_arm_wait_sec": round(max_arm_w, 3),
            "avg_queue_veh": round((qs0 + qs1 + qs2 + qs3) / max(1.0, float(n_rec)), 3),
            "avg_wait_per_direction": {d: round(v, 2) for d, v in avg_w_dir.items()},
        }


class MultiPeriodTrafficEvaluator:
    """12-D Evaluator for E4a (K=3 sequential periods with continuous queue carryover)."""

    def __init__(
        self,
        eval_seeds: List[int],
        period_sec: float = 275.0,
        warmup_sec: float = 120.0,
        alpha_eq: float = ALPHA_EQ,
    ):
        self.eval_seeds = list(eval_seeds)
        self.alpha_eq = float(alpha_eq)
        self.g_min = G_MIN
        self.g_max = G_MAX
        self.bounds = [(G_MIN, G_MAX)] * 12
        self.period_c_max = [180.0, 180.0, 120.0]
        self.simulator = MultiPeriodCarryoverSimulator(period_sec=period_sec, warmup_sec=warmup_sec)
        self.eval_count = 0
        self.sim_call_count = 0

    def _check_12d(self, x12: List[float]) -> Tuple[bool, float]:
        feas = True
        pen = 0.0
        for p_idx in range(3):
            sub = x12[4 * p_idx : 4 * (p_idx + 1)]
            f_p, _ = check_feasibility(sub, g_min=G_MIN, g_max=G_MAX, cycle_max=self.period_c_max[p_idx])
            if not f_p:
                feas = False
            pen += compute_hard_penalty(sub, g_min=G_MIN, g_max=G_MAX, cycle_max=self.period_c_max[p_idx])
        return feas, pen

    def evaluate(self, x12: List[float]) -> dict:
        self.eval_count += 1
        xc = [float(v) for v in x12]
        is_feas, pen = self._check_12d(xc)
        runs = []
        for sd in self.eval_seeds:
            self.sim_call_count += 1
            runs.append(self.simulator.run_simulation(xc, seed=sd))
        k = float(len(runs))
        w_avg = sum(r["avg_wait_time_sec"] for r in runs) / k
        w_max = sum(r["max_arm_wait_sec"] for r in runs) / k
        j_cost = w_avg + self.alpha_eq * w_max + pen
        return {
            "x": xc,
            "avg_wait_sec": round(w_avg, 3),
            "max_arm_wait_sec": round(w_max, 3),
            "penalty": round(pen, 2),
            "objective_cost_J": round(j_cost, 4),
            "selection_fitness_F": round(1.0 / (1.0 + max(0.0, j_cost)), 6),
            "is_feasible": is_feas,
        }

    def evaluate_out_of_sample(self, x12: List[float], test_seeds: List[int]) -> dict:
        xc = [float(v) for v in x12]
        is_feas, pen = self._check_12d(xc)
        js, ws, wms = [], [], []
        for sd in test_seeds:
            r = self.simulator.run_simulation(xc, seed=sd)
            js.append(r["avg_wait_time_sec"] + self.alpha_eq * r["max_arm_wait_sec"] + pen)
            ws.append(r["avg_wait_time_sec"])
            wms.append(r["max_arm_wait_sec"])
        return {
            "x": xc,
            "is_feasible": is_feas,
            "oos_mean_J": round(float(np.mean(js)), 4),
            "oos_sd_J": round(float(np.std(js, ddof=1)), 4) if len(js) > 1 else 0.0,
            "oos_mean_W": round(float(np.mean(ws)), 3),
            "oos_mean_W_max": round(float(np.mean(wms)), 3),
            "per_seed_J": [round(float(v), 4) for v in js],
        }


# ─── E4b Synthetic Tightly Constrained Evaluator (High G_min + FOV Queue Caps) ─
E4B_G_MIN_VEC = [15.0, 20.0, 15.0, 18.0]  # N=15, E=20, S=15, W=18 s
E4B_G_MAX_VEC = [60.0, 60.0, 60.0, 60.0]
E4B_FOV_CAPS = {"EAST": 22.0, "WEST": 19.0}


class ConstrainedFOVTrafficEvaluator:
    """
    SYNTHETIC E4b Evaluator: per-arm minimum greens [15, 20, 15, 18] s, C <= 120 s on Hard,
    plus hard camera-FOV mean standing-queue caps (Q_EAST <= 22.0 veh, Q_WEST <= 19.0 veh).
    """

    def __init__(
        self,
        eval_seeds: List[int],
        complexity: str = "hard",
        horizon_sec: float = 275.0,
        warmup_sec: float = DEFAULT_WARMUP_SEC,
        alpha_eq: float = ALPHA_EQ,
        g_min_vec: Sequence[float] = E4B_G_MIN_VEC,
        g_max_vec: Sequence[float] = E4B_G_MAX_VEC,
        cycle_max: float = 120.0,
        fov_caps: Optional[Dict[str, float]] = None,
    ):
        self.eval_seeds = list(eval_seeds)
        self.complexity = complexity
        self.alpha_eq = float(alpha_eq)
        self.g_min_vec = [float(v) for v in g_min_vec]
        self.g_max_vec = [float(v) for v in g_max_vec]
        self.g_min = min(self.g_min_vec)
        self.g_max = max(self.g_max_vec)
        self.bounds = list(zip(self.g_min_vec, self.g_max_vec))
        self.cycle_max = float(cycle_max)
        self.fov_caps = dict(fov_caps) if fov_caps is not None else dict(E4B_FOV_CAPS)
        self.simulator = FastIntersectionSimulator(
            scenario_name=complexity, horizon_sec=horizon_sec, dt=0.5, warmup_sec=warmup_sec
        )
        self.eval_count = 0
        self.sim_call_count = 0

    def _structural_penalty(self, x: List[float]) -> Tuple[bool, float]:
        feas = True
        pen = 0.0
        for g, lo, hi in zip(x, self.g_min_vec, self.g_max_vec):
            if g < lo - 1e-9:
                feas = False
                pen += PENALTY_BOUND * ((lo - g) ** 2)
            elif g > hi + 1e-9:
                feas = False
                pen += PENALTY_BOUND * ((g - hi) ** 2)
        c = calculate_cycle_time(x)
        if c < CYCLE_MIN - 1e-9:
            feas = False
            pen += PENALTY_CYCLE * ((CYCLE_MIN - c) ** 2)
        elif c > self.cycle_max + 1e-9:
            feas = False
            pen += PENALTY_CYCLE * ((c - self.cycle_max) ** 2)
        return feas, pen

    def evaluate(self, x: List[float]) -> dict:
        self.eval_count += 1
        xc = [float(v) for v in x]
        s_feas, pen = self._structural_penalty(xc)
        runs = []
        for sd in self.eval_seeds:
            self.sim_call_count += 1
            runs.append(self.simulator.run_simulation(xc, seed=sd))
        k = float(len(runs))
        w_avg = sum(r["avg_wait_time_sec"] for r in runs) / k
        w_max = sum(r["max_arm_wait_sec"] for r in runs) / k
        q_e = sum(r["avg_queue_per_direction"]["EAST"] for r in runs) / k
        q_w = sum(r["avg_queue_per_direction"]["WEST"] for r in runs) / k

        q_feas = True
        if q_e > self.fov_caps["EAST"]:
            q_feas = False
            pen += 50.0 * ((q_e - self.fov_caps["EAST"]) ** 2)
        if q_w > self.fov_caps["WEST"]:
            q_feas = False
            pen += 50.0 * ((q_w - self.fov_caps["WEST"]) ** 2)

        is_feas = s_feas and q_feas
        j_raw = w_avg + self.alpha_eq * w_max
        j_cost = j_raw + pen
        return {
            "x": xc,
            "cycle_time": round(calculate_cycle_time(xc), 2),
            "avg_wait_sec": round(w_avg, 3),
            "max_arm_wait_sec": round(w_max, 3),
            "avg_q_east": round(q_e, 3),
            "avg_q_west": round(q_w, 3),
            "raw_J_eq": round(j_raw, 4),
            "penalty": round(pen, 2),
            "objective_cost_J": round(j_cost, 4),
            "selection_fitness_F": round(1.0 / (1.0 + max(0.0, j_cost)), 6),
            "is_feasible": is_feas,
            "queue_cap_feasible": q_feas,
        }

    def evaluate_out_of_sample(self, x: List[float], test_seeds: List[int]) -> dict:
        xc = [float(v) for v in x]
        s_feas, s_pen = self._structural_penalty(xc)
        js_raw, ws, wms, qes, qws = [], [], [], [], []
        for sd in test_seeds:
            r = self.simulator.run_simulation(xc, seed=sd)
            js_raw.append(r["avg_wait_time_sec"] + self.alpha_eq * r["max_arm_wait_sec"])
            ws.append(r["avg_wait_time_sec"])
            wms.append(r["max_arm_wait_sec"])
            qes.append(r["avg_queue_per_direction"]["EAST"])
            qws.append(r["avg_queue_per_direction"]["WEST"])
        mean_qe = float(np.mean(qes))
        mean_qw = float(np.mean(qws))
        q_feas = (mean_qe <= self.fov_caps["EAST"]) and (mean_qw <= self.fov_caps["WEST"])
        seed_viol_rate = float(
            np.mean([(qe > self.fov_caps["EAST"]) or (qw > self.fov_caps["WEST"]) for qe, qw in zip(qes, qws)])
        )
        pen_tot = s_pen
        if mean_qe > self.fov_caps["EAST"]:
            pen_tot += 50.0 * ((mean_qe - self.fov_caps["EAST"]) ** 2)
        if mean_qw > self.fov_caps["WEST"]:
            pen_tot += 50.0 * ((mean_qw - self.fov_caps["WEST"]) ** 2)
        return {
            "x": xc,
            "cycle_sec": round(calculate_cycle_time(xc), 2),
            "is_feasible": bool(s_feas and q_feas),
            "queue_cap_feasible": bool(q_feas),
            "oos_mean_J_raw": round(float(np.mean(js_raw)), 4),
            "oos_mean_J_pen": round(float(np.mean(js_raw)) + pen_tot, 4),
            "oos_sd_J": round(float(np.std(js_raw, ddof=1)), 4) if len(js_raw) > 1 else 0.0,
            "oos_mean_W": round(float(np.mean(ws)), 3),
            "oos_mean_W_max": round(float(np.mean(wms)), 3),
            "oos_mean_Q_east": round(mean_qe, 3),
            "oos_mean_Q_west": round(mean_qw, 3),
            "seed_cap_violation_rate": round(seed_viol_rate, 4),
            "per_seed_J": [round(float(v), 4) for v in js_raw],
        }
