"""
build_english_figures.py
Generates 8 crisp, 300-DPI, 100%-English publication-grade figures in paper_juti/figures/ (v5):
  1. fig1_research_framework.png         - End-to-end UAV -> CV Audit -> Morning-Only Cyclostationary MKJI -> Dual-Objective & TOST workflow
  2. fig2_drone_roi_and_tracking.png     - Orthogonal ROI geometry & live hybrid tracker frame (Unseen-12 4W F1=0.981, Crossings=95.0%)
  3. fig3_signal_phase_and_volume.png    - Inferred stop-line discharge waves (C=115.1s) & asymmetric demand regimes
  4. fig4_calibration_and_holdout.png    - Cyclostationary MKJI calibration (Morning->Blind Midday) & ByteTrack survivorship delay audit
  5. fig5_convergence_all_levels.png     - Mean +/- SD convergence over 600 R=5 CRN evals across Easy/Medium/Hard (N=50)
  6. fig6_boxplot_complexities.png       - Dual-Objective (J_eq & Webster-aligned W_avg) OOS-100 distributions vs Webster & Val->Test Grid
  7. fig7_ablation_and_sensitivity.png   - (a) Active Scout/Bee + Compute-Matched R=5 vs R=1, (b) Fixed G_min (7..15s), (c) 2-D (Y, L) Regime Map
  8. fig8_domain_impact_and_red_time.png - OOS W_avg reduction across regimes & Hard-regime red wait comparison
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
    "font.size": 9.0,
    "axes.titlesize": 9.8,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.0,
    "axes.labelweight": "bold",
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.0,
    "legend.fontsize": 7.8,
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
    cv_rep = json.loads((BASE / "data" / "cv_validation_report.json").read_text(encoding="utf-8"))
    conv = json.loads((BASE / "results" / "comparative_convergence.json").read_text(encoding="utf-8"))
    stats_sum = json.loads((BASE / "results" / "statistical_summary.json").read_text(encoding="utf-8"))
    wait_stats = json.loads((BASE / "results" / "wait_only_statistical_summary.json").read_text(encoding="utf-8"))["group_stats"]
    grid_ref = json.loads((BASE / "results" / "coarse_grid_reference.json").read_text(encoding="utf-8"))
    sens = json.loads((BASE / "results" / "sensitivity_analysis.json").read_text(encoding="utf-8"))
    regime_map = json.loads((BASE / "results" / "regime_map_2d.json").read_text(encoding="utf-8"))
    r1_r5 = json.loads((BASE / "results" / "r1_vs_r5_ablation.json").read_text(encoding="utf-8"))
    overfit = json.loads((BASE / "results" / "overfit_reranking_ablation.json").read_text(encoding="utf-8"))
    v8_ver = json.loads((BASE / "results" / "v8_verification_experiments.json").read_text(encoding="utf-8"))
    v9_ver = json.loads((BASE / "results" / "v9_verification_experiments.json").read_text(encoding="utf-8"))
    with open(BASE / "results" / "comparative_experiments.csv", encoding="utf-8") as f:
        exp_rows = list(csv.DictReader(f))
    with open(BASE / "results" / "comparative_wait_only.csv", encoding="utf-8") as f:
        wait_rows = list(csv.DictReader(f))
    return drone, calib, cv_rep, conv, exp_rows, wait_rows, stats_sum, wait_stats, grid_ref, sens, regime_map, r1_r5, overfit, v8_ver, v9_ver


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
                fontsize=7.6, fontweight="bold", color="white", zorder=4)
        ax.text(x + w / 2, y + (h - 0.46) / 2, body, ha="center", va="center",
                fontsize=6.9, color="#1E293B", linespacing=1.28, zorder=4)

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
    draw_box(xs[1], y_top, w, h, "2. Hybrid CV & OOS Audit",
             "ORB+RANSAC + YOLO11m-OBB\nUnseen-12 4W F1=0.981 (Post-NMS)\nBG-Res Moto (Static F1=0.886)\nCrossings: 57/60 (95% [86-98%])\nByteTrack Survivorship Audited",
             "#F8FAFC", "#0F766E", "#0F766E")
    draw_box(xs[2], y_top, w, h, "3. Cyclo MKJI Calibration",
             "F_calib=0.5800 (gap 1.5–2.5s sens.)\nLTOR (N=77%, E=25.4%), L=16.0 s\n44m FOV Cap + W_paired,main CI95\nMidday Sat: E 1.8%, W 15.6% (8.7%)\nMidday FOV Q MAPE = 34.4% (E +53%)",
             "#F8FAFC", "#B45309", "#B45309")
    draw_box(xs[3], y_top, w, h, "4. Dual-Objective Regimes",
             "Easy: Midday (3,220 veh/h, Y=0.49)\nMedium: Morning (3,812 veh/h, Y=0.58)\nHard: 1.35x Stress + C<=120s (Y=0.78)\nJ_eq = W_avg + 0.5 W_max & W_avg\nVal->Test Grid (Paired vs Webster)",
             "#F8FAFC", "#7C3AED", "#7C3AED")

    for i in range(3):
        arrow(xs[i] + w + 0.08, y_top + h / 2, xs[i + 1] - 0.08, y_top + h / 2)

    ax.plot([xs[3] + w / 2, xs[3] + w / 2, 5.30], [y_top - 0.08, 2.02, 2.02],
            color="#334155", lw=1.3, zorder=5)

    y_bot = 0.14
    hb = 1.65
    draw_box(0.16, y_bot, 3.30, hb, "5. Unconfounded Metaheuristics",
             "Matched Clerc-Kennedy (w=0.7298, c=1.49618)\nPSO, ABC, DE, GA, Hybrid (Active Bee+Scout=4)\n120s Warm-Up + 275s Eval & 1,800s Steady-State\nClamped Webster + 1-D Cycle Search (Webster-1D)\nNelder-Mead 4-D Simplex (Cold & Webster-Warm)",
             "#ECFDF5", "#059669", "#059669")
    draw_box(3.78, y_bot, 3.05, hb, "6. N=50 Benchmarks & Sweeps",
             "1,100 J_eq + 750 W_avg + 180 R=1 Runs\n900 Equal-Cost ReRank & R=15 Runs\n1,600 Sens + 1,120 Dual Regime Runs\n100-Seed Unseen OOS Test (5000..5099)\n25,250-Eval Val->Test Reference Grid",
             "#FEF3C7", "#D97706", "#D97706")
    draw_box(7.15, y_bot, 3.24, hb, "7. Sim-Derived ±5% TOST & 1,800s",
             "k=5 Friedman + Holm + ±5% Sim-Derived TOST\n275s: Hybrid/PSO/DE equiv (p_TOST < 0.001)\nWebster-1D dominates Hard W_avg (24.02 s)\nα_eq (N=30 CIs): 4-D W_max gain grows w/ α\n1,800s (240x2 & 600x2): Web-1D leads (-73%)",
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


def make_fig2_drone_roi_tracking(cv_rep):
    roi_img = Image.open(BASE / "data_generation_baseline" / "video_processed" / "roi_layout_overlay.png").convert("RGB")
    trk_img = Image.open(BASE / "data_generation_baseline" / "video_processed" / "sample_tracked_pagi_1100.jpg").convert("RGB")

    u4w = cv_rep["post_18px_nms_dedup_unseen12"]["four_wheeler_all"]["f1_score"]
    cr_r = cv_rep["moving_stopline_crossing_audit"]["pooled_all"]["recall"]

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
    axes[0].set_title("(a) Calibrated ROI, Dual-Line Zones & RHK Boxes", fontsize=8.8, pad=6)
    axes[0].axis("off")

    axes[1].imshow(np.asarray(trk_img))
    axes[1].set_title(f"(b) Hybrid Tracker (Unseen 4W F1={u4w:.3f}; Crossing Recall={cr_r*100:.1f}%)", fontsize=8.8, pad=6)
    axes[1].axis("off")

    plt.tight_layout(w_pad=0.6)
    plt.savefig(OUT_DIR / "fig2_drone_roi_and_tracking.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig2_drone_roi_and_tracking.png")


def make_fig3_signal_and_volume(drone):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.0), gridspec_kw={"width_ratios": [1.35, 1.0]})

    arms_order = ["EAST", "WEST", "NORTH", "SOUTH"]
    arm_labels = ["EAST\n(We=8.41m)", "WEST\n(We=8.99m)", "NORTH\n(We=6.23m)", "SOUTH\n(We=6.35m)"]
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
                     ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=col)

    ax1.annotate("", xy=(229.3, 3.68), xytext=(114.4, 3.68),
                 arrowprops=dict(arrowstyle="<->", color="#0F172A", lw=1.2))
    ax1.text(171.8, 3.74, "Observed Cycle Gap = 114.9 s (Median C = 115.1 s)",
             ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#0F172A")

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
    b3 = ax2.bar(x + bw, v_hard, bw, label="Hard: Parametric 1.35x Stress (5,146 veh/h)", color="#1E3A8A", ec="#1E293B", lw=0.6)

    for bars in (b1, b2, b3):
        for bar in bars:
            h_val = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h_val + 45, f"{h_val:,}",
                     ha="center", va="bottom", fontsize=6.6, rotation=90, fontweight="bold")

    ax2.set_xticks(x)
    ax2.set_xticklabels(arms, fontweight="bold")
    ax2.set_ylim(0, 3450)
    ax2.set_ylabel("Arrival Flow Rate (veh/h)")
    ax2.set_title("(b) Directional Asymmetry & Stress Multiplier (Y=0.49->0.78)")
    ax2.legend(loc="upper right", fontsize=7.3, frameon=True, framealpha=0.95)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.4)
    plt.savefig(OUT_DIR / "fig3_signal_phase_and_volume.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig3_signal_phase_and_volume.png")


def make_fig4_calibration(calib):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.25))
    cats = ["Morning 11:00\nEAST (Calib)", "Morning 11:00\nWEST (Calib)", "Midday 12:00\nEAST (Hold-out)", "Midday 12:00\nWEST (Hold-out)"]
    s1 = calib["sessions"]["pagi_1100"]["full_session_50_seeds"]
    s2 = calib["sessions"]["siang_1200"]["full_session_50_seeds"]
    recs = [s1["EAST"], s1["WEST"], s2["EAST"], s2["WEST"]]

    q_del = [r["Q_delayed_veh"] for r in recs]
    q_unif_fov = [r["sim_Q_unif_sess_fov_capped"] for r in recs]
    q_unif_err = [[r["sim_Q_unif_sess_fov_capped"] - r["sim_Q_unif_sess_fov_ci95"][0] for r in recs],
                  [r["sim_Q_unif_sess_fov_ci95"][1] - r["sim_Q_unif_sess_fov_capped"] for r in recs]]
    q_cyc_fov = [r["sim_Q_cyclo_fov_capped"] for r in recs]
    q_cyc_err = [[r["sim_Q_cyclo_fov_capped"] - r["sim_Q_cyclo_fov_ci95"][0] for r in recs],
                 [r["sim_Q_cyclo_fov_ci95"][1] - r["sim_Q_cyclo_fov_capped"] for r in recs]]

    w_pair_main = [r["W_paired_main_sec"] for r in recs]
    w_pm_err = [[max(0.0, r["W_paired_main_sec"] - r["W_paired_main_ci95"][0]) for r in recs],
                [max(0.0, r["W_paired_main_ci95"][1] - r["W_paired_main_sec"]) for r in recs]]
    w_sim_main = [r["sim_W_cyclo_main_sec"] for r in recs]
    w_sm_err = [[max(0.0, r["sim_W_cyclo_main_sec"] - r["sim_W_cyclo_main_ci95"][0]) for r in recs],
                [max(0.0, r["sim_W_cyclo_main_ci95"][1] - r["sim_W_cyclo_main_sec"]) for r in recs]]
    w_sim_unif_m = [r["sim_W_unif_main_sec"] for r in recs]

    x = np.arange(len(cats))
    bw = 0.25

    b1 = ax1.bar(x - bw, q_del, bw, label="Field Delayed Queue Q_del (44m/38m FOV)", color="#1E293B", ec="black", lw=0.6)
    b2 = ax1.bar(x, q_unif_fov, bw, yerr=q_unif_err, capsize=2.5, error_kw=dict(lw=0.9),
                 label="Sim Uniform (Matched FOV Cap, 95% CI)", color="#94A3B8", ec="black", lw=0.6)
    b3 = ax1.bar(x + bw, q_cyc_fov, bw, yerr=q_cyc_err, capsize=2.5, error_kw=dict(lw=0.9),
                 label="Sim Cyclostationary (Matched FOV Cap, 95% CI)", color="#0284C7", ec="black", lw=0.6)
    for bars, errs in [(b1, None), (b2, q_unif_err[1]), (b3, q_cyc_err[1])]:
        for i, bar in enumerate(bars):
            v = bar.get_height()
            pad = (errs[i] if errs is not None else 0.0) + 0.30
            ax1.text(bar.get_x() + bar.get_width() / 2, v + pad, f"{v:.1f}", ha="center", va="bottom", fontsize=6.6, fontweight="bold")
    ax1.axvline(1.5, color="#94A3B8", ls="--", lw=1.0)
    cyc_m = calib["cross_session_validation"]["morning_to_midday_forward"]["morning_Q_delayed_cyclo_fov_MAPE_pct"]
    cyc_b = calib["cross_session_validation"]["morning_to_midday_forward"]["blind_midday_Q_delayed_cyclo_fov_MAPE_pct"]
    ax1.annotate(f"Matched FOV MAPE:\nMorn {cyc_m:.1f}% | Hold-out {cyc_b:.1f}%\n(Midday EAST +52.8%, WEST +16.0%)",
                 xy=(2 + bw, q_cyc_fov[2] + 0.6), xytext=(0.35, 15.2),
                 fontsize=6.5, fontweight="bold", color="#0369A1", arrowprops=dict(arrowstyle="->", color="#0369A1", lw=1.0))
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontweight="bold", fontsize=7.5)
    ax1.set_ylim(0, 19.5)
    ax1.set_ylabel("Standing Delayed Queue (veh)")
    ax1.set_title("(a) Matched-FOV Queue Audit (F_calib=0.5800)")
    ax1.legend(loc="upper right", fontsize=6.2, frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    b4 = ax2.bar(x - bw, w_pair_main, bw, yerr=w_pm_err, capsize=2.8, error_kw=dict(lw=0.95),
                 label="Field Independent W_paired,main (95% Boot CI)", color="#D97706", ec="black", lw=0.6)
    b5 = ax2.bar(x, w_sim_unif_m, bw, label="Sim Uniform Main-Lane W_main", color="#94A3B8", ec="black", lw=0.6)
    b6 = ax2.bar(x + bw, w_sim_main, bw, yerr=w_sm_err, capsize=2.5, error_kw=dict(lw=0.9),
                 label="Sim Cyclostationary W_main (95% CI)", color="#059669", ec="black", lw=0.6)
    for bars, errs in [(b4, w_pm_err[1]), (b5, None), (b6, w_sm_err[1])]:
        for i, bar in enumerate(bars):
            v = bar.get_height()
            pad = (errs[i] if errs is not None else 0.0) + 0.8
            ax2.text(bar.get_x() + bar.get_width() / 2, v + pad, f"{v:.1f}", ha="center", va="bottom", fontsize=6.5, fontweight="bold")
    ax2.axvline(1.5, color="#94A3B8", ls="--", lw=1.0)
    sat_mape = calib["cross_session_validation"]["morning_to_midday_forward"]["blind_midday_sat_EW_MAPE_pct"]
    ax2.annotate("WEST Canopy Attrition\n29% Paired (+20.4s offset)\n(EAST also +17.7/+22.7s)",
                 xy=(3 - bw + 0.08, w_pair_main[3] + w_pm_err[1][3] + 2.8), xytext=(1.78, 49.0),
                 fontsize=6.3, fontweight="bold", color="#B45309", arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.0))
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontweight="bold", fontsize=7.5)
    ax2.set_ylim(0, 64.0)
    ax2.set_ylabel("Main-Lane Control Delay (s/veh)")
    ax2.set_title(f"(b) Independent W_paired,main Audit (Hold-out Sat MAPE={sat_mape}%)")
    ax2.legend(loc="upper left", fontsize=6.2, frameon=True)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.3)
    plt.savefig(OUT_DIR / "fig4_calibration_and_holdout.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig4_calibration_and_holdout.png")


def make_fig5_convergence(conv, stats_sum):
    fig, axes = plt.subplots(1, 3, figsize=(11.6, 3.7))
    configs = [
        ("easy", "(a) Easy: Midday 12:00 Real (Y=0.49)", None),
        ("medium", "(b) Medium: Morning 11:00 Real (Y=0.58)", None),
        ("hard", "(c) Hard: Parametric 1.35x (Y=0.78, C<=120s)", None),
    ]
    eval_grid = np.linspace(30, 600, 80)

    for ax, (comp, title, _) in zip(axes, configs):
        for meth, label, col, ls in [
            ("PSO", "PSO", C_PSO, "-"),
            ("ABC", "ABC", C_ABC, "-"),
            ("DE", "DE/rand/1/bin", C_DE, "-."),
            ("GA", "GA (SBX)", C_GA, ":"),
            ("Hybrid_PSO_ABC", "Hybrid PSO-ABC", C_HYB, "-"),
        ]:
            curves = []
            for seed in range(1, 51):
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
        ax.axhline(w_cost, color=C_WEB, ls="--", lw=1.4, label=f"Webster CRN ({w_cost:.2f}s)")
        ax.set_title(title, fontsize=9.0)
        ax.set_xlabel("Candidate Evals (x R=5 CRN each)")
        if comp == "easy":
            ax.set_ylabel("Training Equity-Delay J_eq [s]")
        ax.set_xlim(0, 600)
        ax.grid(True, linestyle=":", alpha=0.55)
        ax.legend(loc="upper right", fontsize=6.9, frameon=True, framealpha=0.92)

    plt.tight_layout(w_pad=0.9)
    plt.savefig(OUT_DIR / "fig5_convergence_all_levels.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig5_convergence_all_levels.png")


def make_fig6_boxplots(exp_rows, wait_rows, stats_sum, wait_stats, grid_ref):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.3))
    levels = ["easy", "medium", "hard"]
    level_labels = ["Easy\n(Midday Real)", "Medium\n(Morning Real)", "Hard\n(1.35x, C<=120s)"]
    methods = [("PSO", C_PSO, "PSO"), ("ABC", C_ABC, "ABC"), ("DE", C_DE, "DE"),
               ("GA", C_GA, "GA"), ("Hybrid_PSO_ABC", C_HYB, "Hybrid PSO-ABC")]
    offsets = np.linspace(-0.28, 0.28, len(methods))

    # Panel (a): Primary J_eq OOS-100
    for li, comp in enumerate(levels):
        for (meth, col, _), off in zip(methods, offsets):
            vals = [float(r["oos_mean_J"]) for r in exp_rows if r["method"] == meth and r["complexity"] == comp]
            ax1.boxplot(vals, positions=[li + off], widths=0.10, patch_artist=True,
                        showmeans=True, meanline=True,
                        meanprops=dict(color="#DC2626", ls="--", lw=1.1),
                        medianprops=dict(color="#0F172A", lw=1.5),
                        boxprops=dict(facecolor=col, edgecolor=col, alpha=0.65, lw=1.0),
                        whiskerprops=dict(color=col, lw=1.0), capprops=dict(color=col, lw=1.0),
                        flierprops=dict(marker="o", markersize=3.0, markerfacecolor=col, alpha=0.8))
        wv = stats_sum[f"Webster_Optimal_{comp}"]["oos_mean_cost"]
        gv = grid_ref[comp]["test_100seed_unseen_mean_J"]
        ax1.hlines(wv, li - 0.36, li + 0.36, colors=C_WEB, linestyles="--", lw=1.6)
        ax1.hlines(gv, li - 0.36, li + 0.36, colors="#16A34A", linestyles=":", lw=1.7)
    ax1.set_xticks([0, 1, 2])
    ax1.set_xticklabels(level_labels, fontweight="bold")
    ax1.set_ylabel("100-Seed Out-of-Sample J_eq [s]")
    ax1.set_title("(a) Equity-Delay Objective J_eq (N=50 Runs, R=5 CRN)")
    ax1.grid(axis="y", ls=":", alpha=0.55)

    # Panel (b): Webster-aligned single-objective W_avg OOS-100
    for li, comp in enumerate(levels):
        for (meth, col, _), off in zip(methods, offsets):
            vals = [float(r["oos_mean_J"]) for r in wait_rows if r["method"] == meth and r["complexity"] == comp]
            ax2.boxplot(vals, positions=[li + off], widths=0.10, patch_artist=True,
                        showmeans=True, meanline=True,
                        meanprops=dict(color="#DC2626", ls="--", lw=1.1),
                        medianprops=dict(color="#0F172A", lw=1.5),
                        boxprops=dict(facecolor=col, edgecolor=col, alpha=0.65, lw=1.0),
                        whiskerprops=dict(color=col, lw=1.0), capprops=dict(color=col, lw=1.0),
                        flierprops=dict(marker="o", markersize=3.0, markerfacecolor=col, alpha=0.8))
        wv_w = wait_stats[f"Webster_Optimal_{comp}"]["oos_mean_cost"]
        ax2.hlines(wv_w, li - 0.36, li + 0.36, colors=C_WEB, linestyles="--", lw=1.6)

    w_hard_web = wait_stats["Webster_Optimal_hard"]["oos_mean_cost"]
    w_hard_abc = wait_stats["ABC_hard"]["oos_mean_cost"]
    ax2.annotate(f"Hard Clamped Web ({w_hard_web:.2f}s) vs ABC ({w_hard_abc:.2f}s)\n(W_max trades off +2.5s vs Web)",
                 xy=(2.0, w_hard_web),
                 xytext=(0.18, 29.8), fontsize=6.8, fontweight="bold", color=C_WEB,
                 arrowprops=dict(arrowstyle="->", color=C_WEB, lw=1.0))
    ax2.set_ylim(15.5, 34.0)

    handles = [patches.Patch(facecolor=col, edgecolor=col, alpha=0.7, label=lbl) for _, col, lbl in methods] + [
        plt.Line2D([0], [0], color=C_WEB, lw=1.7, ls="--", label="Webster Optimal"),
        plt.Line2D([0], [0], color="#16A34A", lw=1.7, ls=":", label="Val→Test Grid Best"),
    ]
    ax1.legend(handles=handles, loc="upper left", ncol=2, fontsize=6.8, frameon=True)
    ax2.set_xticks([0, 1, 2])
    ax2.set_xticklabels(level_labels, fontweight="bold")
    ax2.set_ylabel("100-Seed Out-of-Sample W_avg [s]")
    ax2.set_title("(b) Single-Objective Mean Delay W_avg (Webster Aligned)")
    ax2.grid(axis="y", ls=":", alpha=0.55)

    plt.tight_layout(w_pad=1.2)
    plt.savefig(OUT_DIR / "fig6_boxplot_complexities.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig6_boxplot_complexities.png")


def make_fig7_ablation_and_sensitivity(exp_rows, sens, r1_r5, regime_map, overfit, grid_ref):
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(11.8, 7.35))

    # Panel (a): Equal-Compute 3,000-Sim Overfit Mitigation (R=5 Base vs R=5+Elite ReRank vs R=15) on PSO Medians & IQR
    lvls = ["easy", "medium", "hard"]
    x_l = np.arange(3)
    bw = 0.24
    base_med = [overfit["cells"][c]["PSO"]["R5_base_600"]["oos100_median"] for c in lvls]
    base_iqr = [overfit["cells"][c]["PSO"]["R5_base_600"]["oos100_iqr"] / 2.0 for c in lvls]
    rr_med = [overfit["cells"][c]["PSO"]["R5_rerank10x20"]["oos100_median"] for c in lvls]
    rr_iqr = [overfit["cells"][c]["PSO"]["R5_rerank10x20"]["oos100_iqr"] / 2.0 for c in lvls]
    r15_med = [overfit["cells"][c]["PSO"]["R15_200"]["oos100_median"] for c in lvls]
    r15_iqr = [overfit["cells"][c]["PSO"]["R15_200"]["oos100_iqr"] / 2.0 for c in lvls]
    web_v = [overfit["webster_oos100_J"][c] for c in lvls]
    grd_v = [grid_ref[c]["test_100seed_unseen_mean_J"] for c in lvls]

    b1 = ax1.bar(x_l - bw, base_med, bw, yerr=base_iqr, capsize=3, error_kw=dict(lw=0.9),
                 label="R=5 Base (600 evals, 3k sims)", color="#94A3B8", ec="#0F172A", lw=0.6)
    b2 = ax1.bar(x_l, rr_med, bw, yerr=rr_iqr, capsize=3, error_kw=dict(lw=0.9),
                 label="R=5 + Elite Re-Rank (560+10x20, 3k sims)", color=C_HYB, ec="#0F172A", lw=0.6)
    b3 = ax1.bar(x_l + bw, r15_med, bw, yerr=r15_iqr, capsize=3, error_kw=dict(lw=0.9),
                 label="R=15 High-CRN (200 evals, 3k sims)", color="#D97706", ec="#0F172A", lw=0.6)
    for i in range(3):
        ax1.hlines(web_v[i], i - 0.39, i + 0.39, color=C_WEB, ls="--", lw=1.6, label="Webster Clamped" if i == 0 else "")
        ax1.hlines(grd_v[i], i - 0.39, i + 0.39, color="#DC2626", ls=":", lw=1.6, label="Val→Test Grid Best" if i == 0 else "")
        ax1.text(i, rr_med[i] + rr_iqr[i] + 0.7, f"{rr_med[i]:.2f}", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color="#047857")
    ax1.text(0.02, 0.56, "Active NoScout/NoBee: ±5% TOST (p<0.0001)\nEqual-Cost R=5 vs R=1@3k: Med -3.2s | Hard -1.8s",
             transform=ax1.transAxes, ha="left", va="top", fontsize=6.3, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.24", fc="#FEF3C7", ec="#D97706", alpha=0.92))
    ax1.set_xticks(x_l)
    ax1.set_xticklabels(["Easy (Midday)", "Medium (Morning)", "Hard (1.35x)"], fontsize=8.0, fontweight="bold")
    ax1.set_ylim(28, 66)
    ax1.set_ylabel("OOS-100 Median J_eq ± IQR/2 [s]")
    ax1.set_title("(a) Equal-Compute 3,000-Sim Overfit Mitigation (PSO, N=50)", fontsize=8.8)
    ax1.legend(loc="upper left", fontsize=6.1, frameon=True)
    ax1.grid(axis="y", linestyle=":", alpha=0.55)

    # Panel (b): Minimum Green Bound G_min Sensitivity (Hard & Medium)
    g_hard = [r for r in sens if r["complexity"] == "hard" and r["param_group"] == "G_min_sec"]
    g_med = [r for r in sens if r["complexity"] == "medium" and r["param_group"] == "G_min_sec"]
    x = np.arange(len(g_hard))
    xlabs = [f"{r['param_value']}s" for r in g_hard]

    for arr, prefix, mk, ls_base in [(g_med, "Med", "o", "--"), (g_hard, "Hard", "s", "-")]:
        ax2.plot(x, [float(r["Webster_oos50_J"]) for r in arr], color=C_WEB, marker=mk, lw=1.7, ls=":", label=f"Web Clamp ({prefix})")
        ax2.plot(x, [float(r["PSO_oos50_mean"]) for r in arr], color=C_PSO, marker=mk, lw=1.7, ls=ls_base, label=f"PSO ({prefix})")
        ax2.plot(x, [float(r["Hybrid_oos50_mean"]) for r in arr], color=C_HYB, marker=mk, lw=1.7, ls=ls_base, label=f"Hyb ({prefix})")

    ax2.axvline(1, color="#DC2626", ls="--", lw=1.0, alpha=0.6)
    g15_web = [float(r["Webster_oos50_J"]) for r in g_hard][-1]
    g15_pso = [float(r["PSO_oos50_mean"]) for r in g_hard][-1]
    ax2.annotate(f"Pedestrian G_min=15s\nWeb={g15_web:.1f}s vs PSO={g15_pso:.1f}s",
                 xy=(3.0, g15_web), xytext=(1.25, 48.2),
                 fontsize=6.7, color="#0F172A", fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color="#0F172A", lw=1.0))
    ax2.set_xticks(x)
    ax2.set_xticklabels(xlabs, fontsize=8.0, fontweight="bold")
    ax2.set_xlabel("Minimum Green Bound G_min")
    ax2.set_ylabel("50-Seed OOS J_eq [s]")
    ax2.set_ylim(31.0, 66.5)
    ax2.set_title("(b) Sensitivity to Minimum Green Bound G_min", fontsize=8.8)
    ax2.legend(loc="upper left", ncol=2, fontsize=6.4, frameon=True)
    ax2.grid(True, linestyle=":", alpha=0.55)

    # Panels (c) & (d): Separate 2-D Operating Regime Maps for J_eq AND W_avg (N=20 runs/cell, * = C_web > 120s clamped)
    def _draw_regime(ax, obj_mode, title_str, vmax_cap):
        m_rows = [r for r in regime_map if r["objective_mode"] == obj_mode and abs(r["g_min"] - 10.0) < 0.1]
        d_vals = sorted(set(r["demand_scale"] for r in m_rows))
        l_vals = sorted(set(r["L_sec"] for r in m_rows))
        mat = np.zeros((len(l_vals), len(d_vals)))
        clamp_mat = np.zeros((len(l_vals), len(d_vals)), dtype=bool)
        y_map = {}
        for r in m_rows:
            li = l_vals.index(r["L_sec"])
            di = d_vals.index(r["demand_scale"])
            mat[li, di] = r["Delta_Web_minus_PSO_mean"]
            clamp_mat[li, di] = r["is_cycle_clamped"]
            y_map[r["demand_scale"]] = r["Y_flow_ratio"]

        im = ax.imshow(mat, cmap="RdYlGn", vmin=-vmax_cap, vmax=vmax_cap, aspect="auto", origin="lower")
        for li in range(len(l_vals)):
            for di in range(len(d_vals)):
                val = mat[li, di]
                star = "*" if clamp_mat[li, di] else ""
                txt_c = "white" if abs(val) > 0.62 * vmax_cap else "#0F172A"
                ax.text(di, li, f"{val:+.2f}{star}", ha="center", va="center", fontsize=6.8, fontweight="bold", color=txt_c)
        ax.set_xticks(range(len(d_vals)))
        ax.set_xticklabels([f"{d:.2f}x\n(Y={y_map[d]:.2f})" for d in d_vals], fontsize=6.8, fontweight="bold")
        ax.set_yticks(range(len(l_vals)))
        ax.set_yticklabels([f"L={int(lv)}s" for lv in l_vals], fontsize=7.6, fontweight="bold")
        ax.set_xlabel("Demand Scale (Flow Ratio Y; * = C_web > 120s Clamped)")
        ax.set_title(title_str, fontsize=8.8)
        cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cbar.ax.tick_params(labelsize=6.8)

    _draw_regime(ax3, "equity_delay", "(c) 2-D Regime Trend — J_eq: Δ = Web − PSO [s] (N=20)", 5.0)
    _draw_regime(ax4, "mean_wait_only", "(d) 2-D Regime Trend — W_avg: Δ = Web − PSO [s] (N=20)", 2.6)

    plt.tight_layout(h_pad=1.3, w_pad=1.2)
    plt.savefig(OUT_DIR / "fig7_ablation_and_sensitivity.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig7_ablation_and_sensitivity.png")


def make_fig8_domain_impact(stats_sum):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.0), gridspec_kw={"width_ratios": [1.22, 1.0]})

    levels = ["easy", "medium", "hard"]
    labels = ["Easy\n(Midday Real)", "Medium\n(Morning Real)", "Hard\n(Parametric 1.35x)"]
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
            if m in ("CurrentPractice_RealExisting", "Webster_Optimal", "PSO", "Hybrid_PSO_ABC"):
                ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.7, f"{v:.1f}",
                         ha="center", va="bottom", fontsize=6.3, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontweight="bold")
    ax1.set_ylim(0, 78)
    ax1.set_ylabel("100-Seed OOS Mean Vehicle Delay W_avg (s/veh)")
    ax1.set_title("(a) Mean Intersection Delay OOS across 3 Regimes (L=16s)")
    ax1.legend(loc="upper left", fontsize=7.0, ncol=2, frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    arms = ["EAST\n(3L)", "WEST\n(3L)", "NORTH\n(2L)", "SOUTH\n(2L)"]
    s_ex = [115.1 - 41.32, 115.1 - 30.62, 115.1 - 15.88, 115.1 - 11.28]
    hs = stats_sum["Hybrid_PSO_ABC_hard"]
    hc = hs["mean_cycle_sec"]
    s_hyb = [hc - hs["mean_g_east"], hc - hs["mean_g_west"], hc - hs["mean_g_north"], hc - hs["mean_g_south"]]
    ws = stats_sum["Webster_Optimal_hard"]
    wc = ws["mean_cycle_sec"]
    s_web = [wc - ws["mean_g_east"], wc - ws["mean_g_west"], wc - ws["mean_g_north"], wc - ws["mean_g_south"]]

    xa = np.arange(4)
    bw2 = 0.25
    ax2.bar(xa - bw2, s_ex, bw2, label="Existing 115.1s", color="#B91C1C", alpha=0.85, ec="#0F172A", lw=0.6)
    ax2.bar(xa, s_web, bw2, label=f"Webster {wc:.1f}s", color=C_WEB, alpha=0.85, ec="#0F172A", lw=0.6)
    ax2.bar(xa + bw2, s_hyb, bw2, label=f"Hybrid {hc:.1f}s", color=C_HYB, alpha=0.88, ec="#0F172A", lw=0.6)

    for i, (re, rw, rh) in enumerate(zip(s_ex, s_web, s_hyb)):
        ax2.text(xa[i] - bw2 - 0.02, re + 1.4, f"{re:.1f}", ha="center", va="bottom", fontsize=6.2, fontweight="bold", color="#991B1B")
        ax2.text(xa[i], rw + 1.4, f"{rw:.1f}", ha="center", va="bottom", fontsize=6.2, fontweight="bold", color=C_WEB)
        ax2.text(xa[i] + bw2 + 0.02, rh + 1.4, f"{rh:.1f}", ha="center", va="bottom", fontsize=6.2, fontweight="bold", color="#047857")

    ax2.set_xticks(xa)
    ax2.set_xticklabels(arms, fontweight="bold")
    ax2.set_ylim(0, 122)
    ax2.set_ylabel("Non-Green Wait Span [Red+IG] (s)", fontsize=8.8)
    ax2.set_title("(b) Per-Approach Red Wait Span Under Hard Stress Surge")
    ax2.legend(loc="upper left", fontsize=7.3, frameon=True)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.3)
    plt.savefig(OUT_DIR / "fig8_domain_impact_and_red_time.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig8_domain_impact_and_red_time.png")


def make_fig9_pareto_and_steady_state(v8_ver, v9_ver):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.55), gridspec_kw={"width_ratios": [1.0, 1.28]})

    # Panel (a): Hard-Regime Multi-Weight alpha_eq Pareto Frontier WITH 95% Bootstrap CIs (N=30)
    p3 = v9_ver["part3_alpha_pareto_ci_and_tests"]
    cw = p3["clamped_webster_fixed"]
    alphas = p3["alphas"]

    def extract_series(key):
        ws, w_lo, w_hi, ms, m_lo, m_hi = [], [], [], [], [], []
        for a in alphas:
            d = p3["points"][f"{a:.2f}"][key]
            w, m = d["oos_mean_W"], d["oos_mean_W_max"]
            ws.append(w)
            w_lo.append(max(0.0, w - d["oos_ci95_W"][0]))
            w_hi.append(max(0.0, d["oos_ci95_W"][1] - w))
            ms.append(m)
            m_lo.append(max(0.0, m - d["oos_ci95_W_max"][0]))
            m_hi.append(max(0.0, d["oos_ci95_W_max"][1] - m))
        return ws, [w_lo, w_hi], ms, [m_lo, m_hi]

    w1d_w, w1d_we, w1d_m, w1d_me = extract_series("Webster_1D")
    pso_w, pso_we, pso_m, pso_me = extract_series("PSO_ReRank")
    nm_w,  nm_we,  nm_m,  nm_me  = extract_series("NelderMead_WebWarm")

    ax1.scatter([cw["oos_mean_W"]], [cw["oos_mean_W_max"]], marker="*", s=180, color="#DC2626", ec="black", lw=0.8,
                zorder=7, label=f"Clamped Webster C=120s ({cw['oos_mean_W']:.2f}, {cw['oos_mean_W_max']:.1f})")
    ax1.errorbar(w1d_w, w1d_m, yerr=w1d_me, fmt="-s", color=C_WEB, lw=2.0, ms=5.8, capsize=2.5, elinewidth=0.9,
                 alpha=0.92, label="Webster-1D (100-seed 95% CI)", zorder=5)
    ax1.errorbar(nm_w, nm_m, xerr=nm_we, yerr=nm_me, fmt="--^", color=C_HYB, lw=1.8, ms=5.8, capsize=2.2, elinewidth=0.85,
                 alpha=0.90, label="Nelder–Mead Web-Warm (N=30, 95% CI)", zorder=4)
    ax1.errorbar(pso_w, pso_m, xerr=pso_we, yerr=pso_me, fmt="-o", color=C_PSO, lw=2.0, ms=5.8, capsize=2.2, elinewidth=0.9,
                 alpha=0.95, label="PSO + Top-10 Re-Rank (N=30, 95% CI)", zorder=6)

    ax1.annotate("α=0.0 Web-1D\n(24.02, 61.1)", xy=(w1d_w[0], w1d_m[0]), xytext=(23.15, 55.2),
                 fontsize=6.3, fontweight="bold", color=C_WEB, arrowprops=dict(arrowstyle="->", color=C_WEB, lw=0.85))
    ax1.annotate("α=0.25 (−1.9s W_max,\np=0.0003)", xy=(pso_w[1], pso_m[1]), xytext=(26.35, 63.3),
                 fontsize=6.1, fontweight="bold", color=C_PSO,
                 arrowprops=dict(arrowstyle="->", color=C_PSO, lw=0.85, connectionstyle="arc3,rad=-0.25"))
    ax1.annotate("α=0.5\n(p=0.45)", xy=(pso_w[2], pso_m[2]), xytext=(24.30, 51.3),
                 fontsize=6.2, fontweight="bold", color=C_PSO, arrowprops=dict(arrowstyle="->", color=C_PSO, lw=0.85))
    ax1.annotate("α=1.0\n(−5.2s, p<0.0001)", xy=(pso_w[3], pso_m[3]), xytext=(26.15, 48.0),
                 fontsize=6.1, fontweight="bold", color=C_PSO, arrowprops=dict(arrowstyle="->", color=C_PSO, lw=0.85))
    ax1.annotate("α=2.0 PSO\n(49.8s, −5.4s)", xy=(pso_w[4], pso_m[4]), xytext=(28.85, 53.3),
                 fontsize=6.2, fontweight="bold", color=C_PSO, arrowprops=dict(arrowstyle="->", color=C_PSO, lw=0.85))
    ax1.annotate("Web-1D floor\n(α=2.0: 54.7s)", xy=(w1d_w[4], w1d_m[4]), xytext=(27.85, 58.6),
                 fontsize=6.2, fontweight="bold", color=C_WEB, arrowprops=dict(arrowstyle="->", color=C_WEB, lw=0.85))

    ax1.set_xlim(23.0, 31.1)
    ax1.set_ylim(47.2, 72.5)
    ax1.set_xlabel("100-Seed OOS Mean Delay W_avg (s/veh)")
    ax1.set_ylabel("100-Seed OOS Worst-Arm Wait W_max (s/veh)")
    ax1.set_title("(a) Hard Delay–Equity Frontier With 95% CIs (α_eq ∈ {0..2})", fontsize=8.6)
    ax1.legend(loc="upper right", fontsize=6.1, frameon=True, framealpha=0.95)
    ax1.grid(True, linestyle=":", alpha=0.55)

    # Panel (b): Hard T = 1,800 s (+300 s warm-up, 50 unseen seeds): Transfer vs. 240x2 vs. 600x2 Budget Sensitivity
    tr = v8_ver["exp4_long_horizon_1800s"]["cross_horizon_transfer"]["hard"]
    dr240 = v8_ver["exp4_long_horizon_1800s"]["direct_1800s_opt"]["hard"]["equity_delay"]
    dr600 = v9_ver["part2_hard_1800s_600eval_sensitivity"]["equity_delay"]
    re_h = v9_ver["part1_real_existing_1800s"]["hard"]["RealExisting"]

    labels_b = [
        "Grid 275s\n(96s)",
        "PSO 275s\n(101s)",
        "Clamp\nWeb",
        "Web-1D\n(610s)",
        "NM\n(240×2)",
        "PSO\n(240×2)",
        "Hyb\n(240×2)",
        "Web-1D\n(1220s)",
        "NM\n(600×2)",
        "PSO\n(600×2)",
        "Hyb\n(600×2)",
    ]
    vals_b = [
        tr["ValTest_Grid_275s"]["oos1800_J_eq"],
        tr["PSO_275s_MeanPlan"]["oos1800_J_eq"],
        tr["Webster_Clamped"]["oos1800_J_eq"],
        dr240["Webster_1D_1800s"]["oos_mean_J"],
        dr240["NelderMead_WebWarm_1800s"]["oos_mean_J"],
        dr240["PSO_1800s"]["oos_mean_J"],
        dr240["Hybrid_1800s"]["oos_mean_J"],
        dr600["Webster_1D_1220sims"]["oos_mean_J"],
        dr600["NelderMead_WebWarm_600x2"]["oos_mean_J"],
        dr600["PSO_600x2"]["oos_mean_J"],
        dr600["Hybrid_600x2"]["oos_mean_J"],
    ]
    errs_b = [
        tr["ValTest_Grid_275s"]["oos1800_sd_J"],
        tr["PSO_275s_MeanPlan"]["oos1800_sd_J"],
        tr["Webster_Clamped"]["oos1800_sd_J"],
        dr240["Webster_1D_1800s"]["oos_sd_J"],
        dr240["NelderMead_WebWarm_1800s"]["oos_sd_J"],
        dr240["PSO_1800s"]["oos_sd_J"],
        dr240["Hybrid_1800s"]["oos_sd_J"],
        dr600["Webster_1D_1220sims"]["oos_sd_seed_J"],
        dr600["NelderMead_WebWarm_600x2"]["oos_sd_J"],
        dr600["PSO_600x2"]["oos_sd_J"],
        dr600["Hybrid_600x2"]["oos_sd_J"],
    ]
    # Hatched = deterministic plan (SD_seed); Solid = stochastic N=20 runs (SD_run)
    is_det = [True, True, True, True, False, False, False, True, False, False, False]
    cols_b = [
        "#DC2626", "#94A3B8", "#64748B",
        C_WEB, C_HYB, C_PSO, "#D97706",
        C_WEB, C_HYB, C_PSO, "#D97706",
    ]
    xb = np.arange(len(labels_b))
    bars = ax2.bar(xb, vals_b, width=0.66, yerr=errs_b, capsize=2.5, error_kw=dict(lw=0.85),
                   color=cols_b, ec="#0F172A", lw=0.6)
    for bar, det in zip(bars, is_det):
        if det:
            bar.set_hatch("///")
            bar.set_edgecolor("#1E293B")

    ax2.axvline(2.5, color="#0F172A", ls="--", lw=1.0, alpha=0.65)
    ax2.axvline(6.5, color="#0F172A", ls="--", lw=1.0, alpha=0.65)
    ax2.text(1.0, 134.5, "275s Transfer\n(SD_seed)", ha="center", va="top", fontsize=6.2, fontweight="bold", color="#475569")
    ax2.text(4.5, 134.5, "Direct 240×2\n(0.86M eval-s)", ha="center", va="top", fontsize=6.2, fontweight="bold", color="#B45309")
    ax2.text(8.5, 134.5, "Direct 600×2\n(2.16M eval-s)", ha="center", va="top", fontsize=6.2, fontweight="bold", color="#1D4ED8")

    # Callout for off-scale RealExisting (220.5 s) and restored TOST equivalence at 600x2
    ax2.text(8.45, 112.5,
             f"Off-scale Field RealExisting (115.1s):\n220.5 ± 28.7s (−73.0% vs Web-1D)\n"
             f"600×2 Hyb vs PSO: +0.14% (p_TOST=0.0028)",
             ha="center", va="top", fontsize=5.6, fontweight="bold", color="#0F172A",
             bbox=dict(boxstyle="round,pad=0.30", fc="#F8FAFC", ec="#64748B", lw=0.8))

    for bar, v, e in zip(bars, vals_b, errs_b):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + e + 1.4, f"{v:.1f}",
                 ha="center", va="bottom", fontsize=6.0, fontweight="bold")
    ax2.set_xticks(xb)
    ax2.set_xticklabels(labels_b, fontsize=5.8, fontweight="bold")
    ax2.set_ylim(0, 140)
    ax2.set_ylabel("50-Seed Steady-State J_eq at T=1,800 s (s)")
    ax2.set_title("(b) Hard Steady-State T=1,800 s & Budget Sensitivity (Hatched=SD_seed; Solid=SD_run)", fontsize=8.3)
    ax2.grid(axis="y", linestyle=":", alpha=0.55)

    plt.tight_layout(w_pad=1.15)
    plt.savefig(OUT_DIR / "fig9_pareto_and_steady_state.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig9_pareto_and_steady_state.png")


if __name__ == "__main__":
    drone, calib, cv_rep, conv, exp_rows, wait_rows, stats_sum, wait_stats, grid_ref, sens, regime_map, r1_r5, overfit, v8_ver, v9_ver = load_data()
    make_fig1_framework()
    make_fig2_drone_roi_tracking(cv_rep)
    make_fig3_signal_and_volume(drone)
    make_fig4_calibration(calib)
    make_fig5_convergence(conv, stats_sum)
    make_fig6_boxplots(exp_rows, wait_rows, stats_sum, wait_stats, grid_ref)
    make_fig7_ablation_and_sensitivity(exp_rows, sens, r1_r5, regime_map, overfit, grid_ref)
    make_fig8_domain_impact(stats_sum)
    make_fig9_pareto_and_steady_state(v8_ver, v9_ver)
    print(f"\n[SUCCESS] Generated all 9 updated English v9 JUTI figures in {OUT_DIR}")
