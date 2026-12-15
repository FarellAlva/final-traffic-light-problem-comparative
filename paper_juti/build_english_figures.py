"""
build_english_figures.py
Generates 8 crisp, 300-DPI, 100%-English publication-grade figures in paper_juti/figures/ (v4):
  1. fig1_research_framework.png         - End-to-end UAV -> CV Audit -> Morning-Only MKJI -> Dual-Objective Bench & TOST workflow
  2. fig2_drone_roi_and_tracking.png     - Orthogonal ROI geometry & live hybrid tracker frame (Unseen-12 4W F1=0.981, Crossings=95.0%)
  3. fig3_signal_phase_and_volume.png    - Inferred stop-line discharge waves (C=115.1s) & asymmetric demand regimes
  4. fig4_calibration_and_holdout.png    - Cross-session MKJI calibration (Morning->Blind Midday): Q_delayed, independent W_paired, & sat flows
  5. fig5_convergence_all_levels.png     - Mean +/- SD convergence over 600 R=5 CRN evals across Easy/Medium/Hard (N=50)
  6. fig6_boxplot_complexities.png       - Dual-Objective (J_eq & Webster-aligned W_avg) OOS-100 distributions vs Webster & Val->Test Grid
  7. fig7_ablation_and_sensitivity.png   - (a) R=1 vs R=5 CRN + Unconfounded Ablations & (b) Sensitivity to Lost Time L & G_min (fixed bounds!)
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
    r1_r5 = json.loads((BASE / "results" / "r1_vs_r5_ablation.json").read_text(encoding="utf-8"))
    with open(BASE / "results" / "comparative_experiments.csv", encoding="utf-8") as f:
        exp_rows = list(csv.DictReader(f))
    with open(BASE / "results" / "comparative_wait_only.csv", encoding="utf-8") as f:
        wait_rows = list(csv.DictReader(f))
    return drone, calib, cv_rep, conv, exp_rows, wait_rows, stats_sum, wait_stats, grid_ref, sens, r1_r5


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
             "ORB+RANSAC + YOLO11m-OBB\nUnseen-12 4W F1=0.981 (Post-NMS)\nBG-Res Moto (Static F1=0.886)\nMoving Crossings: 57/60 (95%)\nByteTrack Gap Rate: 1.1%-1.6%",
             "#F8FAFC", "#0F766E", "#0F766E")
    draw_box(xs[2], y_top, w, h, "3. Per-Arm MKJI Calibration",
             "S_d = 600 We_d F_calib / PCU\nF_calib=0.613 fitted Morning only\nLTOR (N=77%, E=14%), L=16.0 s\nBlind Midday Sat MAPE = 14.6%\nBlind WEST Q_del Error = 7.9%",
             "#F8FAFC", "#B45309", "#B45309")
    draw_box(xs[3], y_top, w, h, "4. Dual-Objective Regimes",
             "Easy: Midday (3,220 veh/h)\nMedium: Morning (3,812 veh/h)\nHard: Parametric 1.35x + C<=120s\nJ_eq = W_avg + 0.5 W_max & W_avg\nVal->Test Leakage-Free Grid",
             "#F8FAFC", "#7C3AED", "#7C3AED")

    for i in range(3):
        arrow(xs[i] + w + 0.08, y_top + h / 2, xs[i + 1] - 0.08, y_top + h / 2)

    ax.plot([xs[3] + w / 2, xs[3] + w / 2, 5.30], [y_top - 0.08, 2.02, 2.02],
            color="#334155", lw=1.3, zorder=5)

    y_bot = 0.14
    hb = 1.65
    draw_box(0.16, y_bot, 3.30, hb, "5. Unconfounded Metaheuristics",
             "Matched Clerc-Kennedy (w=0.7298, c=1.49618)\nPSO, ABC (SN=15), DE/rand/1/bin, GA (SBX+Poly)\nHybrid PSO-ABC: PSO + 50% Bee + Scout\nSame T=275s, dt=0.5s, R=5 CRN x 600 Evals\nAnalytical Constrained Webster (L=16s)",
             "#ECFDF5", "#059669", "#059669")
    draw_box(3.78, y_bot, 3.05, hb, "6. N=50 Paired Matrix & Ablations",
             "900 Main J_eq + 200 M/H Ablations (N=50)\n750 Single-Obj W_avg Runs (vs Webster)\n180 R=1 vs R=5 CRN Overfitting Runs\nStrict 100-Seed OOS Test Set (5000..5099)\n+ 36-Cell Sensitivity (G_min, L, sat_scale)",
             "#FEF3C7", "#D97706", "#D97706")
    draw_box(7.15, y_bot, 3.24, hb, "7. TOST & Diagnostic Audit",
             "k=5 Friedman (Excl. RandomSearch) + Holm\nWilcoxon + Paired TOST (+/-1.0s) + HL CI95\nPSO, Hybrid, DE, Webster: Equiv (+/-1.0s)\nHybrid Phase 2/3 adds zero OOS gain\nAll Beat Existing Field Delay -34% to -43%",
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
    ax2.set_title("(b) Directional Asymmetry & Stress Multiplier (Y=0.50->0.80)")
    ax2.legend(loc="upper right", fontsize=7.3, frameon=True, framealpha=0.95)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.4)
    plt.savefig(OUT_DIR / "fig3_signal_phase_and_volume.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig3_signal_phase_and_volume.png")


def make_fig4_calibration(calib):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.0))
    cats = ["Morning 11:00\nEAST (Calib)", "Morning 11:00\nWEST (Calib)", "Midday 12:00\nEAST (Blind)", "Midday 12:00\nWEST (Blind)"]
    s1 = calib["sessions"]["pagi_1100"]["full_session_50_seeds"]
    s2 = calib["sessions"]["siang_1200"]["full_session_50_seeds"]

    q_del = [s1["EAST"]["Q_delayed_veh"], s1["WEST"]["Q_delayed_veh"], s2["EAST"]["Q_delayed_veh"], s2["WEST"]["Q_delayed_veh"]]
    q_cc  = [s1["EAST"]["Q_delayed_closed_cycle_veh"], s1["WEST"]["Q_delayed_closed_cycle_veh"],
             s2["EAST"]["Q_delayed_closed_cycle_veh"], s2["WEST"]["Q_delayed_closed_cycle_veh"]]
    q_sim = [s1["EAST"]["sim_Q_unif_sess"], s1["WEST"]["sim_Q_unif_sess"], s2["EAST"]["sim_Q_unif_sess"], s2["WEST"]["sim_Q_unif_sess"]]
    q_fov = [s1["EAST"]["sim_Q_unif_sess_fov_capped"], s1["WEST"]["sim_Q_unif_sess_fov_capped"],
             s2["EAST"]["sim_Q_unif_sess_fov_capped"], s2["WEST"]["sim_Q_unif_sess_fov_capped"]]

    w_pair = [s1["EAST"]["W_paired_sec"], s1["WEST"]["W_paired_sec"], s2["EAST"]["W_paired_sec"], s2["WEST"]["W_paired_sec"]]
    w_sim  = [s1["EAST"]["sim_W_unif_sess"], s1["WEST"]["sim_W_unif_sess"], s2["EAST"]["sim_W_unif_sess"], s2["WEST"]["sim_W_unif_sess"]]
    w_rp   = [s1["EAST"]["sim_W_platoon_morningRp"], s1["WEST"]["sim_W_platoon_morningRp"],
              s2["EAST"]["sim_W_platoon_morningRp"], s2["WEST"]["sim_W_platoon_morningRp"]]

    x = np.arange(len(cats))
    bw = 0.25

    b1 = ax1.bar(x - bw, q_del, bw, label="Field Delayed Q_delayed (Full)", color="#1E293B", ec="black", lw=0.6)
    b2 = ax1.bar(x, q_cc, bw, label="Field Closed-Cycle Q_del_cc", color="#64748B", ec="black", lw=0.6)
    b3 = ax1.bar(x + bw, q_sim, bw, label="MKJI Sim Q_sim (F_calib=0.613)", color="#0284C7", ec="black", lw=0.6)
    for bars in (b1, b2, b3):
        for bar in bars:
            v = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.35, f"{v:.1f}", ha="center", va="bottom", fontsize=6.9, fontweight="bold")
    ax1.axvline(1.5, color="#94A3B8", ls="--", lw=1.0)
    ax1.annotate("Blind Midday WEST\n7.9% Err (5.86 vs 5.43)", xy=(3 + bw, 5.86), xytext=(2.42, 13.8),
                 fontsize=6.8, fontweight="bold", color="#0369A1", arrowprops=dict(arrowstyle="->", color="#0369A1", lw=1.0))
    ax1.set_xticks(x)
    ax1.set_xticklabels(cats, fontweight="bold", fontsize=7.6)
    ax1.set_ylim(0, 22.5)
    ax1.set_ylabel("Standing Delayed Queue (veh)")
    ax1.set_title("(a) Point-Queue Validation vs. Q_delayed (L=16s, LTOR_N=77%)")
    ax1.legend(loc="upper right", fontsize=6.9, frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)

    b4 = ax2.bar(x - bw, w_pair, bw, label="Drone Paired Trajectory W_paired", color="#1E293B", ec="black", lw=0.6)
    b5 = ax2.bar(x, w_sim, bw, label="Sim Unif Poisson W_sim", color="#059669", ec="black", lw=0.6)
    b6 = ax2.bar(x + bw, w_rp, bw, label="Sim w/ Frozen Morning Platoon Rp", color="#10B981", ec="black", lw=0.6)
    for bars in (b4, b5, b6):
        for bar in bars:
            v = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.8, f"{v:.1f}s", ha="center", va="bottom", fontsize=6.8, fontweight="bold")
    ax2.axvline(1.5, color="#94A3B8", ls="--", lw=1.0)
    sat_mape = calib["cross_session_validation"]["morning_to_midday_forward"]["blind_midday_sat_EW_MAPE_pct"]
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontweight="bold", fontsize=7.6)
    ax2.set_ylim(0, 52.0)
    ax2.set_ylabel("Mean Approach Delay (s/veh)")
    ax2.set_title(f"(b) Independent Trajectory Delay W_paired (Blind Sat MAPE = {sat_mape}%)")
    ax2.legend(loc="upper right", fontsize=6.9, frameon=True)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    plt.tight_layout(w_pad=1.5)
    plt.savefig(OUT_DIR / "fig4_calibration_and_holdout.png", bbox_inches="tight", facecolor="white")
    plt.close()
    print("[OK] fig4_calibration_and_holdout.png")


def make_fig5_convergence(conv, stats_sum):
    fig, axes = plt.subplots(1, 3, figsize=(11.6, 3.7))
    configs = [
        ("easy", "(a) Easy: Midday 12:00 Real (Y=0.50)", None),
        ("medium", "(b) Medium: Morning 11:00 Real (Y=0.59)", None),
        ("hard", "(c) Hard: Parametric 1.35x (Y=0.80, C<=120s)", None),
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

    ax2.annotate("Hard Clamped Webster (29.97s)\nSwarm Beats by -0.45 s (p<0.0001)",
                 xy=(2.0, wait_stats["Webster_Optimal_hard"]["oos_mean_cost"]),
                 xytext=(0.35, 34.5), fontsize=7.0, fontweight="bold", color=C_WEB,
                 arrowprops=dict(arrowstyle="->", color=C_WEB, lw=1.0))
    ax2.set_ylim(17.5, 42.0)

    handles = [patches.Patch(facecolor=col, edgecolor=col, alpha=0.7, label=lbl) for _, col, lbl in methods] + [
        plt.Line2D([0], [0], color=C_WEB, lw=1.7, ls="--", label="Webster Optimal"),
        plt.Line2D([0], [0], color="#16A34A", lw=1.7, ls=":", label="Val->Test Grid Best"),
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


def make_fig7_ablation_and_sensitivity(exp_rows, sens, r1_r5):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.1), gridspec_kw={"width_ratios": [1.05, 1.25]})

    # Panel (a): Component Ablations (PSO, Hybrid, NoScout, NoBee) + R=1 vs R=5 CRN Generalization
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
            vals, positions=[i], widths=0.50, patch_artist=True,
            showmeans=True, meanline=True,
            meanprops=dict(color="#1D4ED8", ls="--", lw=1.2),
            medianprops=dict(color="#0F172A", lw=1.6),
            boxprops=dict(facecolor=col, edgecolor=col, alpha=0.65),
            whiskerprops=dict(color=col), capprops=dict(color=col),
            flierprops=dict(marker="o", markersize=3.0, markerfacecolor=col),
        )
    ax1.axvline(3.5, color="#94A3B8", ls="--", lw=1.1)
    # Annotate R=1 -> R=5 overfitting suppression
    m_gain = r1_r5["medium"]["Hybrid_PSO_ABC"]["oos_gain_R5_minus_R1"]
    h_gain = r1_r5["hard"]["Hybrid_PSO_ABC"]["oos_gain_R5_minus_R1"]
    ax1.text(0.5, 0.97, f"R=5 CRN vs R=1 Gain: Med {m_gain:+.2f}s | Hard {h_gain:+.2f}s\nAll Ablation Shifts Within +/-1.0s TOST (p<0.0001)",
             transform=ax1.transAxes, ha="center", va="top", fontsize=6.9, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.3", fc="#FEF3C7", ec="#D97706", alpha=0.92))
    ax1.set_xticks(range(len(groups)))
    ax1.set_xticklabels([g[3] for g in groups], fontsize=7.4, fontweight="bold")
    ax1.set_ylim(38.5, 68.0)
    ax1.set_ylabel("100-Seed Out-of-Sample J_eq [s]")
    ax1.set_title("(a) Unconfounded Component Ablations (TOST +/-1.0s Equiv)")
    ax1.grid(axis="y", linestyle=":", alpha=0.55)

    # Panel (b): Fixed G_min Sensitivity (Hard & Medium) cleanly showing active lower-bound sensitivity
    g_hard = [r for r in sens if r["complexity"] == "hard" and r["param_group"] == "G_min_sec"]
    g_med = [r for r in sens if r["complexity"] == "medium" and r["param_group"] == "G_min_sec"]
    x = np.arange(len(g_hard))
    xlabs = [f"G_min={r['param_value']}s" for r in g_hard]

    for arr, prefix, mk, ls_base in [(g_med, "Med", "o", "--"), (g_hard, "Hard", "s", "-")]:
        ax2.plot(x, [float(r["Webster_oos50_J"]) for r in arr], color=C_WEB, marker=mk, lw=1.8, ls=":", label=f"Webster ({prefix})")
        ax2.plot(x, [float(r["PSO_oos50_mean"]) for r in arr], color=C_PSO, marker=mk, lw=1.8, ls=ls_base, label=f"PSO ({prefix})")
        ax2.plot(x, [float(r["Hybrid_oos50_mean"]) for r in arr], color=C_HYB, marker=mk, lw=1.8, ls=ls_base, label=f"Hybrid ({prefix})")

    ax2.axvline(1, color="#DC2626", ls="--", lw=1.0, alpha=0.6)
    ax2.annotate("Baseline G_min=10s\n(Pedestrian Clearance)", xy=(1.0, 58.3), xytext=(1.22, 83.0),
                 fontsize=6.9, color="#B91C1C", fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color="#B91C1C", lw=1.0))
    ax2.set_xticks(x)
    ax2.set_xticklabels(xlabs, fontsize=8.0, fontweight="bold")
    ax2.set_ylabel("50-Seed OOS J_eq [s]")
    ax2.set_title("(b) Sensitivity to Minimum Green G_min (Active Optimizer Bounds)")
    ax2.legend(loc="upper left", ncol=2, fontsize=6.8, frameon=True)
    ax2.grid(True, linestyle=":", alpha=0.55)

    plt.tight_layout(w_pad=1.3)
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
                ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.8, f"{v:.1f}",
                         ha="center", va="bottom", fontsize=6.3, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontweight="bold")
    ax1.set_ylim(0, 92)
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
        ax2.text(xa[i] - bw2, re + 1.2, f"{re:.1f}", ha="center", va="bottom", fontsize=6.7, fontweight="bold", color="#991B1B")
        ax2.text(xa[i], rw + 1.2, f"{rw:.1f}", ha="center", va="bottom", fontsize=6.7, fontweight="bold", color=C_WEB)
        ax2.text(xa[i] + bw2, rh + 1.2, f"{rh:.1f}", ha="center", va="bottom", fontsize=6.7, fontweight="bold", color="#047857")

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


if __name__ == "__main__":
    drone, calib, cv_rep, conv, exp_rows, wait_rows, stats_sum, wait_stats, grid_ref, sens, r1_r5 = load_data()
    make_fig1_framework()
    make_fig2_drone_roi_tracking(cv_rep)
    make_fig3_signal_and_volume(drone)
    make_fig4_calibration(calib)
    make_fig5_convergence(conv, stats_sum)
    make_fig6_boxplots(exp_rows, wait_rows, stats_sum, wait_stats, grid_ref)
    make_fig7_ablation_and_sensitivity(exp_rows, sens, r1_r5)
    make_fig8_domain_impact(stats_sum)
    print(f"\n[SUCCESS] Generated all 8 updated English v4 JUTI figures in {OUT_DIR}")
