"""
headless_sim.py
Drone-Calibrated Discrete-Time Stochastic Point-Queue Traffic Simulator (v5).
Calibrated strictly from 4K Top-Down Drone Observations (`DJI_20261205121034_0028_D.MP4`):
  - Real incoming lane geometry: NORTH (2L), EAST (3L), SOUTH (2L), WEST (3L)
  - Real mixed-traffic composition: ~51.1% Car/MPV, ~46.8% Motorcycle, ~2.1% Truck/Bus
  - Per-arm MKJI 1997 capacity: S_d = (600 * We_d * F_calib / mean_PCU), F_calib = 0.5946 fitted on
    Morning (pagi_1100) duration-weighted sustained saturation discharge waves (gaps <= 1.8 s)
  - Real 4-phase non-overlapping sequence: EAST -> WEST -> NORTH -> SOUTH
  - Dedicated left-turn slip-lane (LTOR) bypass: NORTH=0.77, EAST=0.254 (cy>685 matching We=8.41 m),
    SOUTH=0.0, WEST=0.0
  - Cyclostationary arterial platoon profile fitted strictly on Morning (pagi_1100) Line-A crossings
    over C_upstream = 115.1 s (also supports arrival_mode='uniform' for sensitivity audit)
  - Physical lost time L = 16.0 s/cycle (Y=3.0s, AR=1.0s, SU=1.0s, EG=1.0s) grounded in drone transitions.
"""

import math
import random
from collections import OrderedDict
from typing import Dict, List, Optional
from observation_data import get_scenario_profile

DIRECTIONS = ["NORTH", "EAST", "SOUTH", "WEST"]

# Real incoming lane geometry directly counted from 4K top-down drone imagery
LANES_COUNT = {"NORTH": 2, "EAST": 3, "SOUTH": 2, "WEST": 3}

# Measured non-LTOR active approach width We (m) from 4W stop-line crossings + 1.8m vehicle envelope
WE_EFFECTIVE_WIDTH_M = {"NORTH": 6.23, "EAST": 8.41, "SOUTH": 6.35, "WEST": 8.99}

# MKJI 1997 protected signalized mix equivalent: 0.5112*1.0 + 0.0206*1.3 + 0.4682*0.20 = 0.6316 PCU/veh
PCU_MKJI_PROTECTED = 0.6316

# Composite MKJI adjustment factor fitted strictly on Morning (pagi_1100) weighted sustained saturation flows
F_CALIB_MORNING = 0.5800

# Per-arm MKJI 1997 saturation discharge capacities (veh/s and veh/h)
MKJI_SAT_RATES_VPS = {
    d: (600.0 * WE_EFFECTIVE_WIDTH_M[d] * F_CALIB_MORNING / PCU_MKJI_PROTECTED) / 3600.0
    for d in DIRECTIONS
}

# Retained as optional legacy single-headway reference (overridden by MKJI per-arm saturation by default)
EMPIRICAL_MIXED_HEADWAY = 1.463

# Empirical LTOR / dedicated continuous slip-lane bypass fractions (cy>685 EAST mean: 29.1% Morning, 21.7% Midday -> 0.254)
LTOR_BYPASS_FRAC = {"NORTH": 0.77, "EAST": 0.254, "SOUTH": 0.0, "WEST": 0.0}

# Morning-only (pagi_1100) 10-decile upstream Line-A cyclostationary platoon multipliers (C_up = 115.1 s)
UPSTREAM_CLOCK_C = 115.1
UPSTREAM_CLOCK_G0 = {"EAST": 0.0, "WEST": 45.32}
MORNING_CYCLO_PROFILES = {
    "EAST": (0.970, 1.866, 1.493, 0.821, 0.746, 0.970, 0.746, 1.045, 0.746, 0.597),
    "WEST": (0.690, 1.724, 0.345, 1.552, 0.862, 0.690, 1.724, 0.862, 0.517, 1.034),
}

# Real observed phase sequence from drone stop-line discharge waves
REAL_PHASE_ORDER = ["EAST", "WEST", "NORTH", "SOUTH"]

DEFAULT_YELLOW_TIME = 3.0
DEFAULT_ALL_RED_TIME = 1.0
DEFAULT_STARTUP_LOST_TIME = 1.0
DEFAULT_END_GAIN_TIME = 1.0
DEFAULT_WARMUP_SEC = 120.0

# Bounded FIFO cache of exogenous CRN Poisson arrival sequences (decouples RNG from candidate green times)
_ARRIVAL_STREAM_CACHE: OrderedDict = OrderedDict()
_MAX_CACHE_ENTRIES = 2048


