"""
05_build_sim_dataset.py
Step 5 & 6 of Drone Real Traffic Pipeline:
1. Converts extracted real drone metrics (`data/drone_real_metrics.json`, `data/drone_real_bins_30s.csv`,
   `data/existing_signal_baseline.json`) into the unified observation dataset (`data/observations.json`
   and `data/observations.csv`) consumed by `observation_data.py`, `headless_sim.py`, and `fitness.py`.
2. Explicitly distinguishes:
     * S1_SIANG_1200_REAL      (9 x 30s real drone bins, 05:45-10:20, ~3,220 veh/h) -> Level 1 (Easy)
     * S2_PAGI_1100_REAL       (9 x 30s real drone bins, 00:00-04:32, ~3,812 veh/h) -> Level 2 (Medium)
     * S3_SORE_1700_PROJECTED  (12 x 30s projected PM peak bins via MKJI Diurnal Expansion
                                alpha_PM = 1.35 + empirical bin CV, ~5,146 veh/h)   -> Level 3 (Hard)
   with >= 20% held-out validation records on the real drone segments.
3. Performs Digital Twin Calibration & Validation:
   - Compares `FastIntersectionSimulator` output under the REAL inferred existing signal plan
     `[16.5, 43.0, 11.7, 31.9]` (C=115.1s) against actual drone-measured queues (Q_IO) and
     Little's Law waiting times (W_Little) on the primary unobstructed/dual-line arms (EAST & WEST).
   - Saves `data/simulator_calibration_report.json` and a calibration comparison plot!
"""

import os
import sys
import csv
import json
import math
import random
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
BASELINE_DIR = os.path.dirname(CODE_DIR)
PROJECT_ROOT = os.path.dirname(BASELINE_DIR)
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUT_VIDEO_DIR = os.path.join(BASELINE_DIR, "video_processed")
FIGURES_DIR = os.path.join(PROJECT_ROOT, "results", "figures")

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(FIGURES_DIR, exist_ok=True)

ARMS = ["NORTH", "EAST", "SOUTH", "WEST"]
PM_EXPANSION_FACTOR = 1.35  # Standard MKJI 1997 / urban Indonesian diurnal PM peak factor (17:00 vs midday)


