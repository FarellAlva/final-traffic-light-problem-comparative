"""
observation_data.py
Real Drone-Calibrated Observation Dataset Loader for Urban 4-Way Intersection.
Reads empirical data extracted from 4K Top-Down Drone Video (`DJI_20261205121034_0028_D.MP4`):
  - S1_SIANG_1200_REAL     : Real drone footage 05:45-10:20 (12:00 WIB, ~3,220 veh/h) -> Easy
  - S2_PAGI_1100_REAL      : Real drone footage 00:00-04:32 (11:00 WIB, ~3,812 veh/h) -> Medium
  - S3_SORE_1700_PROJECTED : MKJI 1997 diurnal PM peak projection (1.35x, ~5,146 veh/h) -> Hard
"""

import os
import json
import csv
from typing import Dict, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

OBSERVATIONS_JSON = os.path.join(DATA_DIR, "observations.json")
OBSERVATIONS_CSV = os.path.join(DATA_DIR, "observations.csv")


def load_observations_file() -> dict:
    if not os.path.exists(OBSERVATIONS_JSON):
        raise FileNotFoundError(
            f"Missing real drone observations file: {OBSERVATIONS_JSON}. "
            "Run data_generation_baseline/code/05_build_sim_dataset.py first."
        )
    with open(OBSERVATIONS_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def get_existing_signal_plan() -> dict:
    """Returns the real existing 4-phase signal plan inferred from the drone video."""
    data = load_observations_file()
    return data["metadata"]["current_signal_practice"]


def get_scenario_profile(scenario_name: str) -> dict:
    """
    Returns calibrated traffic parameters for a scenario:
      - 'easy' / 'siang_real' / 'normal' / 'sepi' : S1_SIANG_1200_REAL (Observed Drone 12:00 WIB)
      - 'medium' / 'pagi_real' / 'padat'          : S2_PAGI_1100_REAL  (Observed Drone 11:00 WIB)
      - 'hard' / 'sore_projected' / 'peak'        : S3_SORE_1700_PROJECTED (MKJI 1.35x PM Peak)
      - 'validation' / 'heldout'                  : Held-out validation bins of real drone sessions
    """
    data = load_observations_file()
    recs = data["records"]
    meta = data["metadata"]
    s_low = scenario_name.lower()

    if s_low in ("easy", "siang_real", "siang", "s1", "sepi", "normal", "low"):
        subset = [r for r in recs if r["session_id"] == "S1_SIANG_1200_REAL" and not r["is_validation_heldout"]]
        title = "Level 1 (Easy): Sesi Siang Real (12:00 WIB — Drone)"
        data_source = "OBSERVED_REAL_DRONE"
    elif s_low in ("medium", "pagi_real", "pagi", "s2", "padat"):
        subset = [r for r in recs if r["session_id"] == "S2_PAGI_1100_REAL" and not r["is_validation_heldout"]]
        title = "Level 2 (Medium): Sesi Pagi Real (11:00 WIB — Drone)"
        data_source = "OBSERVED_REAL_DRONE"
    elif s_low in ("hard", "sore_projected", "sore", "s3", "high", "peak", "surge"):
        subset = [r for r in recs if r["session_id"] == "S3_SORE_1700_PROJECTED" and not r["is_validation_heldout"]]
        title = "Level 3 (Hard): Sesi Sore Peak Projected (17:00 WIB — 1.35x MKJI)"
        data_source = "PROJECTED_DIURNAL_PM_PEAK"
    elif s_low in ("validation", "val", "heldout"):
        subset = [r for r in recs if r["is_validation_heldout"] and r.get("data_source") == "OBSERVED_REAL_DRONE"]
        title = "Held-Out Validation Set (Real Drone Last-60s Bins)"
        data_source = "OBSERVED_REAL_DRONE"
    else:
        subset = [r for r in recs if not r["is_validation_heldout"]]
        title = "All Development Records"
        data_source = "MIXED"

    n = max(1, len(subset))
    avg_intervals = {
        "NORTH": round(sum(r["arrival_interval_north_sec"] for r in subset) / n, 3),
        "EAST":  round(sum(r["arrival_interval_east_sec"]  for r in subset) / n, 3),
        "SOUTH": round(sum(r["arrival_interval_south_sec"] for r in subset) / n, 3),
        "WEST":  round(sum(r["arrival_interval_west_sec"]  for r in subset) / n, 3),
    }
    avg_current_wait = round(sum(r["avg_wait_time_sec"] for r in subset) / n, 2)
    avg_current_queue = round(sum(r["total_queue_veh"] for r in subset) / n, 2)

    cur_sig = meta["current_signal_practice"]
    g_map = cur_sig["green_durations_sec"]
    g_vec = [g_map["NORTH"], g_map["EAST"], g_map["SOUTH"], g_map["WEST"]]

    return {
        "scenario_name": scenario_name,
        "title": title,
        "data_source": data_source,
        "record_count": len(subset),
        "arrival_intervals_sec": avg_intervals,
        "geometry": meta["geometry"],
        "vehicle_composition": meta["vehicle_composition_average"],
        "empirical_headways": meta["empirical_headways_sec_per_lane"],
        "current_practice": {
            "green": g_vec,
            "yellow": cur_sig["yellow_duration_sec"],
            "cycle": cur_sig["cycle_time_sec"],
            "phase_sequence": cur_sig.get("phase_sequence", ["EAST", "WEST", "NORTH", "SOUTH"]),
            "measured_avg_wait_sec": avg_current_wait,
            "measured_avg_queue_veh": avg_current_queue,
        },
    }


if __name__ == "__main__":
    for s in ["easy", "medium", "hard", "validation"]:
        prof = get_scenario_profile(s)
        print(f"\nProfile [{prof['title']}] ({prof['data_source']}):")
        print(f"  Arrival intervals (s/veh): {prof['arrival_intervals_sec']}")
        print(f"  Existing Real Signal [N,E,S,W]: {prof['current_practice']['green']} (C={prof['current_practice']['cycle']}s)")
