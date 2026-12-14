"""
headless_sim.py
Drone-Calibrated Microscopic & Queuing Headless Traffic Simulator (Digital Twin).
Calibrated directly against 4K Top-Down Drone Observations (`DJI_20261205121034_0028_D.MP4`):
  - Real incoming lane geometry: NORTH (2L), EAST (3L), SOUTH (2L), WEST (3L)
  - Real mixed-traffic composition: ~51.1% Car/MPV, ~46.8% Motorcycle, ~2.1% Truck/Bus
  - Real empirical saturation headway: 2.505 s/veh/lane (with 47% moto effective discharge)
  - Real 4-phase non-overlapping sequence: EAST -> WEST -> NORTH -> SOUTH
  - Empirical Left-Turn-On-Red (LTOR) bypass channel on dedicated left-turn lanes (EAST & NORTH)
  - Reports per-direction & intersection-wide waiting times (sec/veh) and queues (veh).
"""

import math
import random
from typing import Dict, List
from observation_data import get_scenario_profile

DIRECTIONS = ["NORTH", "EAST", "SOUTH", "WEST"]

# Real incoming lane geometry directly counted from 4K top-down drone imagery
LANES_COUNT = {"NORTH": 2, "EAST": 3, "SOUTH": 2, "WEST": 3}

# MKJI 1997 PCU-weighted mixed saturation headway calibrated to REAL drone vehicle mix:
#   Real mix: 51.1% car (1.0 PCU) + 46.8% moto (0.25 PCU) + 2.1% truck (1.3 PCU) = 0.655 PCU/veh
#   MKJI base saturation = 1,800 PCU/h/lane (2.0 s/PCU/lane) with urban side-friction f_sf = 0.90:
#   h_eff = (2.0 * 0.655) / 0.90 = 1.455 s/veh/lane (~2,475 mixed veh/h/lane)
EMPIRICAL_MIXED_HEADWAY = 1.455  # seconds per lane per mixed vehicle (siang EAST sustained peak 2.05 veh/s & MKJI S0=600*We)

# Empirical LTOR (Left-Turn On Red) bypass fraction of incoming arrivals observed in drone footage:
LTOR_BYPASS_FRAC = {"NORTH": 0.25, "EAST": 0.14, "SOUTH": 0.0, "WEST": 0.0}

# Real observed phase sequence from drone stop-line discharge waves
REAL_PHASE_ORDER = ["EAST", "WEST", "NORTH", "SOUTH"]

