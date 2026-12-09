"""
statistical_analysis.py
Comprehensive Statistical and Graphical Analysis for Comparative & Hybrid Optimization:
- Evaluates 300 runs across PSO, ABC, and Hybrid_PSO_ABC across 3 Complexity Levels
- Computes Parametric (Mean, Std, Min, Max) & Non-Parametric (Median, IQR, Feasibility) metrics
- Conducts Paired Wilcoxon Signed-Rank Tests (p-values) and Cohen's d Effect Sizes
- Generates 5 Publication-Quality Figures (300 DPI, IEEE Academic Standards):
  1. fig1_convergence_curves.png (Mean trajectory with shaded std band)
  2. fig2_boxplot_complexities.png (Grouped boxplot across Easy, Medium, Hard)
  3. fig3_ablation_comparison.png (Ablation study: Hybrid vs Hybrid without Scout)
  4. fig4_radar_tradeoffs.png (5-dimension normalized radar chart)
  5. fig5_domain_metrics_barchart.png (Real-world traffic delay & queue metrics)
"""

import os
import sys
import json
import csv
import math
import numpy as np
import scipy.stats as stats
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "results")
FIGURES_DIR = os.path.join(RESULTS_DIR, "figures")
os.makedirs(FIGURES_DIR, exist_ok=True)

COMP_CSV = os.path.join(RESULTS_DIR, "comparative_experiments.csv")
CONV_JSON = os.path.join(RESULTS_DIR, "comparative_convergence.json")
STATS_JSON = os.path.join(RESULTS_DIR, "statistical_summary.json")
WILCOX_JSON = os.path.join(RESULTS_DIR, "wilcoxon_tests.json")
SUMMARY_MD = os.path.join(RESULTS_DIR, "statistical_summary.md")

# IEEE Publication Color Palette
COLOR_PSO = "#2563EB"       # Royal Blue
COLOR_ABC = "#D97706"       # Amber / Orange
COLOR_HYBRID = "#059669"    # Emerald Green
COLOR_ABLATION = "#DC2626"  # Crimson Red
COLOR_CP = "#475569"        # Slate Gray


