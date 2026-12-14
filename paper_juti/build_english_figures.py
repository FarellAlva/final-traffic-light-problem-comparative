"""
build_english_figures.py
Generates 8 crisp, 300-DPI, 100%-English publication-grade figures in paper_juti/figures/
strictly grounded in the updated CV validation, Drone-Calibrated Simulator (L=20s) hold-out
calibration, 930-row multi-benchmark OOS-100 runs, 4-D brute-force grid, and sensitivity sweeps.
"""

import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from PIL import Image, ImageDraw, ImageFont

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
OUT_DIR = BASE / "paper_juti" / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.2,
    "axes.titlesize": 10.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.2,
    "axes.labelweight": "bold",
    "xtick.labelsize": 8.2,
    "ytick.labelsize": 8.2,
    "legend.fontsize": 8.0,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

C_PSO = "#2563EB"      # Royal blue
C_ABC = "#D97706"      # Amber/orange
C_HYB = "#059669"      # Emerald green
C_DE = "#7C3AED"       # Purple
C_GA = "#0891B2"       # Cyan-teal
C_ABL_NS = "#DC2626"   # Crimson
C_ABL_NB = "#EA580C"   # Deep orange
C_WEB = "#0F172A"      # Dark navy
C_EXIST = "#475569"    # Slate
C_STAT = "#94A3B8"     # Light slate


def load_data():
    drone = json.loads((BASE / "data" / "drone_real_metrics.json").read_text(encoding="utf-8"))
    calib = json.loads((BASE / "data" / "simulator_calibration_report.json").read_text(encoding="utf-8"))
    sig = json.loads((BASE / "data" / "existing_signal_baseline.json").read_text(encoding="utf-8"))
    conv = json.loads((BASE / "results" / "comparative_convergence.json").read_text(encoding="utf-8"))
    stats_sum = json.loads((BASE / "results" / "statistical_summary.json").read_text(encoding="utf-8"))
    grid_ref = json.loads((BASE / "results" / "coarse_grid_reference.json").read_text(encoding="utf-8"))
    sens = json.loads((BASE / "results" / "sensitivity_analysis.json").read_text(encoding="utf-8"))
    with open(BASE / "results" / "comparative_experiments.csv", encoding="utf-8") as f:
        exp_rows = list(csv.DictReader(f))
    return drone, calib, sig, conv, exp_rows, stats_sum, grid_ref, sens


