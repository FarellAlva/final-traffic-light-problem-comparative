"""
01_prepare_segments.py
Step 1 of Drone Real Traffic Pipeline:
- Verifies video metadata & extracts reference frames for:
    * Segmen 1 (Pagi 11:00 WIB):  00:00 - 04:32 (0s - 272s)
    * Segmen 2 (Siang 12:00 WIB): 05:45 - 10:20 (345s - 620s)
- Measures camera hover drift (translation px & rotation deg) via ORB+RANSAC homography
  every 15 seconds within each segment AND between Pagi vs Siang reference frames.
- Exports a 12-frame sequence (every 2 seconds) around a signal transition to visually
  check LTOR (left-turn on red) and lane movement directions.
- Benchmarks YOLO detectors on a 4K frame (yolo11m-obb vs yolo11m 2x2 tiling) to pick
  the best detector for top-down cars, motorcycles, buses, and trucks.
"""

import os
import sys
import json
import math
import time
import cv2
import numpy as np

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
BASELINE_DIR = os.path.dirname(CODE_DIR)
VIDEO_PATH = os.path.join(BASELINE_DIR, "video_drone_real", "DJI_20261205121034_0028_D.MP4")
OUT_DIR = os.path.join(BASELINE_DIR, "video_processed")
DIAG_DIR = os.path.join(CODE_DIR, "diagnostics")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(DIAG_DIR, exist_ok=True)

SEGMENTS = {
    "pagi_1100": {"start_sec": 0.0, "end_sec": 272.0, "label": "Sesi 1: Pagi (11:00 WIB)"},
    "siang_1200": {"start_sec": 345.0, "end_sec": 620.0, "label": "Sesi 2: Siang (12:00 WIB)"},
}


