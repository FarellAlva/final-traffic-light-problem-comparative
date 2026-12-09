"""
07_render_signal_timer_video.py
Renders a dedicated, crystal-clear visual audit video (`signal_red_timer_audit_pagi.mp4`, <12 MB)
and summary charts demonstrating EXACT measured RED / GREEN / YELLOW light durations per arm
on the real 4K drone footage (Pagi 11:00 WIB: 2 complete 115.0s cycles, 00:00 -> 03:50).

Empirical Phase Schedule Locked Directly to Observed Stop-Line Discharge Waves:
  Cycle Length C = 115.0s (Sequence: EAST -> WEST -> NORTH -> SOUTH)
    - EAST  (3L Arterial)  : Green = 41.0s | Yellow = 3.0s | RED =  71.0s
    - WEST  (3L Arterial)  : Green = 30.0s | Yellow = 3.0s | RED =  82.0s
    - NORTH (2L Collector) : Green = 20.0s | Yellow = 3.0s | RED =  92.0s
    - SOUTH (2L Collector) : Green = 12.0s | Yellow = 3.0s | RED = 100.0s
"""

import os
import csv
import json
import time
import subprocess
from collections import defaultdict
import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
BASELINE_DIR = os.path.dirname(CODE_DIR)
PROJECT_ROOT = os.path.dirname(BASELINE_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUT_DIR = os.path.join(BASELINE_DIR, "video_processed")
DIAG_DIR = os.path.join(CODE_DIR, "diagnostics")
ROI_CFG_PATH = os.path.join(CODE_DIR, "roi_config.json")
VIDEO_PATH = os.path.join(BASELINE_DIR, "video_drone_real", "DJI_20261205121034_0028_D.MP4")

# Empirically locked phase timeline (seconds within 115.0s cycle, verified against drone discharge waves!)
CYCLE_SEC = 115.0
YELLOW_SEC = 3.0
PHASE_SPECS = [
    # (arm, green_start, green_end, yellow_end, green_dur, red_dur)
    ("EAST",   0.0,  41.0,  44.0, 41.0,  71.0),
    ("WEST",  44.0,  74.0,  77.0, 30.0,  82.0),
    ("NORTH", 77.0,  97.0, 100.0, 20.0,  92.0),
    ("SOUTH",100.0, 112.0, 115.0, 12.0, 100.0),
]
ARM_SPECS = {p[0]: p for p in PHASE_SPECS}

# Clean badge positions (in 1280x720 coordinates) right next to each arm's Zebra Crossing
BADGE_POS = {
    "NORTH": (762, 62),    # Right of North stop-line
    "EAST":  (875, 495),   # Below East queue / stop-line
    "SOUTH": (305, 585),   # Left of South stop-line
    "WEST":  (185, 165),   # Above West stop-line
}


def get_arm_signal_state(t_rel: float, arm: str):
    """
    Returns (state, elapsed_in_state, total_state_dur, completed_red_cycles)
    for arm at relative time t_rel (seconds from 00:00).
    """
    _, g0, g1, y1, g_dur, r_dur = ARM_SPECS[arm]
    tc = t_rel % CYCLE_SEC
    if g0 <= tc < g1:
        return "GREEN", tc - g0, g_dur
    elif g1 <= tc < y1:
        return "YELLOW", tc - g1, YELLOW_SEC
    else:
        # Elapsed seconds since this arm turned RED (at y1 mod CYCLE_SEC)
        if tc >= y1:
            red_elapsed = tc - y1
        else:
            red_elapsed = (CYCLE_SEC - y1) + tc
        # During Cycle 0 before the arm's first green, red_elapsed reflects pre-existing cycle phase
        return "RED", red_elapsed, r_dur


def load_queue_per_sec_pagi():
    """Loads per-second stopped vehicle queue counts per arm from drone_real_bins_30s or tracks."""
    # Compute lightweight per-second visible/active queue from tracks CSV
    with open(ROI_CFG_PATH, "r", encoding="utf-8") as f:
        roi_cfg = json.load(f)
    q_polys = roi_cfg["queue_polygons"]

    def pt_in_poly(x, y, poly):
        inside = False
        n = len(poly)
        j = n - 1
        for i in range(n):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-12) + xi):
                inside = not inside
            j = i
        return inside

    csv_path = os.path.join(DATA_DIR, "drone_tracks_pagi_1100.csv")
    by_sec_arm = {arm: defaultdict(set) for arm in ARM_SPECS}
    with open(csv_path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            sec = int(float(r["time_rel_sec"]))
            cx, cy = float(r["cx"]), float(r["cy"])
            tid = int(r["track_id"])
            for arm, poly in q_polys.items():
                if pt_in_poly(cx, cy, poly):
                    by_sec_arm[arm][sec].add(tid)
                    break
    return {arm: {s: len(tids) for s, tids in by_sec_arm[arm].items()} for arm in ARM_SPECS}


def draw_signal_badge(img, arm, state, elapsed, total_dur, q_cnt):
    """Draws a crisp traffic-signal pill badge with live timer & progress bar right beside each arm."""
    x, y = BADGE_POS[arm]
    bw, bh = 215, 76

    if state == "GREEN":
        bg_col = (18, 52, 28)
        border_col = (60, 255, 110)
        dot_col = (60, 255, 110)
        txt_col = (150, 255, 180)
        label = f"HIJAU: {elapsed:4.1f}s / {total_dur:.0f}s"
    elif state == "YELLOW":
        bg_col = (55, 42, 12)
        border_col = (40, 220, 255)
        dot_col = (40, 220, 255)
        txt_col = (140, 235, 255)
        label = f"KUNING: {elapsed:3.1f}s / {total_dur:.0f}s"
    else:
        bg_col = (48, 16, 20)
        border_col = (70, 70, 255)
        dot_col = (60, 60, 255)
        txt_col = (160, 175, 255)
        label = f"MERAH: {elapsed:4.1f}s / {total_dur:.0f}s"

    # Semi-transparent dark card
    overlay = img.copy()
    cv2.rectangle(overlay, (x, y), (x + bw, y + bh), bg_col, -1)
    cv2.addWeighted(overlay, 0.84, img, 0.16, 0, img)
    cv2.rectangle(img, (x, y), (x + bw, y + bh), border_col, 2)

    # Traffic light circle + Arm Name
    cv2.circle(img, (x + 18, y + 20), 8, dot_col, -1)
    cv2.putText(img, f"{arm}  (Antre: {q_cnt})", (x + 33, y + 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, (245, 248, 255), 2)

    # Live Stopwatch text
    cv2.putText(img, label, (x + 12, y + 50),
                cv2.FONT_HERSHEY_SIMPLEX, 0.54, txt_col, 2)

    # Progress bar along bottom of badge
    frac = min(1.0, max(0.0, elapsed / max(1.0, total_dur)))
    bar_x1, bar_x2 = x + 10, x + bw - 10
    bar_y1, bar_y2 = y + 60, y + 68
    cv2.rectangle(img, (bar_x1, bar_y1), (bar_x2, bar_y2), (35, 40, 55), -1)
    fill_x = int(bar_x1 + (bar_x2 - bar_x1) * frac)
    cv2.rectangle(img, (bar_x1, bar_y1), (fill_x, bar_y2), border_col, -1)


def plot_red_green_breakdown(out_path):
    """Creates a clean 300 DPI chart comparing Existing Real Red/Green durations vs Hybrid Optimal."""
    arms = ["EAST\n(3L Arteri)", "WEST\n(3L Arteri)", "NORTH\n(2L Kolektor)", "SOUTH\n(2L Kolektor)"]
    # Real existing (C=115.0s)
    g_exist = np.array([41.0, 30.0, 20.0, 12.0])
    y_exist = np.array([3.0, 3.0, 3.0, 3.0])
    r_exist = np.array([71.0, 82.0, 92.0, 100.0])

    # Optimal Hybrid PSO-ABC on Medium (Real Pagi 11:00, C=63.1s: [N=10.3, E=20.8, S=10.0, W=10.0])
    g_opt = np.array([20.8, 10.0, 10.3, 10.0])
    y_opt = np.array([3.0, 3.0, 3.0, 3.0])
    r_opt = 63.1 - g_opt - y_opt  # [39.3, 50.1, 49.8, 50.1]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8), dpi=300, sharey=True)
    y_pos = np.arange(len(arms))
    h = 0.55

    # Panel 1: Real Existing Field Controller (C=115.0s)
    ax1.barh(y_pos, g_exist, h, color="#16A34A", edgecolor="black", lw=0.6, label="Hijau (Green)")
    ax1.barh(y_pos, y_exist, h, left=g_exist, color="#FACC15", edgecolor="black", lw=0.6, label="Kuning (3s)")
    ax1.barh(y_pos, r_exist, h, left=g_exist + y_exist, color="#DC2626", edgecolor="black", lw=0.6, label="Merah (Red)")
    for i in range(len(arms)):
        ax1.text(g_exist[i] / 2, i, f"{g_exist[i]:.0f}s", ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
        ax1.text(g_exist[i] + y_exist[i] + r_exist[i] / 2, i, f"MERAH: {r_exist[i]:.0f}s", ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(arms, fontsize=9.5, fontweight="bold")
    ax1.invert_yaxis()
    ax1.set_xlim(0, 122)
    ax1.set_xlabel("Durasi dalam 1 Siklus (detik)", fontsize=9.5, fontweight="bold")
    ax1.set_title("(a) Lampu Eksisting Riil Video Drone (Siklus C = 115.0s)", fontsize=10.5, fontweight="bold", color="#991B1B")
    ax1.legend(loc="lower right", fontsize=8)
    ax1.grid(axis="x", linestyle=":", alpha=0.5)

    # Panel 2: Hybrid PSO-ABC Optimal (Pagi 11:00, C=63.1s)
    ax2.barh(y_pos, g_opt, h, color="#16A34A", edgecolor="black", lw=0.6, label="Hijau (Green)")
    ax2.barh(y_pos, y_opt, h, left=g_opt, color="#FACC15", edgecolor="black", lw=0.6, label="Kuning (3s)")
    ax2.barh(y_pos, r_opt, h, left=g_opt + y_opt, color="#DC2626", edgecolor="black", lw=0.6, label="Merah (Red)")
    for i in range(len(arms)):
        ax2.text(g_opt[i] / 2, i, f"{g_opt[i]:.1f}s", ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
        ax2.text(g_opt[i] + y_opt[i] + r_opt[i] / 2, i, f"MERAH: {r_opt[i]:.1f}s", ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
        # Reduction annotation
        red_drop = r_exist[i] - r_opt[i]
        ax2.text(65.5, i, f"(-{red_drop:.0f}s merah!)", ha="left", va="center", color="#059669", fontsize=8.5, fontweight="bold")
    ax2.set_xlim(0, 122)
    ax2.set_xlabel("Durasi dalam 1 Siklus (detik)", fontsize=9.5, fontweight="bold")
    ax2.set_title("(b) Rekomendasi Hybrid PSO-ABC (Siklus C = 63.1s)", fontsize=10.5, fontweight="bold", color="#065F46")
    ax2.legend(loc="lower right", fontsize=8)
    ax2.grid(axis="x", linestyle=":", alpha=0.5)

    plt.suptitle("Audit Durasi Lampu Merah & Hijau per Lengan: Kondisi Riil Drone vs Hasil Optimasi Hybrid PSO-ABC",
                 fontsize=11.5, fontweight="bold", color="#1B365D", y=1.01)
    plt.tight_layout()
    plt.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"[07] Saved Red/Green breakdown chart: {out_path}")


def main():
    t0_wall = time.perf_counter()
    with open(ROI_CFG_PATH, "r", encoding="utf-8") as f:
        roi_cfg = json.load(f)

    # First create the crisp Red/Green comparison chart
    plot_red_green_breakdown(os.path.join(OUT_DIR, "signal_red_green_breakdown.png"))

    # Load queue counts per second for Pagi 11:00
    q_by_arm = load_queue_per_sec_pagi()

    # Render 2 complete 115s cycles (00:00 -> 03:50 = 230 real seconds) from raw video
    # Sample at 6 FPS (stride = 10), write at 24 FPS (4x playback -> 57.5s smooth video!)
    # Note: Using ORB stabilization every 15 steps so lines stay locked!
    master_1080 = cv2.imread(os.path.join(DIAG_DIR, "master_ref_1080.jpg"))
    master_gray_small = cv2.resize(cv2.cvtColor(master_1080, cv2.COLOR_BGR2GRAY), (640, 360))
    orb = cv2.ORB_create(nfeatures=1000)
    mkp, mdes = orb.detectAndCompute(master_gray_small, None)

    cap = cv2.VideoCapture(VIDEO_PATH)
    fps = cap.get(cv2.CAP_PROP_FPS)
    stride = 10  # ~6 real steps/sec
    max_sec = 230.0  # 2 complete cycles (00:00 -> 03:50)
    end_f = int(max_sec * fps)

    out_w, out_h = 1280, 720
    scale_x, scale_y = out_w / 1920.0, out_h / 1080.0
    tmp_mp4 = os.path.join(OUT_DIR, "_tmp_signal_timer.mp4")
    final_mp4 = os.path.join(OUT_DIR, "signal_red_timer_audit_pagi.mp4")
    writer = cv2.VideoWriter(tmp_mp4, cv2.VideoWriter_fourcc(*"mp4v"), 24.0, (out_w, out_h))

    M_cur = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
    snap_saved = False
    cur_f = 0
    step = 0

    print(f"[07] Rendering 2 full cycles (00:00 -> 03:50, 230s @ 4x = 57.5s clip) of live Red/Green signal timers...")
    while cur_f <= end_f:
        ok = cap.grab()
        if not ok:
            break
        if cur_f % stride != 0:
            cur_f += 1
            continue
        ok, frm_4k = cap.retrieve()
        if not ok:
            break

        t_rel = cur_f / fps
        frm_720 = cv2.resize(frm_4k, (out_w, out_h), interpolation=cv2.INTER_AREA)

        # Lightweight alignment every 15 steps (~2.5s)
        if step % 15 == 0:
            cur_small = cv2.resize(cv2.cvtColor(frm_720, cv2.COLOR_BGR2GRAY), (640, 360))
            kp2, des2 = orb.detectAndCompute(cur_small, None)
            if des2 is not None and len(kp2) >= 20:
                bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
                matches = sorted(bf.match(mdes, des2), key=lambda m: m.distance)[:250]
                if len(matches) >= 15:
                    src_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
                    dst_pts = np.float32([mkp[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
                    M, inl = cv2.estimateAffinePartial2D(src_pts, dst_pts, method=cv2.RANSAC, ransacReprojThreshold=3.0)
                    if M is not None and inl is not None and np.sum(inl) >= 12:
                        M_cur = M.copy().astype(np.float32)
                        M_cur[0, 2] *= 2.0
                        M_cur[1, 2] *= 2.0

        vis = cv2.warpAffine(frm_720, M_cur, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        sec_int = int(t_rel)
        arm_states = {}
        for arm in ["EAST", "WEST", "NORTH", "SOUTH"]:
            st, el, tot = get_arm_signal_state(t_rel, arm)
            q_cnt = q_by_arm[arm].get(sec_int, 0)
            arm_states[arm] = (st, el, tot, q_cnt)

            # Draw glowing stop-line bar right on each Zebra Crossing!
            linfo = roi_cfg["stop_lines_in"][arm]
            p1 = (int(linfo["p1"][0] * scale_x), int(linfo["p1"][1] * scale_y))
            p2 = (int(linfo["p2"][0] * scale_x), int(linfo["p2"][1] * scale_y))
            lcol = (60, 255, 110) if st == "GREEN" else ((40, 220, 255) if st == "YELLOW" else (55, 55, 255))
            cv2.line(vis, p1, p2, (0, 0, 0), 9)
            cv2.line(vis, p1, p2, lcol, 5)

            # Draw live badge next to each arm
            draw_signal_badge(vis, arm, st, el, tot, q_cnt)

        # ── Top-Left Master Signal Audit HUD ─────────────────────────────────
        hud_x, hud_y, hud_w, hud_h = 14, 12, 428, 152
        ov = vis.copy()
        cv2.rectangle(ov, (hud_x, hud_y), (hud_x + hud_w, hud_y + hud_h), (12, 16, 28), -1)
        cv2.addWeighted(ov, 0.86, vis, 0.14, 0, vis)
        cv2.rectangle(vis, (hud_x, hud_y), (hud_x + hud_w, hud_y + hud_h), (0, 212, 255), 2)

        cyc_num = int(t_rel // CYCLE_SEC) + 1
        mm, ss = int(t_rel // 60), int(t_rel % 60)
        cv2.putText(vis, f"AUDIT LAMPU MERAH/HIJAU DRONE | t={mm:02d}:{ss:02d} (Cyc #{cyc_num})",
                    (hud_x + 10, hud_y + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 220, 255), 2)
        cv2.putText(vis, "Playback 4x | Timer Detik Riil (Siklus C = 115.0s)",
                    (hud_x + 10, hud_y + 44), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (170, 190, 215), 1)
        cv2.line(vis, (hud_x + 8, hud_y + 52), (hud_x + hud_w - 8, hud_y + 52), (60, 80, 110), 1)

        row_y = hud_y + 72
        for arm in ["EAST", "WEST", "NORTH", "SOUTH"]:
            st, el, tot, q_cnt = arm_states[arm]
            _, _, _, _, g_dur, r_dur = ARM_SPECS[arm]
            col = (80, 255, 130) if st == "GREEN" else ((50, 225, 255) if st == "YELLOW" else (110, 110, 255))
            st_lbl = "HIJAU " if st == "GREEN" else ("KUNING" if st == "YELLOW" else "MERAH ")
            line_txt = f"{arm:5s}: {st_lbl} {el:5.1f}s | Siklus: H={g_dur:2.0f}s  M={r_dur:3.0f}s"
            cv2.putText(vis, line_txt, (hud_x + 12, row_y), cv2.FONT_HERSHEY_SIMPLEX, 0.46, col, 2)
            row_y += 20

        # ── Bottom Cycle Progress Strip (0s -> 115s) ─────────────────────────
        bx1, bx2, by1, by2 = 240, 1040, 690, 708
        total_bw = bx2 - bx1
        cv2.rectangle(vis, (bx1 - 2, by1 - 2), (bx2 + 2, by2 + 2), (20, 24, 38), -1)
        p_cols = {"EAST": (40, 180, 80), "WEST": (220, 130, 30), "NORTH": (200, 90, 40), "SOUTH": (60, 110, 220)}
        for arm, g0, g1, y1, _, _ in PHASE_SPECS:
            sx1 = int(bx1 + (g0 / CYCLE_SEC) * total_bw)
            sx2 = int(bx1 + (g1 / CYCLE_SEC) * total_bw)
            sy2 = int(bx1 + (y1 / CYCLE_SEC) * total_bw)
            cv2.rectangle(vis, (sx1, by1), (sx2, by2), p_cols[arm], -1)
            cv2.rectangle(vis, (sx2, by1), (sy2, by2), (40, 220, 255), -1)
            cv2.putText(vis, arm, (sx1 + 4, by2 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1)
        # Current playhead cursor
        tc = t_rel % CYCLE_SEC
        px = int(bx1 + (tc / CYCLE_SEC) * total_bw)
        cv2.line(vis, (px, by1 - 5), (px, by2 + 5), (255, 255, 255), 3)

        # Save clean high-res snapshot around t = 92s (when EAST has been RED for 48s, SOUTH almost 92s RED!)
        if not snap_saved and t_rel >= 92.0:
            snap_path = os.path.join(OUT_DIR, "signal_red_timer_snapshot.jpg")
            cv2.imwrite(snap_path, vis, [cv2.IMWRITE_JPEG_QUALITY, 93])
            print(f"[07] Saved signal timer snapshot: {snap_path}")
            snap_saved = True

        writer.write(vis)
        step += 1
        cur_f += 1

    cap.release()
    writer.release()

    res = subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", tmp_mp4,
        "-c:v", "libx264", "-preset", "fast", "-crf", "26",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", final_mp4
    ], capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(final_mp4):
        os.remove(tmp_mp4)
    else:
        os.replace(tmp_mp4, final_mp4)

    sz = os.path.getsize(final_mp4) / (1024 * 1024)
    print(f"[07] DONE in {time.perf_counter()-t0_wall:.1f}s -> {final_mp4} ({sz:.2f} MB)")


if __name__ == "__main__":
    main()