def make_fig1_framework():
    fig, ax = plt.subplots(figsize=(10.6, 4.45))
    ax.set_xlim(0, 10.6)
    ax.set_ylim(0, 4.45)
    ax.axis("off")

    def draw_box(x, y, w, h, title, body, fc, ec, title_fc):
        ax.add_patch(patches.FancyBboxPatch(
            (x + 0.04, y - 0.04), w, h, boxstyle="round,pad=0.06,rounding_size=0.10",
            fc="#E2E8F0", ec="none", zorder=1
        ))
        ax.add_patch(patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.10",
            fc=fc, ec=ec, lw=1.3, zorder=2
        ))
        ax.add_patch(patches.FancyBboxPatch(
            (x + 0.06, y + h - 0.42), w - 0.12, 0.36, boxstyle="round,pad=0.02,rounding_size=0.06",
            fc=title_fc, ec="none", zorder=3
        ))
        ax.text(x + w / 2, y + h - 0.24, title, ha="center", va="center",
                fontsize=7.7, fontweight="bold", color="white", zorder=4)
        ax.text(x + w / 2, y + (h - 0.46) / 2, body, ha="center", va="center",
                fontsize=7.0, color="#1E293B", linespacing=1.30, zorder=4)

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.30",
                                    color="#334155", lw=1.3), zorder=5)

    w, h = 2.25, 1.88
    y_top = 2.32
    xs = [0.16, 2.82, 5.48, 8.14]

    draw_box(xs[0], y_top, w, h, "1. 4K UAV Field Capture",
             "DJI 4K UHD (3840x2160)\n59.94 fps, 11m 33s nadir\nMorning (11:00) & Midday\n(12:00) real intersection\nGSD = 13.85 px/m @ 1080p",
             "#F8FAFC", "#1D4ED8", "#1D4ED8")
    draw_box(xs[1], y_top, w, h, "2. Hybrid CV & GT Audit",
             "ORB+RANSAC + YOLO11m-OBB\n(4W F1=0.958 post-NMS)\nGhost-Free BG Res (Moto F1=0.826)\nDual-Line I/O & 12-frame audit\n427 GT annotated objects",
             "#F8FAFC", "#0F766E", "#0F766E")
    draw_box(xs[2], y_top, w, h, "3. Calibrated Queuing Sim",
             "Real 3L/3L/2L/2L, E->W->N->S\nMKJI 1997 (S0=600We, emp=0.20)\nh=1.455 s/veh, L=20.0s (AR+SU)\n50-seed Q/W MAPE=24.6%/23.5%\nTemporal holdout flow=18.9%",
             "#F8FAFC", "#B45309", "#B45309")
    draw_box(xs[3], y_top, w, h, "4. Equity-Delay & Regimes",
             "Easy: Midday (3,220 veh/h)\nMedium: Morning (3,812 veh/h)\nHard: 1.35x Surge (5,146/h)\nJ_eq = W_avg + 0.5*max(W_d)\n4-D Grid Reference Verified",
             "#F8FAFC", "#7C3AED", "#7C3AED")

    for i in range(3):
        arrow(xs[i] + w + 0.08, y_top + h / 2, xs[i + 1] - 0.08, y_top + h / 2)

    ax.plot([xs[3] + w / 2, xs[3] + w / 2, 5.30], [y_top - 0.08, 2.02, 2.02],
            color="#334155", lw=1.3, zorder=5)

    y_bot = 0.14
    hb = 1.65
    draw_box(0.16, y_bot, 3.30, hb, "5. Unconfounded Benchmarks",
             "Matched Clerc-Kennedy (w=0.7298, c=1.49618)\nPSO, ABC (SN=15), DE/rand/1/bin, GA (SBX+Poly)\nHybrid PSO-ABC: PSO + 50% Bee + Scout\nEqual N=30, Budget=2,000 Evals (900s CRN)\nAnalytical Webster (L=20s) + Random Search",
             "#ECFDF5", "#059669", "#059669")
    draw_box(3.78, y_bot, 3.05, hb, "6. Ablations & 100-Seed OOS",
             "540 Main (6 Iter Methods x 3 x 30 Seeds)\n120 Ablations (No-Scout & No-Bee on M/H)\n270 Baselines (Webster, Real 115.1s, Static)\nEvery Returned Plan Tested on 100 Unseen\n275s OOS Realizations + 34 Sens. Sweeps",
             "#FEF3C7", "#D97706", "#D97706")
    draw_box(7.15, y_bot, 3.24, hb, "7. Honest Inferential Audit",
             "Friedman + Iman-Davenport + Holm Post-Hoc\nWilcoxon W, Non-Ties, Paired d_z, HL 95% CI\nBrown-Forsythe Equality of Variance\nEasy/Med: Webster excels OOS (p<0.001)\nHard: Swarm/EA cut OOS -9.5% vs Webster",
             "#EFF6FF", "#2563EB", "#2563EB")

    ax.annotate("", xy=(1.81, y_bot + hb + 0.07), xytext=(5.30, 2.02),
                arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.30",
                                color="#334155", lw=1.3, connectionstyle="angle,angleA=180,angleB=90,rad=6"), zorder=5)
    arrow(3.54, y_bot + hb / 2, 3.70, y_bot + hb / 2)
    arrow(6.91, y_bot + hb / 2, 7.07, y_bot + hb / 2)

    plt.tight_layout(pad=0.2)
    plt.savefig(OUT_DIR / "fig1_research_framework.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig1_research_framework.png")


