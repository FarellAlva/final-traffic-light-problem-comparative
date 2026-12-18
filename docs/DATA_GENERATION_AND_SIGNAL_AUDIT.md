# 📊 Dokumentasi Data Generation Drone Riil, Proyeksi Sore, & Audit Durasi Lampu Merah

> **Proyek:** `final-traffic-light-problem-comparative`  
> **Sumber Video Mentah:** `data_generation_baseline/video_drone_real/DJI_20261205121034_0028_D.MP4` (`3840 × 2160` 4K UHD, `59.94 fps`, `11m 33s`)  
> **Skrip Terkait:** [`04_extract_traffic_metrics.py`](data_generation_baseline/code/04_extract_traffic_metrics.py), [`05_build_sim_dataset.py`](data_generation_baseline/code/05_build_sim_dataset.py), [`06_make_density_comparison.py`](data_generation_baseline/code/06_make_density_comparison.py), [`07_render_signal_timer_video.py`](data_generation_baseline/code/07_render_signal_timer_video.py)

---

## 1. Perbandingan Kepadatan Riil Pagi vs Siang vs Proyeksi Sore

Dari hasil ekstraksi dan *tracking* kendaraan pada video drone asli (**106.321 baris jejak**), ternyata sesi **Pagi `11:00 WIB` (`00:00–04:32`) lebih padat `+18.4%`** dibandingkan sesi **Siang `12:00 WIB` (`05:45–10:20`)** yang sedikit lebih lengang pada jam istirahat makan siang. Oleh karena itu, pemetaan 3 tingkat kompleksitas penelitian mengikuti urutan kepadatan riilnya:

| Lengan (Jumlah Lajur Riil) | **Level 1 (`Easy`)**<br>Siang 12:00 WIB *(Real Drone)* | **Level 2 (`Medium`)**<br>Pagi 11:00 WIB *(Real Drone)* | **Level 3 (`Hard`)**<br>Sore 17:00 WIB *(Proyeksi 1.35×)* |
| :--- | :---: | :---: | :---: |
| **NORTH (2L — Kolektor)** | `772 veh/h` ($\Delta t = 4.66\text{ s}$) | `913 veh/h` ($\Delta t = 3.94\text{ s}$) | `1.233 veh/h` ($\Delta t = 2.92\text{ s}$) |
| **EAST (3L — Arteri Dominan)** | `1.689 veh/h` ($\Delta t = 2.13\text{ s}$) | `2.091 veh/h` ($\Delta t = 1.72\text{ s}$) | `2.823 veh/h` ($\Delta t = 1.28\text{ s}$) |
| **SOUTH (2L — Minor)** | `170 veh/h` ($\Delta t = 21.15\text{ s}$) | `172 veh/h` ($\Delta t = 20.92\text{ s}$) | `232 veh/h` ($\Delta t = 15.50\text{ s}$) |
| **WEST (3L — Arteri)** | `589 veh/h` ($\Delta t = 6.11\text{ s}$) | `635 veh/h` ($\Delta t = 5.67\text{ s}$) | `858 veh/h` ($\Delta t = 4.20\text{ s}$) |
| **Total Arus Simpang** | **`3.220 veh/h`** *(100% Real)* | **`3.812 veh/h`** *(100% Real, +18.4%)* | **`5.146 veh/h`** *(Proyeksi MKJI)* |
| **Label Sumber Data** | `OBSERVED_REAL_DRONE` | `OBSERVED_REAL_DRONE` | `PROJECTED_DIURNAL_PM_PEAK` |
| **Batasan Siklus ($C$)** | $60 \le C \le 180\text{ s}$ | $60 \le C \le 180\text{ s}$ | **Ketat: $60 \le C \le 120\text{ s}$** |

### Bukti Visual Perbedaan Kepadatan Pagi vs Siang (Fase Siklus Sama)
- **Gambar Bukti Side-by-Side:** [`comparison_pagi_vs_siang_density.png`](data_generation_baseline/video_processed/comparison_pagi_vs_siang_density.png)
- **Video Komparasi 15 Detik (`2.59 MB`):** [`comparison_pagi_vs_siang_sidebyside.mp4`](data_generation_baseline/video_processed/comparison_pagi_vs_siang_sidebyside.mp4)
- **Timestamp Paling Kontras (Fase Identik):**
  - **Titik Puncak #1:** Pagi **`02:18`** (`51` kendaraan aktif: `25` mobil, `26` motor) vs Siang **`08:03`** (`27` kendaraan aktif: `17` mobil, `10` motor) — hampir **2× lipat lebih padat**.
  - **Titik Puncak #2:** Pagi **`01:32`** (`37` kendaraan aktif) vs Siang **`07:17`** (`25` kendaraan aktif).
  - **Jendela 1 Menit Terkontras (`Bin 5–6`):** Pagi **`02:00–03:00`** (`83` kendaraan melintas) vs Siang **`07:45–08:45`** (`54` kendaraan melintas, `+53.7%`).

