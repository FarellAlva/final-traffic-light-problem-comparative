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
        g_map = {
            "NORTH": float(green_times[0]),
            "EAST":  float(green_times[1]),
            "SOUTH": float(green_times[2]),
            "WEST":  float(green_times[3]),
        }

        # Build 4-phase sequence following real intersection order: EAST -> WEST -> NORTH -> SOUTH
        phases = []
        for arm in REAL_PHASE_ORDER:
            phases.append(("G", arm, g_map[arm]))
            if self.yellow_t > 0.0:
                phases.append(("Y", arm, self.yellow_t))
            if self.all_red_t > 0.0:
                phases.append(("AR", None, self.all_red_t))

        cycle_time = sum(p[2] for p in phases)
        effective_lost_time = 4.0 * max(0.0, self.yellow_t + self.all_red_t + self.startup_lost_t - self.end_gain_t)

        # Warm-up >= 1 full cycle or 60s to eliminate zero-initial-queue startup bias
        warmup_sec = max(cycle_time, 60.0)
        total_sim_sec = warmup_sec + self.horizon_sec

        queues = {d: 0.0 for d in DIRECTIONS}
        total_wait_time = {d: 0.0 for d in DIRECTIONS}
        total_arrivals = {d: 0 for d in DIRECTIONS}
        total_passed = {d: 0.0 for d in DIRECTIONS}
        q_samples_total = []
        q_samples_per_dir = {d: [] for d in DIRECTIONS}

        arrival_rates = {
            d: 1.0 / max(0.25, self.arrival_intervals[d]) for d in DIRECTIONS
        }

        n_steps = int(round(total_sim_sec / self.dt))
        p_idx = 0
        p_el = 0.0
        current_time = 0.0
        for _ in range(n_steps):
            while p_el >= phases[p_idx][2] - 1e-9:
                p_el -= phases[p_idx][2]
                p_idx = (p_idx + 1) % len(phases)

            ptype, p_arm, _ = phases[p_idx]
            recording = (current_time >= warmup_sec - 1e-9)

            # 1. Genuine stochastic Poisson arrivals
            for d in DIRECTIONS:
                new_veh = _sample_poisson(arrival_rates[d] * self.dt, rng)
                if recording:
                    total_arrivals[d] += new_veh

                ltor_f = self.ltor_bypass[d]
                if ltor_f > 0.0 and new_veh > 0:
                    bypassed = sum(1 for _ in range(new_veh) if rng.random() < ltor_f)
                    queued_in = new_veh - bypassed
                    if recording:
                        total_passed[d] += bypassed
                else:
                    queued_in = new_veh

                queues[d] += queued_in

            # 2. Saturation discharge gated by start-up lost time and yellow end-gain
            active_dir = None
            if ptype == "G" and p_el >= self.startup_lost_t - 1e-9:
                active_dir = p_arm
            elif ptype == "Y" and p_el < self.end_gain_t - 1e-9:
                active_dir = p_arm

            if active_dir is not None:
                n_lanes = LANES_COUNT[active_dir]
                discharge_cap = (n_lanes * self.dt) / self.headway_s
                discharged = min(queues[active_dir], discharge_cap)
                queues[active_dir] -= discharged
                if recording:
                    total_passed[active_dir] += discharged

            # 3. Accumulate waiting time & queue length strictly during post-warmup recording window
            if recording:
                cur_tot_q = 0.0
                for d in DIRECTIONS:
                    q = queues[d]
                    total_wait_time[d] += q * self.dt
                    q_samples_per_dir[d].append(q)
                    cur_tot_q += q
                q_samples_total.append(cur_tot_q)

            p_el += self.dt
            current_time += self.dt

        sum_arr = sum(total_arrivals.values())
        sum_pass = int(round(sum(total_passed.values())))
        sum_wait = sum(total_wait_time.values())

        avg_wait_sec = sum_wait / max(1.0, float(sum_arr))
        avg_queue_veh = sum(q_samples_total) / max(1.0, len(q_samples_total))
        max_queue_veh = max(q_samples_total) if q_samples_total else 0.0

        avg_q_dir = {
            d: round(sum(q_samples_per_dir[d]) / max(1.0, len(q_samples_per_dir[d])), 2)
            for d in DIRECTIONS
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
