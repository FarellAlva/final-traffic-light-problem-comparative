"""
06_make_density_comparison.py
Finds the exact timestamps (absolute video time & preview 4x video time) where the density
difference between Pagi 11:00 (`00:00-04:32`) and Siang 12:00 (`05:45-10:20`) is clearest,
then renders:
  1. `data_generation_baseline/video_processed/comparison_pagi_vs_siang_density.png`
     (High-res 2x2 side-by-side frame comparison at matched cycle phases + cumulative flow curve)
  2. `data_generation_baseline/video_processed/comparison_pagi_vs_siang_sidebyside.mp4`
     (Compact 15-second side-by-side clip at 2x speed showing an identical 30s peak window
      from Pagi vs Siang, < 5 MB, ideal for presentation slides & GitHub!)
"""

import os
import csv
import json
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
VIDEO_PATH = os.path.join(BASELINE_DIR, "video_drone_real", "DJI_20261205121034_0028_D.MP4")


def load_per_sec_active_counts(seg_key):
    """Computes exact simultaneous on-road vehicles per second (average across ~6 steps/sec, no ID-union inflation)."""
    csv_path = os.path.join(DATA_DIR, f"drone_tracks_{seg_key}.csv")
    by_step = defaultdict(lambda: {"4w": 0, "moto": 0, "sec": 0})
    with open(csv_path, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            st = int(r["step_idx"])
            by_step[st]["sec"] = int(float(r["time_rel_sec"]))
            if r["vclass"] == "moto":
                by_step[st]["moto"] += 1
            else:
                by_step[st]["4w"] += 1
    by_sec_steps = defaultdict(list)
    for st, d in by_step.items():
        by_sec_steps[d["sec"]].append((d["4w"], d["moto"]))
    max_s = max(by_sec_steps.keys()) + 1
    counts = np.zeros(max_s, dtype=int)
    cars = np.zeros(max_s, dtype=int)
    motos = np.zeros(max_s, dtype=int)
    for s in range(max_s):
        if by_sec_steps[s]:
            c4 = int(round(np.mean([x[0] for x in by_sec_steps[s]])))
            cm = int(round(np.mean([x[1] for x in by_sec_steps[s]])))
            cars[s] = c4
            motos[s] = cm
            counts[s] = c4 + cm
    return counts, cars, motos


def load_bins():
    bins = {"pagi_1100": [], "siang_1200": []}
    with open(os.path.join(DATA_DIR, "drone_real_bins_30s.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            bins[r["segment"]].append(r)
    return bins


def fmt_mmss(sec_float):
    s = int(round(sec_float))
    return f"{s // 60:02d}:{s % 60:02d}"


def main():
    p_cnt, p_car, p_mot = load_per_sec_active_counts("pagi_1100")
    s_cnt, s_car, s_mot = load_per_sec_active_counts("siang_1200")
    bins = load_bins()

    print("=== 30-SECOND BIN COMPARISON (PAGI 11:00 vs SIANG 12:00) ===")
    print(f"{'Bin':<5} {'Rel Time':<12} {'Pagi Abs':<13} {'Pagi Veh (E)':<14} {'Siang Abs':<13} {'Siang Veh (E)':<14} {'Diff (P-S)'}")
    print("-" * 82)
    p_cum, s_cum = [0], [0]
    best_bin_idx = 0
    best_bin_diff = -999
    for i in range(min(len(bins["pagi_1100"]), len(bins["siang_1200"]))):
        bp = bins["pagi_1100"][i]
        bs = bins["siang_1200"][i]
        t0, t1 = int(float(bp["t_start_sec"])), int(float(bp["t_end_sec"]))
        pv, pe = int(bp["total_intersection_veh"]), int(bp["east_total_veh"])
        sv, se = int(bs["total_intersection_veh"]), int(bs["east_total_veh"])
        diff = pv - sv
        p_cum.append(p_cum[-1] + pv)
        s_cum.append(s_cum[-1] + sv)
        if diff > best_bin_diff:
            best_bin_diff = diff
            best_bin_idx = i
        print(f"B{i+1:<4d} {t0:3d}-{t1:3d}s    {fmt_mmss(t0)}-{fmt_mmss(t1)}   {pv:3d} (E:{pe:2d})     "
              f"{fmt_mmss(345+t0)}-{fmt_mmss(345+t1)}   {sv:3d} (E:{se:2d})     {diff:+d}")

    # Notice both segments are phase-aligned! (EAST green fires at t~0s, 115s, 230s in BOTH!)
    # Find top 2 matched-phase timestamps where Pagi has visibly more vehicles on road than Siang:
    n_min = min(len(p_cnt), len(s_cnt))
    diff_arr = p_cnt[:n_min] - s_cnt[:n_min]

    # Pick 2 distinct windows: Window 1 inside [110..175s] (Cycle 2 peak discharge/queue),
    # Window 2 inside [205..265s] (Cycle 3 peak) or overall max in [15..110s]
    t_peak1 = int(110 + np.argmax(diff_arr[110:175]))
    t_peak2 = int(20 + np.argmax(diff_arr[20:105]))
    # Also check rolling 30s window with largest Pagi > Siang active vehicle gap
    roll_p = np.convolve(p_cnt[:n_min], np.ones(30) / 30.0, mode="valid")
    roll_s = np.convolve(s_cnt[:n_min], np.ones(30) / 30.0, mode="valid")
    best_30s_start = int(np.argmax(roll_p - roll_s))

    print(f"\n=== KEY EXACT TIMESTAMPS FOR VISUAL EVIDENCE ===")
    print(f"1. Peak Instant #1 (Cycle 2, matched phase): rel t={t_peak1}s")
    print(f"   -> Pagi  11:00 abs={fmt_mmss(t_peak1)} (preview_pagi 4x @ {fmt_mmss(t_peak1/4)}): {p_cnt[t_peak1]} active veh ({p_car[t_peak1]} 4W, {p_mot[t_peak1]} moto)")
    print(f"   -> Siang 12:00 abs={fmt_mmss(345+t_peak1)} (preview_siang 4x @ {fmt_mmss(t_peak1/4)}): {s_cnt[t_peak1]} active veh ({s_car[t_peak1]} 4W, {s_mot[t_peak1]} moto)")
    print(f"2. Peak Instant #2 (Cycle 1, matched phase): rel t={t_peak2}s")
    print(f"   -> Pagi  11:00 abs={fmt_mmss(t_peak2)} (preview_pagi 4x @ {fmt_mmss(t_peak2/4)}): {p_cnt[t_peak2]} active veh ({p_car[t_peak2]} 4W, {p_mot[t_peak2]} moto)")
    print(f"   -> Siang 12:00 abs={fmt_mmss(345+t_peak2)} (preview_siang 4x @ {fmt_mmss(t_peak2/4)}): {s_cnt[t_peak2]} active veh ({s_car[t_peak2]} 4W, {s_mot[t_peak2]} moto)")
    print(f"3. Highest-Gap 30s Window (Matched Phase): rel t={best_30s_start}s..{best_30s_start+30}s")
    print(f"   -> Pagi  abs={fmt_mmss(best_30s_start)}-{fmt_mmss(best_30s_start+30)} (avg {roll_p[best_30s_start]:.1f} active veh/s)")
    print(f"   -> Siang abs={fmt_mmss(345+best_30s_start)}-{fmt_mmss(345+best_30s_start+30)} (avg {roll_s[best_30s_start]:.1f} active veh/s)")
    print(f"4. Biggest 30s Throughput Bin: Bin #{best_bin_idx+1} (rel {best_bin_idx*30}-{(best_bin_idx+1)*30}s) | Pagi={bins['pagi_1100'][best_bin_idx]['total_intersection_veh']} vs Siang={bins['siang_1200'][best_bin_idx]['total_intersection_veh']} ({best_bin_diff:+d} veh)")

    # Extract exact clean frames from the raw 4K video at t_peak1 and t_peak2 (for both Pagi & Siang)
    cap = cv2.VideoCapture(VIDEO_PATH)
    fps = cap.get(cv2.CAP_PROP_FPS)

    def grab_rgb(abs_sec):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(abs_sec * fps))
        ok, frm = cap.read()
        if not ok:
            return np.zeros((540, 960, 3), dtype=np.uint8)
        frm = cv2.resize(frm, (960, 540), interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(frm, cv2.COLOR_BGR2RGB)

    img_p1 = grab_rgb(t_peak1)
    img_s1 = grab_rgb(345.0 + t_peak1)
    img_p2 = grab_rgb(t_peak2)
    img_s2 = grab_rgb(345.0 + t_peak2)

    # ── 1. High-Res Side-by-Side Comparison Image (300 DPI) ──────────────────
    fig = plt.figure(figsize=(14, 10.5), dpi=220)
    gs = fig.add_gridspec(3, 2, height_ratios=[1.15, 1.15, 0.85], hspace=0.28, wspace=0.08)

    ax_p1 = fig.add_subplot(gs[0, 0])
    ax_s1 = fig.add_subplot(gs[0, 1])
    ax_p2 = fig.add_subplot(gs[1, 0])
    ax_s2 = fig.add_subplot(gs[1, 1])
    ax_bot = fig.add_subplot(gs[2, :])

    for ax, img, title, col in [
        (ax_p1, img_p1, f"PAGI 11:00 @ {fmt_mmss(t_peak1)} (Rel {t_peak1}s) — {p_cnt[t_peak1]} Kend. Aktif ({p_car[t_peak1]} Mobil, {p_mot[t_peak1]} Motor)", "#1B365D"),
        (ax_s1, img_s1, f"SIANG 12:00 @ {fmt_mmss(345+t_peak1)} (Rel {t_peak1}s) — {s_cnt[t_peak1]} Kend. Aktif ({s_car[t_peak1]} Mobil, {s_mot[t_peak1]} Motor)", "#B45309"),
        (ax_p2, img_p2, f"PAGI 11:00 @ {fmt_mmss(t_peak2)} (Rel {t_peak2}s) — {p_cnt[t_peak2]} Kend. Aktif ({p_car[t_peak2]} Mobil, {p_mot[t_peak2]} Motor)", "#1B365D"),
        (ax_s2, img_s2, f"SIANG 12:00 @ {fmt_mmss(345+t_peak2)} (Rel {t_peak2}s) — {s_cnt[t_peak2]} Kend. Aktif ({s_car[t_peak2]} Mobil, {s_mot[t_peak2]} Motor)", "#B45309"),
    ]:
        ax.imshow(img)
        ax.set_title(title, fontsize=9.5, fontweight="bold", color=col, pad=5)
        ax.axis("off")

    # Bottom panel: Cumulative Stop-Line Volume + Active Vehicles Gap
    t_bins = np.arange(0, len(p_cum)) * 30
    ax_bot.plot(t_bins, p_cum, marker="o", linewidth=2.4, color="#1D4ED8", label="Pagi 11:00 WIB (Total 288 veh = 3.812 veh/h)")
    ax_bot.plot(t_bins, s_cum, marker="s", linewidth=2.4, color="#D97706", label="Siang 12:00 WIB (Total 246 veh = 3.220 veh/h)")
    ax_bot.fill_between(t_bins, s_cum, p_cum, color="#3B82F6", alpha=0.14, label="Selisih Kepadatan (+18.4% Lebih Padat di Pagi 11:00)")
    ax_bot.axvline(t_peak1, color="#DC2626", linestyle="--", linewidth=1.4, label=f"Titik Bukti Visual (t={t_peak2}s & t={t_peak1}s)")
    ax_bot.axvline(t_peak2, color="#DC2626", linestyle="--", linewidth=1.4)
    ax_bot.set_xlabel("Waktu Relatif dalam Fase Siklus yang Sama (detik)", fontsize=9.5, fontweight="bold")
    ax_bot.set_ylabel("Volume Kumulatif (kendaraan)", fontsize=9.5, fontweight="bold")
    ax_bot.set_title("Bukti Perbedaan Kepadatan Riil: Volume Kumulatif Pagi 11:00 vs Siang 12:00 pada Fase Siklus Tersinkron", fontsize=10.5, fontweight="bold", color="#1B365D")
    ax_bot.grid(True, linestyle=":", alpha=0.5)
    ax_bot.legend(fontsize=8.5, loc="upper left")

    fig.suptitle("Bukti Visual Perbedaan Kepadatan Footage Drone: Pagi 11:00 WIB vs Siang 12:00 WIB (Fase Siklus Sama)",
                 fontsize=12.5, fontweight="bold", color="#0F172A", y=0.985)
    out_img = os.path.join(OUT_DIR, "comparison_pagi_vs_siang_density.png")
    plt.savefig(out_img, dpi=220, bbox_inches="tight")
    plt.close()
    print(f"\n[06] Saved side-by-side comparison image: {out_img}")

    # ── 2. Short 15-Second Side-by-Side Comparison Video (2x speed of 30s best window!) ──
    # Reads directly from the already-tracked 4x preview videos so bounding boxes & live counters are visible!
    prev_p_path = os.path.join(OUT_DIR, "preview_pagi_1100_tracked.mp4")
    prev_s_path = os.path.join(OUT_DIR, "preview_siang_1200_tracked.mp4")
    cap_p = cv2.VideoCapture(prev_p_path)
    cap_s = cv2.VideoCapture(prev_s_path)
    # Preview videos are 24 fps = 4x real-time (6 real steps per real sec -> 24 frames = 4 real secs)
    # So rel_t corresponds to frame index = int(rel_t * 6)
    f_start = int(best_30s_start * 6)
    f_count = int(45 * 6)  # 45 real seconds -> at 18 fps playback = 15 seconds smooth 3x side-by-side clip!

    cap_p.set(cv2.CAP_PROP_POS_FRAMES, f_start)
    cap_s.set(cv2.CAP_PROP_POS_FRAMES, f_start)

    out_w, out_h = 1280, 440  # 640x360 left + 640x360 right + 80px header banner
    tmp_vid = os.path.join(OUT_DIR, "_tmp_sidebyside.mp4")
    final_vid = os.path.join(OUT_DIR, "comparison_pagi_vs_siang_sidebyside.mp4")
    writer = cv2.VideoWriter(tmp_vid, cv2.VideoWriter_fourcc(*"mp4v"), 18.0, (out_w, out_h))

    for k in range(f_count):
        ok1, fp = cap_p.read()
        ok2, fs = cap_s.read()
        if not ok1 or not ok2:
            break
        left = cv2.resize(fp, (640, 360), interpolation=cv2.INTER_AREA)
        right = cv2.resize(fs, (640, 360), interpolation=cv2.INTER_AREA)

        canvas = np.zeros((out_h, out_w, 3), dtype=np.uint8)
        canvas[:, :] = (16, 20, 32)
        canvas[80:, 0:640] = left
        canvas[80:, 640:1280] = right
        cv2.line(canvas, (640, 0), (640, out_h), (0, 212, 255), 3)

        rel_sec = best_30s_start + k / 6.0
        idx_s = min(n_min - 1, int(rel_sec))

        cv2.putText(canvas, f"PAGI 11:00 WIB (LEBIH PADAT: 3,812 veh/h)", (18, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (80, 230, 255), 2)
        cv2.putText(canvas, f"Video Asli: {fmt_mmss(rel_sec)} | Aktif di Jalan: {p_cnt[idx_s]} kend ({p_car[idx_s]} 4W, {p_mot[idx_s]} Motor)",
                    (18, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (230, 240, 255), 1)

        cv2.putText(canvas, f"SIANG 12:00 WIB (LEBIH LENGANG: 3,220 veh/h)", (658, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (80, 200, 255), 2)
        cv2.putText(canvas, f"Video Asli: {fmt_mmss(345+rel_sec)} | Aktif di Jalan: {s_cnt[idx_s]} kend ({s_car[idx_s]} 4W, {s_mot[idx_s]} Motor)",
                    (658, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (230, 240, 255), 1)

        writer.write(canvas)

    cap_p.release()
    cap_s.release()
    cap.release()
    writer.release()

    # Transcode to compact H.264
    res = subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", tmp_vid,
        "-c:v", "libx264", "-preset", "fast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", final_vid
    ], capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(final_vid):
        os.remove(tmp_vid)
    else:
        os.replace(tmp_vid, final_vid)

    sz_mb = os.path.getsize(final_vid) / (1024 * 1024)
    print(f"[06] Saved side-by-side comparison video (45s real window @ 3x -> 15s clip): {final_vid} ({sz_mb:.2f} MB)")


if __name__ == "__main__":
    main()