![Perbandingan Kepadatan Pagi vs Siang](data_generation_baseline/video_processed/comparison_pagi_vs_siang_density.png)

---

## 2. Dasar Baseline & Metodologi Proyeksi Sesi Sore (`17:00 WIB`)

### Mengapa TIDAK Memakai Interpolasi / Ekstrapolasi Linier?
Secara matematis, data drone riil hanya memiliki 2 titik jam observasi yang berdekatan (`11:00` = `3.812 veh/h` dan `12:00` = `3.220 veh/h`, gradien `-592 veh/h per jam`). Jika ditarik garis lurus (ekstrapolasi linier) 5 jam ke depan menuju pukul `17:00`, volumenya justru anjlok mendekati nol (`~260 veh/h`). Hal ini keliru secara rekayasa lalu lintas karena profil harian (*diurnal profile*) jalan perkotaan bersifat **bimodal** (melandai di tengah hari, lalu melonjak tajam saat jam pulang kerja sore).

### Baseline Riil yang Dijadikan Pondasi Proyeksi
Proyeksi Sesi Sore (`S3_SORE_1700_PROJECTED`) di [`05_build_sim_dataset.py`](data_generation_baseline/code/05_build_sim_dataset.py) dibangun di atas **5 baseline empiris yang diukur langsung dari video drone**:

| Komponen Baseline | Nilai Empiris Riil dari Video Drone | Cara Pengukurannya |
| :--- | :--- | :--- |
| **1. Profil Arus Dasar ($\lambda_d^{\text{Base}}$)** | Sesi riil terpadat: **Pagi `11:00 WIB`** (`3.812 veh/h`) | Garis hitung *Stop-Line B* (4 Zebra Crossing, 0% oklusi pohon) |
| **2. Asimetri Proporsi Arah ($\pi_d$)** | **EAST `54.9%`**, **NORTH `24.0%`**, **WEST `16.7%`**, **SOUTH `4.5%`** | Rasio volume riil 4 lengan dipertahankan 100% |
| **3. Geometri Lajur Masuk** | `EAST = 3L`, `WEST = 3L`, `NORTH = 2L`, `SOUTH = 2L` | Dihitung langsung dari latar jalan bersih bebas *ghost* |
| **4. Komposisi Moda & Headway** | **51.1% Mobil**, **46.8% Motor**, **2.1% Truk** $\Rightarrow h_{\text{eff}} = 1.455\text{ s/veh/lajur}$ | Detektor *hybrid* `YOLO11m-OBB` + *BG-Residual* $\times$ konversi PCU MKJI (`0.655 PCU/veh`, $f_{\text{sf}} = 0.90$) |
| **5. Variabilitas Stokastik ($\text{CV}$)** | Fluktuasi antar-bin 30 detik diukur dari standar deviasi `Bin 1–9` Pagi | Digunakan sebagai parameter *jitter* Gaussian (`seed = 2026`, rentang `[0.82, 1.22]`) |

### Rumus Proyeksi *MKJI 1997 Diurnal Peak Expansion*
Menggunakan faktor ekspansi jam puncak sore perkotaan standar **MKJI 1997** sebesar $\alpha_{\text{PM}} = 1.35$ ($+35\%$ di atas arus tengah hari terpadat):

$$\lambda_d^{\text{Sore (17:00)}} = \lambda_d^{\text{Pagi 11:00}} \times 1.35 \quad \Longleftrightarrow \quad \Delta t_{\text{arr}, d}^{\text{Sore}} = \frac{\Delta t_{\text{arr}, d}^{\text{Pagi 11:00}}}{1.35}$$

Untuk 12 bin observasi masing-masing 30 detik (`REC-19` s/d `REC-30` di [`observations.json`](data/observations.json)):
$$N_{\text{arr}, d}(b) = \text{round}\!\left(\lambda_d^{\text{Sore}} \cdot 30\text{ s} \cdot (1 + \varepsilon_b)\right), \qquad \varepsilon_b \sim \mathcal{N}(0, \text{CV}_{\text{emp}}^2)$$
Menghasilkan 12 bin berkisar antara **`35–47 kendaraan per 30 detik`** (ekuivalen **`5.146 veh/h`**) dengan **3 bin terakhir (25%)** ditahan sebagai *held-out validation split*.