def make_fig2_drone_roi_tracking():
    roi_img = Image.open(BASE / "data_generation_baseline" / "video_processed" / "roi_layout_overlay.png").convert("RGB")
    trk_img = Image.open(BASE / "data_generation_baseline" / "video_processed" / "sample_tracked_pagi_1100.jpg").convert("RGB")

    draw = ImageDraw.Draw(trk_img)
    draw.rectangle([16, 16, 622, 140], fill=(15, 20, 28), outline=(250, 204, 21), width=3)
    try:
        f_title = ImageFont.truetype("arialbd.ttf", 21)
        f_body = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        f_title = ImageFont.load_default()
        f_body = ImageFont.load_default()
    draw.text((28, 26), "Morning Session (11:00 WIB) | t = 01:35", fill=(250, 204, 21), font=f_title)
    draw.text((28, 60), "Cumulative Stop-Line Crossings -> N: 28 | E: 41 | S: 1 | W: 23", fill=(255, 255, 255), font=f_body)
    draw.text((28, 94), "Active Vehicles -> Car: 24 | Truck/Bus: 0 | Moto: 8 (OBB + BG-Res)", fill=(134, 239, 172), font=f_body)

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.65))
    axes[0].imshow(np.asarray(roi_img))
    axes[0].set_title("(a) Calibrated ROI, Dual-Line I/O & Queue Polygons", fontsize=8.8, pad=6)
    axes[0].axis("off")

    axes[1].imshow(np.asarray(trk_img))
    axes[1].set_title("(b) Live Hybrid Tracking (4W F1=0.958, Moto F1=0.826)", fontsize=8.8, pad=6)
    axes[1].axis("off")

    plt.tight_layout(w_pad=0.6)
    plt.savefig(OUT_DIR / "fig2_drone_roi_and_tracking.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig2_drone_roi_and_tracking.png")


def make_fig3_signal_and_volume(drone):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.0), gridspec_kw={"width_ratios": [1.35, 1.0]})

    arms_order = ["EAST", "WEST", "NORTH", "SOUTH"]
    arm_labels = ["EAST\n(3 Lanes)", "WEST\n(3 Lanes)", "NORTH\n(2 Lanes)", "SOUTH\n(2 Lanes)"]
    arm_colors = ["#059669", "#DC2626", "#2563EB", "#D97706"]
    sp_pagi = drone["pagi_1100"]["signal_phases"]

    y_pos = [3, 2, 1, 0]
    for arm, y, col in zip(arms_order, y_pos, arm_colors):
        ax1.axhline(y, color="#E2E8F0", lw=1.0, zorder=1)
        for iv in sp_pagi[arm]["intervals"]:
            ts, te = iv["t_start"], iv["t_end"]
            dur = iv["discharge_dur_sec"]
            cnt = iv["veh_count"]
            rect = patches.FancyBboxPatch(
                (ts, y - 0.24), te - ts, 0.48, boxstyle="round,pad=0.02,rounding_size=0.08",
                fc=col, ec="#0F172A", lw=0.7, alpha=0.88, zorder=3
            )
            ax1.add_patch(rect)
            ax1.text((ts + te) / 2, y + 0.31, f"{dur:.0f}s ({cnt} veh)",
                     ha="center", va="bottom", fontsize=7.3, fontweight="bold", color=col)

    ax1.annotate("", xy=(229.3, 3.68), xytext=(114.4, 3.68),
                 arrowprops=dict(arrowstyle="<->", color="#0F172A", lw=1.2))
    ax1.text(171.8, 3.74, "Observed Cycle Gap = 114.9 s (Median C = 115.1 s)",
             ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#0F172A")

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(arm_labels, fontweight="bold")
    ax1.set_xlim(0, 275)
    ax1.set_ylim(-0.6, 4.15)
    ax1.set_xlabel("Relative Drone Observation Time — Morning 11:00 WIB (s)")
    ax1.set_title("(a) Stop-Line Discharge Waves & Inferred 4-Phase Sequence")
    ax1.grid(axis="x", linestyle="--", alpha=0.45)

    arms = ["EAST\n(3L)", "NORTH\n(2L)", "WEST\n(3L)", "SOUTH\n(2L)"]
    v_easy = [1689, 772, 589, 170]
    v_med = [2091, 913, 635, 172]
    v_hard = [2823, 1233, 858, 232]

    x = np.arange(len(arms))
    bw = 0.25
    b1 = ax2.bar(x - bw, v_easy, bw, label="Easy: Midday 12:00 Real (3,220 veh/h)", color="#60A5FA", ec="#1E293B", lw=0.6)
    b2 = ax2.bar(x, v_med, bw, label="Medium: Morning 11:00 Real (3,812 veh/h)", color="#2563EB", ec="#1E293B", lw=0.6)
    b3 = ax2.bar(x + bw, v_hard, bw, label="Hard: Stress Surge 1.35x (5,146 veh/h)", color="#1E3A8A", ec="#1E293B", lw=0.6)

    for bars in (b1, b2, b3):
        for bar in bars:
            h_val = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h_val + 45, f"{h_val:,}",
                     ha="center", va="bottom", fontsize=6.7, rotation=90, fontweight="bold")

    ax2.set_xticks(x)
    ax2.set_xticklabels(arms, fontweight="bold")
    ax2.set_ylim(0, 3450)
    ax2.set_ylabel("Arrival Flow Rate (veh/h)")
    ax2.set_title("(b) Approach Asymmetry Across 3 Complexity Regimes")
    ax2.legend(loc="upper right", fontsize=7.5, frameon=True, framealpha=0.95)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.4)
    plt.savefig(OUT_DIR / "fig3_signal_phase_and_volume.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig3_signal_phase_and_volume.png")


