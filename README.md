# 🚦 Real-Data Comparative & Hybrid Bio-Inspired Optimization for Urban Traffic Light Control
### 4K Top-Down Drone Traffic Extraction → Digital Twin Calibration → PSO vs. ABC vs. Hybrid PSO-ABC

> **Bio-Inspired Computing Research Project (Final Real-Data Edition)**  
> **Author:** Farell Alvaro Theriono  
> **Data Source:** Real 4K UHD Top-Down Drone Video (`3840 × 2160 @ 59.94 fps`, `11m 33s` — Morning 11:00 WIB & Midday 12:00 WIB)  
> **Note on Raw Video:** The raw 7.09 GB drone footage in `data_generation_baseline/video_drone_real/` is git-ignored (see [`README_VIDEO_ASLI.txt`](data_generation_baseline/video_drone_real/README_VIDEO_ASLI.txt)); compact annotated 720p preview videos (`< 14 MB`) and all extracted datasets are tracked in `data_generation_baseline/video_processed/` and `data/`.

---

## 📌 1. End-to-End Real-Data Pipeline Overview

```
[4K Drone Video (11m 33s)]
   ├─ Segmen 1: Pagi 11:00 WIB (00:00–04:32, 272s)
   └─ Segmen 2: Siang 12:00 WIB (05:45–10:20, 275s)
        │
        ▼  01_prepare_segments.py & 02_define_roi.py
[ORB+RANSAC Homography Stabilization + Ghost-Free OBB-Masked Backgrounds + Calibrated ROI]
        │
        ▼  03_detect_and_track.py (RTX 3050 FP16)
[Hybrid Detector: YOLO11m-OBB (4W) + BG-Residual (Motorcycles) + ByteTrack -> 106,321 Track Rows]
        │
        ▼  04_extract_traffic_metrics.py
[Real Volume, Mix, Saturation Headway, Dual-Line I/O Queue (Tree-Immune), Little's Law Wait, Existing Signal Plan]
        │
        ▼  05_build_sim_dataset.py
[Digital Twin Calibration (MAPE 15.2%–15.3%) + MKJI 1.35x PM Peak Projection (17:00 WIB)]
        │
        ▼  run_comparative_experiments.py & statistical_analysis.py
[480 Runs (300 Stochastic + 180 Paired Baselines) • Wilcoxon Signed-Rank • 10 Publication Figures]
```

---

## 🛰️ 2. Real-World Drone Extraction Findings

### 2.1 Measured Geometry, Volume, Composition & Existing Signal Plan
- **Real Incoming Lane Geometry:** `EAST = 3L` (Major Arterial), `WEST = 3L` (Major Arterial), `NORTH = 2L` (Collector), `SOUTH = 2L` (Minor Collector).
- **Real Vehicle Composition (nearly identical across both flights):** **51.1% Cars/MPVs**, **46.8% Motorcycles**, **2.1% Trucks/Buses**.
- **Inferred Existing Field Controller (`existing_signal_baseline.json`):** Fixed-time 4-phase sequence `EAST → WEST → NORTH → SOUTH`, measured cycle **$C = 115.1\text{ s}$**, green timings **`[N=16.5s, E=43.0s, S=11.7s, W=31.9s]`** ($+ 12.0\text{s}$ yellow).
- **Overcoming Field Challenges:**
  - *Tree Canopy Occlusion (`WEST_IN`):* Solved via **Dual-Line Input–Output Conservation** (`Line A` before tree, `Line B` at open Zebra Crossing: $Q_{\text{IO}}(t) = Q(0) + N_A(t) - N_B(t)$).
  - *16:9 Vertical Short FOV (`NORTH_IN` & `SOUTH_IN`):* Stop-line discharge, composition, and phase waves extracted cleanly at unobstructed Zebra Crossings; full-queue & Little's Law delay calibration validated on long-FOV arms (`EAST` & `WEST`).
- **Digital Twin Calibration Accuracy (`data/simulator_calibration_report.json`):**
  - Queue RMSE = **2.21 veh** (MAPE = **15.3%**) | Wait Time MAPE = **15.2%** (with `< 1%` error on `Siang WEST`).

### 2.2 Three Complexity Benchmarks (Observed Real + Transparent Projection)

| Tier | Session ID | Data Source | Hourly Flow | Cycle Constraint |
| :--- | :--- | :--- | :---: | :---: |
| **Level 1 (Easy)** | `S1_SIANG_1200_REAL` | **100% Real Drone (`05:45–10:20`)** | `3,220 veh/h` | $60.0 \le C \le 180.0\text{s}$ |
| **Level 2 (Medium)** | `S2_PAGI_1100_REAL` | **100% Real Drone (`00:00–04:32`)** | `3,812 veh/h` | $60.0 \le C \le 180.0\text{s}$ |
| **Level 3 (Hard)** | `S3_SORE_1700_PROJECTED` | **Projected PM Peak** ($1.35\times$ MKJI 1997 Diurnal Expansion) | `5,146 veh/h` | **Strict $C \le 120.0\text{s}$** |

