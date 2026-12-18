"""
statistical_analysis.py
Rigorous Inferential, Omnibus, Equivalence (TOST), Effect-Size & Visualization Suite (v4):
  - Analyzes Primary Equity-Delay dataset (comparative_experiments.csv, N=50 paired runs, R=5 CRN)
    AND Secondary Mean-Wait-Only dataset (comparative_wait_only.csv, N=50 paired runs, aligned to Webster)
  - Fixes all statistical critiques:
      * Friedman + Iman-Davenport + Holm post-hoc EXCLUDES RandomSearch (k=5 competitive metaheuristics!)
      * Paired Wilcoxon Signed-Rank + exact non-tie count + Win/Tie/Loss + explicit Holm family size m
      * Paired Cohen's d_z and Hodges-Lehmann shift with 95% bootstrap CI
      * Two One-Sided Tests (TOST) equivalence testing at margins Delta_eq = 1.0 s and 1.5 s
      * Brown-Forsythe median-centered variance homogeneity test
"""

import os
import json
import csv
import math
import numpy as np
import scipy.stats as stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(BASE_DIR, "results")
FIGURES_DIR = os.path.join(RESULTS_DIR, "figures")
os.makedirs(FIGURES_DIR, exist_ok=True)

COMP_CSV = os.path.join(RESULTS_DIR, "comparative_experiments.csv")
WAIT_CSV = os.path.join(RESULTS_DIR, "comparative_wait_only.csv")
CONV_JSON = os.path.join(RESULTS_DIR, "comparative_convergence.json")
STATS_JSON = os.path.join(RESULTS_DIR, "statistical_summary.json")
OMNIBUS_JSON = os.path.join(RESULTS_DIR, "friedman_omnibus.json")
WILCOX_JSON = os.path.join(RESULTS_DIR, "wilcoxon_tests.json")
WAIT_STATS_JSON = os.path.join(RESULTS_DIR, "wait_only_statistical_summary.json")
SUMMARY_MD = os.path.join(RESULTS_DIR, "statistical_summary.md")

COLOR_PSO = "#2563EB"
COLOR_ABC = "#D97706"
COLOR_HYBRID = "#059669"
COLOR_DE = "#7C3AED"
COLOR_GA = "#0891B2"
COLOR_RS = "#94A3B8"
COLOR_WEB = "#0F172A"


def load_csv_rows(path: str):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "run_id": r["run_id"],
                "objective_mode": r.get("objective_mode", "equity_delay"),
                "method": r["method"],
                "complexity": r["complexity"],
                "seed": int(r["seed"]),
                "train_eval_seed": int(r["train_eval_seed"]),
                "evaluations": int(r["evaluations"]),
                "runtime_sec": float(r["runtime_sec"]),
                "is_feasible": r["is_feasible"].lower() in ("true", "1"),
                "best_cost": float(r["best_cost"]),
                "g_north": float(r["g_north"]),
                "g_east": float(r["g_east"]),
                "g_south": float(r["g_south"]),
                "g_west": float(r["g_west"]),
                "cycle_time": float(r["cycle_time"]),
                "avg_wait_sec": float(r["avg_wait_sec"]),
                "max_arm_wait_sec": float(r["max_arm_wait_sec"]),
                "avg_queue_veh": float(r["avg_queue_veh"]),
                "max_queue_veh": float(r["max_queue_veh"]),
                "penalty": float(r["penalty"]),
                "oos_mean_J": float(r["oos_mean_J"]),
                "oos_sd_J": float(r["oos_sd_J"]),
                "oos_median_J": float(r["oos_median_J"]),
                "oos_iqr_J": float(r["oos_iqr_J"]),
                "oos_mean_W": float(r["oos_mean_W"]),
                "oos_mean_max_arm_W": float(r["oos_mean_max_arm_W"]),
                "oos_mean_Q": float(r["oos_mean_Q"]),
                "oos_mean_Q_peak": float(r["oos_mean_Q_peak"]),
                "scout_activations": int(r["scout_activations"]),
                "bee_improvements": int(r["bee_improvements"]),
            })
    return rows


