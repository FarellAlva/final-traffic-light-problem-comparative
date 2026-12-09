"""
01b_test_hybrid_detector.py
Tests a domain-specialized top-down 4K detector combining:
  1. YOLO11m-OBB (DOTAv1 aerial model) for 4-wheeled vehicles (car/MPV vs truck/bus by physical OBB length)
  2. Stabilized Temporal-Median Background Subtraction (strictly inside road mask & outside OBB boxes)
     to catch small top-down motorcycles (both moving and queued on RHK) with high precision!
"""

import os
import time
import math
import cv2
import numpy as np
import torch
from ultralytics import YOLO

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
BASELINE_DIR = os.path.dirname(CODE_DIR)
VIDEO_PATH = os.path.join(BASELINE_DIR, "video_drone_real", "DJI_20261205121034_0028_D.MP4")
DIAG_DIR = os.path.join(CODE_DIR, "diagnostics")


def align_frame_to_ref(ref_gray_small, cur_frame_4k, sw, sh, scale_inv):
    """Aligns 4K frame to reference frame using ORB + RANSAC partial affine."""
    h, w = cur_frame_4k.shape[:2]
    cur_small = cv2.resize(cv2.cvtColor(cur_frame_4k, cv2.COLOR_BGR2GRAY), (sw, sh))
    orb = cv2.ORB_create(nfeatures=1500)
    kp1, des1 = orb.detectAndCompute(ref_gray_small, None)
    kp2, des2 = orb.detectAndCompute(cur_small, None)
    if des1 is None or des2 is None or len(kp1) < 20 or len(kp2) < 20:
        return cur_frame_4k
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = sorted(bf.match(des1, des2), key=lambda m: m.distance)[:350]
    if len(matches) < 15:
        return cur_frame_4k
    src_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp1[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
    M, _ = cv2.estimateAffinePartial2D(src_pts, dst_pts, method=cv2.RANSAC, ransacReprojThreshold=3.0)
    if M is None:
        return cur_frame_4k
    M_4k = M.copy()
    M_4k[0, 2] *= scale_inv
    M_4k[1, 2] *= scale_inv
    return cv2.warpAffine(cur_frame_4k, M_4k, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def build_road_mask(w, h):
    """
    Creates an approximate road surface mask covering the 4 arms and central intersection
    (excluding buildings, parking lots, and trees) in 4K (3840x2160) normalized coordinates.
    """
    mask = np.zeros((h, w), dtype=np.uint8)
    # Horizontal corridor (West + Center + East road body)
    # West road y in [0.33, 0.57], East road y in [0.38, 0.69]
    poly_horiz = np.array([
        [int(0.00 * w), int(0.33 * h)],
        [int(0.38 * w), int(0.35 * h)],
        [int(0.62 * w), int(0.37 * h)],
        [int(1.00 * w), int(0.40 * h)],
        [int(1.00 * w), int(0.68 * h)],
        [int(0.62 * w), int(0.69 * h)],
        [int(0.38 * w), int(0.66 * h)],
        [int(0.00 * w), int(0.57 * h)],
    ], dtype=np.int32)
    # Vertical corridor (North + Center + South road body)
    poly_vert = np.array([
        [int(0.42 * w), int(0.00 * h)],
        [int(0.58 * w), int(0.00 * h)],
        [int(0.62 * w), int(0.36 * h)],
        [int(0.60 * w), int(0.70 * h)],
        [int(0.57 * w), int(1.00 * h)],
        [int(0.41 * w), int(1.00 * h)],
        [int(0.40 * w), int(0.66 * h)],
        [int(0.38 * w), int(0.35 * h)],
    ], dtype=np.int32)
    cv2.fillPoly(mask, [poly_horiz], 255)
    cv2.fillPoly(mask, [poly_vert], 255)
    return mask


def main():
    cap = cv2.VideoCapture(VIDEO_PATH)
    fps = cap.get(cv2.CAP_PROP_FPS)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    sw, sh = w // 4, h // 4
    scale_inv = float(w) / sw

    # Reference frame of siang_1200 (at 350s = 05:50)
    ref_sec = 350.0
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(ref_sec * fps))
    ok, ref_frame = cap.read()
    assert ok
    ref_gray_small = cv2.resize(cv2.cvtColor(ref_frame, cv2.COLOR_BGR2GRAY), (sw, sh))

    # Build temporal median background across 25 frames in siang_1200 (345s..620s)
    # Compute at 1920x1080 (2x downscale) for fast memory-friendly median
    mw, mh = w // 2, h // 2
    samples = []
    t0 = time.perf_counter()
    for sec in np.linspace(348.0, 618.0, 25):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(sec * fps))
        ok, frm = cap.read()
        if ok:
            aligned = align_frame_to_ref(ref_gray_small, frm, sw, sh, scale_inv)
            samples.append(cv2.resize(aligned, (mw, mh), interpolation=cv2.INTER_AREA))
    bg_median_1080 = np.median(np.stack(samples, axis=0), axis=0).astype(np.uint8)
    print(f"[01b] Built 1080p temporal median background from {len(samples)} frames in {time.perf_counter()-t0:.2f}s")
    cv2.imwrite(os.path.join(DIAG_DIR, "median_bg_siang_1200.jpg"), bg_median_1080, [cv2.IMWRITE_JPEG_QUALITY, 90])

    # Run YOLO11m-OBB on ref_frame
    device = 0 if torch.cuda.is_available() else "cpu"
    model_obb = YOLO("yolo11m-obb.pt")
    res = model_obb.predict(ref_frame, imgsz=1280, conf=0.25, device=device, half=(device == 0), verbose=False)[0]

    road_mask_1080 = build_road_mask(mw, mh)
    frame_1080 = cv2.resize(ref_frame, (mw, mh), interpolation=cv2.INTER_AREA)

    # Mask out all detected OBB vehicles (expanded slightly) before extracting motorcycle blobs
    obb_mask_1080 = np.zeros((mh, mw), dtype=np.uint8)
    cars, trucks = [], []

    # Estimate pixel scale: from Zebra crossing & car lengths in 1080p (~1920x1080)
    # Typical car in 1080p here is ~60-90 px long (~4.4m -> ~16-18 px/m at 1080p, ~34 px/m at 4K)
    if res.obb is not None:
        xywhr = res.obb.xywhr.cpu().numpy()
        xyxyxyxy = res.obb.xyxyxyxy.cpu().numpy()
        confs = res.obb.conf.cpu().numpy()
        clss = res.obb.cls.cpu().numpy().astype(int)
        for idx in range(len(clss)):
            name = res.names[clss[idx]]
            if name not in ("small vehicle", "large vehicle"):
                continue
            cx, cy, bw, bh, rot = xywhr[idx]
            # Convert to 1080p coords
            cx_s, cy_s = int(cx / 2), int(cy / 2)
            if not (0 <= cx_s < mw and 0 <= cy_s < mh):
                continue
            if road_mask_1080[cy_s, cx_s] == 0:
                continue  # Ignore parked cars outside road corridor!
            pts_1080 = (xyxyxyxy[idx] / 2.0).astype(np.int32)
            cv2.fillPoly(obb_mask_1080, [pts_1080], 255)

            length_1080 = max(bw, bh) / 2.0
            width_1080 = min(bw, bh) / 2.0
            # Physical length classification: standard car/MPV <= 105 px @1080p (~5.8m), bus/truck > 105 px
            if length_1080 > 105.0:
                trucks.append((pts_1080, confs[idx], length_1080, width_1080))
            else:
                cars.append((pts_1080, confs[idx], length_1080, width_1080))

    # Dilate OBB mask so car shadows/edges aren't picked up as motorcycles
    obb_mask_dilated = cv2.dilate(obb_mask_1080, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))

    # Compute Lab / BGR absdiff against clean median road background
    diff = cv2.absdiff(frame_1080, bg_median_1080)
    diff_max = np.max(diff, axis=2)  # strongest channel deviation (catches dark & bright bikes even on red RHK)
    fg = ((diff_max > 28) & (road_mask_1080 > 0) & (obb_mask_dilated == 0)).astype(np.uint8) * 255

    # Clean noise & merge rider+bike into single blob
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))

    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(fg)
    motos = []
    for i in range(1, num_labels):
        x, y, bw, bh, area = stats[i]
        # Motorcycle physical size @ 1080p (~17 px/m): length ~22-55 px, width ~10-30 px, area ~120-1200 px^2
        long_side = max(bw, bh)
        short_side = min(bw, bh)
        if 110 <= area <= 1300 and 14 <= long_side <= 58 and 7 <= short_side <= 34:
            # Reject very elongated thin shadow/tree-edge artifacts
            if long_side / max(1.0, short_side) <= 4.0:
                motos.append((x, y, bw, bh, area))

    print(f"[01b] Road-masked hybrid detections on ref_siang_1200:")
    print(f"      Cars/MPVs : {len(cars)} (median L={np.median([c[2] for c in cars]):.1f}px, W={np.median([c[3] for c in cars]):.1f}px @1080p)")
    print(f"      Truck/Bus : {len(trucks)} (lengths={[round(t[2], 1) for t in trucks]})")
    print(f"      Motorcycles (BG-residual): {len(motos)}")

    # Render clean visual verification
    vis = frame_1080.copy()
    # Draw subtle road mask contour
    contours, _ = cv2.findContours(road_mask_1080, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(vis, contours, -1, (180, 180, 0), 2)

    for pts, conf, L, W in cars:
        cv2.polylines(vis, [pts], True, (0, 255, 100), 2)
        cv2.putText(vis, f"car {L:.0f}px", tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 100), 1)
    for pts, conf, L, W in trucks:
        cv2.polylines(vis, [pts], True, (255, 0, 255), 3)
        cv2.putText(vis, f"TRUCK {L:.0f}px", tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 0, 255), 2)
    for x, y, bw, bh, area in motos:
        cv2.rectangle(vis, (x - 2, y - 2), (x + bw + 2, y + bh + 2), (0, 220, 255), 2)
        cv2.putText(vis, f"moto", (x, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 220, 255), 1)

    out_path = os.path.join(DIAG_DIR, "bench_hybrid_obb_plus_moto.jpg")
    cv2.imwrite(out_path, vis, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"[01b] Saved hybrid visual check: {out_path}")
    cap.release()


if __name__ == "__main__":
    main()
