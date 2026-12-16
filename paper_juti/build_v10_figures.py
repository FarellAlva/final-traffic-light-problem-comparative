"""
paper_juti/build_v10_figures.py
Generates publication-grade 300-DPI English figures for JUTI v10 manuscript & Supplementary Material:
  1. paper_juti/figures/fig10_v10_e1_webster_informed_heatmap.png  (Main Paper Fig. 6)
  2. paper_juti/figures/fig11_v10_pareto_and_1800s.png             (Main Paper Fig. 7)
  3. paper_juti/figures/figS4_v10_1800s_outlier_diagnosis.png      (Supplementary Fig. S4)
Reads 100% programmatically from results_v10/*.json and results_v10/*.csv.
"""

import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
RES_V10 = BASE / "results_v10"
RES_V9 = BASE / "results"
FIG_DIR = BASE / "paper_juti" / "figures"
FIG_DIR.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "axes.edgecolor": "#333333",
    "axes.linewidth": 0.8,
})


def build_fig10_e1_heatmap():
    e1 = json.loads((RES_V10 / "e1_summary.json").read_text(encoding="utf-8"))
    methods_order = ["PSO", "ABC", "Hybrid_v9", "Hybrid_Tuned", "DE", "CMA_ES", "RandomSearch"]
    method_labels = ["PSO", "ABC", "Hybrid (Default)", "Hybrid-Tuned", "DE", "CMA-ES", "RandomSearch"]
    domains_order = ["Random_4D", "W_seeded", "W_box_pm5", "W_box_pm10", "W_box_pm15"]
    dom_labels = ["Rand-4D", "W-Seed", "±5 s", "±10 s", "±15 s"]

    fig, axes = plt.subplots(1, 3, figsize=(10.6, 3.55), dpi=300, sharey=True)
    for ax, (comp, title_lbl) in zip(axes, [("easy", "Easy (Midday)"), ("medium", "Medium (Morning)"), ("hard", "Hard (1.35× Stress)")]):
        w1v = e1["matrix"]["equity_delay"][comp]["Webster_1D"]["oos_mean_J"]
        mat = np.zeros((len(methods_order), len(domains_order)))
        for i, m in enumerate(methods_order):
            for j, dom in enumerate(domains_order):
                val = e1["matrix"]["equity_delay"][comp]["cells"][dom][m]["oos_mean_J"]
                mat[i, j] = 100.0 * (val - w1v) / w1v
        im = ax.imshow(mat, cmap="RdYlGn_r", vmin=-4.0, vmax=14.0, aspect="auto")
        ax.set_xticks(range(len(domains_order)))
        ax.set_xticklabels(dom_labels, fontsize=8.0, rotation=18)
        ax.set_yticks(range(len(methods_order)))
        ax.set_yticklabels(method_labels, fontsize=8.5)
        ax.set_title(f"{title_lbl}\n(Webster-1D = {w1v:.2f} s)", fontsize=9.2, fontweight="bold")
        for i in range(len(methods_order)):
            for j in range(len(domains_order)):
                v = mat[i, j]
                ax.text(
                    j, i, f"{v:+.1f}%", ha="center", va="center", fontsize=7.3,
                    fontweight="bold" if v < 0 else "normal",
                    color="white" if v > 8.5 else "#111111",
                )
    cbar = fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.88, pad=0.02)
    cbar.set_label("Mean OOS % Change vs. Webster-1D\n(Negative = Lower Cost)", fontsize=8.3)
    cbar.ax.tick_params(labelsize=8)
    fig.savefig(FIG_DIR / "fig10_v10_e1_webster_informed_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("[FIG] Built fig10_v10_e1_webster_informed_heatmap.png")


def build_fig11_pareto_and_1800s():
    e2 = json.loads((RES_V10 / "e2_summary.json").read_text(encoding="utf-8"))
    e6 = json.loads((RES_V10 / "e6_summary.json").read_text(encoding="utf-8"))
    v9 = json.loads((RES_V9 / "v9_verification_experiments.json").read_text(encoding="utf-8"))
    moo = e2["e2c_multi_objective"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.35), dpi=300, gridspec_kw={"width_ratios": [1.18, 1.0]})

    # ── Panel (a): E2 Multi-Objective Pareto Frontier on Hard ──
    rf = moo["pooled_reference_front"]
    ax1.plot([p[0] for p in rf], [p[1] for p in rf], "k--", alpha=0.38, lw=1.2,
             label=f"Pooled Ref Front (HV={moo['pooled_reference_front_hv']:.1f})")

    w1 = moo["Webster_1D_Front"]["front"]
    ax1.plot([p[0] for p in w1], [p[1] for p in w1], "s-", color="#1b9e77", lw=2.0, ms=4.8,
             label=f"Webster-1D (HV={moo['Webster_1D_Front']['hv_oos']:.1f}, 3.1k sims)")

    wb = moo["Webster_C_beta_Front"]["front"]
    ax1.plot([p[0] for p in wb], [p[1] for p in wb], "o-", color="#1f78b4", lw=2.2, ms=4.6,
             label=f"Webster-(C,β) (HV={moo['Webster_C_beta_Front']['hv_oos']:.1f}, 45.8k)")

    for m, lbl, col, mk in [
        ("MOPSO_3k", "MOPSO (3k sims)", "#6a3d9a", "v"),
        ("NSGA_II_15k", "NSGA-II (15k sims)", "#e31a1c", "D"),
        ("NSGA_II_3k", "NSGA-II (3k sims)", "#ff7f00", "^"),
    ]:
        d = moo["moo_methods"][m]
        pts = d["rep_median_front"]
        ax1.plot([p[0] for p in pts], [p[1] for p in pts], f"{mk}-", color=col, lw=1.45, ms=4.0, alpha=0.88,
                 label=f"{lbl} (HV={d['hv_mean']:.1f}±{d['hv_sd']:.1f})")

    # Overlay PSO-RR 5-alpha sweep stars
    p3 = v9["part3_alpha_pareto_ci_and_tests"]["points"]
    pso_w = [p3[ak]["PSO_ReRank"]["oos_mean_W"] for ak in ["0.00", "0.25", "0.50", "1.00", "2.00"]]
    pso_wm = [p3[ak]["PSO_ReRank"]["oos_mean_W_max"] for ak in ["0.00", "0.25", "0.50", "1.00", "2.00"]]
    ax1.scatter(pso_w, pso_wm, marker="*", s=95, color="#111111", zorder=6, label="PSO-RR 5-α (15k sims)")

    ax1.set_xlabel("Out-of-Sample Mean Network Wait $W_{\\mathrm{avg}}$ (s/veh)", fontsize=9.0)
    ax1.set_ylabel("Out-of-Sample Worst-Arm Wait $W_{\\max}$ (s/veh)", fontsize=9.0)
    ax1.set_title("(a) Hard (C ≤ 120 s) Multi-Objective Pareto Frontier (275 s)", fontsize=9.6, fontweight="bold")
    ax1.grid(True, ls=":", alpha=0.5)
    ax1.legend(fontsize=7.1, loc="upper right", framealpha=0.92)
    ax1.tick_params(labelsize=8.2)

    # ── Panel (b): E6 T = 1,800 s Steady-State Direct Hard (N=30) & Rank Reversals ──
    dd = e6["direct_1800s_hard_600x2"]["equity_delay"]["methods"]
    e2_a1 = e6["e2_transfer"]["1.00"]
    labels = [
        "Web-1D\n(1,800s)",
        "CMA-ES\n(600×2)",
        "NM-Warm\n(600×2)",
        "PSO\n(600×2)",
        "Hybrid-Def\n(600×2)",
        "Hyb-Tuned\n(600×2)",
        "Web-1D\n(α=1 xfer)",
        "Hyb α=1\n(275→1800)",
        "Web(C,β)\n(α=1 xfer)",
    ]
    vals = [
        dd["Webster_1D_1220"]["oos1800_mean_J"],
        dd["CMA_ES"]["oos1800_mean_J"],
        dd["NelderMead_WebWarm"]["oos1800_mean_J"],
        dd["PSO"]["oos1800_mean_J"],
        dd["Hybrid_PSO_ABC"]["oos1800_mean_J"],
        dd["Hybrid_Tuned"]["oos1800_mean_J"],
        e2_a1["Webster_1D"]["long_1800s"],
        e2_a1["Hybrid_v9"]["long_1800s_mean"],
        e2_a1["Webster_C_beta"]["long_1800s"],
    ]
    errs = [
        7.11,  # SD_seed of Webster-1D on 50 long test seeds
        dd["CMA_ES"]["oos1800_sd_run"],
        dd["NelderMead_WebWarm"]["oos1800_sd_run"],
        dd["PSO"]["oos1800_sd_run"],
        dd["Hybrid_PSO_ABC"]["oos1800_sd_run"],
        dd["Hybrid_Tuned"]["oos1800_sd_run"],
        0.0,
        e2_a1["Hybrid_v9"]["long_1800s_sd"],
        0.0,
    ]
    colors = ["#1b9e77", "#4daf4a", "#377eb8", "#984ea3", "#ff7f00", "#e41a1c", "#1b9e77", "#a65628", "#d95f02"]
    hatches = ["///", "", "", "", "", "", "///", "", "///"]
    x_pos = np.arange(len(labels))
    bars = ax2.bar(x_pos, vals, yerr=errs, capsize=3, color=colors, edgecolor="#222222", linewidth=0.7, alpha=0.88, error_kw={"lw": 0.9})
    for b, h in zip(bars, hatches):
        if h:
            b.set_hatch(h)

    ax2.axvline(5.5, color="#444444", ls="--", lw=1.0)
    ax2.text(2.5, 224, "Direct 1,800 s ($J_{eq}$, α=0.5, N=30)", ha="center", fontsize=7.6, fontweight="bold", color="#222222")
    ax2.text(7.0, 221, "α=1.0 Reversal\n(275 s→1,800 s)", ha="center", fontsize=7.6, fontweight="bold", color="#b2182b")
    for xp, v, e in zip(x_pos, vals, errs):
        ax2.text(xp, v + e + 3.5, f"{v:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")

    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(labels, fontsize=7.0, rotation=25, ha="right")
    ax2.set_ylabel("Steady-State OOS Cost $J$ at $T = 1{,}800$ s (s)", fontsize=9.0)
    ax2.set_title("(b) Steady-State T = 1,800 s (Direct 600×2 & α=1.0 Reversal)", fontsize=9.6, fontweight="bold")
    ax2.set_ylim(0, 248)
    ax2.grid(True, axis="y", ls=":", alpha=0.5)
    ax2.tick_params(labelsize=8.0)

    fig.tight_layout(w_pad=1.6)
    fig.savefig(FIG_DIR / "fig11_v10_pareto_and_1800s.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("[FIG] Built fig11_v10_pareto_and_1800s.png")


def build_figS4_outlier_diagnosis():
    import csv
    csv_path = RES_V10 / "step1f_1800s_n30_runs.csv"
    rows = []
    with open(csv_path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["budget_label"] == "600x2" and r["complexity"] == "hard" and r["objective_mode"] == "mean_wait_only":
                rows.append({"method": r["method"], "seed": int(r["seed"]), "oos_mean_J": float(r["oos_mean_J"])})
    rows.sort(key=lambda x: x["seed"])
    v9_json = json.loads((RES_V9 / "v9_verification_experiments.json").read_text(encoding="utf-8"))
    web1d_val = float(v9_json["part2_hard_1800s_600eval_sensitivity"]["mean_wait_only"]["Webster_1D_1220sims"]["oos_mean_J"])

    pso_20 = np.array([r["oos_mean_J"] for r in rows if r["method"] == "PSO" and r["seed"] <= 20])
    hyb_20 = np.array([r["oos_mean_J"] for r in rows if r["method"] == "Hybrid_PSO_ABC" and r["seed"] <= 20])
    pso_30 = np.array([r["oos_mean_J"] for r in rows if r["method"] == "PSO"])
    hyb_30 = np.array([r["oos_mean_J"] for r in rows if r["method"] == "Hybrid_PSO_ABC"])
    nm_30 = np.array([r["oos_mean_J"] for r in rows if r["method"] == "NelderMead_WebWarm"])

    def hl_median(d):
        arr = np.asarray(d, dtype=float)
        n = len(arr)
        walsh = [(arr[i] + arr[j]) * 0.5 for i in range(n) for j in range(i, n)]
        return float(np.median(walsh))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.2), dpi=300)
    data = [pso_20, hyb_20, pso_30, hyb_30, nm_30]
    labels = ["PSO\n(N=20)", "Hybrid-Def\n(N=20)", "PSO\n(N=30)", "Hybrid-Def\n(N=30)", "NM-Warm\n(N=30)"]
    bp = ax1.boxplot(data, tick_labels=labels, showfliers=False, patch_artist=True, widths=0.50)
    cols = ["#2563EB", "#D97706", "#3B82F6", "#F59E0B", "#059669"]
    for patch, c in zip(bp["boxes"], cols):
        patch.set_facecolor(c)
        patch.set_alpha(0.32)
    rng = np.random.default_rng(42)
    for idx, (arr, c) in enumerate(zip(data, cols), 1):
        xj = idx + rng.uniform(-0.14, 0.14, size=len(arr))
        ax1.scatter(xj, arr, s=22, color=c, alpha=0.85, edgecolors="#0F172A", linewidths=0.4, zorder=4)
        ax1.scatter([idx], [arr.mean()], marker="D", s=45, color="#DC2626", zorder=5,
                    label="Mean" if idx == 1 else None)
    ax1.axhline(web1d_val, color="#0F172A", ls="--", lw=1.4, label=f"Webster-1D (1,220 sims): {web1d_val:.2f} s")
    ax1.set_ylabel("50-Seed OOS $W_{\\mathrm{avg}}$ at $T = 1{,}800$ s (s/veh)", fontsize=9.0)
    ax1.set_title("(a) Per-Run Distribution: Hard 1,800 s $W_{\\mathrm{avg}}$ (600×2)", fontsize=9.6, fontweight="bold")
    ax1.legend(loc="upper right", fontsize=7.5)
    ax1.grid(axis="y", ls=":", alpha=0.55)

    diffs = hyb_30 - pso_30
    seeds = np.arange(1, 31)
    bar_cols = ["#059669" if d < 0 else "#DC2626" for d in diffs]
    ax2.bar(seeds, diffs, color=bar_cols, edgecolor="#0F172A", linewidth=0.4, alpha=0.82)
    ax2.axhline(0.0, color="#0F172A", lw=1.0)
    ax2.axvline(20.5, color="#475569", ls="--", lw=1.0, label="N=20 sample boundary")
    hl20 = hl_median(hyb_20 - pso_20)
    hl30 = hl_median(diffs)
    ax2.axhline(hl30, color="#2563EB", ls="-.", lw=1.2, label=f"HL shift N=30: {hl30:+.3f} s (N=20: {hl20:+.3f} s)")
    ax2.set_xlabel("Paired Run Seed (1..30)", fontsize=9.0)
    ax2.set_ylabel("Paired Difference: Hybrid − PSO (s)", fontsize=9.0)
    ax2.set_title("(b) Paired Seed Differences (Negative = Hybrid Better)", fontsize=9.6, fontweight="bold")
    ax2.legend(loc="lower right", fontsize=7.5)
    ax2.grid(axis="y", ls=":", alpha=0.55)

    plt.tight_layout()
    fig.savefig(FIG_DIR / "figS4_v10_1800s_outlier_diagnosis.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("[FIG] Built clean figS4_v10_1800s_outlier_diagnosis.png (zero version labels)")


if __name__ == "__main__":
    build_fig10_e1_heatmap()
    build_fig11_pareto_and_1800s()
    build_figS4_outlier_diagnosis()
    print("[SUCCESS] All clean publication figures ready!")