def compute_homography_drift(ref_gray_small, cur_gray_small, scale_inv: float):
    """Computes affine/homography drift between two downscaled grayscale frames."""
    orb = cv2.ORB_create(nfeatures=2000)
    kp1, des1 = orb.detectAndCompute(ref_gray_small, None)
    kp2, des2 = orb.detectAndCompute(cur_gray_small, None)
    if des1 is None or des2 is None or len(kp1) < 20 or len(kp2) < 20:
        return None

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(des1, des2)
    matches = sorted(matches, key=lambda m: m.distance)[:400]
    if len(matches) < 15:
        return None

    src_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp1[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)

    M, inliers = cv2.estimateAffinePartial2D(src_pts, dst_pts, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None:
        return None

    tx = float(M[0, 2]) * scale_inv
    ty = float(M[1, 2]) * scale_inv
    angle_deg = math.degrees(math.atan2(float(M[1, 0]), float(M[0, 0])))
    scale = math.hypot(float(M[0, 0]), float(M[1, 0]))
    inlier_ratio = float(np.sum(inliers)) / len(matches) if inliers is not None else 0.0
    return {
        "tx_px_4k": round(tx, 2),
        "ty_px_4k": round(ty, 2),
        "shift_mag_px_4k": round(math.hypot(tx, ty), 2),
        "angle_deg": round(angle_deg, 3),
        "scale": round(scale, 4),
        "inlier_ratio": round(inlier_ratio, 3),
    }


def inspect_video_and_drift():
    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {VIDEO_PATH}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = n_frames / fps

    print(f"[01] Video: {w}x{h} @ {fps:.3f} fps, {n_frames} frames ({duration:.2f}s)")

    # Scale for fast ORB drift check (960x540 -> scale_inv = 4.0)
    sw, sh = w // 4, h // 4
    scale_inv = float(w) / sw

    report = {
        "video_path": VIDEO_PATH,
        "width": w,
        "height": h,
        "fps": round(fps, 4),
        "total_frames": n_frames,
        "duration_sec": round(duration, 2),
        "segments": {},
    }

    ref_grays = {}
    ref_frames_4k = {}

    # Sample frames at start, middle, end + every 20s for drift
    for seg_key, seg in SEGMENTS.items():
        s0, s1 = seg["start_sec"], seg["end_sec"]
        # Use s0 + 5s as clean reference frame (avoid any boundary artifact)
        ref_sec = s0 + 5.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(ref_sec * fps))
        ok, ref_frame = cap.read()
        if not ok:
            raise RuntimeError(f"Failed reading ref frame for {seg_key} at {ref_sec}s")

        ref_frames_4k[seg_key] = ref_frame
        ref_small = cv2.resize(cv2.cvtColor(ref_frame, cv2.COLOR_BGR2GRAY), (sw, sh))
        ref_grays[seg_key] = ref_small

        # Save 1920x1080 reference preview for easy visual inspection
        ref_1080 = cv2.resize(ref_frame, (1920, 1080), interpolation=cv2.INTER_AREA)
        ref_path = os.path.join(DIAG_DIR, f"ref_{seg_key}.jpg")
        cv2.imwrite(ref_path, ref_1080, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(f"[01] Saved reference frame: {ref_path}")

        drift_samples = []
        t = s0
        while t <= s1:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
            ok, frm = cap.read()
            if ok:
                cur_small = cv2.resize(cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY), (sw, sh))
                d = compute_homography_drift(ref_small, cur_small, scale_inv)
                if d:
                    d["time_sec"] = round(t, 1)
                    drift_samples.append(d)
            t += 20.0

        max_shift = max((d["shift_mag_px_4k"] for d in drift_samples), default=0.0)
        max_angle = max((abs(d["angle_deg"]) for d in drift_samples), default=0.0)
        print(f"[01] {seg_key}: max_shift={max_shift:.1f} px (4K), max_angle={max_angle:.2f} deg over {len(drift_samples)} checks")

        report["segments"][seg_key] = {
            "start_sec": s0,
            "end_sec": s1,
            "duration_sec": s1 - s0,
            "ref_sec": ref_sec,
            "max_shift_px_4k": max_shift,
            "max_angle_deg": max_angle,
            "drift_samples": drift_samples,
        }

    # Also check drift BETWEEN pagi_1100 ref and siang_1200 ref!
    cross_drift = compute_homography_drift(ref_grays["pagi_1100"], ref_grays["siang_1200"], scale_inv)
    report["cross_segment_drift_pagi_to_siang"] = cross_drift
    print(f"[01] Cross-segment drift (Pagi -> Siang): {cross_drift}")

    # Create a 3x4 contact sheet across the whole video (every 60s from 0 to 660s)
    tiles = []
    for idx in range(12):
        sec = idx * 60.0 + 5.0
        if sec >= duration - 1:
            sec = duration - 2
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(sec * fps))
        ok, frm = cap.read()
        if ok:
            tile = cv2.resize(frm, (640, 360), interpolation=cv2.INTER_AREA)
            mm, ss = int(sec // 60), int(sec % 60)
            tag = "PAGI" if sec <= 272 else ("SIANG" if 345 <= sec <= 620 else "SKIP")
            color = (0, 255, 120) if tag == "PAGI" else ((0, 215, 255) if tag == "SIANG" else (80, 80, 255))
            cv2.rectangle(tile, (8, 8), (240, 48), (0, 0, 0), -1)
            cv2.putText(tile, f"{mm:02d}:{ss:02d} [{tag}]", (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.85, color, 2)
            tiles.append(tile)
    if len(tiles) == 12:
        rows = [np.hstack(tiles[r * 4:(r + 1) * 4]) for r in range(3)]
        sheet = np.vstack(rows)
        sheet_path = os.path.join(DIAG_DIR, "contact_sheet_full_video.jpg")
        cv2.imwrite(sheet_path, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(f"[01] Saved full video contact sheet: {sheet_path}")

    cap.release()

    rep_path = os.path.join(DIAG_DIR, "video_inspection_report.json")
    with open(rep_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"[01] Saved inspection report: {rep_path}")
    return ref_frames_4k, report


def benchmark_detectors(sample_frame_4k):
    """
    Benchmarks YOLO11m (4K 2x2 tiled + full imgsz=1280) vs YOLO11m-OBB (aerial DOTAv1)
    on a single 4K frame to compare vehicle + motorcycle detection quality and GPU speed.
    """
    import torch
    from ultralytics import YOLO

    device = 0 if torch.cuda.is_available() else "cpu"
    print(f"\n[01-BENCH] Running detector benchmark on device={device} ({torch.cuda.get_device_name(0) if device == 0 else 'CPU'})")
    h, w = sample_frame_4k.shape[:2]

    results_summary = {}

    # --- Test 1: YOLO11m standard COCO @ imgsz=1280 (single pass) ---
    try:
        model_coco = YOLO("yolo11m.pt")
        # Warmup
        _ = model_coco.predict(sample_frame_4k, imgsz=1280, conf=0.20, classes=[2, 3, 5, 7], device=device, half=(device == 0), verbose=False)
        t0 = time.perf_counter()
        res1 = model_coco.predict(sample_frame_4k, imgsz=1280, conf=0.20, classes=[2, 3, 5, 7], device=device, half=(device == 0), verbose=False)[0]
        dt1 = time.perf_counter() - t0
        cls_counts1 = {}
        for c in res1.boxes.cls.cpu().numpy().astype(int):
            name = res1.names[c]
            cls_counts1[name] = cls_counts1.get(name, 0) + 1
        vis1 = cv2.resize(res1.plot(line_width=3, font_size=1.0), (1920, 1080))
        cv2.imwrite(os.path.join(DIAG_DIR, "bench_yolo11m_1280.jpg"), vis1, [cv2.IMWRITE_JPEG_QUALITY, 90])
        results_summary["yolo11m_full_1280"] = {
            "ms_per_frame": round(dt1 * 1000, 1),
            "total_detections": int(len(res1.boxes)),
            "class_counts": cls_counts1,
        }
        print(f"  [1] yolo11m full imgsz=1280: {dt1*1000:.1f} ms | total={len(res1.boxes)} | {cls_counts1}")

        # --- Test 2: YOLO11m standard COCO with 2x2 overlapping tiles (imgsz=1024 per tile) ---
        overlap = 160
        mx, my = w // 2, h // 2
        tile_coords = [
            (0, 0, mx + overlap, my + overlap),
            (mx - overlap, 0, w, my + overlap),
            (0, my - overlap, mx + overlap, h),
            (mx - overlap, my - overlap, w, h),
        ]
        crops = [sample_frame_4k[y1:y2, x1:x2] for (x1, y1, x2, y2) in tile_coords]
        t0 = time.perf_counter()
        tile_preds = model_coco.predict(crops, imgsz=1024, conf=0.22, classes=[2, 3, 5, 7], device=device, half=(device == 0), verbose=False)
        # Merge boxes via NMS
        all_boxes, all_scores, all_cls = [], [], []
        for (x1, y1, _, _), tp in zip(tile_coords, tile_preds):
            b = tp.boxes.xyxy.cpu().numpy()
            if len(b) == 0:
                continue
            b[:, [0, 2]] += x1
            b[:, [1, 3]] += y1
            all_boxes.append(b)
            all_scores.append(tp.boxes.conf.cpu().numpy())
            all_cls.append(tp.boxes.cls.cpu().numpy().astype(int))
        if all_boxes:
            boxes_cat = np.vstack(all_boxes)
            scores_cat = np.concatenate(all_scores)
            cls_cat = np.concatenate(all_cls)
            # Class-agnostic NMS using cv2.dnn.NMSBoxes
            xywh = [[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])] for b in boxes_cat]
            keep = cv2.dnn.NMSBoxes(xywh, scores_cat.tolist(), score_threshold=0.22, nms_threshold=0.45)
            keep_idx = np.array(keep).flatten() if len(keep) > 0 else np.array([], dtype=int)
        else:
            keep_idx = np.array([], dtype=int)
            boxes_cat, scores_cat, cls_cat = np.empty((0, 4)), np.array([]), np.array([])
        dt2 = time.perf_counter() - t0

        cls_counts2 = {}
        vis2 = sample_frame_4k.copy()
        colors = {2: (0, 255, 100), 3: (0, 200, 255), 5: (255, 100, 0), 7: (255, 0, 200)}
        for idx in keep_idx:
            c = int(cls_cat[idx])
            name = model_coco.names[c]
            cls_counts2[name] = cls_counts2.get(name, 0) + 1
            x1, y1, x2, y2 = boxes_cat[idx].astype(int)
            col = colors.get(c, (255, 255, 255))
            cv2.rectangle(vis2, (x1, y1), (x2, y2), col, 3)
            cv2.putText(vis2, f"{name[:4]} {scores_cat[idx]:.2f}", (x1, max(20, y1 - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2)
        vis2_1080 = cv2.resize(vis2, (1920, 1080))
        cv2.imwrite(os.path.join(DIAG_DIR, "bench_yolo11m_tiled2x2.jpg"), vis2_1080, [cv2.IMWRITE_JPEG_QUALITY, 90])
        results_summary["yolo11m_tiled_2x2_1024"] = {
            "ms_per_frame": round(dt2 * 1000, 1),
            "total_detections": int(len(keep_idx)),
            "class_counts": cls_counts2,
        }
        print(f"  [2] yolo11m 2x2 tiled imgsz=1024: {dt2*1000:.1f} ms | total={len(keep_idx)} | {cls_counts2}")
    except Exception as e:
        print(f"  [ERR] YOLO11m COCO failed: {e}")

    # --- Test 3: YOLO11m-OBB (DOTAv1 aerial dataset: small-vehicle=10, large-vehicle=9) ---
    try:
        model_obb = YOLO("yolo11m-obb.pt")
        _ = model_obb.predict(sample_frame_4k, imgsz=1280, conf=0.25, device=device, half=(device == 0), verbose=False)
        t0 = time.perf_counter()
        res3 = model_obb.predict(sample_frame_4k, imgsz=1280, conf=0.25, device=device, half=(device == 0), verbose=False)[0]
        dt3 = time.perf_counter() - t0
        cls_counts3 = {}
        if res3.obb is not None:
            for c in res3.obb.cls.cpu().numpy().astype(int):
                name = res3.names[c]
                cls_counts3[name] = cls_counts3.get(name, 0) + 1
        vis3 = cv2.resize(res3.plot(line_width=3, font_size=1.0), (1920, 1080))
        cv2.imwrite(os.path.join(DIAG_DIR, "bench_yolo11m_obb_1280.jpg"), vis3, [cv2.IMWRITE_JPEG_QUALITY, 90])
        results_summary["yolo11m_obb_1280"] = {
            "ms_per_frame": round(dt3 * 1000, 1),
            "total_detections": int(len(res3.obb)) if res3.obb is not None else 0,
            "class_counts": cls_counts3,
        }
        print(f"  [3] yolo11m-obb imgsz=1280: {dt3*1000:.1f} ms | total={results_summary['yolo11m_obb_1280']['total_detections']} | {cls_counts3}")
    except Exception as e:
        print(f"  [ERR] YOLO11m-OBB failed: {e}")

    bench_path = os.path.join(DIAG_DIR, "detector_benchmark.json")
    with open(bench_path, "w", encoding="utf-8") as f:
        json.dump(results_summary, f, indent=2)
    print(f"[01-BENCH] Saved benchmark results: {bench_path}")


if __name__ == "__main__":
    ref_frames, _ = inspect_video_and_drift()
    # Benchmark on siang_1200 reference frame (usually busy with both cars & motorcycles)
    benchmark_detectors(ref_frames["siang_1200"])
