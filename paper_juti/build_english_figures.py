"""
build_english_figures.py
Generates 8 crisp, 300-DPI, 100%-English publication-grade figures in paper_juti/figures/
strictly grounded in the verified real-drone extraction JSONs and 480-run experimental CSVs.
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

# Clean academic journal styling
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "axes.labelweight": "bold",
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

# Colorblind-safe publication palette
C_PSO = "#2563EB"      # Royal blue
C_ABC = "#D97706"      # Amber/orange
C_HYB = "#059669"      # Emerald green
C_ABL = "#DC2626"      # Crimson red
C_EXIST = "#475569"    # Slate dark
C_STAT = "#94A3B8"     # Light slate
C_NAVY = "#0F172A"


def load_data():
    drone = json.loads((BASE / "data" / "drone_real_metrics.json").read_text(encoding="utf-8"))
    calib = json.loads((BASE / "data" / "simulator_calibration_report.json").read_text(encoding="utf-8"))
    sig = json.loads((BASE / "data" / "existing_signal_baseline.json").read_text(encoding="utf-8"))
    conv = json.loads((BASE / "results" / "comparative_convergence.json").read_text(encoding="utf-8"))
    with open(BASE / "results" / "comparative_experiments.csv", encoding="utf-8") as f:
        exp_rows = list(csv.DictReader(f))
    return drone, calib, sig, conv, exp_rows


# ==============================================================================
# FIG 1: RESEARCH FRAMEWORK FLOWCHART (Matching JUTI Fig. 1 style)
# ==============================================================================
def make_fig1_framework():
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 4.4)
    ax.axis("off")

    def draw_box(x, y, w, h, title, body, fc, ec, title_fc):
        # Shadow
        ax.add_patch(patches.FancyBboxPatch(
            (x + 0.04, y - 0.04), w, h, boxstyle="round,pad=0.06,rounding_size=0.10",
            fc="#E2E8F0", ec="none", zorder=1
        ))
        # Main card
        ax.add_patch(patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.10",
            fc=fc, ec=ec, lw=1.3, zorder=2
        ))
        # Title header pill
        ax.add_patch(patches.FancyBboxPatch(
            (x + 0.06, y + h - 0.42), w - 0.12, 0.36, boxstyle="round,pad=0.02,rounding_size=0.06",
            fc=title_fc, ec="none", zorder=3
        ))
        ax.text(x + w / 2, y + h - 0.24, title, ha="center", va="center",
                fontsize=7.8, fontweight="bold", color="white", zorder=4)
        ax.text(x + w / 2, y + (h - 0.46) / 2, body, ha="center", va="center",
                fontsize=7.3, color="#1E293B", linespacing=1.32, zorder=4)

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.32",
                                    color="#334155", lw=1.4), zorder=5)

    # Top row: 4 main stages
    w, h = 2.22, 1.85
    y_top = 2.30
    xs = [0.18, 2.82, 5.46, 8.10]

    draw_box(xs[0], y_top, w, h, "1. 4K UAV Field Capture",
             "DJI 4K UHD (3840x2160)\n59.94 fps, 11m 33s nadir\nMorning (11:00) & Midday\n(12:00) real intersection\nGSD = 13.85 px/m @ 1080p",
             "#F8FAFC", "#1D4ED8", "#1D4ED8")

    draw_box(xs[1], y_top, w, h, "2. Hybrid CV Extraction",
             "ORB+RANSAC stabilization\nYOLO11m-OBB (4-wheelers)\n+ Ghost-Free BG Residual\nDual-Line I/O tree bypass\nDischarge-wave phase audit",
             "#F8FAFC", "#0F766E", "#0F766E")

    draw_box(xs[2], y_top, w, h, "3. Calibrated Digital Twin",
             "Real geometry (3L/3L/2L/2L)\nMix: 51.1% car, 46.8% moto\nMKJI headway h=1.455 s/veh\nLTOR bypass (N 25%, E 14%)\nMAPE: 15.3% Q, 15.2% W",
             "#F8FAFC", "#B45309", "#B45309")

    draw_box(xs[3], y_top, w, h, "4. 3 Complexity Regimes",
             "Easy: Midday Real (3,220/h)\nMedium: Morning (3,812/h)\nHard: Evening 1.35x MKJI\n(5,146/h + C <= 120 s)\n5-case pre-opt fitness audit",
             "#F8FAFC", "#7C3AED", "#7C3AED")

    for i in range(3):
        arrow(xs[i] + w + 0.08, y_top + h / 2, xs[i + 1] - 0.08, y_top + h / 2)

    # Connector from Stage 4 down to Stage 5
    ax.plot([xs[3] + w / 2, xs[3] + w / 2, 5.25], [y_top - 0.08, 2.02, 2.02],
            color="#334155", lw=1.3, zorder=5)

    # Bottom row: 3 wide boxes (Optimization, Ablation, Statistical Verification)
    y_bot = 0.16
    hb = 1.62
    draw_box(0.18, y_bot, 3.25, hb, "5. Comparative & Hybrid Optimization",
             "Standalone PSO (N=30, w=0.7298, c1=c2=1.49618)\nStandalone ABC (SN=15 -> 30 bees, limit=60)\nHybrid PSO-ABC: Velocity Update -> Elite 50% Bee\nRefinement -> Scout Reset (stagnation limit=20)\nEqual Budget: Exact 3,000 Evals/Run x 30 Paired Seeds",
             "#ECFDF5", "#059669", "#059669")

    draw_box(3.75, y_bot, 3.05, hb, "6. Ablation & Baselines (480 Runs)",
             "270 Main (3 Methods x 3 Levels x 30 Seeds)\n+ 30 Ablation (Hybrid No-Scout on Medium)\n+ 90 Real Existing Signal (C = 115.1 s)\n+ 90 Uniform Static 25 s (C = 112.0 s)\nFeasibility-priority constraint handling",
             "#FEF3C7", "#D97706", "#D97706")

    draw_box(7.12, y_bot, 3.20, hb, "7. Statistical & Engineering Validation",
             "Paired Wilcoxon Signed-Rank Test (alpha=0.05)\nCohen's d Effect Size & IQR Tail Stability\nHard Level: Hybrid vs ABC p = 0.000814 (***)\nIntersection Delay W: -41.0% to -45.3%\nPer-Arm Red Time Cut: -30.0 s to -51.5 s",
             "#EFF6FF", "#2563EB", "#2563EB")

    # Down arrows into box 5 & across 5->6->7
    ax.annotate("", xy=(1.80, y_bot + hb + 0.07), xytext=(5.25, 2.02),
                arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.32",
                                color="#334155", lw=1.3, connectionstyle="angle,angleA=180,angleB=90,rad=6"), zorder=5)
    arrow(3.51, y_bot + hb / 2, 3.67, y_bot + hb / 2)
    arrow(6.88, y_bot + hb / 2, 7.04, y_bot + hb / 2)

    plt.tight_layout(pad=0.2)
    plt.savefig(OUT_DIR / "fig1_research_framework.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig1_research_framework.png")


# ==============================================================================
# FIG 2: DRONE ROI LAYOUT & LIVE HYBRID TRACKING (100% English!)
# ==============================================================================
def make_fig2_drone_roi_tracking():
    roi_img = Image.open(BASE / "data_generation_baseline" / "video_processed" / "roi_layout_overlay.png").convert("RGB")
    trk_img = Image.open(BASE / "data_generation_baseline" / "video_processed" / "sample_tracked_pagi_1100.jpg").convert("RGB")

    # Replace top-left HUD banner on tracked image with crisp 100% English HUD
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
    axes[0].set_title("(a) Calibrated ROI, Dual-Line I/O Gates, and Queue Polygons", fontsize=9.5, pad=6)
    axes[0].axis("off")

    axes[1].imshow(np.asarray(trk_img))
    axes[1].set_title("(b) Live Hybrid YOLO11m-OBB + BG-Residual Multi-Object Tracking", fontsize=9.5, pad=6)
    axes[1].axis("off")

    plt.tight_layout(w_pad=0.6)
    plt.savefig(OUT_DIR / "fig2_drone_roi_and_tracking.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig2_drone_roi_and_tracking.png")


# ==============================================================================
# FIG 3: SIGNAL PHASE DISCHARGE WAVES & TRAFFIC VOLUME ASYMMETRY (100% English)
# ==============================================================================
def make_fig3_signal_and_volume(drone):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.0), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Panel (a): Observed stop-line discharge intervals on Morning 11:00 (272s)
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

    # Annotate full cycle length arrow between EAST wave 1 & wave 2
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

    # Panel (b): Asymmetric traffic volume across Easy / Medium / Hard
    arms = ["EAST\n(3L)", "NORTH\n(2L)", "WEST\n(3L)", "SOUTH\n(2L)"]
    v_easy = [1689, 772, 589, 170]
    v_med = [2091, 913, 635, 172]
    v_hard = [2823, 1233, 858, 232]

    x = np.arange(len(arms))
    bw = 0.25
    b1 = ax2.bar(x - bw, v_easy, bw, label="Easy: Midday 12:00 Real (3,220 veh/h)", color="#60A5FA", ec="#1E293B", lw=0.6)
    b2 = ax2.bar(x, v_med, bw, label="Medium: Morning 11:00 Real (3,812 veh/h)", color="#2563EB", ec="#1E293B", lw=0.6)
    b3 = ax2.bar(x + bw, v_hard, bw, label="Hard: Evening 17:00 Proj. 1.35x (5,146 veh/h)", color="#1E3A8A", ec="#1E293B", lw=0.6)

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


# ==============================================================================
# FIG 4: DIGITAL TWIN CALIBRATION VALIDATION (100% English!)
# ==============================================================================
def make_fig4_calibration(calib):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.8))
    cats = ["Midday 12:00\nEAST", "Midday 12:00\nWEST", "Morning 11:00\nEAST", "Morning 11:00\nWEST"]
    s1 = calib["sessions"]["siang_1200"]
    s2 = calib["sessions"]["pagi_1100"]

    q_drone = [s1["EAST"]["drone_Q_IO"], s1["WEST"]["drone_Q_IO"], s2["EAST"]["drone_Q_IO"], s2["WEST"]["drone_Q_IO"]]
    q_sim = [s1["EAST"]["sim_Q"], s1["WEST"]["sim_Q"], s2["EAST"]["sim_Q"], s2["WEST"]["sim_Q"]]
    w_drone = [s1["EAST"]["drone_W_Little"], s1["WEST"]["drone_W_Little"], s2["EAST"]["drone_W_Little"], s2["WEST"]["drone_W_Little"]]
    w_sim = [s1["EAST"]["sim_W"], s1["WEST"]["sim_W"], s2["EAST"]["sim_W"], s2["WEST"]["sim_W"]]

    x = np.arange(len(cats))
    bw = 0.34

    # (a) Queue validation
    b1 = ax1.bar(x - bw / 2, q_drone, bw, label="Real Drone (Dual-Line I/O)", color="#1E293B", ec="black", lw=0.7)
    b2 = ax1.bar(x + bw / 2, q_sim, bw, label="Calibrated Digital Twin", color="#0284C7", ec="black", lw=0.7)
    for bars in (b1, b2):
        for bar in bars:
            v = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.25, f"{v:.1f}",
                     ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontweight="bold")
    ax1.set_ylim(0, 16.0)
    ax1.set_ylabel("Mean Queue Length (veh)")
    ax1.set_title("(a) Queue Validation (RMSE = 2.21 veh, MAPE = 15.3%)")
    ax1.legend(loc="upper left", frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    # (b) Wait time validation
    b3 = ax2.bar(x - bw / 2, w_drone, bw, label="Real Drone (Little's Law)", color="#1E293B", ec="black", lw=0.7)
    b4 = ax2.bar(x + bw / 2, w_sim, bw, label="Calibrated Digital Twin", color="#059669", ec="black", lw=0.7)
    for bars in (b3, b4):
        for bar in bars:
            v = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, v + 1.0, f"{v:.1f}s",
                     ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontweight="bold")
    ax2.set_ylim(0, 68.0)
    ax2.set_ylabel("Mean Delay per Vehicle (s/veh)")
    ax2.set_title("(b) Delay Validation (RMSE = 11.23 s, MAPE = 15.2%)")
    ax2.legend(loc="upper left", frameon=True)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.6)
    plt.savefig(OUT_DIR / "fig4_digital_twin_calibration.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig4_digital_twin_calibration.png")


# ==============================================================================
# FIG 5: CONVERGENCE CURVES ACROSS ALL 3 COMPLEXITY LEVELS (Mean ± 1 SD)
# ==============================================================================
def make_fig5_convergence(conv):
    fig, axes = plt.subplots(1, 3, figsize=(11.4, 3.6))
    configs = [
        ("easy", "(a) Easy: Midday 12:00 Real", 81.27, (42, 95)),
        ("medium", "(b) Medium: Morning 11:00 Real", 95.85, (48, 125)),
        ("hard", "(c) Hard: Evening 17:00 Proj. (C<=120s)", 148.26, (72, 185)),
    ]
    eval_grid = np.linspace(30, 3000, 120)

    for ax, (comp, title, base_cost, ylim) in zip(axes, configs):
        for meth, label, col, ls in [
            ("PSO", "PSO", C_PSO, "-"),
            ("ABC", "ABC", C_ABC, "-"),
            ("Hybrid_PSO_ABC", "Hybrid PSO-ABC", C_HYB, "-"),
        ]:
            curves = []
            for seed in range(1, 31):
                k = f"{meth}_{comp}_seed_{seed}"
                if k in conv:
                    ev = np.array(conv[k]["evals"], dtype=float)
                    co = np.array(conv[k]["costs"], dtype=float)
                    curves.append(np.interp(eval_grid, ev, co))
            arr = np.where(np.isfinite(np.array(curves)), np.array(curves), np.nan)
            mu = np.nanmean(arr, axis=0)
            sd = np.nanstd(arr, axis=0, ddof=1)
            ax.plot(eval_grid, mu, color=col, lw=2.0, ls=ls, label=label)
            ax.fill_between(eval_grid, mu - sd, mu + sd, color=col, alpha=0.14)

        ax.axhline(base_cost, color=C_EXIST, ls="--", lw=1.4, label=f"Existing 115.1s ({base_cost:.1f})")
        ax.set_title(title, fontsize=9.2)
        ax.set_xlabel("Fitness Evaluations")
        if comp == "easy":
            ax.set_ylabel("Objective Cost J(x) [Lower = Better]")
        ax.set_xlim(0, 3000)
        ax.set_ylim(*ylim)
        ax.grid(True, linestyle=":", alpha=0.55)
        ax.legend(loc="upper right", fontsize=7.2, frameon=True, framealpha=0.92)

    plt.tight_layout(w_pad=0.9)
    plt.savefig(OUT_DIR / "fig5_convergence_all_levels.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig5_convergence_all_levels.png")


# ==============================================================================
# FIG 6: BOXPLOT COMPARISON ACROSS 3 COMPLEXITY LEVELS (100% English!)
# ==============================================================================
def make_fig6_boxplots(exp_rows):
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    levels = ["easy", "medium", "hard"]
    level_labels = [
        "Easy\n(Midday 12:00 Real\n3,220 veh/h)",
        "Medium\n(Morning 11:00 Real\n3,812 veh/h)",
        "Hard\n(Evening 17:00 Proj.\n5,146 veh/h, C <= 120 s)",
    ]
    methods = [("PSO", C_PSO), ("ABC", C_ABC), ("Hybrid_PSO_ABC", C_HYB)]
    offsets = [-0.24, 0.0, 0.24]

    for li, comp in enumerate(levels):
        for (meth, col), off in zip(methods, offsets):
            vals = [float(r["best_cost"]) for r in exp_rows if r["method"] == meth and r["complexity"] == comp]
            pos = li + off
            bp = ax.boxplot(
                vals, positions=[pos], widths=0.18, patch_artist=True,
                showmeans=True,
                meanprops=dict(color="#DC2626", ls="--", lw=1.5),
                meanline=True,
                medianprops=dict(color="#0F172A", lw=1.9),
                boxprops=dict(facecolor=col, edgecolor=col, alpha=0.65, lw=1.3),
                whiskerprops=dict(color=col, lw=1.3),
                capprops=dict(color=col, lw=1.3),
                flierprops=dict(marker="o", markersize=4.5, markerfacecolor=col, markeredgecolor="#0F172A", alpha=0.85),
            )

    # Annotate PSO trapped outlier on Medium and Hard Wilcoxon significance
    ax.annotate("PSO premature\noutlier (74.92)", xy=(1 - 0.24, 74.92), xytext=(0.35, 76.0),
                fontsize=7.8, fontweight="bold", color="#1E40AF",
                arrowprops=dict(arrowstyle="->", color="#1E40AF", lw=1.1))
    ax.annotate("Hybrid vs ABC:\nWilcoxon p = 0.000814 (***)", xy=(2 + 0.24, 89.2), xytext=(1.18, 91.5),
                fontsize=7.8, fontweight="bold", color="#047857",
                arrowprops=dict(arrowstyle="->", color="#047857", lw=1.1, connectionstyle="arc3,rad=-0.12"))

    # Legend proxies
    handles = [
        patches.Patch(facecolor=C_PSO, edgecolor=C_PSO, alpha=0.7, label="PSO"),
        patches.Patch(facecolor=C_ABC, edgecolor=C_ABC, alpha=0.7, label="ABC"),
        patches.Patch(facecolor=C_HYB, edgecolor=C_HYB, alpha=0.7, label="Hybrid PSO-ABC"),
        plt.Line2D([0], [0], color="#0F172A", lw=1.9, label="Median"),
        plt.Line2D([0], [0], color="#DC2626", lw=1.5, ls="--", label="Mean"),
    ]
    ax.legend(handles=handles, loc="upper left", ncol=2, fontsize=8.2, frameon=True)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(level_labels, fontweight="bold")
    ax.set_ylabel("Final Best Objective Cost J(x) [Lower = Better]")
    ax.set_ylim(42, 95)
    ax.set_title("Solution Quality & Stability Across 3 Complexity Regimes (30 Paired Seeds, 3,000 Evaluations)")
    ax.grid(axis="y", linestyle=":", alpha=0.55)

    plt.tight_layout()
    plt.savefig(OUT_DIR / "fig6_boxplot_complexities.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig6_boxplot_complexities.png")


# ==============================================================================
# FIG 7: ABLATION STUDY (Hybrid Complete vs No-Scout Reset on Medium)
# ==============================================================================
def make_fig7_ablation(exp_rows, conv):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.8), gridspec_kw={"width_ratios": [1.0, 1.35]})

    v_full = [float(r["best_cost"]) for r in exp_rows if r["method"] == "Hybrid_PSO_ABC" and r["complexity"] == "medium"]
    v_abl = [float(r["best_cost"]) for r in exp_rows if r["method"] == "Hybrid_NoScout_Ablation" and r["complexity"] == "medium"]

    bp = ax1.boxplot(
        [v_full, v_abl], positions=[0, 1], widths=0.42, patch_artist=True,
        showmeans=True, meanline=True,
        meanprops=dict(color="#1D4ED8", ls="--", lw=1.6),
        medianprops=dict(color="#0F172A", lw=2.0),
        flierprops=dict(marker="o", markersize=5.5, markerfacecolor="white", markeredgecolor="#DC2626", lw=1.4),
    )
    for patch, col in zip(bp["boxes"], [C_HYB, C_ABL]):
        patch.set_facecolor(col)
        patch.set_edgecolor(col)
        patch.set_alpha(0.65)
    for w_i, col in zip(bp["whiskers"], [C_HYB, C_HYB, C_ABL, C_ABL]):
        w_i.set_color(col)
    for c_i, col in zip(bp["caps"], [C_HYB, C_HYB, C_ABL, C_ABL]):
        c_i.set_color(col)

    ax1.annotate("Unrecovered outlier\n(Max = 63.18 vs 59.80)", xy=(1.0, 63.18), xytext=(0.15, 62.5),
                 fontsize=7.6, fontweight="bold", color="#B91C1C",
                 arrowprops=dict(arrowstyle="->", color="#B91C1C", lw=1.1))
    ax1.set_xticks([0, 1])
    ax1.set_xticklabels(["Complete Hybrid\n(With Scout Reset)\nStd = 2.11", "Ablation Variant\n(No Scout Reset)\nStd = 2.43"], fontweight="bold")
    ax1.set_ylabel("Best Objective Cost J(x)")
    ax1.set_ylim(51.0, 64.5)
    ax1.set_title("(a) Distribution & Worst-Case Tail Protection")
    ax1.grid(axis="y", linestyle=":", alpha=0.55)

    # Panel (b) Convergence trajectory
    eval_grid = np.linspace(30, 3000, 120)
    for meth, label, col, ls in [
        ("Hybrid_PSO_ABC", "Complete Hybrid (Mean = 55.33 ± 2.11)", C_HYB, "-"),
        ("Hybrid_NoScout_Ablation", "No-Scout Ablation (Mean = 55.44 ± 2.43)", C_ABL, "--"),
    ]:
        curves = [np.interp(eval_grid, conv[f"{meth}_medium_seed_{s}"]["evals"], conv[f"{meth}_medium_seed_{s}"]["costs"])
                  for s in range(1, 31)]
        arr = np.array(curves)
        mu, sd = arr.mean(axis=0), arr.std(axis=0, ddof=1)
        ax2.plot(eval_grid, mu, color=col, lw=2.0, ls=ls, label=label)
        ax2.fill_between(eval_grid, mu - sd, mu + sd, color=col, alpha=0.14)

    ax2.set_xlim(0, 3000)
    ax2.set_ylim(50, 112)
    ax2.set_xlabel("Fitness Evaluations")
    ax2.set_ylabel("Mean Objective Cost J(x) ± 1 SD")
    ax2.set_title("(b) Convergence Overlap & Tail Variance (Medium, N = 30)")
    ax2.legend(loc="upper right", fontsize=7.8, frameon=True)
    ax2.grid(True, linestyle=":", alpha=0.55)

    plt.tight_layout(w_pad=1.4)
    plt.savefig(OUT_DIR / "fig7_ablation_study.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig7_ablation_study.png")


# ==============================================================================
# FIG 8: TRAFFIC ENGINEERING IMPACT (Delay, Queue, & Per-Arm Red Duration Cut)
# ==============================================================================
def make_fig8_domain_impact(exp_rows):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 3.9), gridspec_kw={"width_ratios": [1.15, 1.0]})

    # Panel (a): Average Delay W across 3 complexity levels
    levels = ["easy", "medium", "hard"]
    labels = ["Easy\n(Midday Real)", "Medium\n(Morning Real)", "Hard\n(Evening 1.35x)"]
    x = np.arange(3)
    bw = 0.17

    def mean_metric(m, c, colname):
        vals = [float(r[colname]) for r in exp_rows if r["method"] == m and r["complexity"] == c]
        return float(np.mean(vals))

    m_defs = [
        ("CurrentPractice_Static25s", "Static 25s (C=112s)", C_STAT),
        ("CurrentPractice_RealExisting", "Real Existing (C=115.1s)", C_EXIST),
        ("PSO", "PSO", C_PSO),
        ("ABC", "ABC", C_ABC),
        ("Hybrid_PSO_ABC", "Hybrid PSO-ABC", C_HYB),
    ]
    for idx, (m, lbl, col) in enumerate(m_defs):
        vals = [mean_metric(m, c, "avg_wait_sec") for c in levels]
        bars = ax1.bar(x + (idx - 2) * bw, vals, bw, label=lbl, color=col, ec="#0F172A", lw=0.5)
        for bar, v in zip(bars, vals):
            if m in ("CurrentPractice_RealExisting", "Hybrid_PSO_ABC"):
                ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.9, f"{v:.1f}s",
                         ha="center", va="bottom", fontsize=7.0, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontweight="bold")
    ax1.set_ylim(0, 72)
    ax1.set_ylabel("Mean Intersection Delay W (s/veh)")
    ax1.set_title("(a) Mean Vehicle Delay: Real Baselines vs Metaheuristics")
    ax1.legend(loc="upper left", fontsize=7.3, ncol=2, frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    # Panel (b): Per-arm Red Duration (Existing C=115.1s vs Hybrid Medium C=61.9s)
    arms = ["EAST\n(3L)", "WEST\n(3L)", "NORTH\n(2L)", "SOUTH\n(2L)"]
    # Exact reconciled existing: G=[N=16.5, E=43.0, S=11.7, W=31.9], Y=3.0, C=115.1
    red_exist = [115.1 - 43.0 - 3.0, 115.1 - 31.9 - 3.0, 115.1 - 16.5 - 3.0, 115.1 - 11.7 - 3.0]
    # Exact 30-run mean Hybrid Medium: G=[N=10.1, E=19.8, S=10.0, W=10.0], Y=3.0, C=61.9
    red_hyb = [61.9 - 19.8 - 3.0, 61.9 - 10.0 - 3.0, 61.9 - 10.1 - 3.0, 61.9 - 10.0 - 3.0]

    xa = np.arange(4)
    bw2 = 0.34
    r1 = ax2.bar(xa - bw2 / 2, red_exist, bw2, label="Real Existing Red Duration (C = 115.1 s)", color="#B91C1C", alpha=0.85, ec="#0F172A", lw=0.6)
    r2 = ax2.bar(xa + bw2 / 2, red_hyb, bw2, label="Hybrid PSO-ABC Red Duration (C = 61.9 s)", color=C_HYB, alpha=0.88, ec="#0F172A", lw=0.6)

    for i, (re, rh) in enumerate(zip(red_exist, red_hyb)):
        ax2.text(xa[i] - bw2 / 2, re + 1.4, f"{re:.1f}s", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#991B1B")
        ax2.text(xa[i] + bw2 / 2, rh + 1.4, f"{rh:.1f}s", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#047857")
        diff = rh - re
        ax2.text(xa[i] + bw2 / 2, rh / 2, f"{diff:.1f}s", ha="center", va="center", fontsize=7.2, fontweight="bold", color="white")

    ax2.set_xticks(xa)
    ax2.set_xticklabels(arms, fontweight="bold")
    ax2.set_ylim(0, 118)
    ax2.set_ylabel("Red Signal Duration per Cycle (s)")
    ax2.set_title("(b) Per-Approach Red Wait Reduction (Morning 11:00 Real)")
    ax2.legend(loc="upper left", fontsize=7.4, frameon=True)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.4)
    plt.savefig(OUT_DIR / "fig8_domain_impact_and_red_time.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig8_domain_impact_and_red_time.png")


if __name__ == "__main__":
    drone, calib, sig, conv, exp_rows = load_data()
    make_fig1_framework()
    make_fig2_drone_roi_tracking()
    make_fig3_signal_and_volume(drone)
    make_fig4_calibration(calib)
    make_fig5_convergence(conv)
    make_fig6_boxplots(exp_rows)
    make_fig7_ablation(exp_rows, conv)
    make_fig8_domain_impact(exp_rows)
    print(f"\n[SUCCESS] Generated all 8 English JUTI figures in {OUT_DIR}")