def _vec_stats(vals):
    arr = np.asarray(vals, dtype=float)
    q25, q75 = float(np.percentile(arr, 25)), float(np.percentile(arr, 75))
    return {
        "mean": round(float(np.mean(arr)), 4),
        "std": round(float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0, 4),
        "median": round(float(np.median(arr)), 4),
        "q25": round(q25, 4),
        "q75": round(q75, 4),
        "iqr": round(q75 - q25, 4),
        "min": round(float(np.min(arr)), 4),
        "max": round(float(np.max(arr)), 4),
    }


def compute_group_statistics(rows: list) -> dict:
    groups = {}
    for r in rows:
        groups.setdefault(f"{r['method']}_{r['complexity']}", []).append(r)

    out = {}
    for key, items in groups.items():
        n = len(items)
        feas_pct = round(sum(1 for it in items if it["is_feasible"]) / n * 100.0, 1)
        tr_s = _vec_stats([it["best_cost"] for it in items])
        oos_s = _vec_stats([it["oos_mean_J"] for it in items])
        out[key] = {
            "group_key": key,
            "method": items[0]["method"],
            "complexity": items[0]["complexity"],
            "sample_size": n,
            "feasibility_rate_pct": feas_pct,
            "oos_mean_cost": oos_s["mean"],
            "oos_std_cost": oos_s["std"],
            "oos_median_cost": oos_s["median"],
            "oos_iqr_cost": oos_s["iqr"],
            "oos_min_cost": oos_s["min"],
            "oos_max_cost": oos_s["max"],
            "oos_mean_wait_sec": round(float(np.mean([it["oos_mean_W"] for it in items])), 3),
            "oos_mean_max_arm_wait_sec": round(float(np.mean([it["oos_mean_max_arm_W"] for it in items])), 3),
            "oos_mean_queue_veh": round(float(np.mean([it["oos_mean_Q"] for it in items])), 3),
            "oos_mean_peak_queue_veh": round(float(np.mean([it["oos_mean_Q_peak"] for it in items])), 2),
            "mean_cost": tr_s["mean"],
            "std_cost": tr_s["std"],
            "median_cost": tr_s["median"],
            "iqr_cost": tr_s["iqr"],
            "min_cost": tr_s["min"],
            "max_cost": tr_s["max"],
            "mean_wait_sec": round(float(np.mean([it["avg_wait_sec"] for it in items])), 3),
            "mean_max_arm_wait_sec": round(float(np.mean([it["max_arm_wait_sec"] for it in items])), 3),
            "mean_queue_veh": round(float(np.mean([it["avg_queue_veh"] for it in items])), 3),
            "mean_cycle_sec": round(float(np.mean([it["cycle_time"] for it in items])), 2),
            "mean_g_north": round(float(np.mean([it["g_north"] for it in items])), 2),
            "mean_g_east": round(float(np.mean([it["g_east"] for it in items])), 2),
            "mean_g_south": round(float(np.mean([it["g_south"] for it in items])), 2),
            "mean_g_west": round(float(np.mean([it["g_west"] for it in items])), 2),
            "mean_runtime_sec": round(float(np.mean([it["runtime_sec"] for it in items])), 3),
            "mean_scout_activations": round(float(np.mean([it["scout_activations"] for it in items])), 1),
            "mean_bee_improvements": round(float(np.mean([it["bee_improvements"] for it in items])), 1),
        }
    return out