def make_fig4_calibration(calib):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 3.9))
    cats = ["Midday 12:00\nEAST", "Midday 12:00\nWEST", "Morning 11:00\nEAST", "Morning 11:00\nWEST"]
    s1 = calib["sessions"]["siang_1200"]["full_session_50_seeds"]
    s2 = calib["sessions"]["pagi_1100"]["full_session_50_seeds"]

    q_io = [s1["EAST"]["drone_Q_IO_zone"], s1["WEST"]["drone_Q_IO_zone"], s2["EAST"]["drone_Q_IO_zone"], s2["WEST"]["drone_Q_IO_zone"]]
    q_del = [s1["EAST"]["drone_Q_implied_delayed"], s1["WEST"]["drone_Q_implied_delayed"], s2["EAST"]["drone_Q_implied_delayed"], s2["WEST"]["drone_Q_implied_delayed"]]
    q_sim = [s1["EAST"]["sim_Q_mean_pooled"], s1["WEST"]["sim_Q_mean_pooled"], s2["EAST"]["sim_Q_mean_pooled"], s2["WEST"]["sim_Q_mean_pooled"]]
    q_sd = [s1["EAST"]["sim_Q_sd_pooled"], s1["WEST"]["sim_Q_sd_pooled"], s2["EAST"]["sim_Q_sd_pooled"], s2["WEST"]["sim_Q_sd_pooled"]]

    w_drone = [s1["EAST"]["drone_W_Little"], s1["WEST"]["drone_W_Little"], s2["EAST"]["drone_W_Little"], s2["WEST"]["drone_W_Little"]]
    w_pool = [s1["EAST"]["sim_W_mean_pooled"], s1["WEST"]["sim_W_mean_pooled"], s2["EAST"]["sim_W_mean_pooled"], s2["WEST"]["sim_W_mean_pooled"]]
    w_sess = [s1["EAST"]["sim_W_mean_session_split"], s1["WEST"]["sim_W_mean_session_split"], s2["EAST"]["sim_W_mean_session_split"], s2["WEST"]["sim_W_mean_session_split"]]

    x = np.arange(len(cats))
    bw = 0.25

    b1 = ax1.bar(x - bw, q_io, bw, label="Drone Dual-Line Q_IO", color="#1E293B", ec="black", lw=0.6)
    b2 = ax1.bar(x, q_del, bw, label="Implied Delayed Q (No Transit)", color="#64748B", ec="black", lw=0.6)
    b3 = ax1.bar(x + bw, q_sim, bw, yerr=q_sd, capsize=3, label="Calibrated Sim (50 Seeds, L=20s)", color="#0284C7", ec="black", lw=0.6)
    for bars in (b1, b2, b3):
        for bar in bars:
            v = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.35, f"{v:.1f}", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontweight="bold")
    ax1.set_ylim(0, 20.5)
    ax1.set_ylabel("Mean Queue Occupancy (veh)")
    ax1.set_title(f"(a) Queue Decomposition & 50-Seed Sim (Q MAPE = {calib['summary_metrics']['full_session_EAST_WEST_Q_MAPE_pct']}%)")
    ax1.legend(loc="upper left", fontsize=7.3, frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    b4 = ax2.bar(x - bw, w_drone, bw, label="Drone Little's Law Wait", color="#1E293B", ec="black", lw=0.6)
    b5 = ax2.bar(x, w_pool, bw, label="Sim Pooled C=115.1s (50 Seeds)", color="#059669", ec="black", lw=0.6)
    b6 = ax2.bar(x + bw, w_sess, bw, label="Sim Session-Split Green", color="#10B981", ec="black", lw=0.6)
    for bars in (b4, b5, b6):
        for bar in bars:
            v = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.9, f"{v:.1f}s", ha="center", va="bottom", fontsize=6.9, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontweight="bold")
    ax2.set_ylim(0, 68.0)
    ax2.set_ylabel("Mean Delay per Vehicle (s/veh)")
    ax2.set_title(f"(b) Wait Validation (W MAPE = {calib['summary_metrics']['full_session_EAST_WEST_W_MAPE_pct']}%, Holdout Flow MAPE = {calib['summary_metrics']['temporal_holdout_flow_MAPE_pct']}%)")
    ax2.legend(loc="upper left", fontsize=7.2, frameon=True)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.5)
    plt.savefig(OUT_DIR / "fig4_calibration_and_holdout.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig4_calibration_and_holdout.png")


