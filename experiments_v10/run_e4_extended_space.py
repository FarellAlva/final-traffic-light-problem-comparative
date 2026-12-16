"""
experiments_v10/run_e4_extended_space.py
Experiment E4: Extended Decision Spaces (Explicitly Labeled SYNTHETIC).

  (E4a) SYNTHETIC 12-D Multi-Period Plan (K=3 sequential periods from data/drone_real_bins_30s.csv
        with CONTINUOUS inter-period queue carryover — no queue reset across P1->P2->P3):
        - Baselines:
            1. Independent Per-Period Webster-1D (3 x 1-D, carryover-unaware)
            2. Joint Carryover Webster-3D (searches [C1, C2, C3] directly inside carryover sim on VAL_SEEDS_20)
            3. 12-D Nelder-Mead (Carryover-Webster-warm-started, N=30, 3,000 sims/run)
        - Search solvers (N=30, 600 evals x R=5 = 3,000 sims/run, tested blindly on TEST_SEEDS_100):
            PSO, ABC, DE, Hybrid_v9, Hybrid_Tuned, CMA_ES, RandomSearch
        - Expanded 12-D budget check (1,200 evals x R=5 = 6,000 sims/run, N=30):
            PSO, DE, Hybrid_Tuned, CMA_ES (testing whether 12-D under-converges at 600 evals).

  (E4b) SYNTHETIC Tightly Constrained Plan (Hard regime + per-arm G_min=[15, 20, 15, 18] s,
        C <= 120 s, AND hard FOV standing-queue caps Q_EAST <= 22.0 veh, Q_WEST <= 19.0 veh):
        - Equal-strength baselines:
            1. Constrained Webster-1D (clamp-and-renormalize enforcing per-arm G_min & C <= 120 s,
               selecting best FOV-feasible cycle C* strictly on VAL_SEEDS_50)
            2. Constrained Nelder-Mead (warm-started from Constrained Webster-1D, N=30, 3,000 sims/run)
            3. Constrained 4-D Grid (2 s feasible lattice, ranked strictly on VAL_SEEDS_20)
        - Search solvers (N=30, 600 evals x R=5 = 3,000 sims/run, tested blindly on TEST_SEEDS_100):
            PSO, ABC, DE, Hybrid_v9, Hybrid_Tuned, CMA_ES
"""

import csv
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fitness import G_MAX, G_MIN, TrafficFitnessEvaluator, calculate_cycle_time
from headless_sim import DIRECTIONS, FastIntersectionSimulator, LTOR_BYPASS_FRAC, MKJI_SAT_RATES_VPS
from experiments_v10.solvers_v10 import (
    ABC_v10,
    CMAES_v10,
    DE_v10,
    E4B_FOV_CAPS,
    E4B_G_MAX_VEC,
    E4B_G_MIN_VEC,
    MAX_WORKERS,
    NelderMead_v10,
    PSO_v10,
    TEST_SEEDS_100,
    VAL_SEEDS_20,
    VAL_SEEDS_50,
    ConstrainedFOVTrafficEvaluator,
    MultiPeriodTrafficEvaluator,
    RandomSearch_v10,
    TunableHybridPSOABC_v10,
    apply_holm_to_pair_dicts,
    classify_pair,
    load_30s_period_arrival_rates,
    mean_ci95,
    train_seeds_for_run,
    webster_beta_split,
)

RESULTS_V9 = BASE_DIR / "results"
OUT_DIR = BASE_DIR / "results_v10"
OUT_DIR.mkdir(exist_ok=True)