def compute_friedman_omnibus(rows: list, metric_key: str = "oos_mean_J", include_random: bool = False) -> dict:
    """
    Runs Friedman + Iman-Davenport + Holm post-hoc strictly across the k=5 competitive metaheuristics
    (Hybrid_PSO_ABC, PSO, ABC, DE, GA) so RandomSearch does NOT inflate the omnibus test.
    """
    methods = ["Hybrid_PSO_ABC", "PSO", "ABC", "DE", "GA"] + (["RandomSearch"] if include_random else [])
    lookup = {(r["method"], r["complexity"], r["seed"]): r[metric_key] for r in rows}
    seeds = sorted(set(r["seed"] for r in rows if r["method"] in methods))
    out = {}

    for comp in ["easy", "medium", "hard"]:
        mat = np.array([[lookup[(m, comp, s)] for m in methods] for s in seeds], dtype=float)
        n, k = mat.shape
        ranks = np.array([stats.rankdata(row) for row in mat])
        mean_ranks = {m: round(float(np.mean(ranks[:, i])), 3) for i, m in enumerate(methods)}

        chi2_f, p_f = stats.friedmanchisquare(*[mat[:, i] for i in range(k)])
        denom = max(1e-9, n * (k - 1) - float(chi2_f))
        f_id = ((n - 1) * float(chi2_f)) / denom
        p_id = float(1.0 - stats.f.cdf(f_id, k - 1, (k - 1) * (n - 1)))

        ctrl_m = min(mean_ranks, key=mean_ranks.get)
        se = math.sqrt(k * (k + 1) / (6.0 * n))
        raw_post = []
        for m in methods:
            if m == ctrl_m:
                continue
            z = abs(mean_ranks[m] - mean_ranks[ctrl_m]) / se
            p_raw = float(2.0 * (1.0 - stats.norm.cdf(z)))
            raw_post.append({"method_vs_control": m, "control": ctrl_m, "rank_diff": round(mean_ranks[m] - mean_ranks[ctrl_m], 3), "z": round(z, 3), "p_raw": p_raw})
        raw_post.sort(key=lambda d: d["p_raw"])
        m_cmp = len(raw_post)
        prev_adj = 0.0
        for idx, item in enumerate(raw_post):
            adj = min(1.0, max(prev_adj, item["p_raw"] * (m_cmp - idx)))
            prev_adj = adj
            item["holm_family_m"] = m_cmp
            item["p_raw"] = round(item["p_raw"], 6)
            item["p_holm"] = round(adj, 6)

        out[comp] = {
            "metric": metric_key,
            "n_blocks": n,
            "k_methods": k,
            "mean_ranks": mean_ranks,
            "control_method": ctrl_m,
            "friedman_chi2": round(float(chi2_f), 4),
            "friedman_p": float(p_f),
            "iman_davenport_F": round(float(f_id), 4),
            "iman_davenport_p": p_id,
            "holm_posthoc": raw_post,
        }
    return out


def _hodges_lehmann_and_ci(diffs: np.ndarray, n_boot: int = 2000, seed: int = 2026):
    n = len(diffs)
    walsh = [0.5 * (diffs[i] + diffs[j]) for i in range(n) for j in range(i, n)]
    hl = float(np.median(walsh))
    rng = np.random.default_rng(seed)
    boot_hl = []
    for _ in range(n_boot):
        sub = diffs[rng.integers(0, n, size=n)]
        w_b = [0.5 * (sub[i] + sub[j]) for i in range(n) for j in range(i, n)]
        boot_hl.append(float(np.median(w_b)))
    lo95, hi95 = float(np.percentile(boot_hl, 2.5)), float(np.percentile(boot_hl, 97.5))
    lo90, hi90 = float(np.percentile(boot_hl, 5.0)), float(np.percentile(boot_hl, 95.0))
    return round(hl, 4), [round(lo95, 4), round(hi95, 4)], [round(lo90, 4), round(hi90, 4)]