---

## 3. Audit Durasi Lampu MERAH & HIJAU Riil per Lengan dari Video Drone

### Cara Menghitung Durasi Lampu Merah dari Video Top-Down
Meskipun bola lampu fisik menghadap horizontal dan tampak sangat kecil dari ketinggian 80 m, **transisi sinyal riil terbaca dengan presisi sub-detik dari gelombang pelepasan (*discharge waves*) kendaraan lurus & belok kanan di keempat Zebra Crossing** (kendaraan belok kiri jalan terus / LTOR pada lajur kiri Timur dan Utara dipisahkan agar tidak mencemari deteksi fase hijau):

- **Urutan 4 Fase Teramati (Identik pada Pagi 11:00 & Siang 12:00):** `EAST → WEST → NORTH → SOUTH`
- **Panjang Siklus Total ($C$):** **`115.0 detik`** (terukur di video `113.1s – 116.4s`, median `115.1s`)
- **Waktu Kuning + All-Red ($y$):** `3.0 detik` per fase (`4 × 3.0s = 12.0s`)
- **Rumus Durasi Lampu Merah per Lengan:**
  $$R_d = C - g_d - y$$

### Tabel Durasi Lampu Hijau, Kuning, dan MERAH Riil Lapangan (Per Lengan)

| Urutan Fase | Lengan (Lajur) | Window Hijau dalam Siklus (`0–115s`) | Durasi **HIJAU ($g_d$)** | Kuning ($y$) | Durasi **MERAH ($R_d$)** | Perbandingan Setelah Optimasi **Hybrid PSO-ABC** (`Pagi 11:00`, $C=63.1\text{s}$) |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| **Fase 1** | **EAST** *(3L Arteri)* | `0.0s – 41.0s` | **`41.0 detik`** | `3.0s` | **`71.0 detik`** *(1 mnt 11 dtk)* | Hijau `20.8s` • **Merah turun ke `39.3s`** (`-31.7s`!) |
| **Fase 2** | **WEST** *(3L Arteri)* | `44.0s – 74.0s` | **`30.0 detik`** | `3.0s` | **`82.0 detik`** *(1 mnt 22 dtk)* | Hijau `10.0s` • **Merah turun ke `50.1s`** (`-31.9s`!) |
| **Fase 3** | **NORTH** *(2L Kolektor)* | `77.0s – 97.0s` | **`20.0 detik`** | `3.0s` | **`92.0 detik`** *(1 mnt 32 dtk)* | Hijau `10.3s` • **Merah turun ke `49.8s`** (`-42.2s`!) |
| **Fase 4** | **SOUTH** *(2L Minor)* | `100.0s – 112.0s` | **`12.0 detik`** | `3.0s` | **`100.0 detik`** *(1 mnt 40 dtk)* | Hijau `10.0s` • **Merah turun ke `50.1s`** (`-49.9s`!) |

> **Insight Kunci:** Inilah alasan utama mengapa waktu tunggu riil di lengan Barat mencapai `37–59 detik` dan Selatan `46–61 detik` — pengendara harus menahan lampu merah hingga **82–100 detik penuh setiap siklus** akibat siklus eksisting `115 detik` terlalu panjang! Dengan optimasi **Hybrid PSO-ABC**, siklus dipadatkan menjadi `63.1s` sehingga durasi lampu merah di seluruh lengan terpangkas **32 hingga 50 detik per siklus** (tundaan turun **-42.3%**).

### Video & Grafik Bukti Audit Lampu Merah Real-Time
- **Video Stopwatch Lampu Merah/Hijau Live di 4 Lengan (2 Siklus Penuh `00:00–03:50` @ 4× speed):**  
  [`signal_red_timer_audit_pagi.mp4`](data_generation_baseline/video_processed/signal_red_timer_audit_pagi.mp4)
- **Snapshot Frame Timer Lampu Merah Live:**  
  [`signal_red_timer_snapshot.jpg`](data_generation_baseline/video_processed/signal_red_timer_snapshot.jpg)
- **Grafik Perbandingan Durasi Merah/Hijau (Eksisting Riil vs Hybrid PSO-ABC):**  
  [`signal_red_green_breakdown.png`](data_generation_baseline/video_processed/signal_red_green_breakdown.png)

![Breakdown Durasi Lampu Merah & Hijau](data_generation_baseline/video_processed/signal_red_green_breakdown.png)