def _sample_poisson(lam_dt: float, rng: random.Random) -> int:
    """Fast exact Knuth Poisson sampler for small lam_dt using stdlib random."""
    if lam_dt <= 0.0:
        return 0
    exp_neg = math.exp(-lam_dt)
    k = 0
    p = 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= exp_neg:
            return k - 1


class FastIntersectionSimulator:
    """
    Drone-calibrated discrete-time stochastic point-queue simulator evaluating x = [g_N, g_E, g_S, g_W].
    Uses per-arm MKJI 1997 capacity S_d = (600 * We_d * F_calib / mean_PCU), empirically grounded lost
    time L = 16.0 s/cycle (Y=3.0s, AR=1.0s, SU=1.0s, EG=1.0s), and fixed CRN warmup streams.
    """

    def __init__(
        self,
        scenario_name: str = "medium",
        horizon_sec: float = 275.0,
        dt: float = 0.5,
        headway_s: Optional[float] = None,
        sat_scale: float = 1.0,
        yellow_t: float = DEFAULT_YELLOW_TIME,
        all_red_t: float = DEFAULT_ALL_RED_TIME,
        startup_lost_t: float = DEFAULT_STARTUP_LOST_TIME,
        end_gain_t: float = DEFAULT_END_GAIN_TIME,
        warmup_sec: float = DEFAULT_WARMUP_SEC,
        ltor_bypass_frac: Optional[dict] = None,
        arrival_mode: str = "cyclostationary",
        demand_scale: float = 1.0,
    ):
        self.scenario_name = scenario_name
        self.horizon_sec = float(horizon_sec)
        self.dt = float(dt)
        self.headway_s = float(headway_s) if headway_s is not None else None
        self.sat_scale = float(sat_scale)
        self.yellow_t = float(yellow_t)
        self.all_red_t = float(all_red_t)
        self.startup_lost_t = float(startup_lost_t)
        self.end_gain_t = float(end_gain_t)
        self.warmup_sec = float(warmup_sec)
        self.ltor_bypass = dict(ltor_bypass_frac) if ltor_bypass_frac is not None else dict(LTOR_BYPASS_FRAC)
        self.arrival_mode = str(arrival_mode).lower()
        self.demand_scale = float(demand_scale)
        self.profile = get_scenario_profile(scenario_name)
        self.arrival_intervals = {
            d: self.profile["arrival_intervals_sec"][d] / max(1e-6, self.demand_scale)
            for d in DIRECTIONS
        }

        if self.headway_s is not None:
            self.sat_rates_vps = {d: (LANES_COUNT[d] / self.headway_s) * self.sat_scale for d in DIRECTIONS}
        else:
            self.sat_rates_vps = {d: MKJI_SAT_RATES_VPS[d] * self.sat_scale for d in DIRECTIONS}

    def _get_arrival_stream(self, seed: int, n_steps: int) -> tuple:
        key = (
            self.scenario_name,
            self.dt,
            self.horizon_sec,
            self.warmup_sec,
            self.arrival_mode,
            round(self.demand_scale, 4),
            tuple(round(self.ltor_bypass[d], 4) for d in DIRECTIONS),
            int(seed),
        )
        cached = _ARRIVAL_STREAM_CACHE.get(key)
        if cached is not None and len(cached[0]) >= n_steps:
            return cached

        rng = random.Random(int(seed))
        rand_fn = rng.random
        dt = self.dt

        # Precompute per-decile Poisson thresholds for ultra-fast CRN stream synthesis
        # Decile 0..9 comes from fixed upstream arterial clock C_up = 115.1 s on EAST & WEST
        exp_q_bins = []
        exp_ltor_bins = []
        use_cyclo = (self.arrival_mode == "cyclostationary")
        for d in DIRECTIONS:
            rate = 1.0 / max(0.25, self.arrival_intervals[d])
            lf = self.ltor_bypass[d]
            if use_cyclo and d in MORNING_CYCLO_PROFILES:
                prof = MORNING_CYCLO_PROFILES[d]
                exp_q_bins.append([math.exp(-rate * mult * (1.0 - lf) * dt) for mult in prof])
                exp_ltor_bins.append([math.exp(-rate * mult * lf * dt) if lf > 0.0 else 1.0 for mult in prof])
            else:
                eq_v = math.exp(-rate * (1.0 - lf) * dt)
                el_v = math.exp(-rate * lf * dt) if lf > 0.0 else 1.0
                exp_q_bins.append([eq_v] * 10)
                exp_ltor_bins.append([el_v] * 10)

        eq0_b, eq1_b, eq2_b, eq3_b = exp_q_bins
        el0_b, el1_b, el2_b, el3_b = exp_ltor_bins
        g0_e = UPSTREAM_CLOCK_G0["EAST"]
        g0_w = UPSTREAM_CLOCK_G0["WEST"]
        inv_cup10 = 10.0 / UPSTREAM_CLOCK_C

        k0_l, k1_l, k2_l, k3_l = [], [], [], []
        b0_l, b1_l, b2_l, b3_l = [], [], [], []
        for s_i in range(n_steps):
            t_cur = s_i * dt
            # Decile bins (NORTH=0 uniform, EAST=1 cyclo, SOUTH=2 uniform, WEST=3 cyclo)
            be = int(((t_cur - g0_e) % UPSTREAM_CLOCK_C) * inv_cup10)
            if be > 9: be = 9
            bw = int(((t_cur - g0_w) % UPSTREAM_CLOCK_C) * inv_cup10)
            if bw > 9: bw = 9
            for kl, bl, eq_v, el_v in (
                (k0_l, b0_l, eq0_b[0], el0_b[0]),
                (k1_l, b1_l, eq1_b[be], el1_b[be]),
                (k2_l, b2_l, eq2_b[0], el2_b[0]),
                (k3_l, b3_l, eq3_b[bw], el3_b[bw]),
            ):
                k = 0; pr = 1.0
                while True:
                    pr *= rand_fn()
                    if pr <= eq_v:
                        break
                    k += 1
                byp = 0
                if el_v < 1.0:
                    pr2 = 1.0
                    while True:
                        pr2 *= rand_fn()
                        if pr2 <= el_v:
                            break
                        byp += 1
                kl.append(k); bl.append(byp)

        stream = (k0_l, k1_l, k2_l, k3_l, b0_l, b1_l, b2_l, b3_l)
        _ARRIVAL_STREAM_CACHE[key] = stream
        if len(_ARRIVAL_STREAM_CACHE) > _MAX_CACHE_ENTRIES:
            _ARRIVAL_STREAM_CACHE.popitem(last=False)
        return stream

    def run_simulation(self, green_times: List[float], seed: int = None) -> dict:
        """
        Runs the calibrated discrete-time stochastic queuing simulation with x = [g_N, g_E, g_S, g_W].
        """
        seed_val = int(seed) if seed is not None else 42
        dt = self.dt
        g_map = {
            "NORTH": float(green_times[0]),
            "EAST":  float(green_times[1]),
            "SOUTH": float(green_times[2]),
            "WEST":  float(green_times[3]),
        }

        eff_windows = []  # (idx, w_start, w_end, rate_per_sec)
        dir_to_idx = {"NORTH": 0, "EAST": 1, "SOUTH": 2, "WEST": 3}
        cursor = 0.0
        eg_usable = min(self.end_gain_t, self.yellow_t)
        for arm in REAL_PHASE_ORDER:
            g_dur = g_map[arm]
            eff_start = cursor + self.startup_lost_t
            eff_end = cursor + g_dur + eg_usable
            if eff_end > eff_start:
                eff_windows.append((dir_to_idx[arm], eff_start, eff_end, self.sat_rates_vps[arm]))
            cursor += g_dur + self.yellow_t + self.all_red_t

        cycle_time = cursor
        effective_lost_time = 4.0 * max(0.0, self.yellow_t + self.all_red_t + self.startup_lost_t - eg_usable)

        # Use fixed CRN warmup window (at least 180s or cycle_time if larger) so candidate comparisons share identical streams
        warmup_sec = max(self.warmup_sec, cycle_time)
        total_sim_sec = warmup_sec + self.horizon_sec
        n_steps = int(round(total_sim_sec / dt))
        warmup_steps = int(round(warmup_sec / dt))

        k0_l, k1_l, k2_l, k3_l, b0_l, b1_l, b2_l, b3_l = self._get_arrival_stream(seed_val, n_steps)

        q0 = q1 = q2 = q3 = 0.0
        w0 = w1 = w2 = w3 = 0.0
        a0 = a1 = a2 = a3 = 0
        p0 = p1 = p2 = p3 = 0.0
        qs0 = qs1 = qs2 = qs3 = 0.0
        max_q_tot = 0.0
        n_rec = 0

        for step_idx in range(n_steps):
            recording = (step_idx >= warmup_steps)

            k0 = k0_l[step_idx]; k1 = k1_l[step_idx]; k2 = k2_l[step_idx]; k3 = k3_l[step_idx]
            q0 += k0; q1 += k1; q2 += k2; q3 += k3
            if recording:
                b0 = b0_l[step_idx]; b1 = b1_l[step_idx]; b2 = b2_l[step_idx]; b3 = b3_l[step_idx]
                a0 += k0 + b0; a1 += k1 + b1; a2 += k2 + b2; a3 += k3 + b3
                p0 += b0; p1 += b1; p2 += b2; p3 += b3

            # 2. Continuous sub-step overlap saturation discharge
            t0 = step_idx * dt
            c0 = t0 % cycle_time
            c1 = c0 + dt
            if c1 <= cycle_time:
                for arm_i, ws, we, cap_rate in eff_windows:
                    ov = (c1 if c1 < we else we) - (c0 if c0 > ws else ws)
                    if ov > 0.0:
                        cap = cap_rate * ov
                        if arm_i == 0:
                            dis = q0 if q0 < cap else cap
                            q0 -= dis
                            if recording: p0 += dis
                        elif arm_i == 1:
                            dis = q1 if q1 < cap else cap
                            q1 -= dis
                            if recording: p1 += dis
                        elif arm_i == 2:
                            dis = q2 if q2 < cap else cap
                            q2 -= dis
                            if recording: p2 += dis
                        else:
                            dis = q3 if q3 < cap else cap
                            q3 -= dis
                            if recording: p3 += dis
            else:
                for sa, sb in ((c0, cycle_time), (0.0, c1 - cycle_time)):
                    for arm_i, ws, we, cap_rate in eff_windows:
                        hi = sb if sb < we else we
                        lo = sa if sa > ws else ws
                        ov = hi - lo
                        if ov > 0.0:
                            cap = cap_rate * ov
                            if arm_i == 0:
                                dis = q0 if q0 < cap else cap
                                q0 -= dis
                                if recording: p0 += dis
                            elif arm_i == 1:
                                dis = q1 if q1 < cap else cap
                                q1 -= dis
                                if recording: p1 += dis
                            elif arm_i == 2:
                                dis = q2 if q2 < cap else cap
                                q2 -= dis
                                if recording: p2 += dis
                            else:
                                dis = q3 if q3 < cap else cap
                                q3 -= dis
                                if recording: p3 += dis

            # 3. Accumulate waiting time & queue length strictly during post-warmup recording window
            if recording:
                w0 += q0 * dt; w1 += q1 * dt; w2 += q2 * dt; w3 += q3 * dt
                qs0 += q0; qs1 += q1; qs2 += q2; qs3 += q3
                tot_q = q0 + q1 + q2 + q3
                if tot_q > max_q_tot:
                    max_q_tot = tot_q
                n_rec += 1

        queues = {"NORTH": q0, "EAST": q1, "SOUTH": q2, "WEST": q3}
        total_wait_time = {"NORTH": w0, "EAST": w1, "SOUTH": w2, "WEST": w3}
        total_arrivals = {"NORTH": a0, "EAST": a1, "SOUTH": a2, "WEST": a3}
        total_passed = {"NORTH": p0, "EAST": p1, "SOUTH": p2, "WEST": p3}

        sum_arr = a0 + a1 + a2 + a3
        sum_pass = int(round(p0 + p1 + p2 + p3))
        sum_wait = w0 + w1 + w2 + w3

        avg_wait_sec = sum_wait / max(1.0, float(sum_arr))
        denom_rec = max(1.0, float(n_rec))
        avg_queue_veh = (qs0 + qs1 + qs2 + qs3) / denom_rec
        max_queue_veh = max_q_tot

        avg_q_dir = {
            "NORTH": round(qs0 / denom_rec, 2),
            "EAST":  round(qs1 / denom_rec, 2),
            "SOUTH": round(qs2 / denom_rec, 2),
            "WEST":  round(qs3 / denom_rec, 2),
        }
        avg_w_dir = {
            d: round(total_wait_time[d] / max(1.0, float(total_arrivals[d])), 2)
            for d in DIRECTIONS
        }
        max_arm_wait = max(avg_w_dir.values())
        mean_arm_w = sum(avg_w_dir.values()) / 4.0
        wait_arm_std = math.sqrt(sum((v - mean_arm_w) ** 2 for v in avg_w_dir.values()) / 4.0)

        return {
            "green_times": [float(v) for v in green_times],
            "cycle_time": round(cycle_time, 2),
            "effective_lost_time_sec": round(effective_lost_time, 2),
            "scenario": self.scenario_name,
            "horizon_sec": self.horizon_sec,
            "total_arrivals": sum_arr,
            "total_passed": sum_pass,
            "total_wait_time_sec": round(sum_wait, 2),
            "avg_wait_time_sec": round(avg_wait_sec, 3),
            "max_arm_wait_sec": round(max_arm_wait, 3),
            "wait_std_across_arms_sec": round(wait_arm_std, 3),
            "avg_queue_length_veh": round(avg_queue_veh, 3),
            "avg_queue_veh": round(avg_queue_veh, 3),
            "max_queue_length_veh": round(max_queue_veh, 2),
            "avg_queue_per_direction": avg_q_dir,
            "avg_wait_per_direction": avg_w_dir,
            "queue_per_direction": {d: round(queues[d], 2) for d in DIRECTIONS},
            "throughput_ratio": round(sum_pass / max(1.0, float(sum_arr)), 4),
        }
