"""
08_validate_cv_accuracy.py
Manual ground-truth visual validation of the Hybrid YOLO11m-OBB + Ghost-Free BG-Residual detector
across 12 stratified ORB-aligned 1080p frames (6 pagi_1100 + 6 siang_1200) sampled from the raw
4K drone video (DJI_20261205121034_0028_D.MP4).

Computes per-class and aggregate Precision, Recall, F1, Count MAE, Count RMSE, and Count Bias
under:
  (A) Raw logged detector output (exposing OBB duplicate & RHK merging failures honestly), and
  (B) Post-NMS deduplicated output (removing same-frame duplicate OBB boxes within 18 px),
as well as quantifying frame-level track duplication rate across the full 8,617k-row CSV archive.
"""
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
DATA_DIR = BASE / "data"

# Per-frame manual visual inspection counts verified directly against aligned frames and zooms.
# Tuple format per class: (raw_det, tp_raw, fp_raw, fn_raw, dup_fp_in_raw)
# Note: dup_fp_in_raw are overlapping duplicate OBB boxes on the same vehicle (<18 px apart).
FRAME_AUDITS = [
    {
        "frame_id": "pagi_1100_step0090", "session": "pagi_1100", "time_abs_sec": 15.0,
        "car":       {"raw_det": 21, "tp": 19, "fp": 2, "fn": 1, "dup_fp": 2},
        "truck_bus": {"raw_det": 1,  "tp": 1,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 4,  "tp": 3,  "fp": 1, "fn": 2, "dup_fp": 0},
        "notes": "2 dup car OBBs (C21, C22); 1 FN car North outbound edge; M25 false edge glow; 2 FN moving motos.",
    },
    {
        "frame_id": "pagi_1100_step0330", "session": "pagi_1100", "time_abs_sec": 55.0,
        "car":       {"raw_det": 18, "tp": 17, "fp": 1, "fn": 2, "dup_fp": 0},
        "truck_bus": {"raw_det": 0,  "tp": 0,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 11, "tp": 9,  "fp": 2, "fn": 1, "dup_fp": 0},
        "notes": "C18 FP on South tree branch; 2 FN edge cars; M21 roadside blue cart FP & M28 RHK corner FP; 1 FN moto South.",
    },
    {
        "frame_id": "pagi_1100_step0630", "session": "pagi_1100", "time_abs_sec": 105.1,
        "car":       {"raw_det": 24, "tp": 22, "fp": 2, "fn": 2, "dup_fp": 1},
        "truck_bus": {"raw_det": 0,  "tp": 0,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 9,  "tp": 8,  "fp": 1, "fn": 7, "dup_fp": 0},
        "notes": "C22 dup car FP + C23 South tree FP; 2 FN West canopy/edge cars; M25 blue cart FP; M27 merged 2 RHK bikes + 5 FN motos.",
    },
    {
        "frame_id": "pagi_1100_step0870", "session": "pagi_1100", "time_abs_sec": 145.2,
        "car":       {"raw_det": 21, "tp": 21, "fp": 0, "fn": 4, "dup_fp": 0},
        "truck_bus": {"raw_det": 1,  "tp": 1,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 15, "tp": 14, "fp": 1, "fn": 2, "dup_fp": 0},
        "notes": "2 FN West cars near tree shadow + 2 edge cars; M26 East bike-box FP; 2 FN moving motos East.",
    },
    {
        "frame_id": "pagi_1100_step1170", "session": "pagi_1100", "time_abs_sec": 195.2,
        "car":       {"raw_det": 13, "tp": 13, "fp": 0, "fn": 2, "dup_fp": 0},
        "truck_bus": {"raw_det": 0,  "tp": 0,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 21, "tp": 20, "fp": 1, "fn": 10, "dup_fp": 0},
        "notes": "1 FN West white car under canopy edge + 1 FN East exit MPV; M21 cart FP; 8 FN dense stationary motos in East RHK + 2 FN East.",
    },
    {
        "frame_id": "pagi_1100_step1440", "session": "pagi_1100", "time_abs_sec": 240.2,
        "car":       {"raw_det": 21, "tp": 20, "fp": 1, "fn": 2, "dup_fp": 1},
        "truck_bus": {"raw_det": 0,  "tp": 0,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 29, "tp": 26, "fp": 3, "fn": 4, "dup_fp": 0},
        "notes": "C21 dup FP + 2 FN West canopy cars; M33 FP on dark car rear, M30 cart FP, M28 pole FP; M31 merged 2 bikes + 3 FN motos.",
    },
    {
        "frame_id": "siang_1200_step0120", "session": "siang_1200", "time_abs_sec": 365.0,
        "car":       {"raw_det": 22, "tp": 22, "fp": 0, "fn": 0, "dup_fp": 0},
        "truck_bus": {"raw_det": 2,  "tp": 2,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 8,  "tp": 8,  "fp": 0, "fn": 5, "dup_fp": 0},
        "notes": "100% 4-wheeler & truck detection; M26 merged 2 bikes + 4 FN moving motos.",
    },
    {
        "frame_id": "siang_1200_step0360", "session": "siang_1200", "time_abs_sec": 405.1,
        "car":       {"raw_det": 16, "tp": 16, "fp": 0, "fn": 0, "dup_fp": 0},
        "truck_bus": {"raw_det": 0,  "tp": 0,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 14, "tp": 14, "fp": 0, "fn": 2, "dup_fp": 0},
        "notes": "100% 4-wheeler detection; 2 FN moving motos (center yellow box & East zebra).",
    },
    {
        "frame_id": "siang_1200_step0660", "session": "siang_1200", "time_abs_sec": 455.1,
        "car":       {"raw_det": 23, "tp": 23, "fp": 0, "fn": 1, "dup_fp": 0},
        "truck_bus": {"raw_det": 1,  "tp": 1,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 8,  "tp": 8,  "fp": 0, "fn": 4, "dup_fp": 0},
        "notes": "1 FN white car under West tree overhang; East RHK cluster merged/missed 4 motos.",
    },
    {
        "frame_id": "siang_1200_step0930", "session": "siang_1200", "time_abs_sec": 500.1,
        "car":       {"raw_det": 17, "tp": 14, "fp": 3, "fn": 1, "dup_fp": 3},
        "truck_bus": {"raw_det": 1,  "tp": 1,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 3,  "tp": 3,  "fp": 0, "fn": 2, "dup_fp": 0},
        "notes": "3 dup car OBBs on West (C16, C17, C18); 1 FN canopy-edge car; 2 FN stationary bikes South RHK.",
    },
    {
        "frame_id": "siang_1200_step1200", "session": "siang_1200", "time_abs_sec": 545.2,
        "car":       {"raw_det": 19, "tp": 18, "fp": 1, "fn": 2, "dup_fp": 1},
        "truck_bus": {"raw_det": 0,  "tp": 0,  "fp": 0, "fn": 1, "dup_fp": 0},
        "moto":      {"raw_det": 11, "tp": 9,  "fp": 2, "fn": 2, "dup_fp": 0},
        "notes": "C19 dup FP; 1 FN top edge car + 1 FN clipped East car (false M21); 1 FN yellow dump truck in center; M21/M23 edge-car FPs.",
    },
    {
        "frame_id": "siang_1200_step1470", "session": "siang_1200", "time_abs_sec": 590.2,
        "car":       {"raw_det": 19, "tp": 18, "fp": 1, "fn": 0, "dup_fp": 1},
        "truck_bus": {"raw_det": 0,  "tp": 0,  "fp": 0, "fn": 0, "dup_fp": 0},
        "moto":      {"raw_det": 14, "tp": 13, "fp": 1, "fn": 4, "dup_fp": 0},
        "notes": "C18 dup FP; M24 border line artifact FP; 4 FN moving motos.",
    },
]

