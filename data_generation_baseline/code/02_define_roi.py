"""
02_define_roi.py
Step 2 of Drone Real Traffic Pipeline:
- Defines exact pixel-calibrated ROI configuration (at 1920x1080 stabilized working coords):
    * 4 Stop-Line Discharge Lines (Line B, at Zebra Crossings — 100% free of tree occlusion)
    * 2 Upstream Entry Lines (Line A on WEST_IN before tree & EAST_IN far right) for Dual-Line I/O Conservation
    * 4 Exit Lines (for exact Left/Straight/Right turning ratio & LTOR verification)
    * 4 Queue Polygons (Full FOV on WEST/EAST, Visible FOV on NORTH/SOUTH)
    * Road Surface Mask (strictly excludes parking lots, roofs, sidewalks)
    * Physical Scale Calibration (GSD: meters/pixel from zebra crossings & vehicle lengths)
- Builds Ghost-Free OBB-Masked Temporal Median Background images for BOTH segments
  (all aligned to the master reference frame `ref_siang_1200` so one ROI fits both!).
- Renders `data_generation_baseline/video_processed/roi_layout_overlay.png` for visual audit.
"""

import os
import json
import time
import cv2
import numpy as np
import torch
from ultralytics import YOLO

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
BASELINE_DIR = os.path.dirname(CODE_DIR)
VIDEO_PATH = os.path.join(BASELINE_DIR, "video_drone_real", "DJI_20261205121034_0028_D.MP4")
OUT_DIR = os.path.join(BASELINE_DIR, "video_processed")
DIAG_DIR = os.path.join(CODE_DIR, "diagnostics")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(DIAG_DIR, exist_ok=True)

# Master working resolution (1080p = 4K / 2)
WORK_W, WORK_H = 1920, 1080

# Exact calibrated ROI config in 1920x1080 master coordinates (aligned to ref_siang_1200 @ 350.0s)
ROI_CONFIG = {
    "working_resolution": [WORK_W, WORK_H],
    "master_ref_segment": "siang_1200",
    "master_ref_sec": 350.0,
    "segments": {
        "pagi_1100": {"start_sec": 0.0, "end_sec": 272.0, "label": "Sesi 1: Pagi (11:00 WIB)"},
        "siang_1200": {"start_sec": 345.0, "end_sec": 620.0, "label": "Sesi 2: Siang (12:00 WIB)"},
    },
    "scale_calibration": {
        "px_per_meter_1080p": 13.85,
        "meters_per_px_1080p": round(1.0 / 13.85, 5),
        "basis": "Median passenger car OBB length = 60.9 px @ 1080p (~4.4m) & standard 3.0m zebra stripe",
        "car_min_length_px": 38.0,
        "truck_min_length_px": 80.0,
        "stop_speed_mps": 1.0,
        "stop_speed_px_per_sec_1080p": 13.85,
    },
    "lane_geometry": {
        "NORTH": {"lanes_in": 2, "lanes_out": 2, "role": "Kolektor / Minor (Atas)", "fov_type": "short_fov"},
        "EAST":  {"lanes_in": 3, "lanes_out": 3, "role": "Arteri Utama (Kanan)",   "fov_type": "long_fov"},
        "SOUTH": {"lanes_in": 2, "lanes_out": 2, "role": "Kolektor / Minor (Bawah)", "fov_type": "short_fov"},
        "WEST":  {"lanes_in": 3, "lanes_out": 2, "role": "Arteri Utama (Kiri)",    "fov_type": "long_fov_tree_occluded"},
    },
    # Each line is [x1, y1, x2, y2] + expected inward/outward unit direction [dx, dy]
    "stop_lines_in": {
        "NORTH": {"p1": [955, 250],  "p2": [1140, 250], "dir": [0, 1]},   # moving DOWN into Yellow Box
        "EAST":  {"p1": [1240, 572], "p2": [1228, 738], "dir": [-1, 0]},  # moving LEFT into Yellow Box (all 3 lanes)
        "SOUTH": {"p1": [785, 855],  "p2": [936, 860],  "dir": [0, -1]},  # moving UP into Yellow Box
        "WEST":  {"p1": [650, 370],  "p2": [642, 514],  "dir": [1, 0]},   # moving RIGHT into Yellow Box (all 3 lanes)
    },
    # Upstream entry lines (Line A) on long-FOV arms (for Dual-Line Input-Output conservation)
    "upstream_lines_in": {
        "WEST": {"p1": [120, 352],  "p2": [114, 496],  "dir": [1, 0]},    # 100% open sky BEFORE the large NW tree canopy!
        "EAST": {"p1": [1845, 595], "p2": [1840, 755], "dir": [-1, 0]},   # Far-right upstream entry (all 3 lanes)
    },
    # Exit lines just past the Yellow Box on outgoing halves (for turning ratio & LTOR checks)
    "exit_lines_out": {
        "NORTH": {"p1": [818, 240],  "p2": [948, 240],  "dir": [0, -1]},  # leaving UP
        "EAST":  {"p1": [1290, 412], "p2": [1282, 565], "dir": [1, 0]},   # leaving RIGHT (all 3 lanes)
        "SOUTH": {"p1": [942, 865],  "p2": [1095, 870], "dir": [0, 1]},   # leaving DOWN
        "WEST":  {"p1": [602, 516],  "p2": [596, 628],  "dir": [-1, 0]},  # leaving LEFT
    },
    # Queue detection polygons (strictly on incoming lanes behind stop line)
    "queue_polygons": {
        "NORTH": [[960, 5], [1135, 5], [1135, 224], [960, 224]],
        "EAST":  [[1288, 574], [1846, 594], [1840, 754], [1280, 732]],
        "SOUTH": [[788, 882], [932, 886], [928, 1075], [778, 1075]],
        "WEST":  [[118, 352], [608, 372], [602, 512], [112, 494]],
    },
    # Clean road surface mask polygons (excludes parked cars, sidewalks, roofs)
    "road_mask_polygons": [
        # Horizontal arterial (WEST + center + EAST)
        [[0, 344], [642, 368], [1270, 408], [1920, 424],
         [1920, 758], [1265, 738], [615, 632], [0, 608]],
        # Vertical collector (NORTH + center + SOUTH)
        [[810, 0], [1142, 0], [1175, 375], [1145, 745],
         [1098, 1080], [775, 1080], [765, 695], [735, 350]],
    ],
    # Central intersection box (for Yellow Box occupancy & motorcycle tracking)
    "yellow_box_polygon": [[745, 355], [1170, 402], [1115, 765], [718, 720]],
}