def make_fig5_convergence(conv, stats_sum):
    fig, axes = plt.subplots(1, 3, figsize=(11.6, 3.7))
    configs = [
        ("easy", "(a) Easy: Midday 12:00 Real", (30.5, 58.0)),
        ("medium", "(b) Medium: Morning 11:00 Real", (33.5, 68.0)),
        ("hard", "(c) Hard: Stress Surge 1.35x (C<=120s)", (46.0, 95.0)),
    ]
    eval_grid = np.linspace(30, 2000, 100)

    for ax, (comp, title, ylim) in zip(axes, configs):
        for meth, label, col, ls in [
            ("PSO", "PSO", C_PSO, "-"),
            ("ABC", "ABC", C_ABC, "-"),
            ("DE", "DE/rand/1/bin", C_DE, "-."),
            ("GA", "GA (SBX)", C_GA, ":"),
            ("Hybrid_PSO_ABC", "Hybrid PSO-ABC", C_HYB, "-"),
        ]:
            curves = []
            for seed in range(1, 31):
                k = f"{meth}_{comp}_seed_{seed}"
                if k in conv and len(conv[k]["evals"]) >= 2:
                    ev = np.array(conv[k]["evals"], dtype=float)
                    co = np.array(conv[k]["costs"], dtype=float)
                    curves.append(np.interp(eval_grid, ev, co))
            arr = np.where(np.isfinite(np.array(curves)), np.array(curves), np.nan)
            mu = np.nanmean(arr, axis=0)
            sd = np.nanstd(arr, axis=0, ddof=1)
            ax.plot(eval_grid, mu, color=col, lw=1.9, ls=ls, label=label)
            ax.fill_between(eval_grid, mu - sd, mu + sd, color=col, alpha=0.10)

        w_cost = stats_sum[f"Webster_Optimal_{comp}"]["mean_cost"]
        ax.axhline(w_cost, color=C_WEB, ls="--", lw=1.4, label=f"Webster 900s ({w_cost:.1f}s)")
        ax.set_title(title, fontsize=9.2)
        ax.set_xlabel("Objective Function Evaluations")
        if comp == "easy":
            ax.set_ylabel("Training Equity-Delay J_eq [s]")
        ax.set_xlim(0, 2000)
        ax.set_ylim(*ylim)
        ax.grid(True, linestyle=":", alpha=0.55)
        ax.legend(loc="upper right", fontsize=7.0, frameon=True, framealpha=0.92)

    plt.tight_layout(w_pad=0.9)
    plt.savefig(OUT_DIR / "fig5_convergence_all_levels.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig5_convergence_all_levels.png")