def load_experiment_data():
    """Loads CSV rows and convergence JSON."""
    rows = []
    with open(COMP_CSV, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            parsed = {
                "run_id": r["run_id"],
                "method": r["method"],
                "complexity": r["complexity"],
                "seed": int(r["seed"]),
                "evaluations": int(r["evaluations"]),
                "runtime_sec": float(r["runtime_sec"]),
                "is_feasible": r["is_feasible"].lower() in ("true", "1"),
                "best_cost": float(r["best_cost"]) if r["best_cost"] else None,
                "g_north": float(r["g_north"]) if r["g_north"] else None,
                "g_east": float(r["g_east"]) if r["g_east"] else None,
                "g_south": float(r["g_south"]) if r["g_south"] else None,
                "g_west": float(r["g_west"]) if r["g_west"] else None,
                "cycle_time": float(r["cycle_time"]) if r["cycle_time"] else None,
                "avg_wait_sec": float(r["avg_wait_sec"]) if r["avg_wait_sec"] else None,
                "avg_queue_veh": float(r["avg_queue_veh"]) if r["avg_queue_veh"] else None,
                "penalty": float(r["penalty"]) if r["penalty"] else 0.0,
                "scout_activations": int(r["scout_activations"]) if r["scout_activations"] else 0,
                "bee_improvements": int(r["bee_improvements"]) if r["bee_improvements"] else 0
            }
            rows.append(parsed)

    with open(CONV_JSON, "r", encoding="utf-8") as f:
        conv_hist = json.load(f)

    return rows, conv_hist


def compute_group_statistics(rows: list) -> dict:
    """Computes descriptive statistics for each (method, complexity) group."""
    groups = {}
    for r in rows:
        key = f"{r['method']}_{r['complexity']}"
        groups.setdefault(key, []).append(r)

    stats_summary = {}

    for key, items in groups.items():
        costs = [it["best_cost"] for it in items if it["best_cost"] is not None]
        waits = [it["avg_wait_sec"] for it in items if it["avg_wait_sec"] is not None]
        queues = [it["avg_queue_veh"] for it in items if it["avg_queue_veh"] is not None]
        cycles = [it["cycle_time"] for it in items if it["cycle_time"] is not None]
        runtimes = [it["runtime_sec"] for it in items]
        scouts = [it["scout_activations"] for it in items]
        bee_imps = [it["bee_improvements"] for it in items]
        feas_count = sum(1 for it in items if it["is_feasible"])

        n = len(items)
        feas_pct = round((feas_count / n) * 100.0, 1)

        if costs:
            mean_c = float(np.mean(costs))
            std_c = float(np.std(costs, ddof=1)) if len(costs) > 1 else 0.0
            med_c = float(np.median(costs))
            q25_c = float(np.percentile(costs, 25))
            q75_c = float(np.percentile(costs, 75))
            iqr_c = round(q75_c - q25_c, 4)
            min_c = float(np.min(costs))
            max_c = float(np.max(costs))
        else:
            mean_c = std_c = med_c = q25_c = q75_c = iqr_c = min_c = max_c = None

        stats_summary[key] = {
            "group_key": key,
            "method": items[0]["method"],
            "complexity": items[0]["complexity"],
            "sample_size": n,
            "feasibility_rate_pct": feas_pct,
            "mean_cost": round(mean_c, 4) if mean_c is not None else None,
            "std_cost": round(std_c, 4) if std_c is not None else None,
            "median_cost": round(med_c, 4) if med_c is not None else None,
            "q25_cost": round(q25_c, 4) if q25_c is not None else None,
            "q75_cost": round(q75_c, 4) if q75_c is not None else None,
            "iqr_cost": iqr_c,
            "min_cost": round(min_c, 4) if min_c is not None else None,
            "max_cost": round(max_c, 4) if max_c is not None else None,
            "mean_wait_sec": round(float(np.mean(waits)), 2) if waits else None,
            "mean_queue_veh": round(float(np.mean(queues)), 2) if queues else None,
            "mean_cycle_sec": round(float(np.mean(cycles)), 1) if cycles else None,
            "mean_runtime_sec": round(float(np.mean(runtimes)), 3),
            "mean_scout_activations": round(float(np.mean(scouts)), 1),
            "mean_bee_improvements": round(float(np.mean(bee_imps)), 1)
        }

    return stats_summary


def compute_wilcoxon_tests(rows: list) -> list:
    """Computes paired Wilcoxon signed-rank tests and Cohen's d effect sizes."""
    # Build dictionary (method, complexity, seed) -> best_cost
    lookup = {}
    for r in rows:
        lookup[(r["method"], r["complexity"], r["seed"])] = r["best_cost"]

    test_pairs = [
        # Easy
        ("easy", "Hybrid_PSO_ABC", "PSO", "Hybrid vs PSO (Easy)"),
        ("easy", "Hybrid_PSO_ABC", "ABC", "Hybrid vs ABC (Easy)"),
        # Medium
        ("medium", "Hybrid_PSO_ABC", "PSO", "Hybrid vs PSO (Medium)"),
        ("medium", "Hybrid_PSO_ABC", "ABC", "Hybrid vs ABC (Medium)"),
        ("medium", "Hybrid_PSO_ABC", "Hybrid_NoScout_Ablation", "Hybrid vs Ablation_NoScout (Medium)"),
        # Hard
        ("hard", "Hybrid_PSO_ABC", "PSO", "Hybrid vs PSO (Hard)"),
        ("hard", "Hybrid_PSO_ABC", "ABC", "Hybrid vs ABC (Hard)"),
    ]

    SEEDS = list(range(1, 31))
    test_results = []

    for comp, m1, m2, label in test_pairs:
        arr1 = [lookup.get((m1, comp, s)) for s in SEEDS if lookup.get((m1, comp, s)) is not None]
        arr2 = [lookup.get((m2, comp, s)) for s in SEEDS if lookup.get((m2, comp, s)) is not None]

        if len(arr1) == len(arr2) and len(arr1) >= 10:
            diffs = np.array(arr1) - np.array(arr2)

            # Check if all differences are zero
            if np.all(diffs == 0):
                w_stat, p_val = 0.0, 1.0
            else:
                try:
                    res_w = stats.wilcoxon(arr1, arr2, alternative="two-sided")
                    w_stat = float(res_w.statistic)
                    p_val = float(res_w.pvalue)
                except Exception as e:
                    w_stat, p_val = None, None

            # Cohen's d effect size
            s1 = np.std(arr1, ddof=1)
            s2 = np.std(arr2, ddof=1)
            s_pooled = math.sqrt((s1**2 + s2**2) / 2.0)
            if s_pooled > 1e-9:
                cohen_d = (np.mean(arr1) - np.mean(arr2)) / s_pooled
            else:
                cohen_d = 0.0

            # Sign interpretation: negative cohen_d means m1 has lower cost (better)
            if p_val is not None:
                if p_val < 0.001:
                    sig_str = "*** (p < 0.001)"
                elif p_val < 0.01:
                    sig_str = "** (p < 0.01)"
                elif p_val < 0.05:
                    sig_str = "* (p < 0.05)"
                else:
                    sig_str = "ns (p >= 0.05)"
            else:
                sig_str = "N/A"

            test_results.append({
                "comparison": label,
                "complexity": comp,
                "method_1": m1,
                "method_2": m2,
                "sample_size": len(arr1),
                "mean_1": round(float(np.mean(arr1)), 4),
                "mean_2": round(float(np.mean(arr2)), 4),
                "median_1": round(float(np.median(arr1)), 4),
                "median_2": round(float(np.median(arr2)), 4),
                "wilcoxon_stat": round(w_stat, 2) if w_stat is not None else None,
                "p_value": round(p_val, 6) if p_val is not None else None,
                "significance": sig_str,
                "cohens_d": round(cohen_d, 4),
                "effect_size_magnitude": "Large" if abs(cohen_d) >= 0.8 else ("Medium" if abs(cohen_d) >= 0.5 else ("Small" if abs(cohen_d) >= 0.2 else "Negligible"))
            })

    return test_results


def plot_figure_1_convergence(conv_hist: dict, stats_dict: dict):
    """Figure 1: Mean convergence curves with shaded ±1 std ribbon on Medium complexity (Real Pagi 11:00)."""
    print("[*] Generating Figure 1: Convergence Curves (Medium - Real Pagi 11:00)...")
    methods = [("PSO", COLOR_PSO, "PSO"),
               ("ABC", COLOR_ABC, "ABC"),
               ("Hybrid_PSO_ABC", COLOR_HYBRID, "Hybrid PSO-ABC")]

    eval_grid = np.linspace(30, 3000, 100)

    plt.figure(figsize=(8.8, 5.2), dpi=300)
    y_min_all, y_max_all = 1e9, -1e9

    for meth, color, lbl in methods:
        interpolated_runs = []
        for s in range(1, 31):
            key = f"{meth}_medium_seed_{s}"
            if key in conv_hist:
                evals = conv_hist[key]["evals"]
                costs = conv_hist[key]["costs"]
                if len(evals) >= 2:
                    y_interp = np.interp(eval_grid, evals, costs)
                    interpolated_runs.append(y_interp)

        if interpolated_runs:
            mat = np.array(interpolated_runs)
            mean_curve = np.mean(mat, axis=0)
            std_curve = np.std(mat, axis=0)
            y_min_all = min(y_min_all, float(np.min(mean_curve - std_curve)))
            y_max_all = max(y_max_all, float(np.max(mean_curve + std_curve)))

            plt.plot(eval_grid, mean_curve, label=lbl, color=color, linewidth=2.4)
            plt.fill_between(eval_grid, mean_curve - std_curve, mean_curve + std_curve, color=color, alpha=0.18)

    # Reference baseline line: Real Existing Drone Signal Plan (C = 115.1s)
    cp_cost = stats_dict.get("CurrentPractice_RealExisting_medium", {}).get("mean_cost")
    if cp_cost is not None:
        plt.axhline(y=cp_cost, color=COLOR_CP, linestyle="--", linewidth=1.6,
                    label=f"Real Existing Controller (C=115.1s, Cost: {cp_cost:.2f})")
        y_max_all = max(y_max_all, cp_cost)

    plt.title("Convergence Trajectories on Medium Complexity (Real Drone Pagi 11:00, 30 Runs)\nMean Objective Cost J(x) ± 1 Standard Deviation", fontsize=11, fontweight="bold", pad=12)
    plt.xlabel("Number of Objective Function Evaluations", fontsize=10, fontweight="bold")
    plt.ylabel("Objective Cost J(x) [Lower is Better]", fontsize=10, fontweight="bold")
    plt.xlim(0, 3000)
    plt.ylim(max(0.0, y_min_all - 5.0), y_max_all + 8.0)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(fontsize=9, loc="upper right", framealpha=0.95)
    plt.tight_layout()

    out_file = os.path.join(FIGURES_DIR, "fig1_convergence_curves.png")
    plt.savefig(out_file)
    plt.close()
    print(f"  -> Saved {out_file}")


def plot_figure_2_boxplots(rows: list):
    """Figure 2: Grouped boxplots comparing Best Cost across Easy, Medium, Hard."""
    print("[*] Generating Figure 2: Boxplots across Complexities...")
    complexities = ["easy", "medium", "hard"]
    methods = ["PSO", "ABC", "Hybrid_PSO_ABC"]
    colors = [COLOR_PSO, COLOR_ABC, COLOR_HYBRID]
    labels = ["PSO", "ABC", "Hybrid PSO-ABC"]

    data_by_comp = {comp: {} for comp in complexities}
    for r in rows:
        if r["method"] in methods and r["complexity"] in complexities and r["best_cost"] is not None:
            data_by_comp[r["complexity"]].setdefault(r["method"], []).append(r["best_cost"])

    fig, ax = plt.subplots(figsize=(9.2, 5.5), dpi=300)

    pos_base = [1, 2, 3]
    offsets = [-0.25, 0.0, 0.25]
    box_width = 0.20

    for idx, (meth, col, lbl) in enumerate(zip(methods, colors, labels)):
        box_data = [data_by_comp[c].get(meth, []) for c in complexities]
        positions = [p + offsets[idx] for p in pos_base]
        bp = ax.boxplot(box_data, positions=positions, widths=box_width, patch_artist=True,
                        showmeans=True, meanline=True,
                        boxprops=dict(facecolor=col, color=col, alpha=0.65),
                        medianprops=dict(color="black", linewidth=1.8),
                        meanprops=dict(color="red", linestyle="--", linewidth=1.5),
                        whiskerprops=dict(color=col, linewidth=1.3),
                        capprops=dict(color=col, linewidth=1.3),
                        flierprops=dict(marker='o', markersize=4, markerfacecolor=col, alpha=0.6))
        # Dummy plot for legend
        ax.plot([], [], color=col, linewidth=3, label=lbl)

    ax.plot([], [], color="black", linewidth=1.8, label="Median")
    ax.plot([], [], color="red", linestyle="--", linewidth=1.5, label="Mean")

    ax.set_xticks(pos_base)
    ax.set_xticklabels(["Easy\n(Siang 12:00 Real)", "Medium\n(Pagi 11:00 Real)", "Hard\n(Sore 17:00 Proj. + C ≤ 120s)"], fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Best Objective Cost J(x) [Lower is Better]", fontsize=10, fontweight="bold")
    ax.set_title("Performance Distribution Across 3 Problem Complexity Levels\n(30 Independent Runs per Configuration, Budget: 3,000 Evaluations)", fontsize=11, fontweight="bold", pad=12)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.legend(fontsize=9, loc="upper left", framealpha=0.95)
    plt.tight_layout()

    out_file = os.path.join(FIGURES_DIR, "fig2_boxplot_complexities.png")
    plt.savefig(out_file)
    plt.close()
    print(f"  -> Saved {out_file}")


def plot_figure_3_ablation(rows: list, conv_hist: dict):
    """Figure 3: Ablation study showing contribution of Scout Diversity Reset on Medium complexity."""
    print("[*] Generating Figure 3: Ablation Study Comparison...")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.8), dpi=300)

    # Subplot 1: Boxplot Hybrid vs Ablation
    hybrid_costs = [r["best_cost"] for r in rows if r["method"] == "Hybrid_PSO_ABC" and r["complexity"] == "medium"]
    ablation_costs = [r["best_cost"] for r in rows if r["method"] == "Hybrid_NoScout_Ablation" and r["complexity"] == "medium"]

    bp = ax1.boxplot([hybrid_costs, ablation_costs], widths=0.45, patch_artist=True,
                     showmeans=True, meanline=True,
                     labels=["Hybrid PSO-ABC\n(Complete)", "Ablation\n(No Scout Reset)"])
    colors = [COLOR_HYBRID, COLOR_ABLATION]
    for patch, col in zip(bp['boxes'], colors):
        patch.set_facecolor(col)
        patch.set_alpha(0.65)
        patch.set_edgecolor(col)
    for median in bp['medians']:
        median.set(color="black", linewidth=2.0)
    for mean in bp['means']:
        mean.set(color="blue", linestyle="--", linewidth=1.6)

    ax1.set_ylabel("Best Objective Cost J(x)", fontsize=10, fontweight="bold")
    ax1.set_title("Ablation Study: Distribution\n(Medium Complexity, 30 Runs)", fontsize=10, fontweight="bold")
    ax1.grid(axis="y", linestyle=":", alpha=0.6)

    # Subplot 2: Convergence comparison
    eval_grid = np.linspace(30, 3000, 100)
    for meth, col, lbl in [("Hybrid_PSO_ABC", COLOR_HYBRID, "Hybrid (With Scout Reset)"),
                           ("Hybrid_NoScout_Ablation", COLOR_ABLATION, "Ablation (No Scout Reset)")]:
        mat = []
        for s in range(1, 31):
            key = f"{meth}_medium_seed_{s}"
            if key in conv_hist:
                evals = conv_hist[key]["evals"]
                costs = conv_hist[key]["costs"]
                if len(evals) >= 2:
                    mat.append(np.interp(eval_grid, evals, costs))
        if mat:
            mean_y = np.mean(mat, axis=0)
            std_y = np.std(mat, axis=0)
            ax2.plot(eval_grid, mean_y, color=col, linewidth=2.2, label=lbl)
            ax2.fill_between(eval_grid, mean_y - std_y, mean_y + std_y, color=col, alpha=0.15)

    ax2.set_xlabel("Evaluations", fontsize=10, fontweight="bold")
    ax2.set_ylabel("Mean Cost J(x) ± Std", fontsize=10, fontweight="bold")
    ax2.set_title("Ablation Trajectory: Premature Convergence vs Diversity", fontsize=10, fontweight="bold")
    ax2.set_xlim(0, 3000)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(fontsize=8.5, loc="upper right")

    plt.tight_layout()
    out_file = os.path.join(FIGURES_DIR, "fig3_ablation_comparison.png")
    plt.savefig(out_file)
    plt.close()
    print(f"  -> Saved {out_file}")


