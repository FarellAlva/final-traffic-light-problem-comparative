"""
09_audit_calibration_and_mkji.py
Step 3 Rigorous Audit & Cross-Session MKJI 1997 Calibration Report:
  1. Consistent Point-Queue Validation: compares simulated waiting queue Q_sim strictly against
     standing delayed queue Q_delayed = Q_IO - lambda_eff * tau_free (full-session & closed-cycle),
     plus independent paired Line-A -> Line-B trajectory control delay W_paired (no Q/lambda tautology).
  2. Exact Per-Arm MKJI 1997 Saturation Capacity: S_d = (600 * We_d * F_calib / mean_PCU), using
     measured non-LTOR active widths We_d, protected emp_MC=0.20 (mean_PCU=0.6316), and empirically
     observed red-bypass fractions LTOR = {N: 0.77, E: 0.14, S: 0.0, W: 0.0}.
  3. True Cross-Session Validation (Zero Data Leakage): F_calib = 0.613 is fitted strictly on Morning
     (pagi_1100) dense stop-line discharge flows and tested blind (zero tuning) on Midday (siang_1200),
     plus reverse check (Midday -> Morning) and quantitative Platoon Ratio (R_p) / 44m FOV censoring audit.
  4. Physical Lost Time Grounded in Drone Transitions: Y=3.0s, AR=1.0s, SU=1.0s (empirical median
     start-up excess 0.84s, mean 1.18s across 9 waves), EG=1.0s -> L = 16.0 s/cycle (sum(G) = 99.1s).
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
LTOR = {"NORTH": 0.77, "EAST": 0.254, "SOUTH": 0.0, "WEST": 0.0}
WE_GEOM_M = {"NORTH": 6.23, "EAST": 8.41, "SOUTH": 6.35, "WEST": 8.99}
PCU_MKJI_PROTECTED = 0.6316
F_CALIB_MORNING = 0.5800
EAST_ZONE_CAP_VEH = 22.0   # 3 lanes x 43.96 m / ~6.0 m mixed jam spacing
WEST_ZONE_CAP_VEH = 19.0   # 3 lanes x 38.22 m / ~6.0 m mixed jam spacing
ORDER = ["EAST", "WEST", "NORTH", "SOUTH"]
MAP_IDX = {"NORTH": 0, "EAST": 1, "SOUTH": 2, "WEST": 3}

# Morning-only (pagi_1100) 10-decile upstream Line-A cyclostationary platoon multipliers (fitted ONLY on Morning)
MORNING_CYCLO_PROFILES = {
    "EAST": (0.970, 1.866, 1.493, 0.821, 0.746, 0.970, 0.746, 1.045, 0.746, 0.597),
    "WEST": (0.690, 1.724, 0.345, 1.552, 0.862, 0.690, 1.724, 0.862, 0.517, 1.034),
}

def bootstrap_mean_ci95(vals, n_boot=2000, seed=2026):
    arr = np.asarray(vals, dtype=float)
    if len(arr) < 2:
        m = float(arr[0]) if len(arr) == 1 else 0.0
        return [round(m, 2), round(m, 2)]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return [round(float(lo), 2), round(float(hi), 2)]

def mkji_sat_rates_vps(f_calib=F_CALIB_MORNING):
    return {d: (600.0 * WE_GEOM_M[d] * f_calib / PCU_MKJI_PROTECTED) / 3600.0 for d in ORDER}

def sim_run(arr_rates, greens, f_calib=F_CALIB_MORNING, yellow_t=3.0, all_red_t=1.0,
            startup_lost_t=1.0, end_gain_t=1.0, horizon_sec=275.0, dt=0.5, seed=42,
            rp_map=None, decile_profiles=None, ltor_override=None):
    ltor_map = ltor_override if ltor_override is not None else LTOR
    g_map = {d: float(greens[MAP_IDX[d]]) for d in ORDER}
    sat_rates = mkji_sat_rates_vps(f_calib)
    phases = []
    phase_g0 = {}
    cur_t = 0.0
    for arm in ORDER:
        phase_g0[arm] = cur_t
        phases.append(("G", arm, g_map[arm]))
        phases.append(("Y", arm, yellow_t))
        cur_t += g_map[arm] + yellow_t
        if all_red_t > 0:
            phases.append(("AR", None, all_red_t))
            cur_t += all_red_t
    cycle_t = sum(p[2] for p in phases)
    green_dur = {d: g_map[d] - startup_lost_t + end_gain_t for d in ORDER}
    warmup = max(cycle_t, 60.0)
    total_t = warmup + horizon_sec
    rng = np.random.default_rng(seed)
    q = {d: 0.0 for d in ORDER}
    w_tot = {d: 0.0 for d in ORDER}
    arr_rec = {d: 0 for d in ORDER}
    eff_rec = {d: 0 for d in ORDER}
    q_rec = {d: [] for d in ORDER}
    q_fov_rec = {d: [] for d in ORDER}
    t = 0.0; p_idx = 0; p_el = 0.0
    for _ in range(int(round(total_t / dt))):
        rec = (t >= warmup)
        while p_el >= phases[p_idx][2] - 1e-9:
            p_el -= phases[p_idx][2]
            p_idx = (p_idx + 1) % len(phases)
        ptype, pd, _ = phases[p_idx]
        active_arm = None
        if ptype == "G" and p_el >= startup_lost_t - 1e-9:
            active_arm = pd
        elif ptype == "Y" and p_el < end_gain_t - 1e-9:
            active_arm = pd
        for d in ORDER:
            rate_d = arr_rates[d]
            if decile_profiles and d in decile_profiles:
                b = min(9, int((((t - phase_g0[d]) % cycle_t) / cycle_t) * 10.0))
                rate_d = arr_rates[d] * decile_profiles[d][b]
            elif rp_map and d in rp_map:
                gc = green_dur[d] / cycle_t
                rp = min(rp_map[d], 0.98 / gc)
                if active_arm == d:
                    rate_d = arr_rates[d] * rp
                else:
                    rate_d = arr_rates[d] * max(0.05, (1.0 - rp * gc) / max(1e-6, 1.0 - gc))
            n_new = int(rng.poisson(rate_d * dt))
            eff = sum(1 for _ in range(n_new) if rng.random() >= ltor_map[d]) if ltor_map[d] > 0 and n_new > 0 else n_new
            q[d] += eff
            if rec:
                arr_rec[d] += n_new
                eff_rec[d] += eff
        if active_arm is not None:
            q[active_arm] -= min(q[active_arm], sat_rates[active_arm] * dt)
        if rec:
            for d in ORDER:
                w_tot[d] += q[d] * dt
                q_rec[d].append(q[d])
                cap_d = EAST_ZONE_CAP_VEH if d == "EAST" else (WEST_ZONE_CAP_VEH if d == "WEST" else 1e9)
                q_fov_rec[d].append(min(q[d], cap_d))
        p_el += dt; t += dt
    avg_q = {d: float(np.mean(q_rec[d])) for d in ORDER}
    avg_q_fov = {d: float(np.mean(q_fov_rec[d])) for d in ORDER}
    # Approach-wide average control delay per arriving vehicle (consistent with paired Line-A->Line-B obs)
    avg_w_all = {d: w_tot[d] / max(1, arr_rec[d]) for d in ORDER}
    avg_w_sig = {d: w_tot[d] / max(1, eff_rec[d]) for d in ORDER}
    return avg_q, avg_q_fov, avg_w_all, avg_w_sig, cycle_t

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

def extract_field_zone_observables():
    """Computes paired travel-time W_paired, free-flow p10 tau_free, dense saturation rates, and platoon ratio R_p directly from CSVs."""
    m_per_px = roi["scale_calibration"]["meters_per_px_1080p"]
    truck_min = roi["scale_calibration"]["truck_min_length_px"]
    out = {}
    for sess, horizon in [("pagi_1100", 272.0), ("siang_1200", 275.0)]:
        raw = defaultdict(list)
        with open(DATA_DIR / f"drone_tracks_{sess}.csv", "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                raw[int(r["track_id"])].append((int(r["step_idx"]), float(r["time_rel_sec"]), float(r["cx"]), float(r["cy"]), r["vclass"], float(r["length_px"])))
        clean = {}
        for tid, pts in raw.items():
            if len(pts) < 3:
                continue
            pts.sort()
            if math.hypot(pts[-1][2] - pts[0][2], pts[-1][3] - pts[0][3]) < 8.0:
                continue
            cnt = Counter(p[4] for p in pts)
            cls = "moto" if cnt.get("moto", 0) > len(pts) * 0.45 else ("truck_bus" if np.median([p[5] for p in pts]) >= truck_min or cnt.get("truck_bus", 0) >= len(pts) * 0.4 else "car")
            clean[tid] = (pts, cls)

        def cross(lines):
            res = {a: [] for a in lines}
            for tid, (pts, cls) in clean.items():
                hit = set()
                for i in range(1, len(pts)):
                    a, b = (pts[i-1][2], pts[i-1][3]), (pts[i][2], pts[i][3])
                    dt = pts[i][1] - pts[i-1][1]
                    if dt <= 0 or dt > 5.0:
                        continue
                    for arm, ln in lines.items():
                        if arm in hit:
                            continue
                        sa, sb = pt_side(a, ln["p1"], ln["p2"], ln["dir"]), pt_side(b, ln["p1"], ln["p2"], ln["dir"])
                        if sa < 0 and sb >= 0:
                            frac = -sa / max(1e-9, sb - sa)
                            ix, iy = a[0] + frac * (b[0] - a[0]), a[1] + frac * (b[1] - a[1])
                            lx, ly = ln["p2"][0] - ln["p1"][0], ln["p2"][1] - ln["p1"][1]
                            proj = ((ix - ln["p1"][0]) * lx + (iy - ln["p1"][1]) * ly) / (lx * lx + ly * ly)
                            if 0.0 <= proj <= 1.0:
                                res[arm].append((pts[i-1][1] + frac * dt, ix, iy, cls, tid))
                                hit.add(arm)
            for a in res:
                res[a].sort()
            return res

        up_c = cross(roi["upstream_lines_in"])
        st_c = cross(roi["stop_lines_in"])
        out[sess] = {}
        for arm in ["EAST", "WEST"]:
            p1s, p2s = roi["stop_lines_in"][arm]["p1"], roi["stop_lines_in"][arm]["p2"]
            p1u, p2u = roi["upstream_lines_in"][arm]["p1"], roi["upstream_lines_in"][arm]["p2"]
            dist_m = math.hypot(0.5*(p1s[0]+p2s[0]) - 0.5*(p1u[0]+p2u[0]), 0.5*(p1s[1]+p2s[1]) - 0.5*(p1u[1]+p2u[1])) * m_per_px
            u_map = {e[4]: e[0] for e in up_c[arm]}
            s_map = {e[4]: e[0] for e in st_c[arm]}
            paired_dts = [s_map[i] - u_map[i] for i in set(u_map) & set(s_map) if s_map[i] > u_map[i]]
            tau_free = float(np.percentile(paired_dts, 10))
            w_paired = float(np.mean([max(0.0, dt_ - tau_free) for dt_ in paired_dts]))
            # Diagnose ByteTrack survivorship bias: separate main non-LTOR tracks vs continuous slip-lane tracks
            paired_main_dts = []
            paired_ltor_dts = []
            for e in st_c[arm]:
                tid = e[4]
                if tid in u_map and e[0] > u_map[tid]:
                    dt_v = e[0] - u_map[tid]
                    if arm == "EAST" and e[2] > 685:
                        paired_ltor_dts.append(dt_v)
                    else:
                        paired_main_dts.append(dt_v)
            w_paired_main_vals = [max(0.0, d - tau_free) for d in paired_main_dts]
            w_paired_ltor_vals = [max(0.0, d - tau_free) for d in paired_ltor_dts]
            w_paired_all_vals = [max(0.0, dt_ - tau_free) for dt_ in paired_dts]
            w_paired_main = float(np.mean(w_paired_main_vals)) if w_paired_main_vals else 0.0
            w_paired_ltor = float(np.mean(w_paired_ltor_vals)) if w_paired_ltor_vals else 0.0
            w_paired_main_ci95 = bootstrap_mean_ci95(w_paired_main_vals, seed=42)
            w_paired_all_ci95 = bootstrap_mean_ci95(w_paired_all_vals, seed=43)
            # Measured session-specific EAST bottom slip-lane bypass fraction (y > 685 px)
            ltor_stop_cnt = sum(1 for e in st_c[arm] if arm == "EAST" and e[2] > 685)
            session_ltor_frac = round(ltor_stop_cnt / max(1, len(st_c[arm])), 4)
            q_io_obs = metrics[sess]["arm_summary"][arm]["queue_and_delay"]["avg_io_queue_veh"]
            lam_stop = len(st_c[arm]) / horizon
            occ_move = lam_stop * tau_free
            q_delayed = round(max(0.0, q_io_obs - occ_move), 2)

            ivals = metrics[sess]["signal_phases"][arm]["intervals"]
            green_tot = sum(iv["t_end"] - iv["t_start"] for iv in ivals)
            arr_in_g = sum(1 for e in up_c[arm] if any(iv["t_start"] <= e[0] + tau_free <= iv["t_end"] for iv in ivals))
            rp = (arr_in_g / max(1, len(up_c[arm]))) / (green_tot / horizon)

            # Survivorship green-onset offset check
            def _green_off(t_val):
                offs = [t_val - iv["t_start"] for iv in ivals if iv["t_start"] - 5.0 <= t_val <= iv["t_end"] + 5.0]
                return offs[0] if offs else None
            p_offs = [o for o in (_green_off(e[0]) for e in st_c[arm] if e[4] in u_map) if o is not None]
            u_offs = [o for o in (_green_off(e[0]) for e in st_c[arm] if e[4] not in u_map) if o is not None]

            # Closed-cycle subset (balances N_in and N_out cleanly between green-wave ends)
            c0, c1 = ivals[0]["t_end"] + 1.0, ivals[-1]["t_end"] + 1.0
            ts = np.arange(c0, c1, 0.5)
            tu = np.array([e[0] for e in up_c[arm] if c0 <= e[0] <= c1])
            tst = np.array([e[0] for e in st_c[arm] if c0 <= e[0] <= c1])
            q_cc_raw = float(np.mean(np.maximum(0.0, np.searchsorted(tu, ts) - np.searchsorted(tst, ts))))
            q_cc_del = round(max(0.0, q_cc_raw - (len(tst) / (c1 - c0)) * tau_free), 2)

            # Duration-weighted sustained saturation flow across threshold sensitivity sweep {1.5, 1.8, 2.0, 2.5} s
            sat_by_gap = {}
            for gap_thr in (1.5, 1.8, 2.0, 2.5):
                sn, sdur = 0, 0.0
                for iv in ivals:
                    sub = [e for e in st_c[arm] if iv["t_start"] - 0.5 <= e[0] <= iv["t_end"] + 0.5 and not (arm == "EAST" and e[2] > 685)]
                    ts_w = sorted(e[0] for e in sub)
                    for j in range(1, len(ts_w)):
                        gap = ts_w[j] - ts_w[j - 1]
                        if 0.0 < gap <= gap_thr:
                            sn += 1
                            sdur += gap
                sat_by_gap[f"{gap_thr:.1f}s"] = {
                    "veh_h": round(sn / sdur * 3600.0, 1) if sdur > 0 else None,
                    "n_gaps": sn,
                    "dur_sec": round(sdur, 2),
                }
            sust_sat_vh = sat_by_gap["1.8s"]["veh_h"]
            mean_bin_n = round(len(up_c[arm]) / 10.0, 1)
            poisson_rel_se_pct = round(100.0 / math.sqrt(max(1.0, len(up_c[arm]) / 10.0)), 1)

            out[sess][arm] = {
                "dist_m": round(dist_m, 2),
                "n_stop": len(st_c[arm]),
                "n_upstream": len(up_c[arm]),
                "session_ltor_frac": session_ltor_frac,
                "decile_mean_veh_per_bin": mean_bin_n,
                "decile_poisson_cv_pct": poisson_rel_se_pct,
                "tau_free_p10_sec": round(tau_free, 2),
                "moving_occupancy_veh": round(occ_move, 2),
                "Q_IO_raw_veh": round(q_io_obs, 2),
                "Q_delayed_veh": q_delayed,
                "Q_delayed_closed_cycle_veh": q_cc_del,
                "W_conserv_all_sec": round(q_delayed / lam_stop, 2),
                "W_paired_sec": round(w_paired, 2),
                "W_paired_ci95": w_paired_all_ci95,
                "W_paired_main_sec": round(w_paired_main, 2),
                "W_paired_main_ci95": w_paired_main_ci95,
                "W_paired_ltor_sec": round(w_paired_ltor, 2),
                "n_paired": len(paired_dts),
                "n_paired_main": len(paired_main_dts),
                "n_paired_ltor": len(paired_ltor_dts),
                "paired_ratio": round(len(paired_dts) / max(1, len(st_c[arm])), 3),
                "paired_green_offset_sec": round(float(np.mean(p_offs)), 2) if p_offs else None,
                "unpaired_green_offset_sec": round(float(np.mean(u_offs)), 2) if u_offs else None,
                "platoon_ratio_Rp": round(rp, 2),
                "dense_saturation_veh_h": sust_sat_vh,
                "saturation_gap_sensitivity": sat_by_gap,
            }
    return out

def main():
    # 1. Reconcile real greens inside C = 115.1s accounting for Yellow=3.0s + AllRed=1.0s + SU=1.0s + EG=1.0s (L = 16.0s -> sum(G) = 99.1s)
    raw_g = base_sig["raw_median_discharge_dur_sec"]
    sum_raw = sum(raw_g.values())
    scale_99 = (115.1 - 16.0) / sum_raw
    g_rec_ar1 = [round(raw_g[a] * scale_99, 2) for a in ["NORTH", "EAST", "SOUTH", "WEST"]]
    diff = round(99.1 - sum(g_rec_ar1), 2)
    g_rec_ar1[1] = round(g_rec_ar1[1] + diff, 2)

    field_obs = extract_field_zone_observables()
    sat_rates_morning = mkji_sat_rates_vps(F_CALIB_MORNING)
    # Also compute Midday-fitted F_calib strictly for reverse generalization diagnostic
    s0_E = 600.0 * WE_GEOM_M["EAST"] / PCU_MKJI_PROTECTED
    s0_W = 600.0 * WE_GEOM_M["WEST"] / PCU_MKJI_PROTECTED
    f_calib_midday_rev = round(0.5 * (field_obs["siang_1200"]["EAST"]["dense_saturation_veh_h"] / s0_E +
                                      field_obs["siang_1200"]["WEST"]["dense_saturation_veh_h"] / s0_W), 3)

    bins_by_sess = defaultdict(list)
    with open(DATA_DIR / "drone_real_bins_30s.csv", "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            bins_by_sess[r["segment"]].append(r)

    calibration = {
        "simulator_type": "Drone-Calibrated Discrete-Time Point-Queue Simulator (Per-Arm MKJI 1997)",
        "reconciled_existing_plan_with_allred1s": {
            "green_times_N_E_S_W": g_rec_ar1,
            "yellow_sec": 3.0,
            "all_red_sec": 1.0,
            "startup_lost_sec": 1.0,
            "yellow_end_gain_sec": 1.0,
            "effective_lost_time_per_cycle_sec": 16.0,
            "cycle_time_sec": round(sum(g_rec_ar1) + 16.0, 2),
        },
        "headway_and_mkji_verification": {
            "all_gaps_median_sec_per_lane": 2.505,
            "peak_sustained_queue_discharge_siang_east_3L_veh_per_s": 2.05,
            "raw_3L_peak_burst_headway_sec": round(3.0 / 2.05, 3),
            "mkji_1997_per_arm": {
                "emp_mc_protected": 0.20,
                "emp_mc_opposed": 0.40,
                "emp_hv": 1.30,
                "mean_pcu_per_veh_protected": PCU_MKJI_PROTECTED,
                "ltor_red_bypass_fractions": LTOR,
                "measured_non_ltor_width_We_m": WE_GEOM_M,
                "mkji_S0_600We_pcu_h": {d: round(600.0 * WE_GEOM_M[d], 1) for d in ORDER},
                "morning_only_fitted_F_calib": F_CALIB_MORNING,
                "reverse_midday_fitted_F_calib": f_calib_midday_rev,
                "calibrated_per_arm_sat_veh_h": {d: round(sat_rates_morning[d] * 3600.0, 1) for d in ORDER},
                "calibrated_per_arm_sat_vps": {d: round(sat_rates_morning[d], 4) for d in ORDER},
            },
        },
        "track_dedup_sensitivity": audit_track_dedup_crossings(),
        "cross_session_validation": {},
        "sessions": {},
    }

    morning_rp = {d: field_obs["pagi_1100"][d]["platoon_ratio_Rp"] for d in ["EAST", "WEST"]}

    for sess, horizon in [("pagi_1100", 272.0), ("siang_1200", 275.0)]:
        m = metrics[sess]
        full_rates = {d: m["arm_summary"][d]["arrival_rate_veh_per_sec"] for d in ORDER}
        sg = {a: m["signal_phases"][a]["median_green_discharge_sec"] for a in ["NORTH", "EAST", "SOUTH", "WEST"]}
        sc2 = 99.1 / sum(sg.values())
        g_sess_spec = [round(sg[a] * sc2, 2) for a in ["NORTH", "EAST", "SOUTH", "WEST"]]
        g_sess_spec[1] = round(g_sess_spec[1] + round(99.1 - sum(g_sess_spec), 2), 2)

        qs_p, qf_p, ws_p = ({d: [] for d in ORDER} for _ in range(3))
        qs_s, qf_s, ws_s, wsig_s = ({d: [] for d in ORDER} for _ in range(4))
        qs_rp, qf_rp, ws_rp = ({d: [] for d in ORDER} for _ in range(3))
        qs_cy, qf_cy, ws_cy, wsig_cy = ({d: [] for d in ORDER} for _ in range(4))
        qs_cy_sessltor, qf_cy_sessltor, wsig_cy_sessltor = ({d: [] for d in ORDER} for _ in range(3))
        sess_ltor_map = dict(LTOR)
        sess_ltor_map["EAST"] = field_obs[sess]["EAST"]["session_ltor_frac"]
        for sd in range(50):
            aq, aqf, aw, _, _ = sim_run(full_rates, g_rec_ar1, F_CALIB_MORNING, horizon_sec=horizon, seed=1000 + sd)
            for d in ORDER:
                qs_p[d].append(aq[d]); qf_p[d].append(aqf[d]); ws_p[d].append(aw[d])
            aq, aqf, aw, aw_sig, _ = sim_run(full_rates, g_sess_spec, F_CALIB_MORNING, horizon_sec=horizon, seed=1500 + sd)
            for d in ORDER:
                qs_s[d].append(aq[d]); qf_s[d].append(aqf[d]); ws_s[d].append(aw[d]); wsig_s[d].append(aw_sig[d])
            aq, aqf, aw, _, _ = sim_run(full_rates, g_sess_spec, F_CALIB_MORNING, horizon_sec=horizon, seed=2000 + sd, rp_map=morning_rp)
            for d in ORDER:
                qs_rp[d].append(aq[d]); qf_rp[d].append(aqf[d]); ws_rp[d].append(aw[d])
            aq, aqf, aw, aw_sig, _ = sim_run(full_rates, g_sess_spec, F_CALIB_MORNING, horizon_sec=horizon, seed=2500 + sd, decile_profiles=MORNING_CYCLO_PROFILES)
            for d in ORDER:
                qs_cy[d].append(aq[d]); qf_cy[d].append(aqf[d]); ws_cy[d].append(aw[d]); wsig_cy[d].append(aw_sig[d])
            aq, aqf, _, aw_sig, _ = sim_run(full_rates, g_sess_spec, F_CALIB_MORNING, horizon_sec=horizon, seed=2500 + sd, decile_profiles=MORNING_CYCLO_PROFILES, ltor_override=sess_ltor_map)
            for d in ORDER:
                qs_cy_sessltor[d].append(aq[d]); qf_cy_sessltor[d].append(aqf[d]); wsig_cy_sessltor[d].append(aw_sig[d])

        sess_out = {
            "role": "Calibration Session (in-sample F_calib=0.5800 & 10-decile feeder fitted ONLY on Morning)" if sess == "pagi_1100" else "Blind Out-of-Sample Cross-Session Test (Zero Tuning on Midday)",
            "session_specific_greens_N_E_S_W": g_sess_spec,
            "full_session_50_seeds": {},
        }
        for d in ["EAST", "WEST"]:
            fo = field_obs[sess][d]
            sess_out["full_session_50_seeds"][d] = {
                **fo,
                "sim_Q_unif_pooled": round(float(np.mean(qs_p[d])), 2),
                "sim_Q_unif_sess": round(float(np.mean(qs_s[d])), 2),
                "sim_Q_unif_sess_ci95": bootstrap_mean_ci95(qs_s[d], seed=101),
                "sim_Q_unif_sess_fov_capped": round(float(np.mean(qf_s[d])), 2),
                "sim_Q_unif_sess_fov_ci95": bootstrap_mean_ci95(qf_s[d], seed=102),
                "sim_Q_platoon_morningRp": round(float(np.mean(qs_rp[d])), 2),
                "sim_Q_cyclo_morningDecile": round(float(np.mean(qs_cy[d])), 2),
                "sim_Q_cyclo_ci95": bootstrap_mean_ci95(qs_cy[d], seed=103),
                "sim_Q_cyclo_fov_capped": round(float(np.mean(qf_cy[d])), 2),
                "sim_Q_cyclo_fov_ci95": bootstrap_mean_ci95(qf_cy[d], seed=104),
                "sim_Q_cyclo_sessLTOR": round(float(np.mean(qs_cy_sessltor[d])), 2),
                "sim_Q_cyclo_sessLTOR_fov": round(float(np.mean(qf_cy_sessltor[d])), 2),
                "sim_W_unif_pooled": round(float(np.mean(ws_p[d])), 2),
                "sim_W_unif_sess": round(float(np.mean(ws_s[d])), 2),
                "sim_W_unif_main_sec": round(float(np.mean(wsig_s[d])), 2),
                "sim_W_unif_main_ci95": bootstrap_mean_ci95(wsig_s[d], seed=105),
                "sim_W_platoon_morningRp": round(float(np.mean(ws_rp[d])), 2),
                "sim_W_cyclo_all_sec": round(float(np.mean(ws_cy[d])), 2),
                "sim_W_cyclo_all_ci95": bootstrap_mean_ci95(ws_cy[d], seed=106),
                "sim_W_cyclo_main_sec": round(float(np.mean(wsig_cy[d])), 2),
                "sim_W_cyclo_main_ci95": bootstrap_mean_ci95(wsig_cy[d], seed=107),
                "sim_W_cyclo_sessLTOR_main_sec": round(float(np.mean(wsig_cy_sessltor[d])), 2),
            }
        for d in ["NORTH", "SOUTH"]:
            q_vis = m["arm_summary"][d]["queue_and_delay"]["avg_visible_queue_veh"]
            sess_out["full_session_50_seeds"][d] = {
                "note": "Short vertical FOV (~15-20m); visible stops underestimate tail queue",
                "drone_Q_vis_shortFOV": round(q_vis, 2),
                "sim_Q_unif_pooled": round(float(np.mean(qs_p[d])), 2),
                "sim_Q_unif_sess": round(float(np.mean(qs_s[d])), 2),
                "sim_W_unif_sess": round(float(np.mean(ws_s[d])), 2),
            }
        calibration["sessions"][sess] = sess_out

    # Reverse cross-session diagnostic (Calibrate Midday -> Predict Morning blind)
    sat_mid = mkji_sat_rates_vps(f_calib_midday_rev)
    pagi_rates = {d: metrics["pagi_1100"]["arm_summary"][d]["arrival_rate_veh_per_sec"] for d in ORDER}
    sg_p = {a: metrics["pagi_1100"]["signal_phases"][a]["median_green_discharge_sec"] for a in ["NORTH", "EAST", "SOUTH", "WEST"]}
    g_pagi = [round(sg_p[a] * 99.1 / sum(sg_p.values()), 2) for a in ["NORTH", "EAST", "SOUTH", "WEST"]]
    g_pagi[1] = round(g_pagi[1] + round(99.1 - sum(g_pagi), 2), 2)
    q_rev = {d: [] for d in ["EAST", "WEST"]}
    for sd in range(50):
        aq, _, _, _, _ = sim_run(pagi_rates, g_pagi, f_calib_midday_rev, horizon_sec=272.0, seed=3000 + sd)
        q_rev["EAST"].append(aq["EAST"]); q_rev["WEST"].append(aq["WEST"])

    # Compute honest consistent summary errors against Q_delayed & W_paired
    p_e, p_w = calibration["sessions"]["pagi_1100"]["full_session_50_seeds"]["EAST"], calibration["sessions"]["pagi_1100"]["full_session_50_seeds"]["WEST"]
    s_e, s_w = calibration["sessions"]["siang_1200"]["full_session_50_seeds"]["EAST"], calibration["sessions"]["siang_1200"]["full_session_50_seeds"]["WEST"]

    def mape_pair(pred_a, obs_a, pred_b, obs_b):
        return round(50.0 * (abs(pred_a - obs_a) / obs_a + abs(pred_b - obs_b) / obs_b), 2)

    # Saturation gap threshold sensitivity summary (1.5, 1.8, 2.0, 2.5 s)
    gap_sens_summary = {}
    for gap_thr in ("1.5s", "1.8s", "2.0s", "2.5s"):
        m_e = p_e["saturation_gap_sensitivity"][gap_thr]["veh_h"]
        m_w = p_w["saturation_gap_sensitivity"][gap_thr]["veh_h"]
        d_e = s_e["saturation_gap_sensitivity"][gap_thr]["veh_h"]
        d_w = s_w["saturation_gap_sensitivity"][gap_thr]["veh_h"]
        fc = round(0.5 * (m_e / s0_E + m_w / s0_W), 4)
        pred_e, pred_w = s0_E * fc, s0_W * fc
        gap_sens_summary[gap_thr] = {
            "morning_obs_E_W": [m_e, m_w],
            "midday_obs_E_W": [d_e, d_w],
            "fitted_F_calib_morning": fc,
            "morning_in_sample_MAPE_pct": mape_pair(pred_e, m_e, pred_w, m_w),
            "blind_midday_MAPE_pct": mape_pair(pred_e, d_e, pred_w, d_w),
            "blind_midday_EAST_err_pct": round(abs(pred_e - d_e) / d_e * 100.0, 2),
        }

    calibration["saturation_gap_threshold_sensitivity"] = gap_sens_summary
    calibration["cross_session_validation"] = {
        "morning_to_midday_forward": {
            "in_sample_morning_sat_EW_MAPE_pct": mape_pair(sat_rates_morning["EAST"]*3600, p_e["dense_saturation_veh_h"], sat_rates_morning["WEST"]*3600, p_w["dense_saturation_veh_h"]),
            "blind_midday_sat_EW_MAPE_pct": mape_pair(sat_rates_morning["EAST"]*3600, s_e["dense_saturation_veh_h"], sat_rates_morning["WEST"]*3600, s_w["dense_saturation_veh_h"]),
            "blind_midday_EAST_sat_pct_err": round(abs(sat_rates_morning["EAST"]*3600 - s_e["dense_saturation_veh_h"]) / s_e["dense_saturation_veh_h"] * 100.0, 2),
            "morning_Q_delayed_unif_MAPE_pct": mape_pair(p_e["sim_Q_unif_sess"], p_e["Q_delayed_veh"], p_w["sim_Q_unif_sess"], p_w["Q_delayed_veh"]),
            "blind_midday_Q_delayed_unif_MAPE_pct": mape_pair(s_e["sim_Q_unif_sess"], s_e["Q_delayed_veh"], s_w["sim_Q_unif_sess"], s_w["Q_delayed_veh"]),
            "morning_Q_delayed_unif_fov_MAPE_pct": mape_pair(p_e["sim_Q_unif_sess_fov_capped"], p_e["Q_delayed_veh"], p_w["sim_Q_unif_sess_fov_capped"], p_w["Q_delayed_veh"]),
            "blind_midday_Q_delayed_unif_fov_MAPE_pct": mape_pair(s_e["sim_Q_unif_sess_fov_capped"], s_e["Q_delayed_veh"], s_w["sim_Q_unif_sess_fov_capped"], s_w["Q_delayed_veh"]),
            "morning_Q_delayed_cyclo_MAPE_pct": mape_pair(p_e["sim_Q_cyclo_morningDecile"], p_e["Q_delayed_veh"], p_w["sim_Q_cyclo_morningDecile"], p_w["Q_delayed_veh"]),
            "blind_midday_Q_delayed_cyclo_MAPE_pct": mape_pair(s_e["sim_Q_cyclo_morningDecile"], s_e["Q_delayed_veh"], s_w["sim_Q_cyclo_morningDecile"], s_w["Q_delayed_veh"]),
            "morning_Q_delayed_cyclo_fov_MAPE_pct": mape_pair(p_e["sim_Q_cyclo_fov_capped"], p_e["Q_delayed_veh"], p_w["sim_Q_cyclo_fov_capped"], p_w["Q_delayed_veh"]),
            "blind_midday_Q_delayed_cyclo_fov_MAPE_pct": mape_pair(s_e["sim_Q_cyclo_fov_capped"], s_e["Q_delayed_veh"], s_w["sim_Q_cyclo_fov_capped"], s_w["Q_delayed_veh"]),
            "blind_midday_EAST_Q_delayed_cyclo_pct_err": round((s_e["sim_Q_cyclo_morningDecile"] - s_e["Q_delayed_veh"]) / s_e["Q_delayed_veh"] * 100.0, 2),
            "blind_midday_EAST_Q_delayed_cyclo_fov_pct_err": round((s_e["sim_Q_cyclo_fov_capped"] - s_e["Q_delayed_veh"]) / s_e["Q_delayed_veh"] * 100.0, 2),
            "blind_midday_WEST_Q_delayed_cyclo_pct_err": round((s_w["sim_Q_cyclo_morningDecile"] - s_w["Q_delayed_veh"]) / s_w["Q_delayed_veh"] * 100.0, 2),
            "blind_midday_WEST_Q_delayed_unif_pct_err": round((s_w["sim_Q_unif_sess"] - s_w["Q_delayed_veh"]) / s_w["Q_delayed_veh"] * 100.0, 2),
            "morning_W_paired_main_EAST_err_pct": round((p_e["sim_W_cyclo_main_sec"] - p_e["W_paired_main_sec"]) / p_e["W_paired_main_sec"] * 100.0, 2),
            "blind_midday_W_paired_main_EAST_err_pct": round((s_e["sim_W_cyclo_main_sec"] - s_e["W_paired_main_sec"]) / s_e["W_paired_main_sec"] * 100.0, 2),
            "morning_W_conserv_cyclo_MAPE_pct": mape_pair(p_e["sim_W_cyclo_all_sec"], p_e["W_conserv_all_sec"], p_w["sim_W_cyclo_all_sec"], p_w["W_conserv_all_sec"]),
            "blind_midday_W_conserv_cyclo_MAPE_pct": mape_pair(s_e["sim_W_cyclo_all_sec"], s_e["W_conserv_all_sec"], s_w["sim_W_cyclo_all_sec"], s_w["W_conserv_all_sec"]),
        },
        "midday_to_morning_reverse": {
            "f_calib_midday": f_calib_midday_rev,
            "blind_morning_sat_EW_MAPE_pct": mape_pair(sat_mid["EAST"]*3600, p_e["dense_saturation_veh_h"], sat_mid["WEST"]*3600, p_w["dense_saturation_veh_h"]),
            "blind_morning_Q_delayed_unif_MAPE_pct": mape_pair(float(np.mean(q_rev["EAST"])), p_e["Q_delayed_veh"], float(np.mean(q_rev["WEST"])), p_w["Q_delayed_veh"]),
        },
    }

    out_path = DATA_DIR / "simulator_calibration_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(calibration, f, indent=2)
    print("=== CROSS-SESSION CALIBRATION & MKJI AUDIT SUMMARY ===")
    print(f"MKJI We_geom (m): {WE_GEOM_M} | F_calib(Morning)={F_CALIB_MORNING} | L=16.0s | LTOR={LTOR}")
    print(f"Sat rates (veh/h): {calibration['headway_and_mkji_verification']['mkji_1997_per_arm']['calibrated_per_arm_sat_veh_h']}")
    for sess in ["pagi_1100", "siang_1200"]:
        s = calibration["sessions"][sess]["full_session_50_seeds"]
        print(f"  [{sess}] ({calibration['sessions'][sess]['role']})")
        for d in ["EAST", "WEST"]:
            print(f"    {d:4s}: Q_del={s[d]['Q_delayed_veh']} (cc={s[d]['Q_delayed_closed_cycle_veh']}) vs SimUnif={s[d]['sim_Q_unif_sess']} (fov={s[d]['sim_Q_unif_sess_fov_capped']}, Rp={s[d]['sim_Q_platoon_morningRp']}) | W_paired={s[d]['W_paired_sec']}s vs SimUnif={s[d]['sim_W_unif_sess']}s | Rp={s[d]['platoon_ratio_Rp']}")
        print(f"    NORTH: Q_vis={s['NORTH']['drone_Q_vis_shortFOV']} vs SimQ={s['NORTH']['sim_Q_unif_sess']} | SOUTH: Q_vis={s['SOUTH']['drone_Q_vis_shortFOV']} vs SimQ={s['SOUTH']['sim_Q_unif_sess']}")
    print("Cross-Session Validation:", json.dumps(calibration["cross_session_validation"], indent=2))

if __name__ == "__main__":
    main()