def make_fig6_boxplots(exp_rows, stats_sum, grid_ref):
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    levels = ["easy", "medium", "hard"]
    level_labels = [
        "Easy\n(Midday 12:00 Real\n3,220 veh/h)",
        "Medium\n(Morning 11:00 Real\n3,812 veh/h)",
        "Hard\n(Stress Surge 1.35x\n5,146 veh/h, C <= 120 s)",
    ]
    methods = [("PSO", C_PSO, "PSO"), ("ABC", C_ABC, "ABC"), ("DE", C_DE, "DE"),
               ("GA", C_GA, "GA"), ("Hybrid_PSO_ABC", C_HYB, "Hybrid PSO-ABC")]
    offsets = np.linspace(-0.30, 0.30, len(methods))

    for li, comp in enumerate(levels):
        for (meth, col, _), off in zip(methods, offsets):
            vals = [float(r["oos_mean_J"]) for r in exp_rows if r["method"] == meth and r["complexity"] == comp]
            pos = li + off
            ax.boxplot(
                vals, positions=[pos], widths=0.11, patch_artist=True,
                showmeans=True, meanline=True,
                meanprops=dict(color="#DC2626", ls="--", lw=1.2),
                medianprops=dict(color="#0F172A", lw=1.6),
                boxprops=dict(facecolor=col, edgecolor=col, alpha=0.65, lw=1.1),
                whiskerprops=dict(color=col, lw=1.1),
                capprops=dict(color=col, lw=1.1),
                flierprops=dict(marker="o", markersize=3.5, markerfacecolor=col, markeredgecolor="#0F172A", alpha=0.85),
            )
        # Overlay analytical Webster & Brute-force Global Optimum lines
        wv = stats_sum[f"Webster_Optimal_{comp}"]["oos_mean_cost"]
        gv = grid_ref[comp]["global_grid_100seed_oos_mean_J"]
        ax.hlines(wv, li - 0.38, li + 0.38, colors=C_WEB, linestyles="--", lw=1.8)
        ax.hlines(gv, li - 0.38, li + 0.38, colors="#16A34A", linestyles=":", lw=1.8)

    ax.annotate("Webster OOS = 59.77s\n(Over-allocates high Y)", xy=(2.0, 59.77), xytext=(1.10, 62.2),
                fontsize=7.6, fontweight="bold", color=C_WEB,
                arrowprops=dict(arrowstyle="->", color=C_WEB, lw=1.1))
    ax.annotate("ABC lowest OOS SD\n(54.05 ± 0.99 s)", xy=(2.0 - 0.15, 53.72), xytext=(1.22, 47.0),
                fontsize=7.6, fontweight="bold", color="#B45309",
                arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.1))

    handles = [
        patches.Patch(facecolor=col, edgecolor=col, alpha=0.7, label=lbl) for _, col, lbl in methods
    ] + [
        plt.Line2D([0], [0], color=C_WEB, lw=1.8, ls="--", label="Webster Optimal OOS"),
        plt.Line2D([0], [0], color="#16A34A", lw=1.8, ls=":", label="Brute-Force 4-D Grid Best"),
    ]
    ax.legend(handles=handles, loc="upper left", ncol=4, fontsize=7.6, frameon=True)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(level_labels, fontweight="bold")
    ax.set_ylabel("100-Seed Out-of-Sample J_OOS [s]")
    ax.set_ylim(33.0, 68.5)
    ax.set_title("100-Seed Out-of-Sample Generalization Across All Benchmarks & Optimizers (N = 30 Runs)")
    ax.grid(axis="y", linestyle=":", alpha=0.55)

    plt.tight_layout()
    plt.savefig(OUT_DIR / "fig6_boxplot_complexities.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig6_boxplot_complexities.png")