def _period_webster_split(rates: Dict[str, float], c_target: float) -> List[float]:
    """Proportional Webster split for a single period given per-arm arrival rates (veh/s)."""
    intergreen = 16.0
    y = {d: (rates[d] * (1.0 - LTOR_BYPASS_FRAC[d])) / MKJI_SAT_RATES_VPS[d] for d in DIRECTIONS}
    Y = sum(y.values())
    tg = max(40.0, float(c_target) - intergreen)
    fixed = {d: round(max(G_MIN, min(G_MAX, tg * (y[d] / Y))), 1) for d in DIRECTIONS}
    for _ in range(15):
        cc = sum(fixed.values()) + intergreen
        if cc <= c_target + 1e-9:
            break
        exc = cc - c_target
        flex = [d for d in DIRECTIONS if fixed[d] > G_MIN + 1e-6]
        hr = sum(fixed[d] - G_MIN for d in flex)
        if hr <= 1e-9:
            break
        ratio = min(1.0, exc / hr)
        for d in flex:
            fixed[d] = round(max(G_MIN, fixed[d] - ratio * (fixed[d] - G_MIN)), 1)
    while sum(fixed.values()) + intergreen > c_target + 1e-9:
        flex = [d for d in DIRECTIONS if fixed[d] > G_MIN + 0.05]
        if not flex:
            break
        td = max(flex, key=lambda d: fixed[d])
        fixed[td] = round(fixed[td] - 0.1, 1)
    x = [round(fixed[d], 1) for d in DIRECTIONS]
    cyc = calculate_cycle_time(x)
    if cyc < 60.0:
        x[1] = round(x[1] + (60.0 - cyc), 1)
    return x


def _worker_e4a_web3d_batch(args):
    triples, val_seeds, period_rates = args
    ev = MultiPeriodTrafficEvaluator(eval_seeds=val_seeds[:1], period_sec=275.0, warmup_sec=120.0)
    out = []
    for c1, c2, c3 in triples:
        x12 = _period_webster_split(period_rates[0], c1) + _period_webster_split(period_rates[1], c2) + _period_webster_split(period_rates[2], c3)
        res = ev.evaluate_out_of_sample(x12, val_seeds)
        out.append((c1, c2, c3, x12, res["oos_mean_J"]))
    return out


def _worker_e4a_solver(args):
    method, max_evals, seed, anchor_x12, tuned_cfg = args
    ev = MultiPeriodTrafficEvaluator(eval_seeds=train_seeds_for_run(seed, r_reps=5), period_sec=275.0, warmup_sec=120.0)
    if method == "PSO":
        opt = PSO_v10(ev, population_size=30, dimension=12, max_evals=max_evals, seed=seed)
    elif method == "ABC":
        opt = ABC_v10(ev, SN=15, limit=180, dimension=12, max_evals=max_evals, seed=seed)
    elif method == "DE":
        opt = DE_v10(ev, population_size=30, dimension=12, max_evals=max_evals, seed=seed)
    elif method == "Hybrid_v9":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=12, max_evals=max_evals,
            bee_refinement_ratio=0.50, stagnation_limit=4, abc_limit=None, seed=seed, method_label="Hybrid_v9",
        )
    elif method == "Hybrid_Tuned":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=12, max_evals=max_evals,
            bee_refinement_ratio=tuned_cfg["bee_refinement_ratio"],
            stagnation_limit=tuned_cfg["stagnation_limit"],
            abc_limit=tuned_cfg["abc_limit"], seed=seed, method_label="Hybrid_Tuned",
        )
    elif method == "CMA_ES":
        opt = CMAES_v10(ev, dimension=12, max_evals=max_evals, sigma0=10.0, seed=seed)
    elif method == "RandomSearch":
        opt = RandomSearch_v10(ev, dimension=12, max_evals=max_evals, seed=seed)
    elif method == "NelderMead_WebWarm":
        opt = NelderMead_v10(ev, dimension=12, max_evals=max_evals, anchor_x=anchor_x12, n_starts=3, seed=seed)
    else:
        raise ValueError(method)

    res = opt.optimize()
    x12 = res["best_feasible_x"]
    oos = ev.evaluate_out_of_sample(x12, TEST_SEEDS_100)
    return {
        "method": method,
        "max_evals": max_evals,
        "sim_calls": res["sim_calls"],
        "seed": seed,
        "is_feasible": bool(res["is_feasible"] and oos["is_feasible"]),
        "runtime_sec": res["runtime_sec"],
        "x12_json": json.dumps(x12),
        "oos_mean_J": oos["oos_mean_J"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_W_max"],
    }


def _worker_e4b_grid_batch(args):
    cand_list, val_seeds = args
    ev = ConstrainedFOVTrafficEvaluator(eval_seeds=val_seeds[:1], complexity="hard")
    out = []
    for x in cand_list:
        r = ev.evaluate_out_of_sample(x, val_seeds)
        out.append((x, r["is_feasible"], r["oos_mean_J_raw"], r["oos_mean_J_pen"], r["oos_mean_Q_east"], r["oos_mean_Q_west"]))
    return out


def _worker_e4b_solver(args):
    method, seed, anchor_x, tuned_cfg = args
    ev = ConstrainedFOVTrafficEvaluator(eval_seeds=train_seeds_for_run(seed, r_reps=5), complexity="hard")
    bounds = ev.bounds
    if method == "PSO":
        opt = PSO_v10(ev, population_size=30, dimension=4, max_evals=600, bounds=bounds, seed=seed)
    elif method == "ABC":
        opt = ABC_v10(ev, SN=15, limit=60, dimension=4, max_evals=600, bounds=bounds, seed=seed)
    elif method == "DE":
        opt = DE_v10(ev, population_size=30, dimension=4, max_evals=600, bounds=bounds, seed=seed)
    elif method == "Hybrid_v9":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=0.50, stagnation_limit=4, abc_limit=None, bounds=bounds, seed=seed, method_label="Hybrid_v9",
        )
    elif method == "Hybrid_Tuned":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=tuned_cfg["bee_refinement_ratio"],
            stagnation_limit=tuned_cfg["stagnation_limit"],
            abc_limit=tuned_cfg["abc_limit"], bounds=bounds, seed=seed, method_label="Hybrid_Tuned",
        )
    elif method == "CMA_ES":
        opt = CMAES_v10(ev, dimension=4, max_evals=600, sigma0=6.0, bounds=bounds, seed=seed)
    elif method == "Constrained_NelderMead":
        opt = NelderMead_v10(ev, dimension=4, max_evals=600, bounds=bounds, anchor_x=anchor_x, n_starts=3, seed=seed)
    else:
        raise ValueError(method)

    res = opt.optimize()
    x = res["best_feasible_x"]
    oos = ev.evaluate_out_of_sample(x, TEST_SEEDS_100)
    return {
        "method": method,
        "seed": seed,
        "sim_calls": res["sim_calls"],
        "runtime_sec": res["runtime_sec"],
        "train_feasible": res["is_feasible"],
        "oos_feasible": oos["is_feasible"],
        "queue_cap_feasible": oos["queue_cap_feasible"],
        "g_north": x[0], "g_east": x[1], "g_south": x[2], "g_west": x[3],
        "cycle_sec": oos["cycle_sec"],
        "oos_mean_J_raw": oos["oos_mean_J_raw"],
        "oos_mean_J_pen": oos["oos_mean_J_pen"],
        "oos_mean_W": oos["oos_mean_W"],
        "oos_mean_W_max": oos["oos_mean_W_max"],
        "oos_mean_Q_east": oos["oos_mean_Q_east"],
        "oos_mean_Q_west": oos["oos_mean_Q_west"],
        "seed_cap_violation_rate": oos["seed_cap_violation_rate"],
    }