def _wilcoxon_tost(diffs: np.ndarray, margin: float = 1.0) -> float:
    """Non-parametric paired Wilcoxon TOST: max(p(diff > -margin), p(diff < +margin))."""
    d_lo = diffs + margin
    d_hi = margin - diffs
    nz_lo = d_lo[np.abs(d_lo) > 1e-6]
    nz_hi = d_hi[np.abs(d_hi) > 1e-6]
    p1 = float(stats.wilcoxon(nz_lo, alternative="greater").pvalue) if len(nz_lo) > 0 else 0.0
    p2 = float(stats.wilcoxon(nz_hi, alternative="greater").pvalue) if len(nz_hi) > 0 else 0.0
    return round(max(p1, p2), 6)


def compute_wilcoxon_tests(rows: list, metric_key: str = "oos_mean_J", include_ablations: bool = True) -> list:
    lookup = {(r["method"], r["complexity"], r["seed"]): r[metric_key] for r in rows}
    avail_m = set(r["method"] for r in rows)
    seeds = sorted(set(r["seed"] for r in rows if r["method"] == "PSO"))

    test_pairs = []
    for comp in ["easy", "medium", "hard"]:
        cands = [
            (comp, "Hybrid_PSO_ABC", "PSO", f"Hybrid vs PSO ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "ABC", f"Hybrid vs ABC ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "DE", f"Hybrid vs DE ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "GA", f"Hybrid vs GA ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "RandomSearch", f"Hybrid vs RandomSearch ({comp.capitalize()})", "main"),
            (comp, "PSO", "ABC", f"PSO vs ABC ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "Webster_Optimal", f"Hybrid vs Webster ({comp.capitalize()})", "baseline"),
            (comp, "Webster_Unclamped", "Webster_Optimal", f"WebUnclamped vs WebClamped ({comp.capitalize()})", "baseline"),
            (comp, "PSO", "Webster_Optimal", f"PSO vs Webster ({comp.capitalize()})", "baseline"),
            (comp, "Hybrid_PSO_ABC", "CurrentPractice_RealExisting", f"Hybrid vs RealExisting ({comp.capitalize()})", "baseline"),
        ]
        for pair in cands:
            if pair[1] in avail_m and pair[2] in avail_m:
                test_pairs.append(pair)
    if include_ablations:
        for comp in ["medium", "hard"]:
            for m2, lbl in [("Hybrid_NoScout_Ablation", "NoScout"), ("Hybrid_NoBee_Ablation", "NoBee")]:
                if m2 in avail_m:
                    test_pairs.append((comp, "Hybrid_PSO_ABC", m2, f"Hybrid vs {lbl} ({comp.capitalize()})", "ablation"))

    results = []
    for comp, m1, m2, label, fam in test_pairs:
        a1 = np.array([lookup[(m1, comp, s)] for s in seeds if (m1, comp, s) in lookup], dtype=float)
        a2 = np.array([lookup[(m2, comp, s)] for s in seeds if (m2, comp, s) in lookup], dtype=float)
        if len(a1) != len(a2) or len(a1) < 10:
            continue

        diffs = a1 - a2
        tol = 1e-4
        wins_m1 = int(np.sum(diffs < -tol))
        losses_m1 = int(np.sum(diffs > tol))
        ties = int(len(diffs) - wins_m1 - losses_m1)
        n_nz = int(wins_m1 + losses_m1)

        if n_nz == 0:
            w_stat, p_val = 0.0, 1.0
        else:
            nz_diffs = diffs[np.abs(diffs) > tol]
            res_w = stats.wilcoxon(nz_diffs, alternative="two-sided")
            w_stat, p_val = float(res_w.statistic), float(res_w.pvalue)

        sd_diff = float(np.std(diffs, ddof=1))
        d_z = float(np.mean(diffs) / sd_diff) if sd_diff > 1e-9 else 0.0
        hl_est, hl_ci95, hl_ci90 = _hodges_lehmann_and_ci(diffs)
        ref_scale = max(1e-6, float(np.mean(a2)))
        hl_pct = round(100.0 * hl_est / ref_scale, 2)
        hl_pct_ci95 = [round(100.0 * hl_ci95[0] / ref_scale, 2), round(100.0 * hl_ci95[1] / ref_scale, 2)]
        p_tost_1s = _wilcoxon_tost(diffs, margin=1.0)
        p_tost_15s = _wilcoxon_tost(diffs, margin=1.5)
        p_tost_20s = _wilcoxon_tost(diffs, margin=2.0)
        m_rel_3 = 0.03 * ref_scale
        m_rel_5 = 0.05 * ref_scale
        p_tost_3pct = _wilcoxon_tost(diffs, margin=m_rel_3)
        p_tost_5pct = _wilcoxon_tost(diffs, margin=m_rel_5)

        if np.std(a1) > 1e-9 or np.std(a2) > 1e-9:
            bf_f, bf_p = stats.levene(a1, a2, center="median")
            bf_f, bf_p = float(bf_f), float(bf_p)
        else:
            bf_f, bf_p = 0.0, 1.0

        results.append({
            "metric": metric_key,
            "family": fam,
            "comparison": label,
            "complexity": comp,
            "method_1": m1,
            "method_2": m2,
            "n_pairs": len(a1),
            "n_non_ties": n_nz,
            "win_tie_loss_m1": f"{wins_m1}/{ties}/{losses_m1}",
            "mean_1": round(float(np.mean(a1)), 4),
            "sd_1": round(float(np.std(a1, ddof=1)), 4),
            "mean_2": round(float(np.mean(a2)), 4),
            "sd_2": round(float(np.std(a2, ddof=1)), 4),
            "median_1": round(float(np.median(a1)), 4),
            "median_2": round(float(np.median(a2)), 4),
            "hodges_lehmann_shift": hl_est,
            "hl_ci95": hl_ci95,
            "hl_ci90": hl_ci90,
            "hl_pct_shift": hl_pct,
            "hl_pct_ci95": hl_pct_ci95,
            "margin_3pct_sec": round(m_rel_3, 3),
            "margin_5pct_sec": round(m_rel_5, 3),
            "wilcoxon_W": round(w_stat, 2),
            "p_value": round(p_val, 6),
            "p_tost_1_0s": p_tost_1s,
            "p_tost_1_5s": p_tost_15s,
            "p_tost_2_0s": p_tost_20s,
            "p_tost_3pct": p_tost_3pct,
            "p_tost_5pct": p_tost_5pct,
            "equiv_1_0s": p_tost_1s < 0.05,
            "equiv_1_5s": p_tost_15s < 0.05,
            "equiv_2_0s": p_tost_20s < 0.05,
            "equiv_3pct": p_tost_3pct < 0.05,
            "equiv_5pct": p_tost_5pct < 0.05,
            "paired_cohens_dz": round(d_z, 4),
            "brown_forsythe_F": round(bf_f, 3),
            "brown_forsythe_p": round(bf_p, 6),
        })

    # Holm-Bonferroni correction strictly within each (complexity, family), storing family size m explicitly
    by_cf = {}
    for idx, r in enumerate(results):
        by_cf.setdefault((r["complexity"], r["family"]), []).append((idx, r["p_value"]))
    for _, pairs in by_cf.items():
        pairs.sort(key=lambda z: z[1])
        m_cnt = len(pairs)
        prev = 0.0
        for rank_i, (r_idx, p_raw) in enumerate(pairs):
            adj = min(1.0, max(prev, p_raw * (m_cnt - rank_i)))
            prev = adj
            results[r_idx]["holm_family_m"] = m_cnt
            results[r_idx]["p_holm"] = round(adj, 6)
            results[r_idx]["sig_holm"] = "***" if adj < 0.001 else ("**" if adj < 0.01 else ("*" if adj < 0.05 else "ns"))

    return results


def plot_summary_figures(rows, conv_hist, stats_dict):
    max_b = max(r["evaluations"] for r in rows if r["method"] == "PSO")
    eval_grid = np.linspace(30, max_b, 80)
    seeds_n = max(r["seed"] for r in rows if r["method"] == "PSO")

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5), dpi=300)
    styles = [
        ("PSO", COLOR_PSO, "PSO"),
        ("ABC", COLOR_ABC, "ABC"),
        ("DE", COLOR_DE, "DE/rand/1/bin"),
        ("GA", COLOR_GA, "GA (SBX)"),
        ("Hybrid_PSO_ABC", COLOR_HYBRID, "Hybrid PSO-ABC"),
    ]
    for ax, comp, ttl in zip(axes, ["medium", "hard"], ["Medium (Morning 11:00 Real)", "Hard (Parametric 1.35x + C<=120s)"]):
        for m, col, lbl in styles:
            mats = []
            for s in range(1, seeds_n + 1):
                k = f"{m}_{comp}_seed_{s}"
                if k in conv_hist and len(conv_hist[k]["evals"]) >= 2:
                    mats.append(np.interp(eval_grid, conv_hist[k]["evals"], conv_hist[k]["costs"]))
            if mats:
                arr = np.array(mats)
                mn, sd = np.mean(arr, axis=0), np.std(arr, axis=0)
                ax.plot(eval_grid, mn, color=col, lw=2.0, label=lbl)
                ax.fill_between(eval_grid, mn - sd, mn + sd, color=col, alpha=0.12)
        w_val = stats_dict.get(f"Webster_Optimal_{comp}", {}).get("mean_cost")
        if w_val:
            ax.axhline(w_val, color=COLOR_WEB, ls="--", lw=1.4, label=f"Webster Optimal ({w_val:.2f}s)")
        ax.set_title(ttl, fontweight="bold")
        ax.set_xlabel("Objective Evaluations (R=5 CRN each)")
        ax.set_ylabel("Training Equity-Delay J(x) [s]")
        ax.set_xlim(0, max_b)
        ax.grid(True, ls=":", alpha=0.6)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "fig1_convergence_curves.png"))
    plt.close()

    fig, ax = plt.subplots(figsize=(10.5, 5.0), dpi=300)
    comp_list = ["easy", "medium", "hard"]
    m_list = [("PSO", COLOR_PSO, "PSO"), ("ABC", COLOR_ABC, "ABC"), ("DE", COLOR_DE, "DE"),
              ("GA", COLOR_GA, "GA"), ("Hybrid_PSO_ABC", COLOR_HYBRID, "Hybrid PSO-ABC")]
    offsets = np.linspace(-0.28, 0.28, len(m_list))
    for i, (m, col, lbl) in enumerate(m_list):
        bdata = [[r["oos_mean_J"] for r in rows if r["method"] == m and r["complexity"] == c] for c in comp_list]
        pos = [p + offsets[i] for p in [1, 2, 3]]
        ax.boxplot(bdata, positions=pos, widths=0.11, patch_artist=True,
                   boxprops=dict(facecolor=col, color=col, alpha=0.65),
                   medianprops=dict(color="black", lw=1.5),
                   whiskerprops=dict(color=col), capprops=dict(color=col),
                   flierprops=dict(marker="o", markersize=3, markerfacecolor=col))
        ax.plot([], [], color=col, lw=3, label=lbl)
    for idx_c, c in enumerate(comp_list):
        wv = stats_dict[f"Webster_Optimal_{c}"]["oos_mean_cost"]
        ax.hlines(wv, idx_c + 0.62, idx_c + 1.38, colors=COLOR_WEB, linestyles="--", lw=1.8,
                  label="Webster Optimal" if idx_c == 0 else "")
    ax.set_xticks([1, 2, 3])
    ax.set_xticklabels(["Easy\n(Midday 12:00 Real)", "Medium\n(Morning 11:00 Real)", "Hard\n(Parametric 1.35x + C<=120s)"], fontweight="bold")
    ax.set_ylabel("Out-of-Sample Expected Cost J_OOS (100 Unseen Seeds) [s]")
    ax.set_title("100-Seed Out-of-Sample Generalization (N=50 Paired Runs, R=5 CRN, L=16s)", fontweight="bold")
    ax.grid(axis="y", ls=":", alpha=0.6)
    ax.legend(fontsize=8.5, ncol=3, loc="upper left")
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "fig2_boxplot_complexities.png"))
    plt.close()