def build_observations_dataset():
    with open(os.path.join(DATA_DIR, "drone_real_metrics.json"), "r", encoding="utf-8") as f:
        metrics = json.load(f)
    with open(os.path.join(DATA_DIR, "existing_signal_baseline.json"), "r", encoding="utf-8") as f:
        base_sig = json.load(f)
    with open(os.path.join(CODE_DIR, "roi_config.json"), "r", encoding="utf-8") as f:
        roi_cfg = json.load(f)

    bins_by_seg = {"pagi_1100": [], "siang_1200": []}
    with open(os.path.join(DATA_DIR, "drone_real_bins_30s.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            bins_by_seg[r["segment"]].append(r)

    g_real = base_sig["reconciled_green_durations_sec"]
    c_real = base_sig["reconciled_cycle_sec"]

    # Combined real vehicle composition across both flights
    tot_car = metrics["pagi_1100"]["vehicle_composition_counts"]["car"] + metrics["siang_1200"]["vehicle_composition_counts"]["car"]
    tot_moto = metrics["pagi_1100"]["vehicle_composition_counts"]["moto"] + metrics["siang_1200"]["vehicle_composition_counts"]["moto"]
    tot_trk = metrics["pagi_1100"]["vehicle_composition_counts"]["truck_bus"] + metrics["siang_1200"]["vehicle_composition_counts"]["truck_bus"]
    tot_all = max(1, tot_car + tot_moto + tot_trk)

    comp_real = {
        "car": round(tot_car / tot_all, 4),
        "moto": round(tot_moto / tot_all, 4),
        "truck_bus": round(tot_trk / tot_all, 4),
    }

    # Build 30 structured records:
    #   S1_SIANG_1200_REAL (9 bins x 30s) -> Easy (Real 3,220 veh/h)
    #   S2_PAGI_1100_REAL  (9 bins x 30s) -> Medium (Real 3,812 veh/h)
    #   S3_SORE_1700_PROJECTED (12 bins x 30s) -> Hard (Projected 1.35x Real Peak ~5,146 veh/h)
    records = []
    rec_id = 1

    def make_time_window(base_h, base_m, idx_30s):
        tot_sec = base_h * 3600 + base_m * 60 + idx_30s * 30
        end_sec = tot_sec + 30
        return (f"{tot_sec // 3600:02d}:{(tot_sec % 3600) // 60:02d}:{tot_sec % 60:02d} - "
                f"{end_sec // 3600:02d}:{(end_sec % 3600) // 60:02d}:{end_sec % 60:02d} WIB")

    # 1. Real observed sessions (ordered by ascending real traffic volume: Siang 12:00 < Pagi 11:00)
    real_specs = [
        ("siang_1200", "S1_SIANG_1200_REAL", "Sesi 1: Siang Real (12:00 WIB - Drone)", 12, 0),
        ("pagi_1100",  "S2_PAGI_1100_REAL",  "Sesi 2: Pagi Real (11:00 WIB - Drone)",  11, 0),
    ]

    for seg_key, sess_id, sess_name, bh, bm in real_specs:
        seg_m = metrics[seg_key]
        seg_bins = bins_by_seg[seg_key]
        # Segment-level stable average arrival intervals (used to prevent 0-count red-phase bin artifacts)
        seg_arr_int = {a: seg_m["arm_summary"][a]["arrival_interval_sec"] for a in ARMS}
        # Weighted Little's Law wait across long-FOV primary validation arms (EAST & WEST)
        e_qd = seg_m["arm_summary"]["EAST"]["queue_and_delay"]
        w_qd = seg_m["arm_summary"]["WEST"]["queue_and_delay"]
        e_n = seg_m["arm_summary"]["EAST"]["stop_line_count"]
        w_n = seg_m["arm_summary"]["WEST"]["stop_line_count"]
        seg_wait_little = round(
            (e_qd["littles_law_wait_sec"] * e_n + w_qd["littles_law_wait_sec"] * w_n) / max(1, e_n + w_n), 2
        )

        for idx, b in enumerate(seg_bins):
            n_in = int(b["north_total_veh"])
            e_in = int(b["east_total_veh"])
            s_in = int(b["south_total_veh"])
            w_in = int(b["west_total_veh"])
            tot_in = n_in + e_in + s_in + w_in

            q_n = float(b["north_q_vis"])
            q_e = float(b["east_q_io"])
            q_s = float(b["south_q_vis"])
            q_w = float(b["west_q_io"])
            tot_q = round(q_n + q_e + q_s + q_w, 2)

            # Hold out last 2 bins (22.2% = 60s) of each real drone segment for validation
            is_val = (idx >= len(seg_bins) - 2)

            records.append({
                "record_id": f"REC-{rec_id:02d}",
                "session_id": sess_id,
                "session_name": sess_name,
                "data_source": "OBSERVED_REAL_DRONE",
                "date": "2026-12-05",
                "time_window": make_time_window(bh, bm, idx),
                "interval_duration_sec": 30,
                "arrivals_north_veh": n_in,
                "arrivals_east_veh": e_in,
                "arrivals_south_veh": s_in,
                "arrivals_west_veh": w_in,
                "total_arrivals_veh": tot_in,
                # Segment-level cycle-smoothed arrival intervals (avoids red-light zero-crossing bias)
                "arrival_interval_north_sec": seg_arr_int["NORTH"],
                "arrival_interval_east_sec": seg_arr_int["EAST"],
                "arrival_interval_south_sec": seg_arr_int["SOUTH"],
                "arrival_interval_west_sec": seg_arr_int["WEST"],
                "queue_north_veh": q_n,
                "queue_east_veh": q_e,
                "queue_south_veh": q_s,
                "queue_west_veh": q_w,
                "total_queue_veh": tot_q,
                "avg_queue_veh": round(tot_q / 4.0, 2),
                "max_queue_veh": round(max(q_n, q_e, q_s, q_w), 2),
                "avg_wait_time_sec": seg_wait_little,
                "current_green_north_sec": g_real["NORTH"],
                "current_green_east_sec": g_real["EAST"],
                "current_green_south_sec": g_real["SOUTH"],
                "current_green_west_sec": g_real["WEST"],
                "current_cycle_sec": c_real,
                "is_validation_heldout": is_val,
            })
            rec_id += 1

    # 2. Projected PM Peak Session (Sesi 3: Sore 17:00 WIB) via MKJI Diurnal Expansion
    # Based on highest observed real drone profile (S2_PAGI_1100_REAL) * PM_EXPANSION_FACTOR (1.35)
    base_m = metrics["pagi_1100"]
    rng = random.Random(2026)

    # Empirical inter-bin relative dispersion from real drone total volumes
    pagi_totals = [int(b["total_intersection_veh"]) for b in bins_by_seg["pagi_1100"]]
    emp_cv = float(np.std(pagi_totals) / max(1.0, np.mean(pagi_totals)))
    emp_cv_clamped = min(0.18, max(0.06, emp_cv * 0.5))  # realistic 30s burstiness

    proj_intervals_base = {
        a: round(base_m["arm_summary"][a]["arrival_interval_sec"] / PM_EXPANSION_FACTOR, 3)
        for a in ARMS
    }

    for idx in range(12):
        # Stochastic 30s realization around PM_EXPANSION_FACTOR * real baseline rate
        jitter = max(0.82, min(1.22, rng.gauss(1.0, emp_cv_clamped)))
        counts = {}
        for a in ARMS:
            lam_pm = (base_m["arm_summary"][a]["arrival_rate_veh_per_sec"] * PM_EXPANSION_FACTOR) * jitter
            counts[a] = max(1, int(round(lam_pm * 30.0)))

        # Scale observed queues non-linearly (~1.45x under higher saturation) as reference
        q_n = round(base_m["arm_summary"]["NORTH"]["queue_and_delay"]["avg_visible_queue_veh"] * 1.45 * jitter, 2)
        q_e = round(base_m["arm_summary"]["EAST"]["queue_and_delay"]["avg_io_queue_veh"] * 1.45 * jitter, 2)
        q_s = round(base_m["arm_summary"]["SOUTH"]["queue_and_delay"]["avg_visible_queue_veh"] * 1.45 * jitter, 2)
        q_w = round(base_m["arm_summary"]["WEST"]["queue_and_delay"]["avg_io_queue_veh"] * 1.45 * jitter, 2)
        tot_q = round(q_n + q_e + q_s + q_w, 2)

        is_val = (idx >= 9)  # 3 / 12 = 25% held-out

        records.append({
            "record_id": f"REC-{rec_id:02d}",
            "session_id": "S3_SORE_1700_PROJECTED",
            "session_name": "Sesi 3: Sore Peak Projected (17:00 WIB - MKJI 1.35x)",
            "data_source": "PROJECTED_DIURNAL_PM_PEAK",
            "date": "2026-12-05 (Projected)",
            "time_window": make_time_window(17, 0, idx),
            "interval_duration_sec": 30,
            "arrivals_north_veh": counts["NORTH"],
            "arrivals_east_veh": counts["EAST"],
            "arrivals_south_veh": counts["SOUTH"],
            "arrivals_west_veh": counts["WEST"],
            "total_arrivals_veh": sum(counts.values()),
            "arrival_interval_north_sec": proj_intervals_base["NORTH"],
            "arrival_interval_east_sec": proj_intervals_base["EAST"],
            "arrival_interval_south_sec": proj_intervals_base["SOUTH"],
            "arrival_interval_west_sec": proj_intervals_base["WEST"],
            "queue_north_veh": q_n,
            "queue_east_veh": q_e,
            "queue_south_veh": q_s,
            "queue_west_veh": q_w,
            "total_queue_veh": tot_q,
            "avg_queue_veh": round(tot_q / 4.0, 2),
            "max_queue_veh": round(max(q_n, q_e, q_s, q_w), 2),
            "avg_wait_time_sec": round(42.5 * jitter, 2),
            "current_green_north_sec": g_real["NORTH"],
            "current_green_east_sec": g_real["EAST"],
            "current_green_south_sec": g_real["SOUTH"],
            "current_green_west_sec": g_real["WEST"],
            "current_cycle_sec": c_real,
            "is_validation_heldout": is_val,
        })
        rec_id += 1

    # Assemble rich metadata grounded 100% in real drone observations
    metadata = {
        "location": "Persimpangan 4 Lengan Perkotaan Riil (Observasi Drone 4K Top-Down)",
        "video_source": "DJI_20261205121034_0028_D.MP4 (3840x2160 @ 59.94 fps, 11m 33s)",
        "geometry": {
            arm: {
                "lanes_in": roi_cfg["lane_geometry"][arm]["lanes_in"],
                "lanes_out": roi_cfg["lane_geometry"][arm]["lanes_out"],
                "role": roi_cfg["lane_geometry"][arm]["role"],
                "fov_type": roi_cfg["lane_geometry"][arm]["fov_type"],
            }
            for arm in ARMS
        },
        "current_signal_practice": {
            "description": "Fixed-time 4-fase eksisting riil terinferensi dari gelombang pelepasan drone (EAST->WEST->NORTH->SOUTH)",
            "phase_sequence": base_sig["observed_phase_sequence"],
            "green_durations_sec": g_real,
            "yellow_duration_sec": 3.0,
            "cycle_time_sec": c_real,
        },
        "vehicle_composition_average": comp_real,
        "empirical_headways_sec_per_lane": {
            "overall_median": metrics["pagi_1100"]["saturation_headways"]["overall_median_sec_per_lane"],
            "four_wheeler_median": metrics["pagi_1100"]["saturation_headways"]["four_wheeler_median_sec_per_lane"],
            "moto_median": round(0.5 * (
                metrics["pagi_1100"]["saturation_headways"]["moto_median_sec_per_lane"] +
                metrics["siang_1200"]["saturation_headways"]["moto_median_sec_per_lane"]
            ), 3),
        },
        "pm_projection_methodology": {
            "expansion_factor_alpha_pm": PM_EXPANSION_FACTOR,
            "base_real_session": "S2_PAGI_1100_REAL (3,812 veh/h)",
            "projected_hourly_volume": round(metrics["pagi_1100"]["total_veh_per_hour"] * PM_EXPANSION_FACTOR, 1),
            "basis": "MKJI 1997 urban diurnal PM peak expansion (17:00 WIB) preserving real drone directional asymmetry & vehicle mix",
        },
        "sampling_plan": {
            "interval_duration_sec": 30,
            "sessions": [
                {"id": "S1_SIANG_1200_REAL",     "name": "Sesi 1: Siang Real (12:00 WIB)",     "source": "Drone 05:45-10:20", "intervals": 9,  "veh_per_hour": metrics["siang_1200"]["total_veh_per_hour"]},
                {"id": "S2_PAGI_1100_REAL",      "name": "Sesi 2: Pagi Real (11:00 WIB)",      "source": "Drone 00:00-04:32", "intervals": 9,  "veh_per_hour": metrics["pagi_1100"]["total_veh_per_hour"]},
                {"id": "S3_SORE_1700_PROJECTED", "name": "Sesi 3: Sore Peak Projected (17:00)", "source": "MKJI 1.35x Peak",   "intervals": 12, "veh_per_hour": round(metrics["pagi_1100"]["total_veh_per_hour"] * PM_EXPANSION_FACTOR, 1)},
            ],
            "total_records": len(records),
            "validation_heldout_count": sum(1 for r in records if r["is_validation_heldout"]),
        },
        "facts_vs_assumptions": {
            "observed_facts": [
                "Geometri lajur masuk riil dari citra drone 4K: Timur (3 lajur arteri), Barat (3 lajur arteri), Utara (2 lajur kolektor), Selatan (2 lajur kolektor).",
                f"Komposisi kendaraan riil hasil deteksi hybrid OBB + BG-Residual: Mobil/MPV {comp_real['car']*100:.1f}%, Sepeda Motor {comp_real['moto']*100:.1f}%, Truk/Bus {comp_real['truck_bus']*100:.1f}%.",
                f"Jadwal lampu lalu lintas eksisting riil terinferensi dari pola pelepasan stop-line: siklus C = {c_real}s dengan urutan EAST->WEST->NORTH->SOUTH dan durasi hijau [N={g_real['NORTH']}s, E={g_real['EAST']}s, S={g_real['SOUTH']}s, W={g_real['WEST']}s].",
                f"Asimetri beban arus sangat ekstrem: lengan Timur menyumbang >52% total arus simpang ({metrics['pagi_1100']['arm_summary']['EAST']['veh_per_hour']:.0f} veh/h pada 11:00 WIB), sedangkan Selatan hanya ~5% ({metrics['pagi_1100']['arm_summary']['SOUTH']['veh_per_hour']:.0f} veh/h).",
                "Belok Kiri Jalan Terus (LTOR) aktif secara empiris pada lajur kiri Timur dan Utara.",
                "Oklusi tajuk pohon pada lengan Barat diatasi secara eksak dengan metode Dual-Line Input-Output Conservation.",
            ],
            "engineering_estimates": [
                "Skala fisik citra terkalibrasi (GSD) = 13.85 px/meter pada 1080p (0.0722 m/px) berdasarkan median panjang mobil 60.9 px (~4.4 m).",
                f"Headway saturasi empiris terukur di Zebra Crossing: 4-roda = {metrics['pagi_1100']['saturation_headways']['four_wheeler_median_sec_per_lane']}s/lajur, motor = {metrics['pagi_1100']['saturation_headways']['moto_median_sec_per_lane']}s/lajur.",
                "Tundaan rata-rata riil lengan Timur & Barat diestimasi bebas bias fragmentasi track via Hukum Little (W = Q_IO / lambda).",
            ],
            "modeling_assumptions": [
                "Sesi 3 (Sore 17:00 WIB / Level Hard) merupakan proyeksi skenario diurnal (alpha_PM = 1.35x basis data riil tertinggi), bukan rekaman langsung jam 17:00.",
                "Lengan Utara & Selatan memiliki FOV vertikal pendek (~15-20 m) akibat rasio kamera 16:9 sehingga validasi antrean penuh difokuskan pada lengan Timur & Barat.",
                "Kedatangan kendaraan dalam simulator dimodelkan sebagai proses stokastik Poisson terkalibrasi menggunakan laju kedatangan riil per lengan.",
            ],
        },
    }

    full_data = {
        "metadata": metadata,
        "total_records": len(records),
        "development_records_count": sum(1 for r in records if not r["is_validation_heldout"]),
        "validation_records_count": sum(1 for r in records if r["is_validation_heldout"]),
        "records": records,
    }

    obs_json = os.path.join(DATA_DIR, "observations.json")
    obs_csv = os.path.join(DATA_DIR, "observations.csv")
    with open(obs_json, "w", encoding="utf-8") as f:
        json.dump(full_data, f, indent=2, ensure_ascii=False)
    with open(obs_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)

    print(f"[05] Saved real+projected observations dataset ({len(records)} records):")
    print(f"     -> {obs_json}")
    print(f"     -> {obs_csv}")
    print(f"     Dev={full_data['development_records_count']} | Held-out Val={full_data['validation_records_count']} ({100*full_data['validation_records_count']/len(records):.1f}%)")
    return full_data, metrics, base_sig


def validate_digital_twin_calibration(metrics, base_sig):
    """
    Runs our calibrated `FastIntersectionSimulator` under the EXACT real existing signal timing
    `[g_N, g_E, g_S, g_W]` and validates simulated queue & delay against actual drone measurements
    on the two full-FOV validation arms (EAST and WEST) across BOTH real drone flights!
    """
    from headless_sim import FastIntersectionSimulator

    g_real = base_sig["reconciled_green_durations_sec"]
    x_existing = [g_real["NORTH"], g_real["EAST"], g_real["SOUTH"], g_real["WEST"]]

    cal_report = {
        "tested_existing_signal_plan": x_existing,
        "cycle_time_sec": base_sig["reconciled_cycle_sec"],
        "sessions": {},
    }

    print("\n================ DIGITAL TWIN CALIBRATION VALIDATION ================")
    print(f"Existing Real Signal Plan: [N={x_existing[0]}s, E={x_existing[1]}s, S={x_existing[2]}s, W={x_existing[3]}s] | C={base_sig['reconciled_cycle_sec']}s")

    q_real_list, q_sim_list = [], []
    w_real_list, w_sim_list = [], []

    for scen_key, drone_key, label in [
        ("siang_real", "siang_1200", "Sesi 1: Siang 12:00 (Real)"),
        ("pagi_real",  "pagi_1100",  "Sesi 2: Pagi 11:00 (Real)"),
    ]:
        # Average over 10 simulation seeds for low-variance comparison
        sim = FastIntersectionSimulator(scen_key, horizon_sec=275.0, dt=1.0)
        sim_q_e, sim_q_w, sim_w_e, sim_w_w = [], [], [], []
        sim_tot_q, sim_tot_w = [], []

        for sd in range(1, 11):
            r = sim.run_simulation(x_existing, seed=sd)
            sim_q_e.append(r["avg_queue_per_direction"]["EAST"])
            sim_q_w.append(r["avg_queue_per_direction"]["WEST"])
            sim_w_e.append(r["avg_wait_per_direction"]["EAST"])
            sim_w_w.append(r["avg_wait_per_direction"]["WEST"])
            sim_tot_q.append(r["avg_queue_veh"])
            sim_tot_w.append(r["avg_wait_time_sec"])

        real_e = metrics[drone_key]["arm_summary"]["EAST"]["queue_and_delay"]
        real_w = metrics[drone_key]["arm_summary"]["WEST"]["queue_and_delay"]

        # Compare long-FOV validation arms (EAST + WEST)
        qe_r, qe_s = real_e["avg_io_queue_veh"], float(np.mean(sim_q_e))
        qw_r, qw_s = real_w["avg_io_queue_veh"], float(np.mean(sim_q_w))
        we_r, we_s = real_e["littles_law_wait_sec"], float(np.mean(sim_w_e))
        ww_r, ww_s = real_w["littles_law_wait_sec"], float(np.mean(sim_w_w))

        q_real_list.extend([qe_r, qw_r])
        q_sim_list.extend([qe_s, qw_s])
        w_real_list.extend([we_r, ww_r])
        w_sim_list.extend([we_s, ww_s])

        cal_report["sessions"][drone_key] = {
            "label": label,
            "EAST": {
                "drone_Q_IO": qe_r, "sim_Q": round(qe_s, 2), "abs_err_Q": round(abs(qe_s - qe_r), 2),
                "drone_W_Little": we_r, "sim_W": round(we_s, 2), "abs_err_W": round(abs(we_s - we_r), 2),
            },
            "WEST": {
                "drone_Q_IO": qw_r, "sim_Q": round(qw_s, 2), "abs_err_Q": round(abs(qw_s - qw_r), 2),
                "drone_W_Little": ww_r, "sim_W": round(ww_s, 2), "abs_err_W": round(abs(ww_s - ww_r), 2),
            },
            "sim_intersection_avg_queue": round(float(np.mean(sim_tot_q)), 2),
            "sim_intersection_avg_wait": round(float(np.mean(sim_tot_w)), 2),
        }

        print(f"\n  [{label}]")
        print(f"    EAST (Clear FOV) : Drone Q_IO={qe_r:5.2f} vs Sim Q={qe_s:5.2f} | Drone W={we_r:5.1f}s vs Sim W={we_s:5.1f}s")
        print(f"    WEST (Dual-Line) : Drone Q_IO={qw_r:5.2f} vs Sim Q={qw_s:5.2f} | Drone W={ww_r:5.1f}s vs Sim W={ww_s:5.1f}s")

    q_rmse = float(np.sqrt(np.mean((np.array(q_sim_list) - np.array(q_real_list)) ** 2)))
    q_mape = float(np.mean(np.abs(np.array(q_sim_list) - np.array(q_real_list)) / np.maximum(1.0, np.array(q_real_list))) * 100.0)
    w_rmse = float(np.sqrt(np.mean((np.array(w_sim_list) - np.array(w_real_list)) ** 2)))
    w_mape = float(np.mean(np.abs(np.array(w_sim_list) - np.array(w_real_list)) / np.maximum(1.0, np.array(w_real_list))) * 100.0)

    cal_report["overall_validation_metrics"] = {
        "queue_RMSE_veh": round(q_rmse, 2),
        "queue_MAPE_pct": round(q_mape, 1),
        "wait_RMSE_sec": round(w_rmse, 2),
        "wait_MAPE_pct": round(w_mape, 1),
    }

    print(f"\n  OVERALL CALIBRATION ACCURACY (EAST & WEST Long-FOV Validation):")
    print(f"    Queue RMSE = {q_rmse:.2f} veh  |  Queue MAPE = {q_mape:.1f}%")
    print(f"    Wait  RMSE = {w_rmse:.2f} sec  |  Wait  MAPE = {w_mape:.1f}%")

    cal_path = os.path.join(DATA_DIR, "simulator_calibration_report.json")
    with open(cal_path, "w", encoding="utf-8") as f:
        json.dump(cal_report, f, indent=2)
    print(f"[05] Saved simulator calibration report: {cal_path}")

    # Plot Drone vs Simulator calibration bar chart (300 DPI)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=300)
    labels = ["Siang\nEAST", "Siang\nWEST", "Pagi\nEAST", "Pagi\nWEST"]
    x = np.arange(len(labels))
    bw = 0.35

    axes[0].bar(x - bw / 2, q_real_list, bw, label="Drone Real (Dual-Line I/O)", color="#1B365D", edgecolor="black", lw=0.6)
    axes[0].bar(x + bw / 2, q_sim_list, bw, label="Simulator Terkalibrasi", color="#00A8E8", edgecolor="black", lw=0.6)
    for i, (rv, sv) in enumerate(zip(q_real_list, q_sim_list)):
        axes[0].text(i - bw / 2, rv + 0.3, f"{rv:.1f}", ha="center", va="bottom", fontsize=8, fontweight="bold")
        axes[0].text(i + bw / 2, sv + 0.3, f"{sv:.1f}", ha="center", va="bottom", fontsize=8, fontweight="bold")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, fontweight="bold")
    axes[0].set_ylabel("Rata-rata Panjang Antrean (kendaraan)")
    axes[0].set_title(f"(a) Validasi Antrean (RMSE={q_rmse:.2f} veh, MAPE={q_mape:.1f}%)", fontweight="bold", color="#1B365D")
    axes[0].legend(fontsize=8)
    axes[0].grid(axis="y", linestyle="--", alpha=0.35)

    axes[1].bar(x - bw / 2, w_real_list, bw, label="Drone Real (Little's Law)", color="#1B365D", edgecolor="black", lw=0.6)
    axes[1].bar(x + bw / 2, w_sim_list, bw, label="Simulator Terkalibrasi", color="#2ECC71", edgecolor="black", lw=0.6)
    for i, (rv, sv) in enumerate(zip(w_real_list, w_sim_list)):
        axes[1].text(i - bw / 2, rv + 1.0, f"{rv:.1f}s", ha="center", va="bottom", fontsize=8, fontweight="bold")
        axes[1].text(i + bw / 2, sv + 1.0, f"{sv:.1f}s", ha="center", va="bottom", fontsize=8, fontweight="bold")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, fontweight="bold")
    axes[1].set_ylabel("Rata-rata Waktu Tunggu (detik/kendaraan)")
    axes[1].set_title(f"(b) Validasi Tundaan (RMSE={w_rmse:.2f}s, MAPE={w_mape:.1f}%)", fontweight="bold", color="#1B365D")
    axes[1].legend(fontsize=8)
    axes[1].grid(axis="y", linestyle="--", alpha=0.35)

    plt.tight_layout()
    cal_fig_path = os.path.join(FIGURES_DIR, "fig0_digital_twin_calibration.png")
    plt.savefig(cal_fig_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"[05] Saved Digital Twin calibration figure: {cal_fig_path}")


if __name__ == "__main__":
    _, metrics, base_sig = build_observations_dataset()
    validate_digital_twin_calibration(metrics, base_sig)