def main():
    t0 = time.perf_counter()
    tuned_cfg = json.loads((OUT_DIR / "e5_hybrid_tuned_config.json").read_text(encoding="utf-8"))
    v8_json = json.loads((RESULTS_V9 / "v8_verification_experiments.json").read_text(encoding="utf-8"))
    print(f"=== [E4] SYNTHETIC EXTENDED SPACES: 12-D MULTI-PERIOD & TIGHTLY CONSTRAINED ({MAX_WORKERS} workers) ===")

    # ── E4a: SYNTHETIC 12-D Multi-Period Continuous Carryover ──
    print("\n  [E4a] Building K=3 continuous-carryover Webster baselines (Per-Period & Joint 3-D)...")
    ta = time.perf_counter()
    period_rates = load_30s_period_arrival_rates()
    ev_mp_test = MultiPeriodTrafficEvaluator(eval_seeds=TEST_SEEDS_100[:1], period_sec=275.0, warmup_sec=120.0)

    # Baseline 1: Independent Per-Period Webster-1D (from v9 single-period Webster-1D)
    x12_per_period = (
        v8_json["exp1_webster_1d"]["easy"]["equity_delay"]["best_x"]
        + v8_json["exp1_webster_1d"]["medium"]["equity_delay"]["best_x"]
        + v8_json["exp1_webster_1d"]["hard"]["equity_delay"]["best_x"]
    )
    oos_pp_w1d = ev_mp_test.evaluate_out_of_sample(x12_per_period, TEST_SEEDS_100)

    # Baseline 2: Joint Carryover Webster-3D (coarse 6x6x5=180 triples on VAL_SEEDS_20 + local +-5s step 2s refinement)
    c1_grid = [60, 68, 76, 84, 96, 110]
    c2_grid = [64, 72, 80, 90, 102, 115]
    c3_grid = [84, 92, 100, 108, 116]
    coarse_triples = [(c1, c2, c3) for c1 in c1_grid for c2 in c2_grid for c3 in c3_grid]
    chunks = [coarse_triples[i::MAX_WORKERS] for i in range(MAX_WORKERS)]
    coarse_res = []
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for batch in ex.map(_worker_e4a_web3d_batch, [(ch, VAL_SEEDS_20, period_rates) for ch in chunks if ch]):
            coarse_res.extend(batch)
    best_c1, best_c2, best_c3, _, _ = min(coarse_res, key=lambda r: r[4])

    # Local 3-D refinement around best coarse triple (step 2 s, +-4 s -> 5x5x5 = 125 triples)
    fine_triples = [
        (max(60, min(180, best_c1 + d1)), max(60, min(180, best_c2 + d2)), max(60, min(120, best_c3 + d3)))
        for d1 in (-4, -2, 0, 2, 4)
        for d2 in (-4, -2, 0, 2, 4)
        for d3 in (-4, -2, 0, 2, 4)
    ]
    fine_triples = sorted(set(fine_triples))
    f_chunks = [fine_triples[i::MAX_WORKERS] for i in range(MAX_WORKERS)]
    fine_res = []
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for batch in ex.map(_worker_e4a_web3d_batch, [(ch, VAL_SEEDS_20, period_rates) for ch in f_chunks if ch]):
            fine_res.extend(batch)
    w3d_c1, w3d_c2, w3d_c3, x12_web3d, w3d_val_j = min(fine_res, key=lambda r: r[4])
    w3d_sims = (len(coarse_triples) + len(fine_triples)) * len(VAL_SEEDS_20)
    oos_web3d = ev_mp_test.evaluate_out_of_sample(x12_web3d, TEST_SEEDS_100)
    print(f"  [E4a] PerPeriod-Web1D={oos_pp_w1d['oos_mean_J']:.2f} s | Carryover-Web3D={oos_web3d['oos_mean_J']:.2f} s "
          f"(C*=[{w3d_c1},{w3d_c2},{w3d_c3}], {w3d_sims:,} val sims)")

    # 12-D Solvers: 600 evals (3,000 sims) for all 8 methods + 1,200 evals (6,000 sims) check for 4 top methods
    e4a_tasks = []
    for m in ("PSO", "ABC", "DE", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES", "RandomSearch", "NelderMead_WebWarm"):
        for sd in range(1, 31):
            e4a_tasks.append((m, 600, sd, x12_web3d, tuned_cfg))
    for m in ("PSO", "DE", "Hybrid_Tuned", "CMA_ES"):
        for sd in range(1, 31):
            e4a_tasks.append((m, 1200, sd, x12_web3d, tuned_cfg))

    print(f"  [E4a] Launching {len(e4a_tasks)} 12-D multi-period runs (600 & 1,200 eval budgets, N=30)...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        e4a_rows = list(ex.map(_worker_e4a_solver, e4a_tasks))
    print(f"  [E4a] Completed {len(e4a_rows)} 12-D runs in {time.perf_counter() - ta:.1f} s!")

    with open(OUT_DIR / "e4a_multiperiod_12d_runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(e4a_rows[0].keys()))
        w.writeheader()
        w.writerows(e4a_rows)

    e4a_summary = {
        "label": "SYNTHETIC_12D_MULTIPERIOD_CARRYOVER",
        "period_sec": 275.0,
        "total_horizon_sec": 825.0,
        "period_rates_vps": period_rates,
        "PerPeriod_Webster_1D": {
            "x12": x12_per_period, "sim_calls": 15150,
            "oos_mean_J": oos_pp_w1d["oos_mean_J"], "oos_sd_seed_J": oos_pp_w1d["oos_sd_J"],
            "oos_ci95_seed_J": mean_ci95(oos_pp_w1d["per_seed_J"])[2],
            "oos_mean_W": oos_pp_w1d["oos_mean_W"], "oos_mean_W_max": oos_pp_w1d["oos_mean_W_max"],
        },
        "Carryover_Webster_3D": {
            "cycles": [w3d_c1, w3d_c2, w3d_c3], "x12": x12_web3d, "sim_calls": w3d_sims,
            "oos_mean_J": oos_web3d["oos_mean_J"], "oos_sd_seed_J": oos_web3d["oos_sd_J"],
            "oos_ci95_seed_J": mean_ci95(oos_web3d["per_seed_J"])[2],
            "oos_mean_W": oos_web3d["oos_mean_W"], "oos_mean_W_max": oos_web3d["oos_mean_W_max"],
        },
        "solvers": {},
    }
    holm_e4a = []
    w3d_val_oos = oos_web3d["oos_mean_J"]
    pp_val_oos = oos_pp_w1d["oos_mean_J"]
    for mevals in (600, 1200):
        ms = ("PSO", "ABC", "DE", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES", "RandomSearch", "NelderMead_WebWarm") if mevals == 600 else ("PSO", "DE", "Hybrid_Tuned", "CMA_ES")
        for m in ms:
            key = f"{m}_{mevals}eval"
            sub = sorted([r for r in e4a_rows if r["method"] == m and r["max_evals"] == mevals], key=lambda r: r["seed"])
            arr = np.array([r["oos_mean_J"] for r in sub], dtype=float)
            jm, jsd, jci = mean_ci95(arr)
            med_idx = int(np.argmin(np.abs(arr - np.median(arr))))
            vs_w3 = classify_pair(arr, np.full(30, w3d_val_oos), w3d_val_oos, name_a=key, name_b="Carryover_Web3D")
            vs_pp = classify_pair(arr, np.full(30, pp_val_oos), pp_val_oos, name_a=key, name_b="PerPeriod_Web1D")
            holm_e4a.extend([vs_w3, vs_pp])
            e4a_summary["solvers"][key] = {
                "method": m, "max_evals": mevals, "sim_calls_per_run": mevals * 5,
                "n_runs": len(sub), "feasible_rate": round(float(np.mean([r["is_feasible"] for r in sub])), 4),
                "oos_mean_J": jm, "oos_sd_run_J": jsd, "oos_ci95_J": jci,
                "oos_mean_W": round(float(np.mean([r["oos_mean_W"] for r in sub])), 3),
                "oos_mean_W_max": round(float(np.mean([r["oos_mean_W_max"] for r in sub])), 3),
                "rep_median_x12": json.loads(sub[med_idx]["x12_json"]),
                "vs_Carryover_Web3D": vs_w3,
                "vs_PerPeriod_Web1D": vs_pp,
            }
            print(f"  [E4a] {key:25s}: J={jm:.2f}±{jsd:.2f} | vs Web3D({w3d_val_oos:.2f}): {vs_w3['hl_pct']:+.2f}% ({vs_w3['verdict']})")
    apply_holm_to_pair_dicts(holm_e4a)

    # ── E4b: SYNTHETIC Tightly Constrained Plan (High G_min + Hard FOV Queue Caps) ──
    print("\n  [E4b] Running Tightly Constrained Hard regime (G_min=[15,20,15,18] s, C<=120 s, Q_E<=22, Q_W<=19)...")
    tb = time.perf_counter()
    ev_c_val = ConstrainedFOVTrafficEvaluator(eval_seeds=VAL_SEEDS_50[:1], complexity="hard")
    ev_c_test = ConstrainedFOVTrafficEvaluator(eval_seeds=TEST_SEEDS_100[:1], complexity="hard")

    # Baseline 1: Constrained Webster-1D (clamp-and-renormalize, C in [84, 120] step 1s = 37 cycles x 50 val = 1,850 sims)
    cw_cands = []
    for c_t in range(84, 121, 1):
        x_c = webster_beta_split(ev_c_val.simulator, float(c_t), beta=1.0, g_min_vec=E4B_G_MIN_VEC, g_max_vec=E4B_G_MAX_VEC)
        vr = ev_c_val.evaluate_out_of_sample(x_c, VAL_SEEDS_50)
        cw_cands.append((c_t, x_c, vr["is_feasible"], vr["oos_mean_J_raw"], vr["oos_mean_J_pen"], vr["oos_mean_Q_east"], vr["oos_mean_Q_west"]))
    cw_cands.sort(key=lambda r: (0 if r[2] else 1, r[4]))
    best_cw_c, best_cw_x, cw_val_feas, _, _, _, _ = cw_cands[0]
    oos_cw1d = ev_c_test.evaluate_out_of_sample(best_cw_x, TEST_SEEDS_100)
    print(f"  [E4b] Constrained-Web1D: C*={best_cw_c}s x={best_cw_x} feas={oos_cw1d['is_feasible']} "
          f"J={oos_cw1d['oos_mean_J_raw']:.2f} (Q_E={oos_cw1d['oos_mean_Q_east']:.2f}, Q_W={oos_cw1d['oos_mean_Q_west']:.2f})")

    # Baseline 3: Constrained 4-D Feasible Grid (step 3 s over sum(g) <= 104, g >= [15,20,15,18])
    grid_cands = []
    for gn in range(15, 31, 3):
        for gs in range(15, 28, 3):
            for gw in range(18, 37, 3):
                max_ge = min(56, 104 - gn - gs - gw)
                for ge in range(20, max_ge + 1, 3):
                    if gn + ge + gs + gw >= 84:
                        grid_cands.append([float(gn), float(ge), float(gs), float(gw)])
    g_chunks = [grid_cands[i::MAX_WORKERS] for i in range(MAX_WORKERS)]
    g_res = []
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for batch in ex.map(_worker_e4b_grid_batch, [(ch, VAL_SEEDS_20) for ch in g_chunks if ch]):
            g_res.extend(batch)
    g_res.sort(key=lambda r: (0 if r[1] else 1, r[3]))
    best_grid_x = g_res[0][0]
    grid_sims = len(grid_cands) * len(VAL_SEEDS_20)
    oos_cgrid = ev_c_test.evaluate_out_of_sample(best_grid_x, TEST_SEEDS_100)
    print(f"  [E4b] Constrained-4D-Grid ({len(grid_cands)} pts, {grid_sims:,} val sims): x={best_grid_x} feas={oos_cgrid['is_feasible']} "
          f"J={oos_cgrid['oos_mean_J_raw']:.2f} (Q_E={oos_cgrid['oos_mean_Q_east']:.2f}, Q_W={oos_cgrid['oos_mean_Q_west']:.2f})")

    # Constrained Solvers (N=30, 600 evals x R=5 = 3,000 sims/run)
    e4b_methods = ("Constrained_NelderMead", "PSO", "ABC", "DE", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES")
    e4b_tasks = [(m, sd, best_cw_x, tuned_cfg) for m in e4b_methods for sd in range(1, 31)]
    print(f"  [E4b] Launching {len(e4b_tasks)} constrained solver runs (7 methods x N=30)...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        e4b_rows = list(ex.map(_worker_e4b_solver, e4b_tasks))
    print(f"  [E4b] Completed E4b in {time.perf_counter() - tb:.1f} s!")

    with open(OUT_DIR / "e4b_constrained_fov_runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(e4b_rows[0].keys()))
        w.writeheader()
        w.writerows(e4b_rows)

    e4b_summary = {
        "label": "SYNTHETIC_CONSTRAINED_HIGH_GMIN_FOV_CAPS",
        "g_min_vec": E4B_G_MIN_VEC,
        "cycle_max": 120.0,
        "fov_caps": E4B_FOV_CAPS,
        "Constrained_Webster_1D": {
            "C_star": best_cw_c, "x": best_cw_x, "sim_calls": 37 * 50,
            "oos_feasible": oos_cw1d["is_feasible"],
            "oos_mean_J_raw": oos_cw1d["oos_mean_J_raw"],
            "oos_mean_J_pen": oos_cw1d["oos_mean_J_pen"],
            "oos_ci95_seed_J": mean_ci95(oos_cw1d["per_seed_J"])[2],
            "oos_mean_Q_east": oos_cw1d["oos_mean_Q_east"],
            "oos_mean_Q_west": oos_cw1d["oos_mean_Q_west"],
            "seed_cap_violation_rate": oos_cw1d["seed_cap_violation_rate"],
        },
        "Constrained_4D_Grid": {
            "x": best_grid_x, "n_candidates": len(grid_cands), "sim_calls": grid_sims,
            "oos_feasible": oos_cgrid["is_feasible"],
            "oos_mean_J_raw": oos_cgrid["oos_mean_J_raw"],
            "oos_mean_J_pen": oos_cgrid["oos_mean_J_pen"],
            "oos_ci95_seed_J": mean_ci95(oos_cgrid["per_seed_J"])[2],
            "oos_mean_Q_east": oos_cgrid["oos_mean_Q_east"],
            "oos_mean_Q_west": oos_cgrid["oos_mean_Q_west"],
            "seed_cap_violation_rate": oos_cgrid["seed_cap_violation_rate"],
        },
        "solvers": {},
    }
    holm_e4b = []
    cw_ref = oos_cw1d["oos_mean_J_raw"]
    cg_ref = oos_cgrid["oos_mean_J_raw"]
    for m in e4b_methods:
        sub = sorted([r for r in e4b_rows if r["method"] == m], key=lambda r: r["seed"])
        arr_raw = np.array([r["oos_mean_J_raw"] for r in sub], dtype=float)
        arr_pen = np.array([r["oos_mean_J_pen"] for r in sub], dtype=float)
        feas_sub = [r["oos_mean_J_raw"] for r in sub if r["oos_feasible"]]
        jm, jsd, jci = mean_ci95(arr_raw)
        fm, fsd, fci = mean_ci95(feas_sub) if feas_sub else (float("nan"), 0.0, [float("nan"), float("nan")])
        med_idx = int(np.argmin(np.abs(arr_pen - np.median(arr_pen))))
        vs_cw = classify_pair(arr_pen, np.full(30, oos_cw1d["oos_mean_J_pen"]), oos_cw1d["oos_mean_J_pen"], name_a=m, name_b="Constr_Web1D")
        vs_cg = classify_pair(arr_pen, np.full(30, oos_cgrid["oos_mean_J_pen"]), oos_cgrid["oos_mean_J_pen"], name_a=m, name_b="Constr_Grid")
        holm_e4b.extend([vs_cw, vs_cg])
        e4b_summary["solvers"][m] = {
            "n_runs": len(sub), "sim_calls_per_run": 3000,
            "oos_feasible_rate": round(float(np.mean([r["oos_feasible"] for r in sub])), 4),
            "oos_mean_J_raw_all": jm, "oos_sd_J_raw_all": jsd, "oos_ci95_J_raw_all": jci,
            "oos_mean_J_feasible_only": fm, "oos_sd_J_feasible_only": fsd, "oos_ci95_J_feasible_only": fci,
            "oos_mean_J_pen": round(float(arr_pen.mean()), 4),
            "oos_mean_Q_east": round(float(np.mean([r["oos_mean_Q_east"] for r in sub])), 3),
            "oos_mean_Q_west": round(float(np.mean([r["oos_mean_Q_west"] for r in sub])), 3),
            "mean_seed_cap_violation_rate": round(float(np.mean([r["seed_cap_violation_rate"] for r in sub])), 4),
            "rep_median_x": [sub[med_idx]["g_north"], sub[med_idx]["g_east"], sub[med_idx]["g_south"], sub[med_idx]["g_west"]],
            "vs_Constrained_Web1D": vs_cw,
            "vs_Constrained_Grid": vs_cg,
        }
        print(f"  [E4b] {m:24s}: Feas={e4b_summary['solvers'][m]['oos_feasible_rate']*100:5.1f}% | "
              f"J_raw={jm:.2f}±{jsd:.2f} (Q_E={e4b_summary['solvers'][m]['oos_mean_Q_east']:.1f}, Q_W={e4b_summary['solvers'][m]['oos_mean_Q_west']:.1f}) | "
              f"vs CW1D({cw_ref:.2f}): {vs_cw['hl_pct']:+.2f}% ({vs_cw['verdict']})")
    apply_holm_to_pair_dicts(holm_e4b)

    out_summary = {
        "meta": {"elapsed_sec": round(time.perf_counter() - t0, 2), "workers": MAX_WORKERS},
        "e4a_multiperiod_12d": e4a_summary,
        "e4b_constrained_fov": e4b_summary,
    }
    (OUT_DIR / "e4_summary.json").write_text(json.dumps(out_summary, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] E4 complete in {out_summary['meta']['elapsed_sec']} s -> {OUT_DIR / 'e4_summary.json'}")


if __name__ == "__main__":
    main()
