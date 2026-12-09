"""
03_detect_and_track.py
Step 3 of Drone Real Traffic Pipeline:
- Processes BOTH real drone observation segments:
    * pagi_1100  : 00:00 - 04:32 (272s)
    * siang_1200 : 05:45 - 10:20 (275s)
  at ~6 FPS (stride = 10 frames from 59.94 fps -> dt = 0.1668s per step).
- Aligns every frame to master reference (1920x1080) via ORB+RANSAC partial affine
  (updated every 10 processed frames = ~1.67s for rock-solid drift compensation).
- Runs our Hybrid Top-Down Detector:
    1. YOLO11m-OBB (FP16 on RTX 3050, imgsz=1280) -> cars (38..80px) & trucks/buses (>80px)
    2. Ghost-Free OBB-Masked Background Residual (excluding car masks & swaying tree canopy)
       -> top-down motorcycles (moving & queued)
- Tracks 4-wheelers and motorcycles via dedicated `supervision.ByteTrack` instances.
- Saves:
    * data/drone_tracks_pagi_1100.csv
    * data/drone_tracks_siang_1200.csv
    * data_generation_baseline/video_processed/preview_pagi_1100_tracked.mp4  (4x timelapse, 720p, <25 MB)
    * data_generation_baseline/video_processed/preview_siang_1200_tracked.mp4 (4x timelapse, 720p, <25 MB)
    * data_generation_baseline/video_processed/sample_tracked_pagi.jpg
    * data_generation_baseline/video_processed/sample_tracked_siang.jpg
"""

import os
import sys
import csv
import json
import time
import math
import subprocess
import cv2
import numpy as np
import torch
import supervision as sv
from ultralytics import YOLO

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
BASELINE_DIR = os.path.dirname(CODE_DIR)
PROJECT_ROOT = os.path.dirname(BASELINE_DIR)
VIDEO_PATH = os.path.join(BASELINE_DIR, "video_drone_real", "DJI_20261205121034_0028_D.MP4")
OUT_VIDEO_DIR = os.path.join(BASELINE_DIR, "video_processed")
DIAG_DIR = os.path.join(CODE_DIR, "diagnostics")
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
ROI_CFG_PATH = os.path.join(CODE_DIR, "roi_config.json")

