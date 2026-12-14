"""
statistical_analysis.py
Comprehensive Inferential, Omnibus, Post-Hoc, Effect-Size, and Graphical Analysis Suite:
  - Evaluates all iterative methods (PSO, ABC, Hybrid_PSO_ABC, DE, GA, RandomSearch),
    both unconfounded ablations (Hybrid_NoScout, Hybrid_NoBee on Medium & Hard), and
    baselines (Webster_Optimal, CurrentPractice_RealExisting, Static25s)
  - Analyzes BOTH In-Sample Training J (900s CRN) AND Strict Out-of-Sample 100-Seed Mean J_OOS (275s)
  - Computes:
      * Friedman Chi-Square + Iman-Davenport F-test + Average Friedman Ranks + Holm post-hoc
      * Paired Wilcoxon Signed-Rank W, exact non-tie count n_nz, Win/Tie/Loss, Holm-adjusted p
      * Paired Cohen's d_z = mean(diff) / sd(diff) AND Hodges-Lehmann shift with 95% bootstrap CI
      * Brown-Forsythe (median-centered Levene) equality-of-variance test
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "results")
FIGURES_DIR = os.path.join(RESULTS_DIR, "figures")
os.makedirs(FIGURES_DIR, exist_ok=True)

COMP_CSV = os.path.join(RESULTS_DIR, "comparative_experiments.csv")
CONV_JSON = os.path.join(RESULTS_DIR, "comparative_convergence.json")
STATS_JSON = os.path.join(RESULTS_DIR, "statistical_summary.json")
OMNIBUS_JSON = os.path.join(RESULTS_DIR, "friedman_omnibus.json")
WILCOX_JSON = os.path.join(RESULTS_DIR, "wilcoxon_tests.json")
SUMMARY_MD = os.path.join(RESULTS_DIR, "statistical_summary.md")

COLOR_PSO = "#2563EB"
COLOR_ABC = "#D97706"
COLOR_HYBRID = "#059669"
COLOR_DE = "#7C3AED"
COLOR_GA = "#0891B2"
COLOR_RS = "#94A3B8"
COLOR_ABL = "#DC2626"
COLOR_WEB = "#0F172A"
COLOR_CP = "#475569"


def load_experiment_data():
    rows = []
    with open(COMP_CSV, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            parsed = {
                "run_id": r["run_id"],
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
            }
            rows.append(parsed)
    with open(CONV_JSON, "r", encoding="utf-8") as f:
        conv_hist = json.load(f)
    return rows, conv_hist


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
            # Primary out-of-sample (100 unseen seeds) distribution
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
            # Training objective distribution (900s CRN)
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


def compute_friedman_omnibus(rows: list, metric_key: str = "oos_mean_J") -> dict:
    """
    Runs Friedman test + Iman-Davenport F-correction + Holm post-hoc step-down across
    the 6 iterative algorithms (Hybrid_PSO_ABC, PSO, ABC, DE, GA, RandomSearch).
    """
    methods = ["Hybrid_PSO_ABC", "PSO", "ABC", "DE", "GA", "RandomSearch"]
    lookup = {(r["method"], r["complexity"], r["seed"]): r[metric_key] for r in rows}
    seeds = list(range(1, 31))
    out = {}

    for comp in ["easy", "medium", "hard"]:
        mat = np.array([[lookup[(m, comp, s)] for m in methods] for s in seeds], dtype=float)
        n, k = mat.shape
        # Compute average ranks per block (1 = lowest/best cost)
        ranks = np.array([stats.rankdata(row) for row in mat])
        mean_ranks = {m: round(float(np.mean(ranks[:, i])), 3) for i, m in enumerate(methods)}

        # Friedman chi-square with ties
        chi2_f, p_f = stats.friedmanchisquare(*[mat[:, i] for i in range(k)])
        # Iman-Davenport F-statistic distributed F(k-1, (k-1)*(n-1))
        denom = max(1e-9, n * (k - 1) - float(chi2_f))
        f_id = ((n - 1) * float(chi2_f)) / denom
        p_id = float(1.0 - stats.f.cdf(f_id, k - 1, (k - 1) * (n - 1)))

        # Holm post-hoc vs best-ranked control method using normal rank z-test (Derrac et al. 2011)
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
    """Exact pairwise Walsh-average Hodges-Lehmann pseudomedian shift with 95% bootstrap CI."""
    n = len(diffs)
    walsh = []
    for i in range(n):
        for j in range(i, n):
            walsh.append(0.5 * (diffs[i] + diffs[j]))
    hl = float(np.median(walsh))
    rng = np.random.default_rng(seed)
    boot_hl = []
    for _ in range(n_boot):
        sub = diffs[rng.integers(0, n, size=n)]
        # Fast median of sample means/walsh subset
        w_b = [0.5 * (sub[i] + sub[j]) for i in range(n) for j in range(i, n)]
        boot_hl.append(float(np.median(w_b)))
    lo, hi = float(np.percentile(boot_hl, 2.5)), float(np.percentile(boot_hl, 97.5))
    return round(hl, 4), [round(lo, 4), round(hi, 4)]


def compute_wilcoxon_tests(rows: list, metric_key: str = "oos_mean_J") -> list:
    lookup = {(r["method"], r["complexity"], r["seed"]): r[metric_key] for r in rows}
    seeds = list(range(1, 31))

    test_pairs = []
    for comp in ["easy", "medium", "hard"]:
        test_pairs.extend([
            (comp, "Hybrid_PSO_ABC", "PSO", f"Hybrid vs PSO ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "ABC", f"Hybrid vs ABC ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "DE", f"Hybrid vs DE ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "GA", f"Hybrid vs GA ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "RandomSearch", f"Hybrid vs RandomSearch ({comp.capitalize()})", "main"),
            (comp, "PSO", "ABC", f"PSO vs ABC ({comp.capitalize()})", "main"),
            (comp, "Hybrid_PSO_ABC", "Webster_Optimal", f"Hybrid vs Webster ({comp.capitalize()})", "baseline"),
            (comp, "Hybrid_PSO_ABC", "CurrentPractice_RealExisting", f"Hybrid vs RealExisting ({comp.capitalize()})", "baseline"),
        ])
    for comp in ["medium", "hard"]:
        test_pairs.extend([
            (comp, "Hybrid_PSO_ABC", "Hybrid_NoScout_Ablation", f"Hybrid vs NoScout ({comp.capitalize()})", "ablation"),
            (comp, "Hybrid_PSO_ABC", "Hybrid_NoBee_Ablation", f"Hybrid vs NoBee ({comp.capitalize()})", "ablation"),
        ])

    results = []
    for comp, m1, m2, label, fam in test_pairs:
        a1 = np.array([lookup[(m1, comp, s)] for s in seeds if (m1, comp, s) in lookup], dtype=float)
        a2 = np.array([lookup[(m2, comp, s)] for s in seeds if (m2, comp, s) in lookup], dtype=float)
        if len(a1) != len(a2) or len(a1) < 10:
            continue

        diffs = a1 - a2  # negative means m1 has lower (better) cost than m2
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

        # Paired Cohen's d_z
        sd_diff = float(np.std(diffs, ddof=1))
        d_z = float(np.mean(diffs) / sd_diff) if sd_diff > 1e-9 else 0.0
        hl_est, hl_ci = _hodges_lehmann_and_ci(diffs)

        # Brown-Forsythe equality of variance (median-centered Levene)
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
            "hl_ci95": hl_ci,
            "wilcoxon_W": round(w_stat, 2),
            "p_value": round(p_val, 6),
            "paired_cohens_dz": round(d_z, 4),
            "brown_forsythe_F": round(bf_f, 3),
            "brown_forsythe_p": round(bf_p, 6),
        })

    # Holm-Bonferroni correction within each (complexity, family)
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
            results[r_idx]["p_holm"] = round(adj, 6)
            results[r_idx]["sig_holm"] = "***" if adj < 0.001 else ("**" if adj < 0.01 else ("*" if adj < 0.05 else "ns"))

    return results


def plot_summary_figures(rows, conv_hist, stats_dict):
    # Figure 1: Convergence trajectories (Medium & Hard training CRN)
    eval_grid = np.linspace(30, 2000, 100)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5), dpi=300)
    styles = [
        ("PSO", COLOR_PSO, "PSO"),
        ("ABC", COLOR_ABC, "ABC"),
        ("DE", COLOR_DE, "DE/rand/1/bin"),
        ("GA", COLOR_GA, "GA (SBX)"),
        ("Hybrid_PSO_ABC", COLOR_HYBRID, "Hybrid PSO-ABC"),
    ]
    for ax, comp, ttl in zip(axes, ["medium", "hard"], ["Medium (Morning 11:00 Real)", "Hard (Peak Stress + C <= 120s)"]):
        for m, col, lbl in styles:
            mats = []
            for s in range(1, 31):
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
        ax.set_xlabel("Objective Function Evaluations")
        ax.set_ylabel("Training Equity-Delay J(x) [s]")
        ax.set_xlim(0, 2000)
        ax.grid(True, ls=":", alpha=0.6)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "fig1_convergence_curves.png"))
    plt.close()

    # Figure 2: OOS Boxplot across Easy/Medium/Hard comparing Metaheuristics vs Webster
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
    ax.set_xticklabels(["Easy\n(Midday 12:00 Real)", "Medium\n(Morning 11:00 Real)", "Hard\n(Peak 1.35x + C<=120s)"], fontweight="bold")
    ax.set_ylabel("Out-of-Sample Expected Cost J_OOS (100 Unseen Seeds) [s]")
    ax.set_title("100-Seed Out-of-Sample Generalization Across All Optimizers vs. Analytical Webster", fontweight="bold")
    ax.grid(axis="y", ls=":", alpha=0.6)
    ax.legend(fontsize=8.5, ncol=3, loc="upper left")
    plt.tight_layout()
    plt.savefig(os.path.join(FIGURES_DIR, "fig2_boxplot_complexities.png"))
    plt.close()


def generate_markdown_summary_report(stats_dict: dict, omnibus_oos: dict, wilcox_oos: list, wilcox_tr: list):
    lines = ["# RE-EXPERIMENT STATISTICAL SUMMARY (PHYSICAL L=20s, EQUITY-DELAY OBJECTIVE, 100-SEED OOS)\n"]
    lines.append("## 1. Out-of-Sample Generalization Summary (100 Unseen 275s Seeds per Plan, N=30 Runs)\n")
    lines.append("| Method | Complexity | Feas (%) | Train Mean±SD | **OOS Mean±SD** | **OOS Med (IQR)** | OOS W_avg | OOS W_max | Cycle (s) | Runtime (s) |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    order_m = ["CurrentPractice_RealExisting", "CurrentPractice_Static25s", "Webster_Optimal",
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

    lines.append("\n## 2. Friedman Omnibus & Iman-Davenport ANOVA (6 Iterative Optimizers, OOS-100 J)\n")
    lines.append("| Complexity | Chi2_F | p_Friedman | Iman-Davenport F | p_ID | Control (Best Rank) | Mean Ranks |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :--- | :--- |")
    for comp in ["easy", "medium", "hard"]:
        om = omnibus_oos[comp]
        rk_str = ", ".join(f"{k}:{v:.2f}" for k, v in om["mean_ranks"].items())
        lines.append(f"| {comp.capitalize()} | {om['friedman_chi2']:.2f} | {om['friedman_p']:.3e} | {om['iman_davenport_F']:.2f} | {om['iman_davenport_p']:.3e} | {om['control_method']} | {rk_str} |")

    lines.append("\n## 3. Paired Wilcoxon Tests on 100-Seed Out-of-Sample J_OOS (N=30 Paired Seeds)\n")
    lines.append("| Comparison | W/T/L (M1) | Non-Ties | Med1 vs Med2 | HL Shift [95% CI] | p_raw | p_Holm | Paired d_z | BF Var p |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for t in wilcox_oos:
        lines.append(
            f"| **{t['comparison']}** | {t['win_tie_loss_m1']} | {t['n_non_ties']}/30 | "
            f"{t['median_1']:.3f} vs {t['median_2']:.3f} | {t['hodges_lehmann_shift']:+.3f} [{t['hl_ci95'][0]:+.3f}, {t['hl_ci95'][1]:+.3f}] | "
            f"{t['p_value']:.4f} | **{t['p_holm']:.4f} ({t['sig_holm']})** | {t['paired_cohens_dz']:+.3f} | {t['brown_forsythe_p']:.4f} |"
        )

    lines.append("\n## 4. Paired Wilcoxon Tests on In-Sample CRN Training J (900s)\n")
    lines.append("| Comparison | W/T/L (M1) | Non-Ties | Med1 vs Med2 | HL Shift | p_Holm | Paired d_z |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
    for t in wilcox_tr:
        lines.append(
            f"| **{t['comparison']}** | {t['win_tie_loss_m1']} | {t['n_non_ties']}/30 | "
            f"{t['median_1']:.3f} vs {t['median_2']:.3f} | {t['hodges_lehmann_shift']:+.3f} | "
            f"**{t['p_holm']:.4f} ({t['sig_holm']})** | {t['paired_cohens_dz']:+.3f} |"
        )

    with open(SUMMARY_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[*] Saved full statistical report to: {SUMMARY_MD}")


def run_full_analysis():
    rows, conv_hist = load_experiment_data()
    print(f"[*] Loaded {len(rows)} experiment rows and {len(conv_hist)} convergence trajectories.")
    stats_dict = compute_group_statistics(rows)
    with open(STATS_JSON, "w", encoding="utf-8") as f:
        json.dump(stats_dict, f, indent=2)

    omnibus_oos = compute_friedman_omnibus(rows, metric_key="oos_mean_J")
    omnibus_tr = compute_friedman_omnibus(rows, metric_key="best_cost")
    with open(OMNIBUS_JSON, "w", encoding="utf-8") as f:
        json.dump({"oos_100": omnibus_oos, "train_900s": omnibus_tr}, f, indent=2)

    wilcox_oos = compute_wilcoxon_tests(rows, metric_key="oos_mean_J")
    wilcox_tr = compute_wilcoxon_tests(rows, metric_key="best_cost")
    with open(WILCOX_JSON, "w", encoding="utf-8") as f:
        json.dump({"oos_100": wilcox_oos, "train_900s": wilcox_tr}, f, indent=2)

    plot_summary_figures(rows, conv_hist, stats_dict)
    generate_markdown_summary_report(stats_dict, omnibus_oos, wilcox_oos, wilcox_tr)
    print("[SUCCESS] Full inferential statistical analysis complete!")


if __name__ == "__main__":
    run_full_analysis()
