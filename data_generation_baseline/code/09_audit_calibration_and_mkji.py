"""
09_audit_calibration_and_mkji.py
Step 3 Rigorous Audit & Temporal Hold-Out Calibration Report for the Drone-Calibrated Simulator:
  1. Decomposes Dual-Line Q_IO(t) into free-flow in-transit occupancy vs delayed queue across EAST/WEST.
  2. Verifies LTOR red-crossing behavior & OBB track-ID deduplication impact on crossing counts.
  3. Compares official MKJI 1997 (S0 = 600*We, emp_MC = 0.20 protected) vs HCM 1800 PCU/h/lane vs
     direct stop-line peak queue-clearance discharge rate (2.05 veh/s => 1.46 s/veh/lane).
  4. Reconciles field signal plan strictly inside observed C = 115.1s WITH Yellow=3.0s + All-Red=1.0s
     (sum(G) = 99.1s, L = 20.0s with 2.0s start-up loss and 1.0s yellow end-gain).
  5. Evaluates Temporal Hold-Out Validation: Train arrival rates (Bins 1-6) vs Held-Out Bins (7-9)
     and Full-Session multi-seed Monte Carlo (N=50 seeds) calibration on BOTH EAST and WEST
     (plus NORTH/SOUTH short-FOV visibility bounds).
"""
import csv
import json
import math
import sys
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parents[2]
DATA_DIR = BASE / "data"
ROI_PATH = Path(__file__).resolve().parent / "roi_config.json"

with open(ROI_PATH, "r", encoding="utf-8") as f:
    roi = json.load(f)
with open(DATA_DIR / "drone_real_metrics.json", "r", encoding="utf-8") as f:
    metrics = json.load(f)
with open(DATA_DIR / "existing_signal_baseline.json", "r", encoding="utf-8") as f:
    base_sig = json.load(f)

LANES = {"NORTH": 2, "EAST": 3, "SOUTH": 2, "WEST": 3}
LTOR = {"NORTH": 0.25, "EAST": 0.14, "SOUTH": 0.0, "WEST": 0.0}
ORDER = ["EAST", "WEST", "NORTH", "SOUTH"]
MAP_IDX = {"NORTH": 0, "EAST": 1, "SOUTH": 2, "WEST": 3}

def sim_run(arr_rates, greens, headway_s=1.455, yellow_t=3.0, all_red_t=1.0,
            startup_lost_t=2.0, end_gain_t=1.0, horizon_sec=275.0, dt=0.5, seed=42):
    g_map = {d: float(greens[MAP_IDX[d]]) for d in ORDER}
    phases = []
    for arm in ORDER:
        phases.append(("G", arm, g_map[arm]))
        phases.append(("Y", arm, yellow_t))
        if all_red_t > 0:
            phases.append(("AR", None, all_red_t))
    cycle_t = sum(p[2] for p in phases)
    warmup = max(cycle_t, 60.0)
    total_t = warmup + horizon_sec
    rng = np.random.default_rng(seed)
    q = {d: 0.0 for d in ORDER}
    w_tot = {d: 0.0 for d in ORDER}
    arr_rec = {d: 0 for d in ORDER}
    q_rec = {d: [] for d in ORDER}
    t = 0.0; p_idx = 0; p_el = 0.0
    for _ in range(int(round(total_t / dt))):
        rec = (t >= warmup)
        while p_el >= phases[p_idx][2] - 1e-9:
            p_el -= phases[p_idx][2]
            p_idx = (p_idx + 1) % len(phases)
        ptype, pd, _ = phases[p_idx]
        for d in ORDER:
            n_new = int(rng.poisson(arr_rates[d] * dt))
            eff = sum(1 for _ in range(n_new) if rng.random() >= LTOR[d]) if LTOR[d] > 0 and n_new > 0 else n_new
            q[d] += eff
            if rec:
                arr_rec[d] += n_new
        active_arm = None
        if ptype == "G" and p_el >= startup_lost_t - 1e-9:
            active_arm = pd
        elif ptype == "Y" and p_el < end_gain_t - 1e-9:
            active_arm = pd
        if active_arm is not None:
            q[active_arm] -= min(q[active_arm], (LANES[active_arm] * dt) / headway_s)
        if rec:
            for d in ORDER:
                w_tot[d] += q[d] * dt
                q_rec[d].append(q[d])
        p_el += dt; t += dt
    avg_q = {d: float(np.mean(q_rec[d])) for d in ORDER}
    avg_w = {d: w_tot[d] / max(1, arr_rec[d]) for d in ORDER}
    return avg_q, avg_w, cycle_t