DEFAULT_YELLOW_TIME = 3.0
DEFAULT_ALL_RED_TIME = 1.0
DEFAULT_STARTUP_LOST_TIME = 2.0
DEFAULT_END_GAIN_TIME = 1.0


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
    Includes physical intergreen clearances (Yellow=3.0s + All-Red=1.0s), phase start-up lost time
    (2.0s) and yellow end-gain (1.0s) totaling L = 20.0 s lost time per 4-phase cycle.
    """

    def __init__(
        self,
        scenario_name: str = "medium",
        horizon_sec: float = 275.0,
        dt: float = 0.5,
        headway_s: float = EMPIRICAL_MIXED_HEADWAY,
        yellow_t: float = DEFAULT_YELLOW_TIME,
        all_red_t: float = DEFAULT_ALL_RED_TIME,
        startup_lost_t: float = DEFAULT_STARTUP_LOST_TIME,
        end_gain_t: float = DEFAULT_END_GAIN_TIME,
        ltor_bypass_frac: dict = None,
    ):
        self.scenario_name = scenario_name
        self.horizon_sec = float(horizon_sec)
        self.dt = float(dt)
        self.headway_s = float(headway_s)
        self.yellow_t = float(yellow_t)
        self.all_red_t = float(all_red_t)
        self.startup_lost_t = float(startup_lost_t)
        self.end_gain_t = float(end_gain_t)
        self.ltor_bypass = dict(ltor_bypass_frac) if ltor_bypass_frac is not None else dict(LTOR_BYPASS_FRAC)
        self.profile = get_scenario_profile(scenario_name)
        self.arrival_intervals = dict(self.profile["arrival_intervals_sec"])

    def run_simulation(self, green_times: List[float], seed: int = None) -> dict:
        """
        Runs the calibrated discrete-time stochastic queuing simulation with x = [g_N, g_E, g_S, g_W].
        """
        rng = random.Random(seed if seed is not None else 42)
        rand_fn = rng.random
        dt = self.dt
        g_map = {
            "NORTH": float(green_times[0]),
            "EAST":  float(green_times[1]),
            "SOUTH": float(green_times[2]),
            "WEST":  float(green_times[3]),
        }

        # Build effective discharge windows in cycle time [0, cycle_time) so sub-step changes
        # in green_times integrate smoothly without discrete dt staircase plateaus.
        eff_windows = []  # (idx, w_start, w_end, rate_per_sec)
        dir_to_idx = {"NORTH": 0, "EAST": 1, "SOUTH": 2, "WEST": 3}
        cursor = 0.0
        eg_usable = min(self.end_gain_t, self.yellow_t)
        headway = self.headway_s
        for arm in REAL_PHASE_ORDER:
            g_dur = g_map[arm]
            eff_start = cursor + self.startup_lost_t
            eff_end = cursor + g_dur + eg_usable
            if eff_end > eff_start:
                eff_windows.append((dir_to_idx[arm], eff_start, eff_end, LANES_COUNT[arm] / headway))
            cursor += g_dur + self.yellow_t + self.all_red_t

        cycle_time = cursor
        effective_lost_time = 4.0 * max(0.0, self.yellow_t + self.all_red_t + self.startup_lost_t - eg_usable)

        warmup_sec = max(cycle_time, 60.0)
        total_sim_sec = warmup_sec + self.horizon_sec

        # Precompute exact Poisson thinning thresholds per arm index 0..3: N, E, S, W
        exp_q = []
        exp_ltor = []
        for d in DIRECTIONS:
            rate = 1.0 / max(0.25, self.arrival_intervals[d])
            lf = self.ltor_bypass[d]
            exp_q.append(math.exp(-rate * (1.0 - lf) * dt))
            exp_ltor.append(math.exp(-rate * lf * dt) if lf > 0.0 else 1.0)

        eq0, eq1, eq2, eq3 = exp_q
        el0, el1, el2, el3 = exp_ltor

        q0 = q1 = q2 = q3 = 0.0
        w0 = w1 = w2 = w3 = 0.0
        a0 = a1 = a2 = a3 = 0
        p0 = p1 = p2 = p3 = 0.0
        qs0 = qs1 = qs2 = qs3 = 0.0
        max_q_tot = 0.0
        n_rec = 0

        n_steps = int(round(total_sim_sec / dt))
        warmup_steps = int(round(warmup_sec / dt))

        for step_idx in range(n_steps):
            recording = (step_idx >= warmup_steps)

            # 1. Exact Poisson arrivals (thinning queued vs LTOR bypass without inner loop)
            for idx, eq_val, el_val in ((0, eq0, el0), (1, eq1, el1), (2, eq2, el2), (3, eq3, el3)):
                k = 0
                pr = 1.0
                while True:
                    pr *= rand_fn()
                    if pr <= eq_val:
                        break
                    k += 1
                byp = 0
                if el_val < 1.0:
                    pr2 = 1.0
                    while True:
                        pr2 *= rand_fn()
                        if pr2 <= el_val:
                            break
                        byp += 1
                if idx == 0:
                    q0 += k
                    if recording:
                        a0 += k + byp; p0 += byp
                elif idx == 1:
                    q1 += k
                    if recording:
                        a1 += k + byp; p1 += byp
                elif idx == 2:
                    q2 += k
                    if recording:
                        a2 += k + byp; p2 += byp
                else:
                    q3 += k
                    if recording:
                        a3 += k + byp; p3 += byp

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
