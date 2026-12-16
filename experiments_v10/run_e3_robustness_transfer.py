"""
experiments_v10/run_e3_robustness_transfer.py
Experiment E3: Robustness & Out-of-Distribution Transfer.

  (E3a) Cross-Session Transfer (Morning <-> Midday):
        - Evaluate Morning (Medium)-optimized plans blindly on Midday (Easy, 100 unseen test seeds)
        - Evaluate Midday (Easy)-optimized plans blindly on Morning (Medium, 100 unseen test seeds)
        - Covers Webster_Clamped, Webster_1D, NelderMead_WebWarm, PSO, ABC, DE, Hybrid_v9,
          Hybrid_Tuned, CMA_ES (N=30 paired runs for stochastic solvers).
        - Reports Mean J_eq, 95% CI, P90 delay, and degradation vs. target-session in-distribution optimum.

  (E3b) Synthetic Input Perturbation (+/-15% per-arm saturation & arrival multipliers on Hard):
        - 100 fixed LHS/seeded perturbed scenarios (50 train + 50 disjoint unseen test scenarios).
        - Equal information parity:
            * Robust Webster-1D (Mean & CVaR_85): selects C* on exact 50 train scenarios (3,050 sims).
            * Robust Webster-(C, beta) (Mean & CVaR_85): selects (C*, beta*) on exact 50 train scenarios.
            * Robust Metaheuristics (PSO, ABC, DE, Hybrid_v9, Hybrid_Tuned, CMA_ES, N=30):
              optimize Mean AND CVaR_85 using 600 evals x 5 stratified train scenarios = 3,000 sims/run.
            * Nominal-only versions of ALL methods evaluated on the same 50 unseen test scenarios.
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

from de_ga_optimizers import compute_webster_optimal_plan
from fitness import G_MAX, G_MIN, TrafficFitnessEvaluator, calculate_cycle_time
from headless_sim import DIRECTIONS
from experiments_v10.solvers_v10 import (
    ABC_v10,
    CMAES_v10,
    DE_v10,
    MAX_WORKERS,
    NelderMead_v10,
    PSO_v10,
    TEST_SEEDS_100,
    PerturbedIntersectionSimulator,
    PerturbedScenarioEvaluator,
    TunableHybridPSOABC_v10,
    apply_holm_to_pair_dicts,
    classify_pair,
    exact_cvar,
    mean_ci95,
    train_seeds_for_run,
    webster_beta_split,
)

RESULTS_V9 = BASE_DIR / "results"
OUT_DIR = BASE_DIR / "results_v10"
OUT_DIR.mkdir(exist_ok=True)
E3B_BETAS = [0.25, 0.50, 0.75, 1.00, 1.25]


def generate_perturbed_scenarios(n_total: int = 100, master_seed: int = 202610) -> List[dict]:
    """Generates 100 fixed reproducible per-arm +/-15% saturation & arrival perturbed scenarios."""
    rng = np.random.default_rng(master_seed)
    scenarios = []
    for idx in range(n_total):
        sat_mult = {d: round(float(rng.uniform(0.85, 1.15)), 4) for d in DIRECTIONS}
        arr_mult = {d: round(float(rng.uniform(0.85, 1.15)), 4) for d in DIRECTIONS}
        # Severity index = EAST dominant load ratio + mean load ratio (for clean quintile stratification)
        severity = (arr_mult["EAST"] / sat_mult["EAST"]) * 0.6 + 0.4 * float(
            np.mean([arr_mult[d] / sat_mult[d] for d in DIRECTIONS])
        )
        scenarios.append({
            "scenario_id": idx,
            "split": "train" if idx < 50 else "test",
            "seed": 8000 + idx,
            "sat_mult": sat_mult,
            "arr_mult": arr_mult,
            "severity": round(severity, 5),
        })
    return scenarios


def _worker_eval_transfer(args):
    src_comp, tgt_comp, method, seed, x = args
    c_max = 120.0 if tgt_comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=tgt_comp, horizon_sec=275.0, dt=0.5,
        eval_seeds=TEST_SEEDS_100[:1], objective_mode="equity_delay", cycle_max_override=c_max,
    )
    js, ws, wms = [], [], []
    for sd in TEST_SEEDS_100:
        r = ev.simulator.run_simulation(x, seed=sd)
        js.append(r["avg_wait_time_sec"] + 0.50 * r["max_arm_wait_sec"])
        ws.append(r["avg_wait_time_sec"])
        wms.append(r["max_arm_wait_sec"])
    return {
        "direction": f"{src_comp}_to_{tgt_comp}",
        "src_comp": src_comp,
        "tgt_comp": tgt_comp,
        "method": method,
        "seed": seed,
        "x": x,
        "cycle_sec": round(calculate_cycle_time(x), 2),
        "transfer_mean_J": round(float(np.mean(js)), 4),
        "transfer_p90_J": round(float(np.percentile(js, 90)), 4),
        "transfer_mean_W": round(float(np.mean(ws)), 3),
        "transfer_mean_W_max": round(float(np.mean(wms)), 3),
        "per_seed_J": [round(v, 4) for v in js],
    }


def _worker_nm_source(args):
    comp, seed = args
    c_max = 120.0 if comp == "hard" else 180.0
    ev = TrafficFitnessEvaluator(
        complexity=comp, horizon_sec=275.0, dt=0.5,
        eval_seeds=train_seeds_for_run(seed, r_reps=5), objective_mode="equity_delay", cycle_max_override=c_max,
    )
    x_w = compute_webster_optimal_plan(ev, clamp_cycle=True)["best_feasible_x"]
    ev.eval_count = 0
    ev.sim_call_count = 0
    res = NelderMead_v10(ev, dimension=4, max_evals=600, anchor_x=x_w, n_starts=3, seed=seed).optimize()
    return comp, seed, res["best_feasible_x"]


def _worker_e3b_eval_plan_on_scenarios(args):
    label, x, scenarios = args
    ev = PerturbedScenarioEvaluator(scenarios, base_complexity="hard", agg_mode="mean")
    res = ev.evaluate(x)
    return label, x, res["mean_J"], res["cvar85_J"], res["p90_J"], res["avg_wait_sec"], res["max_arm_wait_sec"], res["per_scenario_J"]


def _worker_e3b_robust_solver(args):
    method, agg_mode, seed, train_5, test_50, tuned_cfg = args
    ev = PerturbedScenarioEvaluator(train_5, base_complexity="hard", agg_mode=agg_mode)
    if method == "PSO":
        opt = PSO_v10(ev, population_size=30, dimension=4, max_evals=600, seed=seed)
    elif method == "ABC":
        opt = ABC_v10(ev, SN=15, limit=60, dimension=4, max_evals=600, seed=seed)
    elif method == "DE":
        opt = DE_v10(ev, population_size=30, dimension=4, max_evals=600, seed=seed)
    elif method == "Hybrid_v9":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=0.50, stagnation_limit=4, abc_limit=None, seed=seed, method_label="Hybrid_v9",
        )
    elif method == "Hybrid_Tuned":
        opt = TunableHybridPSOABC_v10(
            ev, population_size=30, dimension=4, max_evals=600,
            bee_refinement_ratio=tuned_cfg["bee_refinement_ratio"],
            stagnation_limit=tuned_cfg["stagnation_limit"],
            abc_limit=tuned_cfg["abc_limit"], seed=seed, method_label="Hybrid_Tuned",
        )
    elif method == "CMA_ES":
        opt = CMAES_v10(ev, dimension=4, max_evals=600, sigma0=10.0, seed=seed)
    else:
        raise ValueError(method)

    res = opt.optimize()
    x = res["best_feasible_x"]
    ev_test = PerturbedScenarioEvaluator(test_50, base_complexity="hard", agg_mode=agg_mode)
    t_res = ev_test.evaluate(x)
    return {
        "method": method,
        "agg_mode": agg_mode,
        "seed": seed,
        "is_feasible": res["is_feasible"],
        "sim_calls": res["sim_calls"],
        "runtime_sec": res["runtime_sec"],
        "g_north": x[0], "g_east": x[1], "g_south": x[2], "g_west": x[3],
        "cycle_sec": round(calculate_cycle_time(x), 2),
        "test_mean_J": t_res["mean_J"],
        "test_cvar85_J": t_res["cvar85_J"],
        "test_p90_J": t_res["p90_J"],
        "test_mean_W": t_res["avg_wait_sec"],
        "test_mean_W_max": t_res["max_arm_wait_sec"],
    }


def _worker_e3b_webster_cand(args):
    beta, c_t, train_50 = args
    sim_nom = PerturbedIntersectionSimulator("hard")
    x = webster_beta_split(sim_nom, float(c_t), beta=beta)
    ev = PerturbedScenarioEvaluator(train_50, base_complexity="hard", agg_mode="mean")
    r = ev.evaluate(x)
    return {
        "beta": beta, "cycle": float(c_t), "x": x,
        "train_mean_J": r["mean_J"], "train_cvar85_J": r["cvar85_J"], "train_p90_J": r["p90_J"],
    }


def load_plans_by_comp(n_runs: int = 30) -> Dict[Tuple[str, str], List[Tuple[int, List[float]]]]:
    plans: Dict[Tuple[str, str], List[Tuple[int, List[float]]]] = {}
    mmap = {"Hybrid_PSO_ABC": "Hybrid_v9"}
    with open(RESULTS_V9 / "comparative_experiments.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sd = int(row["seed"])
            if not (1 <= sd <= n_runs):
                continue
            m = mmap.get(row["method"], row["method"])
            if m in ("PSO", "ABC", "DE", "Hybrid_v9"):
                plans.setdefault((row["complexity"], m), []).append(
                    (sd, [float(row["g_north"]), float(row["g_east"]), float(row["g_south"]), float(row["g_west"])])
                )
    with open(OUT_DIR / "e5b_hybrid_tuned_and_cmaes_runs.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sd = int(row["seed"])
            if row["objective_mode"] == "equity_delay" and 1 <= sd <= n_runs:
                plans.setdefault((row["complexity"], row["method"]), []).append(
                    (sd, [float(row["g_north"]), float(row["g_east"]), float(row["g_south"]), float(row["g_west"])])
                )
    for k in plans:
        plans[k].sort(key=lambda t: t[0])
    return plans


def main():
    t0 = time.perf_counter()
    tuned_cfg = json.loads((OUT_DIR / "e5_hybrid_tuned_config.json").read_text(encoding="utf-8"))
    v8_json = json.loads((RESULTS_V9 / "v8_verification_experiments.json").read_text(encoding="utf-8"))
    print(f"=== [E3] CROSS-SESSION TRANSFER & +/-15% PERTURBATION ROBUSTNESS ({MAX_WORKERS} workers) ===")

    # ── E3a: Cross-Session Transfer (Morning <-> Midday) ──
    print("\n  [E3a] Evaluating Morning (Medium) <-> Midday (Easy) cross-session transfer (N=30)...")
    ta = time.perf_counter()
    plans = load_plans_by_comp(n_runs=30)

    # Also generate N=30 NelderMead_WebWarm plans for easy & medium so NM has full 30-run CIs
    nm_tasks = [(comp, sd) for comp in ("easy", "medium", "hard") for sd in range(1, 31)]
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for comp, sd, x_nm in ex.map(_worker_nm_source, nm_tasks):
            plans.setdefault((comp, "NelderMead_WebWarm"), []).append((sd, x_nm))
    for comp in ("easy", "medium", "hard"):
        plans[(comp, "NelderMead_WebWarm")].sort(key=lambda t: t[0])

    # Deterministic Webster_Clamped & Webster_1D plans
    det_plans = {}
    for comp in ("easy", "medium", "hard"):
        c_max = 120.0 if comp == "hard" else 180.0
        ev_d = TrafficFitnessEvaluator(complexity=comp, horizon_sec=275.0, dt=0.5, eval_seed=5000, cycle_max_override=c_max)
        det_plans[(comp, "Webster_Clamped")] = compute_webster_optimal_plan(ev_d, clamp_cycle=True)["best_feasible_x"]
        det_plans[(comp, "Webster_1D")] = v8_json["exp1_webster_1d"][comp]["equity_delay"]["best_x"]

    transfer_tasks = []
    for src, tgt in (("medium", "easy"), ("easy", "medium")):
        for dm in ("Webster_Clamped", "Webster_1D"):
            transfer_tasks.append((src, tgt, dm, 0, det_plans[(src, dm)]))
        for sm in ("NelderMead_WebWarm", "PSO", "ABC", "DE", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES"):
            for sd, x_p in plans[(src, sm)]:
                transfer_tasks.append((src, tgt, sm, sd, x_p))

    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        e3a_rows = list(ex.map(_worker_eval_transfer, transfer_tasks))
    print(f"  [E3a] Completed {len(e3a_rows)} transfer evaluations in {time.perf_counter() - ta:.1f} s!")

    e3a_csv_rows = [{k: v for k, v in r.items() if k not in ("per_seed_J", "x")} | {
        "g_north": r["x"][0], "g_east": r["x"][1], "g_south": r["x"][2], "g_west": r["x"][3]
    } for r in e3a_rows]
    with open(OUT_DIR / "e3a_cross_session_transfer.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(e3a_csv_rows[0].keys()))
        w.writeheader()
        w.writerows(e3a_csv_rows)

    e3a_summary = {}
    holm_e3a = []
    for src, tgt in (("medium", "easy"), ("easy", "medium")):
        dkey = f"{src}_to_{tgt}"
        in_dist_opt = v8_json["exp1_webster_1d"][tgt]["equity_delay"]["oos_mean_J"]
        w1d_trans = next(r for r in e3a_rows if r["direction"] == dkey and r["method"] == "Webster_1D")
        w1d_val = w1d_trans["transfer_mean_J"]
        e3a_summary[dkey] = {
            "target_in_dist_webster1d_J": in_dist_opt,
            "methods": {},
        }
        for dm in ("Webster_Clamped", "Webster_1D"):
            r = next(rr for rr in e3a_rows if rr["direction"] == dkey and rr["method"] == dm)
            jm, jsd, jci = mean_ci95(r["per_seed_J"])
            deg = round(r["transfer_mean_J"] - in_dist_opt, 4)
            deg_pct = round(100.0 * deg / in_dist_opt, 2)
            e3a_summary[dkey]["methods"][dm] = {
                "type": "deterministic",
                "x": r["x"], "cycle_sec": r["cycle_sec"],
                "transfer_mean_J": r["transfer_mean_J"],
                "sd_seed_J": jsd, "ci95_seed_J": jci,
                "transfer_p90_J": r["transfer_p90_J"],
                "degradation_vs_indist_s": deg,
                "degradation_vs_indist_pct": deg_pct,
            }
        for sm in ("NelderMead_WebWarm", "PSO", "ABC", "DE", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES"):
            sub = sorted([r for r in e3a_rows if r["direction"] == dkey and r["method"] == sm], key=lambda r: r["seed"])
            arr = np.array([r["transfer_mean_J"] for r in sub], dtype=float)
            p90s = np.array([r["transfer_p90_J"] for r in sub], dtype=float)
            jm, jsd, jci = mean_ci95(arr)
            deg = round(jm - in_dist_opt, 4)
            deg_pct = round(100.0 * deg / in_dist_opt, 2)
            vs_w1 = classify_pair(arr, np.full(len(arr), w1d_val), w1d_val, name_a=sm, name_b="Webster_1D_transfer")
            holm_e3a.append(vs_w1)
            e3a_summary[dkey]["methods"][sm] = {
                "type": "stochastic", "n_runs": len(sub),
                "transfer_mean_J": jm, "sd_run_J": jsd, "ci95_J": jci,
                "transfer_p90_J": round(float(p90s.mean()), 4),
                "degradation_vs_indist_s": deg,
                "degradation_vs_indist_pct": deg_pct,
                "vs_Webster_1D_transfer": vs_w1,
            }
            print(f"  [E3a {dkey:14s}] {sm:18s}: J={jm:.2f}±{jsd:.2f} P90={p90s.mean():.2f} deg={deg_pct:+.2f}% | vs Web1D({w1d_val:.2f}): {vs_w1['hl_pct']:+.2f}% ({vs_w1['verdict']})")
    apply_holm_to_pair_dicts(holm_e3a)

    # ── E3b: +/-15% Per-Arm Perturbation Robustness (SYNTHETIC, Hard base) ──
    print("\n  [E3b] Running +/-15% Per-Arm Perturbation Robustness (50 train + 50 unseen test scenarios)...")
    tb = time.perf_counter()
    scenarios = generate_perturbed_scenarios(100, master_seed=202610)
    (OUT_DIR / "e3b_perturbed_scenarios_100.json").write_text(json.dumps(scenarios, indent=2), encoding="utf-8")
    train_50 = [s for s in scenarios if s["split"] == "train"]
    test_50 = [s for s in scenarios if s["split"] == "test"]

    # Stratify 50 train scenarios into 5 severity quintiles (10 scenarios each) so each 5-scenario sample spans the full distribution
    sorted_tr = sorted(train_50, key=lambda s: s["severity"])
    quintiles = [sorted_tr[q * 10 : (q + 1) * 10] for q in range(5)]

    # 1. Robust Webster-1D (beta=1.0, 61 cycles x 50 train = 3,050 sims) & Robust Webster-(C, beta) (5 betas x 61 x 50 = 15,250 sims)
    wb_tasks = [(beta, c_t, train_50) for beta in E3B_BETAS for c_t in range(60, 121, 1)]
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        wb_cands = list(ex.map(_worker_e3b_webster_cand, wb_tasks))

    w1d_cands = [c for c in wb_cands if abs(c["beta"] - 1.0) < 1e-6]
    rob_w1d_mean = min(w1d_cands, key=lambda c: c["train_mean_J"])
    rob_w1d_cvar = min(w1d_cands, key=lambda c: c["train_cvar85_J"])
    rob_wb_mean = min(wb_cands, key=lambda c: c["train_mean_J"])
    rob_wb_cvar = min(wb_cands, key=lambda c: c["train_cvar85_J"])

    # Evaluate deterministic Robust + Nominal Webster plans on 50 unseen test perturbation scenarios
    det_eval_tasks = [
        ("Nominal_Webster_Clamped", det_plans[("hard", "Webster_Clamped")], test_50),
        ("Nominal_Webster_1D", det_plans[("hard", "Webster_1D")], test_50),
        ("Robust_Webster_1D_Mean", rob_w1d_mean["x"], test_50),
        ("Robust_Webster_1D_CVaR85", rob_w1d_cvar["x"], test_50),
        ("Robust_WebsterBeta_Mean", rob_wb_mean["x"], test_50),
        ("Robust_WebsterBeta_CVaR85", rob_wb_cvar["x"], test_50),
    ]
    # Also evaluate Nominal Hard stochastic plans (N=30) on 50 unseen test perturbation scenarios
    nom_stoch_methods = ("PSO", "ABC", "DE", "Hybrid_v9", "Hybrid_Tuned", "CMA_ES")
    for m in nom_stoch_methods:
        for sd, x_p in plans[("hard", m)]:
            det_eval_tasks.append((f"Nominal_{m}__seed{sd}", x_p, test_50))

    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        det_res_list = list(ex.map(_worker_e3b_eval_plan_on_scenarios, det_eval_tasks))
    det_res_map = {lbl: rest for lbl, *rest in det_res_list}

    # 2. Robust Metaheuristics (Mean & CVaR_85, N=30, 600 evals x 5 stratified train scenarios = 3,000 sims/run)
    rob_tasks = []
    for agg_mode in ("mean", "cvar85"):
        for m in nom_stoch_methods:
            for sd in range(1, 31):
                rng_s = np.random.default_rng(9000 + sd)
                t5 = [quintiles[q][int(rng_s.integers(0, 10))] for q in range(5)]
                rob_tasks.append((m, agg_mode, sd, t5, test_50, tuned_cfg))

    print(f"  [E3b] Launching {len(rob_tasks)} robust metaheuristic runs (6 methods x 2 risk objectives x N=30)...")
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as ex:
        rob_rows = list(ex.map(_worker_e3b_robust_solver, rob_tasks))
    print(f"  [E3b] Completed all E3b runs in {time.perf_counter() - tb:.1f} s!")

    with open(OUT_DIR / "e3b_robustness_runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rob_rows[0].keys()))
        w.writeheader()
        w.writerows(rob_rows)

    # Summarize E3b
    e3b_summary = {
        "label": "SYNTHETIC_PERTURBATION_PM15_HARD",
        "n_train_scenarios": 50,
        "n_test_scenarios": 50,
        "deterministic_baselines": {},
        "nominal_stochastic": {},
        "robust_solvers": {"mean": {}, "cvar85": {}},
        "paired_tests": {"mean": {}, "cvar85": {}},
    }
    for key_lbl, sim_cost, extra in (
        ("Nominal_Webster_Clamped", 1, {}),
        ("Nominal_Webster_1D", 3050, {}),
        ("Robust_Webster_1D_Mean", 3050, {"C_star": rob_w1d_mean["cycle"]}),
        ("Robust_Webster_1D_CVaR85", 3050, {"C_star": rob_w1d_cvar["cycle"]}),
        ("Robust_WebsterBeta_Mean", len(E3B_BETAS) * 61 * 50, {"C_star": rob_wb_mean["cycle"], "beta_star": rob_wb_mean["beta"]}),
        ("Robust_WebsterBeta_CVaR85", len(E3B_BETAS) * 61 * 50, {"C_star": rob_wb_cvar["cycle"], "beta_star": rob_wb_cvar["beta"]}),
    ):
        x_u, mj, cj, p90, mw, mwm, per_sc = det_res_map[key_lbl]
        _, sd_sc, ci_sc = mean_ci95(per_sc)
        e3b_summary["deterministic_baselines"][key_lbl] = {
            "x": x_u, "cycle_sec": round(calculate_cycle_time(x_u), 2),
            "sim_calls": sim_cost, **extra,
            "test_mean_J": mj, "test_sd_scen_J": sd_sc, "test_ci95_scen_J": ci_sc,
            "test_cvar85_J": cj, "test_p90_J": p90, "test_mean_W": mw, "test_mean_W_max": mwm,
        }

    nom_arrays_mean = {}
    nom_arrays_cvar = {}
    for m in nom_stoch_methods:
        ms = [det_res_map[f"Nominal_{m}__seed{sd}"][1] for sd in range(1, 31)]
        cs = [det_res_map[f"Nominal_{m}__seed{sd}"][2] for sd in range(1, 31)]
        ps = [det_res_map[f"Nominal_{m}__seed{sd}"][3] for sd in range(1, 31)]
        nom_arrays_mean[m] = np.array(ms, dtype=float)
        nom_arrays_cvar[m] = np.array(cs, dtype=float)
        mm, msd, mci = mean_ci95(ms)
        cm, csd, cci = mean_ci95(cs)
        e3b_summary["nominal_stochastic"][m] = {
            "n_runs": 30, "test_mean_J": mm, "sd_run_mean_J": msd, "ci95_mean_J": mci,
            "test_cvar85_J": cm, "sd_run_cvar85_J": csd, "ci95_cvar85_J": cci,
            "test_p90_J": round(float(np.mean(ps)), 4),
        }

    holm_e3b = []
    for agg_mode in ("mean", "cvar85"):
        w1_ref_key = "Robust_Webster_1D_Mean" if agg_mode == "mean" else "Robust_Webster_1D_CVaR85"
        wb_ref_key = "Robust_WebsterBeta_Mean" if agg_mode == "mean" else "Robust_WebsterBeta_CVaR85"
        metric_key = "test_mean_J" if agg_mode == "mean" else "test_cvar85_J"
        w1_ref_val = e3b_summary["deterministic_baselines"][w1_ref_key][metric_key]
        wb_ref_val = e3b_summary["deterministic_baselines"][wb_ref_key][metric_key]

        for m in nom_stoch_methods:
            sub = sorted([r for r in rob_rows if r["agg_mode"] == agg_mode and r["method"] == m], key=lambda r: r["seed"])
            arr_m = np.array([r["test_mean_J"] for r in sub], dtype=float)
            arr_c = np.array([r["test_cvar85_J"] for r in sub], dtype=float)
            arr_p = np.array([r["test_p90_J"] for r in sub], dtype=float)
            arr_target = arr_m if agg_mode == "mean" else arr_c
            nom_target = nom_arrays_mean[m] if agg_mode == "mean" else nom_arrays_cvar[m]

            mm, msd, mci = mean_ci95(arr_m)
            cm, csd, cci = mean_ci95(arr_c)
            med_idx = int(np.argmin(np.abs(arr_target - np.median(arr_target))))
            e3b_summary["robust_solvers"][agg_mode][m] = {
                "n_runs": len(sub), "sim_calls_per_run": 3000,
                "test_mean_J": mm, "sd_run_mean_J": msd, "ci95_mean_J": mci,
                "test_cvar85_J": cm, "sd_run_cvar85_J": csd, "ci95_cvar85_J": cci,
                "test_p90_J": round(float(arr_p.mean()), 4),
                "mean_cycle_sec": round(float(np.mean([r["cycle_sec"] for r in sub])), 2),
                "rep_median_x": [sub[med_idx]["g_north"], sub[med_idx]["g_east"], sub[med_idx]["g_south"], sub[med_idx]["g_west"]],
            }
            p_w1 = classify_pair(arr_target, np.full(30, w1_ref_val), w1_ref_val, name_a=f"Rob_{m}", name_b=w1_ref_key)
            p_wb = classify_pair(arr_target, np.full(30, wb_ref_val), wb_ref_val, name_a=f"Rob_{m}", name_b=wb_ref_key)
            p_nom = classify_pair(arr_target, nom_target, float(nom_target.mean()), name_a=f"Rob_{m}", name_b=f"Nom_{m}")
            e3b_summary["paired_tests"][agg_mode][f"{m}_vs_RobWeb1D"] = p_w1
            e3b_summary["paired_tests"][agg_mode][f"{m}_vs_RobWebBeta"] = p_wb
            e3b_summary["paired_tests"][agg_mode][f"{m}_vs_Nominal"] = p_nom
            holm_e3b.extend([p_w1, p_wb, p_nom])

    apply_holm_to_pair_dicts(holm_e3b)

    print("\n=== [E3b] ROBUSTNESS SUMMARY ON 50 UNSEEN +/-15% PERTURBED SCENARIOS ===")
    for k, d in e3b_summary["deterministic_baselines"].items():
        print(f"  {k:28s}: Mean={d['test_mean_J']:.2f} | CVaR85={d['test_cvar85_J']:.2f} | P90={d['test_p90_J']:.2f} (C={d['cycle_sec']:.1f}s)")
    for agg_mode in ("mean", "cvar85"):
        print(f"  -- Robust Metaheuristics ({agg_mode}) --")
        for m in nom_stoch_methods:
            d = e3b_summary["robust_solvers"][agg_mode][m]
            pt = e3b_summary["paired_tests"][agg_mode][f"{m}_vs_RobWeb1D"]
            print(f"    Rob_{m:14s}: Mean={d['test_mean_J']:.2f}±{d['sd_run_mean_J']:.2f} | CVaR85={d['test_cvar85_J']:.2f}±{d['sd_run_cvar85_J']:.2f} | P90={d['test_p90_J']:.2f} | vs RobWeb1D: {pt['hl_pct']:+.2f}% ({pt['verdict']})")

    out_summary = {
        "meta": {"elapsed_sec": round(time.perf_counter() - t0, 2), "workers": MAX_WORKERS},
        "e3a_cross_session_transfer": e3a_summary,
        "e3b_input_perturbation": e3b_summary,
    }
    (OUT_DIR / "e3_summary.json").write_text(json.dumps(out_summary, indent=2), encoding="utf-8")
    print(f"\n[SUCCESS] E3 complete in {out_summary['meta']['elapsed_sec']} s -> {OUT_DIR / 'e3_summary.json'}")


if __name__ == "__main__":
    main()