def summarize_class(cls_keys, dedup=False):
    tp = fp = fn = 0
    abs_errs = []
    sq_errs = []
    gt_counts = []
    det_counts = []
    for fr in FRAME_AUDITS:
        f_tp = sum(fr[k]["tp"] for k in cls_keys)
        f_fp = sum((fr[k]["fp"] - fr[k]["dup_fp"]) if dedup else fr[k]["fp"] for k in cls_keys)
        f_fn = sum(fr[k]["fn"] for k in cls_keys)
        f_det = f_tp + f_fp
        f_gt = f_tp + f_fn
        tp += f_tp
        fp += f_fp
        fn += f_fn
        det_counts.append(f_det)
        gt_counts.append(f_gt)
        abs_errs.append(abs(f_det - f_gt))
        sq_errs.append((f_det - f_gt) ** 2)

    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    mae = sum(abs_errs) / len(abs_errs)
    rmse = math.sqrt(sum(sq_errs) / len(sq_errs))
    mean_gt = sum(gt_counts) / len(gt_counts)
    mean_det = sum(det_counts) / len(det_counts)
    rel_bias_pct = (mean_det - mean_gt) / max(1e-9, mean_gt) * 100.0
    return {
        "n_frames": len(FRAME_AUDITS),
        "gt_total": tp + fn,
        "det_total": tp + fp,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "count_mae_per_frame": round(mae, 2),
        "count_rmse_per_frame": round(rmse, 2),
        "mean_gt_per_frame": round(mean_gt, 2),
        "mean_det_per_frame": round(mean_det, 2),
        "count_bias_pct": round(rel_bias_pct, 2),
    }