def plot_figure_4_radar_tradeoffs(stats_dict: dict):
    """Figure 4: 5-dimension normalized radar chart comparing PSO, ABC, and Hybrid on Medium complexity."""
    print("[*] Generating Figure 4: Multi-Criteria Radar Chart...")
    categories = [
        "Solution Quality\n(1 / Median Cost)",
        "Convergence Speed\n(1 / Mean Wait)",
        "Search Stability\n(1 / Std Dev)",
        "Feasibility Rate\n(%)",
        "Computational Speed\n(1 / Runtime)"
    ]
    N = len(categories)

    # Medium complexity items
    pso = stats_dict["PSO_medium"]
    abc = stats_dict["ABC_medium"]
    hyb = stats_dict["Hybrid_PSO_ABC_medium"]

    # Raw metrics
    raw_pso = [1.0 / pso["median_cost"], 1.0 / pso["mean_wait_sec"], 1.0 / max(0.01, pso["std_cost"]), pso["feasibility_rate_pct"], 1.0 / pso["mean_runtime_sec"]]
    raw_abc = [1.0 / abc["median_cost"], 1.0 / abc["mean_wait_sec"], 1.0 / max(0.01, abc["std_cost"]), abc["feasibility_rate_pct"], 1.0 / abc["mean_runtime_sec"]]
    raw_hyb = [1.0 / hyb["median_cost"], 1.0 / hyb["mean_wait_sec"], 1.0 / max(0.01, hyb["std_cost"]), hyb["feasibility_rate_pct"], 1.0 / hyb["mean_runtime_sec"]]

    # Normalize each dimension to [0.3, 1.0] for radar visibility
    norm_pso, norm_abc, norm_hyb = [], [], []
    for dim_idx in range(N):
        vals = [raw_pso[dim_idx], raw_abc[dim_idx], raw_hyb[dim_idx]]
        min_v, max_v = min(vals), max(vals)
        span = max_v - min_v if max_v != min_v else 1.0
        norm_pso.append(0.3 + 0.7 * (raw_pso[dim_idx] - min_v) / span)
        norm_abc.append(0.3 + 0.7 * (raw_abc[dim_idx] - min_v) / span)
        norm_hyb.append(0.3 + 0.7 * (raw_hyb[dim_idx] - min_v) / span)

    angles = [n / float(N) * 2 * math.pi for n in range(N)]
    angles += angles[:1]
    norm_pso += norm_pso[:1]
    norm_abc += norm_abc[:1]
    norm_hyb += norm_hyb[:1]

    fig, ax = plt.subplots(figsize=(7.5, 6.5), subplot_kw=dict(polar=True), dpi=300)

    plt.xticks(angles[:-1], categories, fontsize=9.5, fontweight="bold")
    ax.set_rlabel_position(30)
    plt.yticks([0.4, 0.6, 0.8, 1.0], ["0.4", "0.6", "0.8", "1.0 (Best)"], color="grey", size=7.5)
    plt.ylim(0.2, 1.05)

    ax.plot(angles, norm_pso, linewidth=2.2, color=COLOR_PSO, label="PSO")
    ax.fill(angles, norm_pso, color=COLOR_PSO, alpha=0.15)

    ax.plot(angles, norm_abc, linewidth=2.2, color=COLOR_ABC, label="ABC")
    ax.fill(angles, norm_abc, color=COLOR_ABC, alpha=0.15)

    ax.plot(angles, norm_hyb, linewidth=2.4, color=COLOR_HYBRID, label="Hybrid PSO-ABC")
    ax.fill(angles, norm_hyb, color=COLOR_HYBRID, alpha=0.22)

    plt.title("Multi-Criteria Optimization Trade-Off Radar Analysis\n(Normalized Performance Dimensions on Medium Complexity)", fontsize=11, fontweight="bold", pad=20)
    plt.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1), fontsize=9.5)
    plt.tight_layout()

    out_file = os.path.join(FIGURES_DIR, "fig4_radar_tradeoffs.png")
    plt.savefig(out_file)
    plt.close()
    print(f"  -> Saved {out_file}")