def make_fig7_ablation_and_sensitivity(exp_rows, sens):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.1), gridspec_kw={"width_ratios": [1.05, 1.25]})

    # Panel (a): Full Unconfounded Ablation OOS-100 across Medium & Hard
    groups = [
        ("PSO", "medium", C_PSO, "PSO\n(Med)"),
        ("Hybrid_PSO_ABC", "medium", C_HYB, "Hyb\n(Med)"),
        ("Hybrid_NoScout_Ablation", "medium", C_ABL_NS, "NoScout\n(Med)"),
        ("Hybrid_NoBee_Ablation", "medium", C_ABL_NB, "NoBee\n(Med)"),
        ("PSO", "hard", C_PSO, "PSO\n(Hard)"),
        ("Hybrid_PSO_ABC", "hard", C_HYB, "Hyb\n(Hard)"),
        ("Hybrid_NoScout_Ablation", "hard", C_ABL_NS, "NoScout\n(Hard)"),
        ("Hybrid_NoBee_Ablation", "hard", C_ABL_NB, "NoBee\n(Hard)"),
    ]
    for i, (m, c, col, lbl) in enumerate(groups):
        vals = [float(r["oos_mean_J"]) for r in exp_rows if r["method"] == m and r["complexity"] == c]
        ax1.boxplot(
            vals, positions=[i], widths=0.52, patch_artist=True,
            showmeans=True, meanline=True,
            meanprops=dict(color="#1D4ED8", ls="--", lw=1.3),
            medianprops=dict(color="#0F172A", lw=1.7),
            boxprops=dict(facecolor=col, edgecolor=col, alpha=0.65),
            whiskerprops=dict(color=col), capprops=dict(color=col),
            flierprops=dict(marker="o", markersize=3.5, markerfacecolor=col),
        )
    ax1.axvline(3.5, color="#94A3B8", ls="--", lw=1.1)
    ax1.set_xticks(range(len(groups)))
    ax1.set_xticklabels([g[3] for g in groups], fontsize=7.5, fontweight="bold")
    ax1.set_ylabel("100-Seed Out-of-Sample J_OOS [s]")
    ax1.set_title("(a) Unconfounded Ablations (All p_Holm >= 0.265 ns)")
    ax1.grid(axis="y", linestyle=":", alpha=0.55)

    # Panel (b): Physical Sensitivity on Hard Regime (Headway & Lost Time L)
    # Show Lost Time L sweep on Hard (Webster vs PSO vs ABC vs Hybrid vs DE)
    l_rows = [r for r in sens if r["complexity"] == "hard" and r["param_group"] == "lost_time_L"]
    xlabs = ["L=12s\n(AR=0,SU=0)", "L=16s\n(AR=1,SU=0)", "L=20s\n(Baseline)", "L=24s\n(AR=2,SU=2)"]
    x = np.arange(len(l_rows))
    for col, key, lbl, mk in [
        (C_WEB, "Webster_oos50_J", "Webster", "s"),
        (C_PSO, "PSO_oos50_mean", "PSO", "o"),
        (C_ABC, "ABC_oos50_mean", "ABC", "^"),
        (C_DE, "DE_oos50_mean", "DE", "D"),
        (C_HYB, "Hybrid_oos50_mean", "Hybrid PSO-ABC", "v"),
    ]:
        ys = [float(r[key]) for r in l_rows]
        ax2.plot(x, ys, color=col, marker=mk, lw=2.0, markersize=5.5, label=lbl,
                 ls="--" if lbl == "Webster" else "-")
    ax2.set_xticks(x)
    ax2.set_xticklabels(xlabs, fontsize=7.8, fontweight="bold")
    ax2.set_ylabel("50-Seed OOS J_eq on Hard Surge [s]")
    ax2.set_title("(b) Hard Regime Sensitivity to Physical Lost Time L")
    ax2.legend(loc="upper left", fontsize=7.6, frameon=True)
    ax2.grid(True, linestyle=":", alpha=0.55)

    plt.tight_layout(w_pad=1.3)
    plt.savefig(OUT_DIR / "fig7_ablation_and_sensitivity.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig7_ablation_and_sensitivity.png")