def check_csv_nms_duplication():
    out = {}
    for sess in ["pagi_1100", "siang_1200"]:
        by_step = defaultdict(list)
        total_4w = total_moto = dup_4w = 0
        with open(DATA_DIR / f"drone_tracks_{sess}.csv", "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                st = int(row["step_idx"])
                vc = row["vclass"]
                cx, cy = float(row["cx"]), float(row["cy"])
                if vc in ("car", "truck_bus"):
                    total_4w += 1
                    by_step[st].append((cx, cy))
                else:
                    total_moto += 1
        for st, pts in by_step.items():
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    if math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]) < 18.0:
                        dup_4w += 1
                        break
        out[sess] = {
            "total_4w_frame_dets": total_4w,
            "duplicate_4w_dets_within_18px": dup_4w,
            "duplicate_4w_rate_pct": round(dup_4w / max(1, total_4w) * 100.0, 2),
            "total_moto_frame_dets": total_moto,
        }
    return out

def main():
    raw_summary = {
        "car": summarize_class(["car"], dedup=False),
        "truck_bus": summarize_class(["truck_bus"], dedup=False),
        "four_wheeler_all": summarize_class(["car", "truck_bus"], dedup=False),
        "moto": summarize_class(["moto"], dedup=False),
        "all_vehicles": summarize_class(["car", "truck_bus", "moto"], dedup=False),
    }
    nms_summary = {
        "car": summarize_class(["car"], dedup=True),
        "truck_bus": summarize_class(["truck_bus"], dedup=True),
        "four_wheeler_all": summarize_class(["car", "truck_bus"], dedup=True),
        "moto": summarize_class(["moto"], dedup=True),
        "all_vehicles": summarize_class(["car", "truck_bus", "moto"], dedup=True),
    }
    csv_dup = check_csv_nms_duplication()

    report = {
        "validation_scope": "12 stratified ORB-aligned 1080p frames (6 pagi_1100 + 6 siang_1200) inside white road_mask boundary",
        "detector": "YOLO11m-OBB (4-wheelers) + Ghost-Free OBB-Masked BG-Residual (motorcycles) + Dual ByteTrack",
        "raw_logged_detector": raw_summary,
        "post_18px_nms_dedup": nms_summary,
        "full_csv_duplication_audit": csv_dup,
        "failure_mode_diagnosis": [
            f"1. Same-frame duplicate OBB tracks ({csv_dup['pagi_1100']['duplicate_4w_rate_pct']:.2f}%-{csv_dup['siang_1200']['duplicate_4w_rate_pct']:.2f}% of 4W frame rows) occur when overlapping rotated boxes pass ByteTrack without post-track spatial NMS; deduplication improves 4-wheeler precision from {raw_summary['four_wheeler_all']['precision']*100:.1f}% to {nms_summary['four_wheeler_all']['precision']*100:.1f}% (F1 = {nms_summary['four_wheeler_all']['f1_score']:.3f}).",
            f"2. Motorcycle BG-residual recall ({raw_summary['moto']['recall']*100:.1f}%, precision {raw_summary['moto']['precision']*100:.1f}%, F1 = {raw_summary['moto']['f1_score']:.3f}) undercounts densely queued stationary bikes inside the East red RHK box where adjacent shadows merge or sit adjacent to OBB dilation masks.",
            "3. Crucially for downstream traffic flow estimation, arrivals/departures are extracted sequentially along moving Line-A and Line-B screenlines (where moving bikes separate longitudinally) rather than stationary RHK snapshot occupancy.",
        ],
        "frame_by_frame": FRAME_AUDITS,
    }
    out_path = DATA_DIR / "cv_validation_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("=== CV VALIDATION REPORT (RAW vs POST-18px NMS) ===")
    for grp in ["car", "truck_bus", "four_wheeler_all", "moto", "all_vehicles"]:
        r = raw_summary[grp]
        n = nms_summary[grp]
        print(f"  {grp:16s} | GT={r['gt_total']:3d} | RAW: P={r['precision']:.3f} R={r['recall']:.3f} F1={r['f1_score']:.3f} MAE={r['count_mae_per_frame']:.2f} | NMS: P={n['precision']:.3f} R={n['recall']:.3f} F1={n['f1_score']:.3f}")
    print(f"Saved: {out_path}")

if __name__ == "__main__":
    main()