def plot_figure_5_domain_metrics(stats_dict: dict):
    """Figure 5: Real-world delay (seconds) and queue length (vehicles) bar chart vs Real Existing Controller."""
    print("[*] Generating Figure 5: Domain Traffic Metrics...")
    complexities = ["easy", "medium", "hard"]
    comp_labels = ["Easy\n(Siang 12:00 Real)", "Medium\n(Pagi 11:00 Real)", "Hard\n(Sore 17:00 Proj.+C≤120s)"]
    methods = ["CurrentPractice_RealExisting", "PSO", "ABC", "Hybrid_PSO_ABC"]
    mlabs = ["Eksisting Riil (115.1s)", "PSO", "ABC", "Hybrid PSO-ABC"]
    colors = [COLOR_CP, COLOR_PSO, COLOR_ABC, COLOR_HYBRID]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.0), dpi=300)

    x = np.arange(len(complexities))
    width = 0.20

    for idx, (m, ml, col) in enumerate(zip(methods, mlabs, colors)):
        wait_vals = [stats_dict[f"{m}_{c}"]["mean_wait_sec"] for c in complexities]
        queue_vals = [stats_dict[f"{m}_{c}"]["mean_queue_veh"] for c in complexities]

        offset = (idx - 1.5) * width
        rects1 = ax1.bar(x + offset, wait_vals, width, label=ml, color=col, alpha=0.82, edgecolor="black", linewidth=0.5)
        rects2 = ax2.bar(x + offset, queue_vals, width, label=ml, color=col, alpha=0.82, edgecolor="black", linewidth=0.5)

        for r in rects1:
            h = r.get_height()
            ax1.text(r.get_x() + r.get_width()/2, h + 0.4, f"{h:.1f}s", ha="center", va="bottom", fontsize=7, fontweight="bold")
        for r in rects2:
            h = r.get_height()
            ax2.text(r.get_x() + r.get_width()/2, h + 0.4, f"{h:.1f}", ha="center", va="bottom", fontsize=7, fontweight="bold")

    ax1.set_ylabel("Rata-rata Tundaan per Kendaraan (detik)", fontsize=9.5, fontweight="bold")
    ax1.set_title("(a) Perbandingan Waktu Tunggu W_avg (Data Drone Riil)", fontsize=10.5, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(comp_labels, fontsize=8.5)
    ax1.grid(axis="y", linestyle=":", alpha=0.6)
    ax1.legend(fontsize=8)

    ax2.set_ylabel("Rata-rata Panjang Antrean Simpang (kendaraan)", fontsize=9.5, fontweight="bold")
    ax2.set_title("(b) Perbandingan Antrean Q_avg (Data Drone Riil)", fontsize=10.5, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(comp_labels, fontsize=8.5)
    ax2.grid(axis="y", linestyle=":", alpha=0.6)
    ax2.legend(fontsize=8)

    plt.tight_layout()
    out_file = os.path.join(FIGURES_DIR, "fig5_domain_metrics_barchart.png")
    plt.savefig(out_file)
    plt.close()
    print(f"  -> Saved {out_file}")


def generate_markdown_summary_report(stats_dict: dict, wilcoxon_tests: list):
    """Generates formatted Markdown summary tables."""
    lines = []
    lines.append("# STATISTICAL ANALYSIS REPORT: COMPARATIVE & HYBRID OPTIMIZATION (PSO vs ABC vs HYBRID PSO-ABC)\n")
    lines.append("## 1. Descriptive Statistics per Method and Complexity (30 Independent Runs, Budget: 3,000 Evaluations)\n")
    lines.append("| Method | Complexity | Feas (%) | Mean Cost ± Std | Median Cost | IQR | Min Cost | Max Cost | Delay W (s) | Queue Q (veh) | Runtime (s) |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")

    for key, s in stats_dict.items():
        if s["method"] == "CurrentPractice_Static25s":
            continue
        m_str = f"{s['mean_cost']:.2f} ± {s['std_cost']:.2f}" if s["mean_cost"] else "-"
        med_str = f"**{s['median_cost']:.2f}**" if s["median_cost"] else "-"
        iqr_str = f"{s['iqr_cost']:.2f}" if s["iqr_cost"] else "-"
        min_str = f"{s['min_cost']:.2f}" if s["min_cost"] else "-"
        max_str = f"{s['max_cost']:.2f}" if s["max_cost"] else "-"
        lines.append(f"| **{s['method']}** | {s['complexity'].capitalize()} | {s['feasibility_rate_pct']}% | {m_str} | {med_str} | {iqr_str} | {min_str} | {max_str} | {s['mean_wait_sec']}s | {s['mean_queue_veh']} | {s['mean_runtime_sec']}s |")

    lines.append("\n## 2. Inferential Statistics: Paired Wilcoxon Signed-Rank Test & Cohen's d Effect Size (N = 30 Runs)\n")
    lines.append("| Comparison Hypothesis | Complexity | Median (M1 vs M2) | Wilcoxon W | p-value | Significance | Cohen's d | Effect Size |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")

    for t in wilcoxon_tests:
        w_val = f"{t['wilcoxon_stat']:.1f}" if t['wilcoxon_stat'] is not None else "-"
        p_val = f"{t['p_value']:.4e}" if t['p_value'] is not None else "-"
        med_comp = f"{t['median_1']:.2f} vs {t['median_2']:.2f}"
        lines.append(f"| **{t['comparison']}** | {t['complexity'].capitalize()} | {med_comp} | {w_val} | {p_val} | {t['significance']} | {t['cohens_d']:.3f} | **{t['effect_size_magnitude']}** |")

    with open(SUMMARY_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[*] Saved Markdown Summary Report to: {SUMMARY_MD}")


def run_full_analysis():
    print("================================================================================")
    print("     STARTING COMPREHENSIVE STATISTICAL ANALYSIS & PLOTTING SUITE              ")
    print("================================================================================")

    rows, conv_hist = load_experiment_data()
    print(f"[*] Loaded {len(rows)} experiment rows and {len(conv_hist)} convergence trajectories.")

    # 1. Descriptive stats
    stats_dict = compute_group_statistics(rows)
    with open(STATS_JSON, "w", encoding="utf-8") as f:
        json.dump(stats_dict, f, indent=2)
    print(f"[*] Saved Descriptive Stats to: {STATS_JSON}")

    # 2. Wilcoxon tests
    wilcoxon_tests = compute_wilcoxon_tests(rows)
    with open(WILCOX_JSON, "w", encoding="utf-8") as f:
        json.dump(wilcoxon_tests, f, indent=2)
    print(f"[*] Saved Wilcoxon Tests to: {WILCOX_JSON}")

    # 3. Generate 5 IEEE publication-quality figures
    plot_figure_1_convergence(conv_hist, stats_dict)
    plot_figure_2_boxplots(rows)
    plot_figure_3_ablation(rows, conv_hist)
    plot_figure_4_radar_tradeoffs(stats_dict)
    plot_figure_5_domain_metrics(stats_dict)

    # 4. Markdown summary report
    generate_markdown_summary_report(stats_dict, wilcoxon_tests)

    print("\n[SUCCESS] Statistical analysis and figure generation completed successfully!")


if __name__ == "__main__":
    run_full_analysis()