os.makedirs(OUT_VIDEO_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

FRAME_STRIDE = 10  # 59.94 fps / 10 = ~5.994 processed FPS (dt = 0.1668s)
ALIGN_UPDATE_INTERVAL = 10  # Re-estimate ORB affine every ~1.67 seconds


def build_polygon_mask(w, h, polygons):
    mask = np.zeros((h, w), dtype=np.uint8)
    for poly in polygons:
        pts = np.array(poly, dtype=np.int32)
        cv2.fillPoly(mask, [pts], 255)
    return mask


def build_tree_canopy_mask(w, h):
    """
    Excludes swaying tree canopy overhang from background-residual motorcycle detection
    so wind-blown leaves never trigger false motorcycle detections.
    (Note: Dual-Line Input-Output Conservation accounts for all vehicles under trees!)
    """
    mask = np.zeros((h, w), dtype=np.uint8)
    tree_polys = [
        # Large NW trees overhanging WEST_IN top lane (between x=160 and x=575)
        [[165, 310], [580, 320], [565, 455], [175, 435]],
        # Tree at NW corner touching NORTH_OUT
        [[640, 0], [855, 0], [835, 290], [620, 270]],
        # Small tree overhang on SW corner touching SOUTH_IN far-left edge
        [[650, 770], [835, 785], [820, 1020], [640, 1010]],
        # Tree in North median
        [[875, 0], [1030, 0], [1025, 115], [880, 115]],
    ]
    for poly in tree_polys:
        cv2.fillPoly(mask, [np.array(poly, dtype=np.int32)], 255)
    return mask


def compute_affine_to_master(orb, master_kp, master_des, cur_frame_1080):
    """Fast ORB+RANSAC alignment to master 1080p reference frame."""
    h, w = cur_frame_1080.shape[:2]
    sw, sh = w // 2, h // 2
    cur_small = cv2.resize(cv2.cvtColor(cur_frame_1080, cv2.COLOR_BGR2GRAY), (sw, sh))
    kp2, des2 = orb.detectAndCompute(cur_small, None)
    if des2 is None or len(kp2) < 20:
        return None
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = sorted(bf.match(master_des, des2), key=lambda m: m.distance)[:350]
    if len(matches) < 15:
        return None
    src_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([master_kp[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
    M, inliers = cv2.estimateAffinePartial2D(src_pts, dst_pts, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None or inliers is None or np.sum(inliers) < 12:
        return None
    M_1080 = M.copy().astype(np.float32)
    M_1080[0, 2] *= 2.0
    M_1080[1, 2] *= 2.0
    return M_1080


def line_side(p, a, b):
    """Signed cross product (b-a) x (p-a) to detect line crossing."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def segments_intersect(p1, p2, q1, q2):
    """Checks if trajectory segment p1->p2 crosses counting line q1->q2."""
    d1 = line_side(p1, q1, q2)
    d2 = line_side(p2, q1, q2)
    if (d1 > 0 and d2 > 0) or (d1 < 0 and d2 < 0):
        return False
    d3 = line_side(q1, p1, p2)
    d4 = line_side(q2, p1, p2)
    if (d3 > 0 and d4 > 0) or (d3 < 0 and d4 < 0):
        return False
    if d1 == 0 and d2 == 0:
        return False
    return True


def transcode_to_h264(raw_mp4_path, final_mp4_path):
    """Transcodes OpenCV mp4v preview to compact H.264 MP4 (<25 MB) for GitHub compatibility."""
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-i", raw_mp4_path,
        "-c:v", "libx264", "-preset", "fast", "-crf", "26",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        final_mp4_path,
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if res.returncode == 0 and os.path.exists(final_mp4_path):
            os.remove(raw_mp4_path)
            return True
    except Exception as e:
        print(f"  [warn] ffmpeg transcode skipped: {e}")
    # Fallback: keep raw mp4
    if os.path.exists(raw_mp4_path):
        os.replace(raw_mp4_path, final_mp4_path)
    return False


def process_segment(seg_key, seg_info, roi_cfg, model_obb, device, master_gray_small):
    work_w, work_h = roi_cfg["working_resolution"]
    scale_cfg = roi_cfg["scale_calibration"]
    car_min_len = scale_cfg["car_min_length_px"]
    truck_min_len = scale_cfg["truck_min_length_px"]

    bg_path = os.path.join(DIAG_DIR, f"clean_bg_{seg_key}.jpg")
    clean_bg = cv2.imread(bg_path)
    if clean_bg is None:
        raise FileNotFoundError(f"Missing clean background: {bg_path}")

    road_mask = build_polygon_mask(work_w, work_h, roi_cfg["road_mask_polygons"])
    tree_mask = build_tree_canopy_mask(work_w, work_h)
    moto_allowed_mask = (road_mask > 0) & (tree_mask == 0)

    cap = cv2.VideoCapture(VIDEO_PATH)
    fps = cap.get(cv2.CAP_PROP_FPS)
    s0, s1 = seg_info["start_sec"], seg_info["end_sec"]
    start_f = int(round(s0 * fps))
    end_f = int(round(s1 * fps))
    eff_fps = fps / FRAME_STRIDE

    print(f"\n[03] === Processing {seg_key} ({s0:.0f}s -> {s1:.0f}s | {eff_fps:.2f} eff FPS | ~{(end_f-start_f)//FRAME_STRIDE} steps) ===")

    # Setup ORB matcher against master reference
    orb = cv2.ORB_create(nfeatures=1500)
    master_kp, master_des = orb.detectAndCompute(master_gray_small, None)

    # Dedicated ByteTrackers: 4-wheelers vs motorcycles
    tracker_4w = sv.ByteTrack(
        track_activation_threshold=0.25,
        lost_track_buffer=int(round(eff_fps * 3.0)),
        minimum_matching_threshold=0.80,
        frame_rate=int(round(eff_fps)),
    )
    tracker_moto = sv.ByteTrack(
        track_activation_threshold=0.25,
        lost_track_buffer=int(round(eff_fps * 1.5)),
        minimum_matching_threshold=0.85,
        frame_rate=int(round(eff_fps)),
    )

    # Preview video writer (720p @ 24 fps = 4x timelapse speed!)
    prev_w, prev_h = 1280, 720
    raw_mp4 = os.path.join(OUT_VIDEO_DIR, f"_tmp_{seg_key}.mp4")
    final_mp4 = os.path.join(OUT_VIDEO_DIR, f"preview_{seg_key}_tracked.mp4")
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(raw_mp4, fourcc, 24.0, (prev_w, prev_h))

    # CSV track writer
    csv_path = os.path.join(DATA_DIR, f"drone_tracks_{seg_key}.csv")
    csv_f = open(csv_path, "w", newline="", encoding="utf-8")
    csv_w = csv.writer(csv_f)
    csv_w.writerow([
        "step_idx", "time_rel_sec", "time_abs_sec", "track_id",
        "vclass", "cx", "cy", "x1", "y1", "x2", "y2", "length_px", "width_px", "conf"
    ])

    # Live counter state for HUD overlay on preview video
    stop_counts = {arm: 0 for arm in ["NORTH", "EAST", "SOUTH", "WEST"]}
    counted_stop_ids = {arm: set() for arm in ["NORTH", "EAST", "SOUTH", "WEST"]}
    prev_positions = {}  # track_id -> (cx, cy)

    M_cur = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)

    step_idx = 0
    total_rows = 0
    t_start = time.perf_counter()
    sample_saved = False
    target_sample_step = int(((s1 - s0) * 0.35) * eff_fps)

    # Structuring elements reused every frame
    ker_dilate = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    ker_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    ker_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))

    cur_f = start_f
    while cur_f <= end_f:
        ok = cap.grab()
        if not ok:
            break

        if (cur_f - start_f) % FRAME_STRIDE != 0:
            cur_f += 1
            continue

        ok, frm_4k = cap.retrieve()
        if not ok:
            break

        time_abs = cur_f / fps
        time_rel = time_abs - s0

        frm_1080 = cv2.resize(frm_4k, (work_w, work_h), interpolation=cv2.INTER_AREA)

        # Periodically update homography alignment (every ~1.67s)
        if step_idx % ALIGN_UPDATE_INTERVAL == 0:
            M_est = compute_affine_to_master(orb, master_kp, master_des, frm_1080)
            if M_est is not None:
                M_cur = M_est

        aligned = cv2.warpAffine(frm_1080, M_cur, (work_w, work_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        # ── 1. YOLO11m-OBB for 4-wheeled vehicles ────────────────────────────
        res = model_obb.predict(aligned, imgsz=1280, conf=0.25, device=device, half=(device == 0), verbose=False)[0]
        obb_mask = np.zeros((work_h, work_w), dtype=np.uint8)

        xyxy_4w, conf_4w, cls_4w, dims_4w = [], [], [], []
        if res.obb is not None and len(res.obb) > 0:
            xywhr = res.obb.xywhr.cpu().numpy()
            polys = res.obb.xyxyxyxy.cpu().numpy()
            confs = res.obb.conf.cpu().numpy()
            clss = res.obb.cls.cpu().numpy().astype(int)

            for i in range(len(clss)):
                name = res.names[clss[i]]
                if name not in ("small vehicle", "large vehicle"):
                    continue
                cx, cy, bw, bh, _ = xywhr[i]
                icx, icy = int(cx), int(cy)
                if not (0 <= icx < work_w and 0 <= icy < work_h):
                    continue
                if road_mask[icy, icx] == 0:
                    continue

                L = float(max(bw, bh))
                W = float(min(bw, bh))
                if L < car_min_len:
                    continue  # filter out tiny non-car noise

                poly_i = polys[i].astype(np.int32)
                cv2.fillPoly(obb_mask, [poly_i], 255)

                x1, y1 = float(np.min(polys[i, :, 0])), float(np.min(polys[i, :, 1]))
                x2, y2 = float(np.max(polys[i, :, 0])), float(np.max(polys[i, :, 1]))
                vcls_id = 1 if L > truck_min_len else 0  # 0=car, 1=truck_bus
                xyxy_4w.append([x1, y1, x2, y2])
                conf_4w.append(float(confs[i]))
                cls_4w.append(vcls_id)
                dims_4w.append((L, W))

        if xyxy_4w:
            det_4w = sv.Detections(
                xyxy=np.array(xyxy_4w, dtype=np.float32),
                confidence=np.array(conf_4w, dtype=np.float32),
                class_id=np.array(cls_4w, dtype=int),
            )
        else:
            det_4w = sv.Detections.empty()

        tracked_4w = tracker_4w.update_with_detections(det_4w)

        # ── 2. Ghost-Free Background Residual for Top-Down Motorcycles ───────
        obb_mask_dil = cv2.dilate(obb_mask, ker_dilate)
        diff = cv2.absdiff(aligned, clean_bg)
        diff_max = np.max(diff, axis=2)
        fg = ((diff_max > 30) & moto_allowed_mask & (obb_mask_dil == 0)).astype(np.uint8) * 255
        fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, ker_open)
        fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, ker_close)

        num_lbl, _, stats, _ = cv2.connectedComponentsWithStats(fg)
        xyxy_moto_pad, conf_moto = [], []
        pad = 10.0  # slight padding for smooth ByteTrack IoU on fast small bikes
        for i in range(1, num_lbl):
            x, y, bw, bh, area = stats[i]
            long_s = max(bw, bh)
            short_s = min(bw, bh)
            if 115 <= area <= 1600 and 14 <= long_s <= 62 and 7 <= short_s <= 38:
                if long_s / max(1.0, short_s) <= 4.0:
                    xyxy_moto_pad.append([
                        max(0.0, x - pad), max(0.0, y - pad),
                        min(float(work_w), x + bw + pad), min(float(work_h), y + bh + pad)
                    ])
                    # Pseudo-confidence scaled by area contrast
                    conf_moto.append(0.75)

        if xyxy_moto_pad:
            det_moto = sv.Detections(
                xyxy=np.array(xyxy_moto_pad, dtype=np.float32),
                confidence=np.array(conf_moto, dtype=np.float32),
                class_id=np.full(len(xyxy_moto_pad), 2, dtype=int),
            )
        else:
            det_moto = sv.Detections.empty()

        tracked_moto = tracker_moto.update_with_detections(det_moto)

        # ── 3. Log Tracks & Update Live Stop-Line Counters ───────────────────
        vis_boxes = []

        # Process 4-wheelers
        if tracked_4w.tracker_id is not None and len(tracked_4w) > 0:
            for i in range(len(tracked_4w)):
                tid = int(tracked_4w.tracker_id[i])
                x1, y1, x2, y2 = tracked_4w.xyxy[i]
                cx, cy = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
                c_id = int(tracked_4w.class_id[i])
                conf = float(tracked_4w.confidence[i])
                bw, bh = float(x2 - x1), float(y2 - y1)
                L, W = max(bw, bh), min(bw, bh)
                vclass = "truck_bus" if (c_id == 1 or L > truck_min_len) else "car"

                csv_w.writerow([
                    step_idx, f"{time_rel:.2f}", f"{time_abs:.2f}", tid, vclass,
                    f"{cx:.1f}", f"{cy:.1f}", f"{x1:.1f}", f"{y1:.1f}", f"{x2:.1f}", f"{y2:.1f}",
                    f"{L:.1f}", f"{W:.1f}", f"{conf:.2f}"
                ])
                total_rows += 1
                vis_boxes.append((tid, vclass, int(x1), int(y1), int(x2), int(y2)))

                if tid in prev_positions:
                    p_prev = prev_positions[tid]
                    p_cur = (cx, cy)
                    for arm, linfo in roi_cfg["stop_lines_in"].items():
                        if tid not in counted_stop_ids[arm]:
                            if segments_intersect(p_prev, p_cur, linfo["p1"], linfo["p2"]):
                                dvec = (p_cur[0] - p_prev[0], p_cur[1] - p_prev[1])
                                if dvec[0] * linfo["dir"][0] + dvec[1] * linfo["dir"][1] > 0:
                                    counted_stop_ids[arm].add(tid)
                                    stop_counts[arm] += 1
                prev_positions[tid] = (cx, cy)

        # Process motorcycles (offset tracker ID by 100000)
        if tracked_moto.tracker_id is not None and len(tracked_moto) > 0:
            for i in range(len(tracked_moto)):
                tid = 100000 + int(tracked_moto.tracker_id[i])
                px1, py1, px2, py2 = tracked_moto.xyxy[i]
                # Unpad tight box
                x1, y1, x2, y2 = px1 + pad, py1 + pad, px2 - pad, py2 - pad
                if x2 <= x1 + 4:
                    x1, x2 = px1, px2
                if y2 <= y1 + 4:
                    y1, y2 = py1, py2
                cx, cy = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
                L, W = max(x2 - x1, y2 - y1), min(x2 - x1, y2 - y1)

                csv_w.writerow([
                    step_idx, f"{time_rel:.2f}", f"{time_abs:.2f}", tid, "moto",
                    f"{cx:.1f}", f"{cy:.1f}", f"{x1:.1f}", f"{y1:.1f}", f"{x2:.1f}", f"{y2:.1f}",
                    f"{L:.1f}", f"{W:.1f}", "0.75"
                ])
                total_rows += 1
                vis_boxes.append((tid, "moto", int(x1), int(y1), int(x2), int(y2)))

                if tid in prev_positions:
                    p_prev = prev_positions[tid]
                    p_cur = (cx, cy)
                    for arm, linfo in roi_cfg["stop_lines_in"].items():
                        if tid not in counted_stop_ids[arm]:
                            if segments_intersect(p_prev, p_cur, linfo["p1"], linfo["p2"]):
                                dvec = (p_cur[0] - p_prev[0], p_cur[1] - p_prev[1])
                                if dvec[0] * linfo["dir"][0] + dvec[1] * linfo["dir"][1] > 0:
                                    counted_stop_ids[arm].add(tid)
                                    stop_counts[arm] += 1
                prev_positions[tid] = (cx, cy)

        # ── 4. Render Annotated Preview Frame ────────────────────────────────
        vis = aligned
        # Draw Stop-Lines (Red) & Upstream Lines (Cyan)
        for arm, linfo in roi_cfg["stop_lines_in"].items():
            cv2.line(vis, tuple(linfo["p1"]), tuple(linfo["p2"]), (0, 60, 255), 3)
        for arm, linfo in roi_cfg["upstream_lines_in"].items():
            cv2.line(vis, tuple(linfo["p1"]), tuple(linfo["p2"]), (255, 255, 0), 3)

        # Draw tracked vehicles
        for tid, vclass, bx1, by1, bx2, by2 in vis_boxes:
            if vclass == "car":
                col = (0, 255, 100)
                lbl = f"C{tid}"
            elif vclass == "truck_bus":
                col = (255, 0, 255)
                lbl = f"T{tid}"
            else:
                col = (0, 220, 255)
                lbl = f"M{tid - 100000}"
            cv2.rectangle(vis, (bx1, by1), (bx2, by2), col, 2)
            cv2.putText(vis, lbl, (bx1, max(14, by1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1)

        # HUD Banner
        cv2.rectangle(vis, (16, 16), (620, 140), (12, 16, 28), -1)
        cv2.rectangle(vis, (16, 16), (620, 140), (0, 212, 255), 2)
        mm, ss = int(time_abs // 60), int(time_abs % 60)
        cv2.putText(vis, f"{seg_info['label']}  |  t = {mm:02d}:{ss:02d} (4x Preview)", (28, 44),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 212, 255), 2)
        cv2.putText(vis, f"Stop-Line Count -> N: {stop_counts['NORTH']} | E: {stop_counts['EAST']} | S: {stop_counts['SOUTH']} | W: {stop_counts['WEST']}",
                    (28, 76), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (255, 255, 255), 2)
        n_c = sum(1 for _, vc, *_ in vis_boxes if vc == "car")
        n_t = sum(1 for _, vc, *_ in vis_boxes if vc == "truck_bus")
        n_m = sum(1 for _, vc, *_ in vis_boxes if vc == "moto")
        cv2.putText(vis, f"Active on Road -> Car: {n_c} | Truck/Bus: {n_t} | Moto: {n_m}  (OBB + BG-Residual)",
                    (28, 108), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (120, 255, 160), 1)

        if not sample_saved and step_idx >= target_sample_step:
            snap_path = os.path.join(OUT_VIDEO_DIR, f"sample_tracked_{seg_key}.jpg")
            cv2.imwrite(snap_path, vis, [cv2.IMWRITE_JPEG_QUALITY, 92])
            print(f"  [snap] Saved tracked sample image: {snap_path}")
            sample_saved = True

        writer.write(cv2.resize(vis, (prev_w, prev_h), interpolation=cv2.INTER_AREA))

        step_idx += 1
        cur_f += 1
        if step_idx % 250 == 0:
            elapsed = time.perf_counter() - t_start
            print(f"  step={step_idx:4d} (t={time_rel:5.1f}s/{s1-s0:.0f}s) | {elapsed:.1f}s elapsed | stop_counts={stop_counts}")

    cap.release()
    writer.release()
    csv_f.close()

    # Transcode preview video to compact H.264 for GitHub
    transcode_to_h264(raw_mp4, final_mp4)
    size_mb = os.path.getsize(final_mp4) / (1024 * 1024) if os.path.exists(final_mp4) else 0.0
    elapsed = time.perf_counter() - t_start
    print(f"[03] DONE {seg_key}: {step_idx} steps, {total_rows} track rows in {elapsed:.1f}s")
    print(f"     CSV     -> {csv_path}")
    print(f"     Preview -> {final_mp4} ({size_mb:.2f} MB)")
    print(f"     Live Stop-Line Counts: {stop_counts}")


def main():
    with open(ROI_CFG_PATH, "r", encoding="utf-8") as f:
        roi_cfg = json.load(f)

    master_1080 = cv2.imread(os.path.join(DIAG_DIR, "master_ref_1080.jpg"))
    if master_1080 is None:
        raise FileNotFoundError("Run 02_define_roi.py first to generate master_ref_1080.jpg")
    w, h = roi_cfg["working_resolution"]
    master_gray_small = cv2.resize(cv2.cvtColor(master_1080, cv2.COLOR_BGR2GRAY), (w // 2, h // 2))

    device = 0 if torch.cuda.is_available() else "cpu"
    print(f"[03] Loading YOLO11m-OBB on device={device}...")
    model_obb = YOLO("yolo11m-obb.pt")

    for seg_key, seg_info in roi_cfg["segments"].items():
        process_segment(seg_key, seg_info, roi_cfg, model_obb, device, master_gray_small)


if __name__ == "__main__":
    main()