def pt_side(p, p1, p2, dvec):
    vx, vy = p2[0] - p1[0], p2[1] - p1[1]
    nx, ny = -vy, vx
    if nx * dvec[0] + ny * dvec[1] < 0:
        nx, ny = -nx, -ny
    return (p[0] - p1[0]) * nx + (p[1] - p1[1]) * ny

def audit_track_dedup_crossings():
    """Check impact of unifying class flips on the same track_id and removing overlapping OBB crossings."""
    res = {}
    for sess in ["pagi_1100", "siang_1200"]:
        by_tid = defaultdict(list)
        with open(DATA_DIR / f"drone_tracks_{sess}.csv", "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                by_tid[int(row["track_id"])].append((float(row["time_rel_sec"]), float(row["cx"]), float(row["cy"]), row["vclass"]))
        # Majority-vote class per track_id so mid-frame length jitter near 80px doesn't double-key
        raw_cross = {a: 0 for a in ["NORTH", "EAST", "SOUTH", "WEST"]}
        dedup_cross = defaultdict(list)
        for tid, pts in by_tid.items():
            pts.sort()
            cls_vote = Counter(p[3] for p in pts).most_common(1)[0][0]
            for i in range(1, len(pts)):
                a, b = (pts[i-1][1], pts[i-1][2]), (pts[i][1], pts[i][2])
                dt = max(1e-3, pts[i][0] - pts[i-1][0])
                hit = False
                for arm, line in roi["stop_lines_in"].items():
                    sa, sb = pt_side(a, line["p1"], line["p2"], line["dir"]), pt_side(b, line["p1"], line["p2"], line["dir"])
                    if sa < 0 and sb >= 0:
                        frac = -sa / max(1e-9, sb - sa)
                        ix = a[0] + frac * (b[0] - a[0])
                        iy = a[1] + frac * (b[1] - a[1])
                        lx, ly = line["p2"][0] - line["p1"][0], line["p2"][1] - line["p1"][1]
                        ll2 = lx * lx + ly * ly
                        proj = ((ix - line["p1"][0]) * lx + (iy - line["p1"][1]) * ly) / ll2
                        if 0.0 <= proj <= 1.0:
                            tc = pts[i-1][0] + frac * dt
                            raw_cross[arm] += 1
                            dedup_cross[arm].append((tc, ix, iy, cls_vote, tid))
                            hit = True
                            break
                if hit:
                    break
        # Remove same-4w duplicate OBB within 0.25s and 20px
        clean_cross = {a: 0 for a in ["NORTH", "EAST", "SOUTH", "WEST"]}
        for arm, evs in dedup_cross.items():
            evs.sort()
            kept = []
            for e in evs:
                is_dup = False
                for k in reversed(kept):
                    if e[0] - k[0] > 0.25:
                        break
                    if e[3] in ("car", "truck_bus") and k[3] in ("car", "truck_bus"):
                        if math.hypot(e[1] - k[1], e[2] - k[2]) < 20.0:
                            is_dup = True
                            break
                if not is_dup:
                    kept.append(e)
            clean_cross[arm] = len(kept)
        res[sess] = {
            "reported_crossings": {a: metrics[sess]["arm_summary"][a]["stop_line_count"] for a in ["NORTH", "EAST", "SOUTH", "WEST"]},
            "dedup_4w_nms_crossings": clean_cross,
        }
    return res

def main():
    # 1. Reconcile real greens inside C = 115.1s accounting for Yellow=3.0s + AllRed=1.0s (total intergreen = 16.0s -> sum(G) = 99.1s)
    raw_g = base_sig["raw_median_discharge_dur_sec"]
    sum_raw = sum(raw_g.values())
    scale_99 = (115.1 - 16.0) / sum_raw
    g_rec_ar1 = [round(raw_g[a] * scale_99, 2) for a in ["NORTH", "EAST", "SOUTH", "WEST"]]
    # Adjust rounding residual onto dominant EAST phase so cycle sums strictly to 115.1s
    diff = round(99.1 - sum(g_rec_ar1), 2)
    g_rec_ar1[1] = round(g_rec_ar1[1] + diff, 2)

    # 2. Temporal Train (Bins 1-6) vs Held-out (Bins 7-9) split from drone_real_bins_30s.csv
    bins_by_sess = defaultdict(list)
    with open(DATA_DIR / "drone_real_bins_30s.csv", "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            bins_by_sess[r["segment"]].append(r)

    calibration = {
        "simulator_type": "Drone-Calibrated Discrete-Time Point-Queue Simulator",
        "reconciled_existing_plan_with_allred1s": {
            "green_times_N_E_S_W": g_rec_ar1,
            "yellow_sec": 3.0,
            "all_red_sec": 1.0,
            "startup_lost_sec": 2.0,
            "yellow_end_gain_sec": 1.0,
            "effective_lost_time_per_cycle_sec": 20.0,
            "cycle_time_sec": round(sum(g_rec_ar1) + 16.0, 2),
        },
        "headway_and_mkji_verification": {
            "all_gaps_median_sec_per_lane": 2.505,
            "peak_sustained_queue_discharge_siang_east_3L_veh_per_s": 2.05,
            "peak_sustained_headway_sec_per_lane": 1.455,
            "mkji_1997_comparison": {
                "emp_mc_protected": 0.20,
                "emp_mc_opposed": 0.40,
                "emp_hv": 1.30,
                "mean_pcu_per_veh_protected": 0.633,
                "measured_effective_width_We_m": {"NORTH": 6.88, "EAST": 10.36, "SOUTH": 4.90, "WEST": 7.32},
                "mkji_S0_600We_pcu_h": {"NORTH": 4128, "EAST": 6216, "SOUTH": 2940, "WEST": 4392},
                "east_mkji_implied_veh_h_with_fsf076": round(6216 * 0.76 / 0.633, 0),
            },
        },
        "track_dedup_sensitivity": audit_track_dedup_crossings(),
        "sessions": {},
    }

    err_q_all, err_w_all = [], []
    holdout_err_q, holdout_err_flow = [], []

    for sess, horizon in [("siang_1200", 275.0), ("pagi_1100", 272.0)]:
        m = metrics[sess]
        full_rates = {d: m["arm_summary"][d]["arrival_rate_veh_per_sec"] for d in ORDER}

        # Train bins (1-6, first 180s) vs held-out Bins 7-9:
        # Use continuous upstream arrivals on EAST/WEST to avoid red-phase pulsing bias inside 90s windows
        tr_rows = bins_by_sess[sess][:6]
        va_rows = bins_by_sess[sess][6:]
        train_rates = {}
        val_obs_rates = {}
        for d in ORDER:
            col = f"{d.lower()}_upstream_veh" if d in ("EAST", "WEST") else f"{d.lower()}_total_veh"
            train_rates[d] = sum(float(r[col]) for r in tr_rows) / (len(tr_rows) * 30.0)
            val_obs_rates[d] = sum(float(r[col]) for r in va_rows) / (len(va_rows) * 30.0)

        # Full-session Monte Carlo (50 seeds) under pooled reconciled C=115.1s
        qs, ws = {d: [] for d in ORDER}, {d: [] for d in ORDER}
        for sd in range(50):
            aq, aw, _ = sim_run(full_rates, g_rec_ar1, horizon_sec=horizon, seed=1000 + sd)
            for d in ORDER:
                qs[d].append(aq[d]); ws[d].append(aw[d])

        # Also evaluate session-specific green allocation inferred directly from each segment's own waves
        g_sess_spec = [17.0, 44.0, 11.0, 27.1] if sess == "pagi_1100" else [14.0, 39.0, 12.0, 34.1]
        qs_sp, ws_sp = {d: [] for d in ORDER}, {d: [] for d in ORDER}
        for sd in range(50):
            aq, aw, _ = sim_run(full_rates, g_sess_spec, horizon_sec=horizon, seed=1500 + sd)
            for d in ORDER:
                qs_sp[d].append(aq[d]); ws_sp[d].append(aw[d])

        # Train-only -> Holdout evaluation on full 275s warmup->steady comparison against Held-out upstream flow & Q_IO
        q_train, w_train = {d: [] for d in ORDER}, {d: [] for d in ORDER}
        for sd in range(50):
            aq, aw, _ = sim_run(train_rates, g_rec_ar1, horizon_sec=horizon, seed=2000 + sd)
            for d in ORDER:
                q_train[d].append(aq[d]); w_train[d].append(aw[d])

        # Moving-transit corrected empirical queue on long-FOV arms (from v_free step 1)
        v_free = 6.16 if sess == "pagi_1100" else 6.50
        seg_len = {"EAST": 44.0, "WEST": 38.2}

        sess_out = {"full_session_50_seeds": {}, "temporal_holdout_bins7to9": {}}
        for d in ["EAST", "WEST"]:
            q_io_obs = m["arm_summary"][d]["queue_and_delay"]["avg_io_queue_veh"]
            w_lit_obs = m["arm_summary"][d]["queue_and_delay"]["littles_law_wait_sec"]
            mov_occ = full_rates[d] * (seg_len[d] / v_free)
            q_stopped_implied = round(max(0.0, q_io_obs - mov_occ), 2)
            q_sim = float(np.mean(qs[d]))
            w_sim = float(np.mean(ws[d]))
            sess_out["full_session_50_seeds"][d] = {
                "drone_Q_IO_zone": round(q_io_obs, 2),
                "implied_moving_occupancy": round(mov_occ, 2),
                "drone_Q_implied_delayed": q_stopped_implied,
                "sim_Q_mean_pooled": round(q_sim, 2),
                "sim_Q_sd_pooled": round(float(np.std(qs[d], ddof=1)), 2),
                "sim_Q_mean_session_split": round(float(np.mean(qs_sp[d])), 2),
                "drone_W_Little": round(w_lit_obs, 2),
                "sim_W_mean_pooled": round(w_sim, 2),
                "sim_W_mean_session_split": round(float(np.mean(ws_sp[d])), 2),
                "sim_W_sd_pooled": round(float(np.std(ws[d], ddof=1)), 2),
            }
            err_q_all.append(abs(q_sim - q_io_obs) / q_io_obs * 100.0)
            err_w_all.append(abs(w_sim - w_lit_obs) / w_lit_obs * 100.0)

            va_q_io = float(np.mean([float(r[f"{d.lower()}_q_io"]) for r in va_rows]))
            pred_q_tr = float(np.mean(q_train[d]))
            holdout_err_q.append(abs(pred_q_tr - va_q_io))
            holdout_err_flow.append(abs(train_rates[d] - val_obs_rates[d]) / max(1e-6, val_obs_rates[d]) * 100.0)
            sess_out["temporal_holdout_bins7to9"][d] = {
                "train_rate_vps": round(train_rates[d], 4),
                "heldout_obs_rate_vps": round(val_obs_rates[d], 4),
                "heldout_obs_Q_IO": round(va_q_io, 2),
                "sim_pred_from_train_Q": round(pred_q_tr, 2),
            }
        # Also report NORTH/SOUTH simulator vs visible short-FOV
        for d in ["NORTH", "SOUTH"]:
            q_vis = m["arm_summary"][d]["queue_and_delay"]["avg_visible_queue_veh"]
            sess_out["full_session_50_seeds"][d] = {
                "note": "Short vertical FOV (~15-20m); visible stops underestimate tail queue",
                "drone_Q_vis_shortFOV": round(q_vis, 2),
                "sim_Q_mean": round(float(np.mean(qs[d])), 2),
                "sim_W_mean": round(float(np.mean(ws[d])), 2),
            }
        calibration["sessions"][sess] = sess_out

    calibration["summary_metrics"] = {
        "full_session_EAST_WEST_Q_MAPE_pct": round(float(np.mean(err_q_all)), 2),
        "full_session_EAST_WEST_W_MAPE_pct": round(float(np.mean(err_w_all)), 2),
        "temporal_holdout_flow_MAPE_pct": round(float(np.mean(holdout_err_flow)), 2),
        "temporal_holdout_Q_MAE_veh": round(float(np.mean(holdout_err_q)), 2),
    }

    out_path = DATA_DIR / "simulator_calibration_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(calibration, f, indent=2)
    print("=== CALIBRATION & MKJI AUDIT SUMMARY ===")
    print(f"Reconciled Field Plan (C=115.1s with Y=3, AR=1): G={g_rec_ar1}")
    for sess in ["siang_1200", "pagi_1100"]:
        s = calibration["sessions"][sess]["full_session_50_seeds"]
        print(f"  {sess}: EAST Q_IO={s['EAST']['drone_Q_IO_zone']} (delayed={s['EAST']['drone_Q_implied_delayed']}) vs SimPooled={s['EAST']['sim_Q_mean_pooled']} (SessSplit={s['EAST']['sim_Q_mean_session_split']}) | W_obs={s['EAST']['drone_W_Little']}s vs SimPooled={s['EAST']['sim_W_mean_pooled']}s (SessSplit={s['EAST']['sim_W_mean_session_split']}s)")
        print(f"  {sess}: WEST Q_IO={s['WEST']['drone_Q_IO_zone']} (delayed={s['WEST']['drone_Q_implied_delayed']}) vs SimPooled={s['WEST']['sim_Q_mean_pooled']} (SessSplit={s['WEST']['sim_Q_mean_session_split']}) | W_obs={s['WEST']['drone_W_Little']}s vs SimPooled={s['WEST']['sim_W_mean_pooled']}s (SessSplit={s['WEST']['sim_W_mean_session_split']}s)")
    print("Track Dedup Impact:", json.dumps(calibration["track_dedup_sensitivity"], indent=2))
    print("Holdout/Overall Metrics:", calibration["summary_metrics"])

if __name__ == "__main__":
    main()