def generate_markdown_summary_report(stats_dict, omnibus_k5, wilcox_oos, wait_stats, wait_wilcox):
    lines = ["# V5 STATISTICAL & EQUIVALENCE SUMMARY (CYCLOSTATIONARY MKJI, LTOR_E=0.254, F_CALIB=0.5800, L=16s, R=5 CRN, N=50 RUNS)\n"]
    lines.append("## 1. Primary Out-of-Sample Equity-Delay Summary (J_eq = W_avg + 0.5*W_max, 100 Unseen 275s Seeds, N=50)\n")
    lines.append("| Method | Comp | Feas% | Train Mean±SD | **OOS Mean±SD** | **OOS Med (IQR)** | OOS W_avg | OOS W_max | Cycle (s) | Time (s) |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    order_m = ["CurrentPractice_RealExisting", "CurrentPractice_Static25s", "Webster_Optimal", "Webster_Unclamped",
               "RandomSearch", "GA", "DE", "PSO", "ABC", "Hybrid_PSO_ABC",
               "Hybrid_NoScout_Ablation", "Hybrid_NoBee_Ablation"]
    for comp in ["easy", "medium", "hard"]:
        for m in order_m:
            k = f"{m}_{comp}"
            if k not in stats_dict:
                continue
            s = stats_dict[k]
            lines.append(
                f"| **{m}** | {comp.capitalize()} | {s['feasibility_rate_pct']}% | "
                f"{s['mean_cost']:.2f}±{s['std_cost']:.2f} | **{s['oos_mean_cost']:.2f}±{s['oos_std_cost']:.2f}** | "
                f"{s['oos_median_cost']:.2f} ({s['oos_iqr_cost']:.2f}) | {s['oos_mean_wait_sec']:.2f}s | "
                f"{s['oos_mean_max_arm_wait_sec']:.2f}s | {s['mean_cycle_sec']:.1f} | {s['mean_runtime_sec']:.2f} |"
            )

    lines.append("\n## 2. Friedman Omnibus & Iman-Davenport (k=5 Competitive Metaheuristics EXCLUDING RandomSearch, N=50)\n")
    lines.append("| Complexity | Chi2_F | p_Friedman | Iman-Davenport F | p_ID | Control | Mean Ranks |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :--- | :--- |")
    for comp in ["easy", "medium", "hard"]:
        om = omnibus_k5[comp]
        rk_str = ", ".join(f"{k}:{v:.2f}" for k, v in om["mean_ranks"].items())
        lines.append(f"| {comp.capitalize()} | {om['friedman_chi2']:.2f} | {om['friedman_p']:.3e} | {om['iman_davenport_F']:.2f} | {om['iman_davenport_p']:.3e} | {om['control_method']} | {rk_str} |")

    lines.append("\n## 3. Paired Wilcoxon + TOST Equivalence Tests (OOS-100 J_eq, N=50, Holm within Family m)\n")
    lines.append("| Comparison | W/T/L (M1) | Non-Ties | HL Shift [95% CI] | p_Holm (m) | p_TOST (±1.5s) | Equiv (±1.5s) | p_TOST (±2.0s) | Paired d_z | BF Var p |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for t in wilcox_oos:
        lines.append(
            f"| **{t['comparison']}** | {t['win_tie_loss_m1']} | {t['n_non_ties']}/{t['n_pairs']} | "
            f"{t['hodges_lehmann_shift']:+.3f} [{t['hl_ci95'][0]:+.3f}, {t['hl_ci95'][1]:+.3f}] | "
            f"{t['p_holm']:.4f} ({t['sig_holm']}, m={t['holm_family_m']}) | {t['p_tost_1_5s']:.4f} | {t['equiv_1_5s']} | {t['p_tost_2_0s']:.4f} | "
            f"{t['paired_cohens_dz']:+.3f} | {t['brown_forsythe_p']:.4f} |"
        )

    lines.append("\n## 4. Single-Objective W_avg Comparison (Aligned Directly to Webster 1958, N=50)\n")
    lines.append("| Method | Comp | **OOS W_avg Mean±SD** | **OOS Med (IQR)** | OOS W_max | Cycle (s) |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: |")
    for comp in ["easy", "medium", "hard"]:
        for m in ["CurrentPractice_RealExisting", "Webster_Optimal", "PSO", "ABC", "DE", "GA", "Hybrid_PSO_ABC"]:
            k = f"{m}_{comp}"
            if k in wait_stats:
                s = wait_stats[k]
                lines.append(f"| **{m}** | {comp.capitalize()} | **{s['oos_mean_cost']:.2f}±{s['oos_std_cost']:.2f}** | {s['oos_median_cost']:.2f} ({s['oos_iqr_cost']:.2f}) | {s['oos_mean_max_arm_wait_sec']:.2f}s | {s['mean_cycle_sec']:.1f} |")

    with open(SUMMARY_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[*] Saved V4 statistical report: {SUMMARY_MD}")


def run_full_analysis():
    rows = load_csv_rows(COMP_CSV)
    with open(CONV_JSON, "r", encoding="utf-8") as f:
        conv_hist = json.load(f)
    print(f"[*] Loaded {len(rows)} J_eq rows and {len(conv_hist)} convergence curves.")

    stats_dict = compute_group_statistics(rows)
    with open(STATS_JSON, "w", encoding="utf-8") as f:
        json.dump(stats_dict, f, indent=2)

    omnibus_k5 = compute_friedman_omnibus(rows, metric_key="oos_mean_J", include_random=False)
    omnibus_k6 = compute_friedman_omnibus(rows, metric_key="oos_mean_J", include_random=True)
    with open(OMNIBUS_JSON, "w", encoding="utf-8") as f:
        json.dump({"meta5_oos100": omnibus_k5, "all6_incl_random_oos100": omnibus_k6}, f, indent=2)

    wilcox_oos = compute_wilcoxon_tests(rows, metric_key="oos_mean_J", include_ablations=True)
    wilcox_tr = compute_wilcoxon_tests(rows, metric_key="best_cost", include_ablations=True)
    with open(WILCOX_JSON, "w", encoding="utf-8") as f:
        json.dump({"oos_100": wilcox_oos, "train_crn": wilcox_tr}, f, indent=2)

    wait_stats = {}
    wait_wilcox = []
    if os.path.exists(WAIT_CSV):
        w_rows = load_csv_rows(WAIT_CSV)
        wait_stats = compute_group_statistics(w_rows)
        wait_omni = compute_friedman_omnibus(w_rows, metric_key="oos_mean_J", include_random=False)
        wait_wilcox = compute_wilcoxon_tests(w_rows, metric_key="oos_mean_J", include_ablations=False)
        with open(WAIT_STATS_JSON, "w", encoding="utf-8") as f:
            json.dump({"group_stats": wait_stats, "meta5_friedman": wait_omni, "wilcoxon_tost": wait_wilcox}, f, indent=2)

    plot_summary_figures(rows, conv_hist, stats_dict)
    generate_markdown_summary_report(stats_dict, omnibus_k5, wilcox_oos, wait_stats, wait_wilcox)
    print("[SUCCESS] V4 statistical + TOST + dual-objective analysis complete!")


if __name__ == "__main__":
    run_full_analysis()