---

## 📊 3. Comparative Optimization Results (480 Runs, Exact 3,000 Evals/Run)

| Complexity | Method | Feas (%) | Mean $J \pm \sigma$ | Median $J$ | IQR | Delay $\bar{W}$ | Queue $\bar{Q}$ | Runtime |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Easy** *(12:00 Real)* | **Eksisting Riil (115.1s)** | 100% | `81.27 ± 3.16` | 80.77 | 4.04 | 29.15s | 26.06 | 0.01s |
| Easy | **PSO** | 100% | `47.63 ± 1.50` | **47.68** | 1.70 | 17.09s | 15.27 | 6.32s |
| Easy | **ABC** | 100% | `47.67 ± 1.50` | 47.74 | 1.71 | 17.10s | 15.29 | 6.95s |
| Easy | **Hybrid PSO-ABC** | 100% | `47.95 ± 1.95` | 47.91 | 1.70 | 17.20s | 15.37 | 6.63s |
| **Medium** *(11:00 Real)* | **Eksisting Riil (115.1s)** | 100% | `95.85 ± 4.24` | 94.58 | 4.72 | 30.77s | 32.54 | 0.01s |
| Medium | **PSO** | 100% | `55.94 ± 4.07` | 54.97 | 2.64 | 17.93s | 19.01 | 6.83s |
| Medium | **ABC** | 100% | `55.26 ± 2.02` | 55.13 | 2.46 | 17.71s | 18.77 | 7.08s |
| Medium | **Hybrid PSO-ABC** | 100% | `55.33 ± 2.11` | **54.82** | 2.93 | 17.74s | 18.80 | 6.92s |
| *Ablation* *(Medium)* | **Hybrid No-Scout** | 100% | `55.44 ± 2.43` | 54.82 | 2.93 | 17.77s | 18.84 | 6.85s |
| **Hard** *(17:00 Proj.)* | **Eksisting Riil (115.1s)** | 100% | `148.26 ± 7.95` | 147.72 | 11.32 | 38.43s | 54.91 | 0.01s |
| Hard | **PSO** | 100% | `81.09 ± 3.69` | 81.10 | 3.38 | 21.02s | 30.03 | 7.22s |
| Hard | **ABC** | 100% | `81.41 ± 3.68` | 81.56 | 3.28 | 21.10s | 30.15 | 7.51s |
| Hard | **Hybrid PSO-ABC** | 100% | `81.14 ± 3.61` | **81.10** | **3.27** | 21.04s | 30.05 | 7.38s |

### Key Statistical Takeaways
1. **Highly Significant Superiority on Hard (`*** p < 0.001`):** Paired Wilcoxon Signed-Rank Test (`Hybrid vs ABC` on Hard): **$W = 56.0,\; p = 0.000814$**.
2. **2× Greater Stability than Pure PSO on Real Peak (`Medium`):** Pure PSO suffers premature stagnation outliers (`Max = 74.92, Std = 4.07`), whereas Hybrid PSO-ABC keeps variance tightly bounded (`Std = 2.11, Max = 59.80`) with the lowest median (`54.82`).
3. **Real-World Impact:** Cuts objective impedance $J(x)$, delay $\bar{W}$, and queue $\bar{Q}$ by **41.0% (Easy)**, **42.3% (Medium)**, and **45.3% (Hard)** versus the actual 115.1s field controller.

---

## 🚀 4. Reproducing the Entire Pipeline

```bash
# 1. Drone Video -> Real Traffic Extraction & Digital Twin Calibration
cd data_generation_baseline/code
python 01_prepare_segments.py
python 02_define_roi.py
python 03_detect_and_track.py
python 04_extract_traffic_metrics.py
python 05_build_sim_dataset.py

# 2. Comparative Optimization (480 Runs) & Statistical Analysis
cd ../..
python fitness.py
python run_comparative_experiments.py
python statistical_analysis.py
python build_indonesian_docx_report.py

# 3. Interactive Comparative Traffic Simulator UI
cd simulator
python simulator.py
```

---

## 📂 5. Processed Media & Report Deliverables
- **Processed Annotated Drone Videos (GitHub-ready, `<14 MB`):**
  - `data_generation_baseline/video_processed/preview_pagi_1100_tracked.mp4` (`13.15 MB`)
  - `data_generation_baseline/video_processed/preview_siang_1200_tracked.mp4` (`12.55 MB`)
  - `data_generation_baseline/video_processed/roi_layout_overlay.png`
- **Reports (Indonesian Word `.docx`, 10 Embedded Figures):**
  - `Laporan_Komparatif_dan_Hibridisasi_Traffic_Light_PSO_ABC_Farell.docx`
  - `Paper_Comparative_Hybrid_Optimization_PSO_ABC_Farell.docx`