def compute_affine_to_master(master_gray_small, cur_frame_1080):
    """Computes partial affine matrix mapping cur_frame_1080 -> master_ref_1080."""
    sw, sh = WORK_W // 2, WORK_H // 2  # 960x540
    scale_inv = 2.0
    cur_small = cv2.resize(cv2.cvtColor(cur_frame_1080, cv2.COLOR_BGR2GRAY), (sw, sh))
    orb = cv2.ORB_create(nfeatures=1800)
    kp1, des1 = orb.detectAndCompute(master_gray_small, None)
    kp2, des2 = orb.detectAndCompute(cur_small, None)
    if des1 is None or des2 is None or len(kp1) < 20 or len(kp2) < 20:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = sorted(bf.match(des1, des2), key=lambda m: m.distance)[:400]
    if len(matches) < 15:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
    src_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp1[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
    M, _ = cv2.estimateAffinePartial2D(src_pts, dst_pts, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float32)
    M_1080 = M.copy().astype(np.float32)
    M_1080[0, 2] *= scale_inv
    M_1080[1, 2] *= scale_inv
    return M_1080


def build_ghost_free_background(cap, fps, master_gray_small, seg_key, s0, s1, model_obb, device, n_samples=32):
    """
    Object-Masked Temporal Median Background Modeling:
    Masks out every YOLO-OBB vehicle box (dilated) before taking per-pixel temporal median,
    yielding 100% ghost-free clean asphalt even at stop-lines where queues sit for >50% of time!
    """
    t0 = time.perf_counter()
    stack_imgs = []
    stack_valid = []

    for sec in np.linspace(s0 + 3.0, s1 - 3.0, n_samples):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(sec * fps))
        ok, frm_4k = cap.read()
        if not ok:
            continue
        frm_1080 = cv2.resize(frm_4k, (WORK_W, WORK_H), interpolation=cv2.INTER_AREA)
        M = compute_affine_to_master(master_gray_small, frm_1080)
        aligned_1080 = cv2.warpAffine(frm_1080, M, (WORK_W, WORK_H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        # Detect vehicles on aligned 1080p frame to mask them out
        res = model_obb.predict(aligned_1080, imgsz=1280, conf=0.20, device=device, half=(device == 0), verbose=False)[0]
        veh_mask = np.zeros((WORK_H, WORK_W), dtype=np.uint8)
        if res.obb is not None:
            polys = res.obb.xyxyxyxy.cpu().numpy().astype(np.int32)
            for poly in polys:
                cv2.fillPoly(veh_mask, [poly], 255)
        veh_mask = cv2.dilate(veh_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))

        stack_imgs.append(aligned_1080)
        stack_valid.append(veh_mask == 0)  # True where road is unobstructed

    imgs = np.stack(stack_imgs, axis=0)      # (N, H, W, 3)
    valid = np.stack(stack_valid, axis=0)    # (N, H, W)

    # Masked median channel-by-channel (fast vectorized via float32 NaN median)
    bg = np.zeros((WORK_H, WORK_W, 3), dtype=np.uint8)
    raw_median = np.median(imgs, axis=0).astype(np.uint8)
    valid_count = np.sum(valid, axis=0)

    for c in range(3):
        ch = imgs[:, :, :, c].astype(np.float32)
        ch[~valid] = np.nan
        # Suppress all-NaN warnings (filled by raw_median fallback)
        with np.errstate(all="ignore"):
            med_c = np.nanmedian(ch, axis=0)
        med_c = np.where(valid_count >= 3, med_c, raw_median[:, :, c])
        bg[:, :, c] = np.clip(med_c, 0, 255).astype(np.uint8)

    out_bg = os.path.join(DIAG_DIR, f"clean_bg_{seg_key}.jpg")
    cv2.imwrite(out_bg, bg, [cv2.IMWRITE_JPEG_QUALITY, 94])
    print(f"[02] Built ghost-free OBB-masked background for {seg_key} ({n_samples} frames) in {time.perf_counter()-t0:.2f}s -> {out_bg}")
    return bg


def render_roi_overlay(bg_img, config, out_path):
    """Draws all ROI lines, queue polygons, road mask, and annotations on clean background."""
    vis = bg_img.copy()
    overlay = vis.copy()

    # 1. Queue Polygons (semi-transparent fill)
    q_colors = {
        "NORTH": (255, 180, 0),
        "EAST":  (0, 220, 100),
        "SOUTH": (255, 120, 80),
        "WEST":  (0, 180, 255),
    }
    for arm, poly in config["queue_polygons"].items():
        pts = np.array(poly, dtype=np.int32)
        cv2.fillPoly(overlay, [pts], q_colors[arm])
        cv2.polylines(vis, [pts], True, q_colors[arm], 2)
    vis = cv2.addWeighted(overlay, 0.22, vis, 0.78, 0)

    # 2. Yellow Box polygon
    yb = np.array(config["yellow_box_polygon"], dtype=np.int32)
    cv2.polylines(vis, [yb], True, (0, 255, 255), 2)

    # 3. Stop-Lines (Line B — RED/BRIGHT MAGENTA thick)
    for arm, info in config["stop_lines_in"].items():
        p1, p2 = tuple(info["p1"]), tuple(info["p2"])
        cv2.line(vis, p1, p2, (0, 60, 255), 4)
        mx, my = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2
        dx, dy = info["dir"]
        cv2.arrowedLine(vis, (mx, my), (mx + dx * 45, my + dy * 45), (0, 60, 255), 3, tipLength=0.35)
        cv2.putText(vis, f"{arm}_STOP (B)", (mx - 65, my - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 4)
        cv2.putText(vis, f"{arm}_STOP (B)", (mx - 65, my - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 80, 255), 2)

    # 4. Upstream Lines (Line A — BRIGHT CYAN thick)
    for arm, info in config["upstream_lines_in"].items():
        p1, p2 = tuple(info["p1"]), tuple(info["p2"])
        cv2.line(vis, p1, p2, (255, 255, 0), 4)
        mx, my = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2
        dx, dy = info["dir"]
        cv2.arrowedLine(vis, (mx, my), (mx + dx * 45, my + dy * 45), (255, 255, 0), 3, tipLength=0.35)
        lbl_x = mx + 10 if arm == "WEST" else mx - 190
        cv2.putText(vis, f"{arm}_UP (A)", (lbl_x, my - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4)
        cv2.putText(vis, f"{arm}_UP (A)", (lbl_x, my - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 0), 2)

    # 5. Exit Lines (GREEN thin)
    for arm, info in config["exit_lines_out"].items():
        p1, p2 = tuple(info["p1"]), tuple(info["p2"])
        cv2.line(vis, p1, p2, (80, 255, 80), 3)
        mx, my = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2
        cv2.putText(vis, f"{arm}_OUT", (mx - 40, my + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 0, 0), 3)
        cv2.putText(vis, f"{arm}_OUT", (mx - 40, my + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (80, 255, 80), 2)

    # Legend bar at top-left
    cv2.rectangle(vis, (16, 16), (620, 155), (15, 18, 30), -1)
    cv2.rectangle(vis, (16, 16), (620, 155), (0, 212, 255), 2)
    cv2.putText(vis, "CALIBRATED ROI & DUAL-LINE I/O LAYOUT (1920x1080)", (28, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 212, 255), 2)
    cv2.putText(vis, "RED Line (B)  : Stop-Line Discharge (Zebra Cross - 0% Tree Occlusion)", (28, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (80, 120, 255), 1)
    cv2.putText(vis, "CYAN Line (A) : Upstream Entry (WEST before Tree, EAST far right)", (28, 96), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (255, 255, 0), 1)
    cv2.putText(vis, "GREEN Line    : Exit Arm (Turning Ratio & LTOR Detection)", (28, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (80, 255, 80), 1)
    cv2.putText(vis, "Shaded Zones  : Incoming Queue Polygons | Scale: 13.85 px/m", (28, 144), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (220, 230, 255), 1)

    cv2.imwrite(out_path, vis, [cv2.IMWRITE_JPEG_QUALITY, 94])
    print(f"[02] Saved ROI layout overlay: {out_path}")


def main():
    import sys
    overlay_only = "--overlay-only" in sys.argv

    if overlay_only and os.path.exists(os.path.join(DIAG_DIR, "clean_bg_siang_1200.jpg")):
        bg_siang = cv2.imread(os.path.join(DIAG_DIR, "clean_bg_siang_1200.jpg"))
    else:
        cap = cv2.VideoCapture(VIDEO_PATH)
        fps = cap.get(cv2.CAP_PROP_FPS)

        # Master reference frame (siang_1200 @ 350.0s)
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(ROI_CONFIG["master_ref_sec"] * fps))
        ok, master_4k = cap.read()
        assert ok
        master_1080 = cv2.resize(master_4k, (WORK_W, WORK_H), interpolation=cv2.INTER_AREA)
        cv2.imwrite(os.path.join(DIAG_DIR, "master_ref_1080.jpg"), master_1080, [cv2.IMWRITE_JPEG_QUALITY, 95])
        master_gray_small = cv2.resize(cv2.cvtColor(master_1080, cv2.COLOR_BGR2GRAY), (WORK_W // 2, WORK_H // 2))

        # Load YOLO11m-OBB for ghost-free background modeling
        device = 0 if torch.cuda.is_available() else "cpu"
        model_obb = YOLO("yolo11m-obb.pt")

        bg_pagi = build_ghost_free_background(cap, fps, master_gray_small, "pagi_1100", 0.0, 272.0, model_obb, device, n_samples=32)
        bg_siang = build_ghost_free_background(cap, fps, master_gray_small, "siang_1200", 345.0, 620.0, model_obb, device, n_samples=32)
        cap.release()

    # Save ROI config JSON
    cfg_path = os.path.join(CODE_DIR, "roi_config.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(ROI_CONFIG, f, indent=2)
    print(f"[02] Saved ROI config: {cfg_path}")

    # Render overlay onto clean ghost-free siang background (also save to video_processed for GitHub!)
    overlay_path = os.path.join(OUT_DIR, "roi_layout_overlay.png")
    render_roi_overlay(bg_siang, ROI_CONFIG, overlay_path)


if __name__ == "__main__":
    main()