def make_fig8_domain_impact(exp_rows, stats_sum):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.0), gridspec_kw={"width_ratios": [1.22, 1.0]})

    levels = ["easy", "medium", "hard"]
    labels = ["Easy\n(Midday Real)", "Medium\n(Morning Real)", "Hard\n(Surge 1.35x)"]
    x = np.arange(3)
    bw = 0.135

    m_defs = [
        ("CurrentPractice_Static25s", "Static 25s (C=116s)", C_STAT),
        ("CurrentPractice_RealExisting", "Real Existing (C=115.1s)", C_EXIST),
        ("Webster_Optimal", "Webster Optimal", C_WEB),
        ("PSO", "PSO", C_PSO),
        ("ABC", "ABC", C_ABC),
        ("Hybrid_PSO_ABC", "Hybrid PSO-ABC", C_HYB),
    ]
    for idx, (m, lbl, col) in enumerate(m_defs):
        vals = [stats_sum[f"{m}_{c}"]["oos_mean_wait_sec"] for c in levels]
        bars = ax1.bar(x + (idx - 2.5) * bw, vals, bw, label=lbl, color=col, ec="#0F172A", lw=0.45)
        for bar, v in zip(bars, vals):
            if m in ("CurrentPractice_RealExisting", "Webster_Optimal", "ABC", "Hybrid_PSO_ABC"):
                ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.8, f"{v:.1f}",
                         ha="center", va="bottom", fontsize=6.4, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontweight="bold")
    ax1.set_ylim(0, 82)
    ax1.set_ylabel("100-Seed OOS Mean Vehicle Delay W (s/veh)")
    ax1.set_title("(a) Mean Intersection Delay OOS across 3 Regimes")
    ax1.legend(loc="upper left", fontsize=7.0, ncol=2, frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    # Panel (b): Per-arm Red Duration under Hard Surge (Real Existing C=115.1 vs ABC Best Mean C=89.7 vs Hybrid Mean C=92.8)
    arms = ["EAST\n(3L)", "WEST\n(3L)", "NORTH\n(2L)", "SOUTH\n(2L)"]
    # Existing G=[15.88, 41.32, 11.28, 30.62], C=115.1s (intergreen 4s/phase -> red = C - G)
    s_ex = [115.1 - 41.32, 115.1 - 30.62, 115.1 - 15.88, 115.1 - 11.28]
    # Hard Hybrid mean G=[N, E, S, W] from stats_sum
    hs = stats_sum["Hybrid_PSO_ABC_hard"]
    hc = hs["mean_cycle_sec"]
    s_hyb = [hc - hs["mean_g_east"], hc - hs["mean_g_west"], hc - hs["mean_g_north"], hc - hs["mean_g_south"]]
    ws = stats_sum["Webster_Optimal_hard"]
    wc = ws["mean_cycle_sec"]
    s_web = [wc - ws["mean_g_east"], wc - ws["mean_g_west"], wc - ws["mean_g_north"], wc - ws["mean_g_south"]]

    xa = np.arange(4)
    bw2 = 0.25
    ax2.bar(xa - bw2, s_ex, bw2, label=f"Existing 115.1s", color="#B91C1C", alpha=0.85, ec="#0F172A", lw=0.6)
    ax2.bar(xa, s_web, bw2, label=f"Webster {wc:.1f}s", color=C_WEB, alpha=0.85, ec="#0F172A", lw=0.6)
    ax2.bar(xa + bw2, s_hyb, bw2, label=f"Hybrid {hc:.1f}s", color=C_HYB, alpha=0.88, ec="#0F172A", lw=0.6)

    for i, (re, rw, rh) in enumerate(zip(s_ex, s_web, s_hyb)):
        ax2.text(xa[i] - bw2, re + 1.2, f"{re:.1f}", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color="#991B1B")
        ax2.text(xa[i], rw + 1.2, f"{rw:.1f}", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color=C_WEB)
        ax2.text(xa[i] + bw2, rh + 1.2, f"{rh:.1f}", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color="#047857")

    ax2.set_xticks(xa)
    ax2.set_xticklabels(arms, fontweight="bold")
    ax2.set_ylim(0, 122)
    ax2.set_ylabel("Non-Green Wait Span [Red+IG] (s)", fontsize=8.8)
    ax2.set_title("(b) Per-Approach Red Wait Span Under Hard Peak Surge")
    ax2.legend(loc="upper left", fontsize=7.4, frameon=True)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.3)
    plt.savefig(OUT_DIR / "fig8_domain_impact_and_red_time.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig8_domain_impact_and_red_time.png")


if __name__ == "__main__":
    drone, calib, sig, conv, exp_rows, stats_sum, grid_ref, sens = load_data()
    make_fig1_framework()
    make_fig2_drone_roi_tracking()
    make_fig3_signal_and_volume(drone)
    make_fig4_calibration(calib)
    make_fig5_convergence(conv, stats_sum)
    make_fig6_boxplots(exp_rows, stats_sum, grid_ref)
    make_fig7_ablation_and_sensitivity(exp_rows, sens)
    make_fig8_domain_impact(exp_rows, stats_sum)
    print(f"\n[SUCCESS] Generated all 8 updated English JUTI figures in {OUT_DIR}")
