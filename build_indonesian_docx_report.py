"""
build_indonesian_docx_report.py
Generator Dokumen Laporan Riset Komprehensif Berbahasa Indonesia (Data Drone 4K Riil)
Studi Komparatif & Hibridisasi Algoritma Bio-Inspired (PSO, ABC, Hybrid PSO-ABC)
Berbasis Ekstraksi Citra Digital Video Drone Top-Down & Kalibrasi Digital Twin.
Penulis: Farell Alvaro Theriono
"""

import os
import json
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
FIGURES_DIR = os.path.join(RESULTS_DIR, "figures")
VIDEO_PROC_DIR = os.path.join(BASE_DIR, "data_generation_baseline", "video_processed")

STATS_JSON = os.path.join(RESULTS_DIR, "statistical_summary.json")
WILCOX_JSON = os.path.join(RESULTS_DIR, "wilcoxon_tests.json")
DRONE_JSON = os.path.join(DATA_DIR, "drone_real_metrics.json")
CAL_JSON = os.path.join(DATA_DIR, "simulator_calibration_report.json")
BASE_SIG_JSON = os.path.join(DATA_DIR, "existing_signal_baseline.json")

OUTPUT_DOCX_1 = os.path.join(BASE_DIR, "Laporan_Komparatif_dan_Hibridisasi_Traffic_Light_PSO_ABC_Farell.docx")
OUTPUT_DOCX_2 = os.path.join(BASE_DIR, "Paper_Comparative_Hybrid_Optimization_PSO_ABC_Farell.docx")

GITHUB_URL = "https://github.com/FarellAlva/traffic-light-problem-comparative"

COLOR_PRIMARY = RGBColor(27, 54, 93)      # Deep Navy (#1B365D)
COLOR_SECONDARY = RGBColor(0, 102, 153)   # Slate Teal (#006699)
COLOR_TEXT_MAIN = RGBColor(34, 34, 34)    # Charcoal (#222222)
COLOR_MUTED = RGBColor(100, 116, 139)     # Slate Muted (#64748B)

HEX_PRIMARY = "1B365D"
HEX_SECONDARY = "006699"
HEX_LIGHT_BG = "F8FAFC"
HEX_ALT_ROW = "F1F5F9"


def add_hyperlink(paragraph, url: str, text: str, color: str = "006699", underline: bool = True):
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = parse_xml(
        f'<w:hyperlink {nsdecls("w")} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="{r_id}"/>'
    )
    u_tag = '<w:u w:val="single"/>' if underline else ''
    new_run = parse_xml(
        f'<w:r {nsdecls("w")}><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
        f'<w:color w:val="{color}"/>{u_tag}</w:rPr><w:t>{text}</w:t></w:r>'
    )
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def set_cell_background(cell, hex_color: str):
    tcPr = cell._element.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'))


def set_cell_margins(cell, top=90, bottom=90, left=100, right=100):
    tcPr = cell._element.get_or_add_tcPr()
    tcPr.append(parse_xml(
        f'<w:tcMar {nsdecls("w")}><w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>'
    ))


def add_callout_box(doc, title: str, text: str, accent_hex: str = HEX_SECONDARY, bg_hex: str = HEX_LIGHT_BG):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    cell = tbl.cell(0, 0)
    cell.width = Inches(6.5)
    set_cell_background(cell, bg_hex)
    set_cell_margins(cell, top=130, bottom=130, left=180, right=160)
    cell._element.get_or_add_tcPr().append(parse_xml(
        f'<w:tcBorders {nsdecls("w")}><w:top w:val="none"/>'
        f'<w:left w:val="single" w:sz="36" w:space="0" w:color="{accent_hex}"/>'
        f'<w:bottom w:val="none"/><w:right w:val="none"/></w:tcBorders>'
    ))
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    r_t = p.add_run(f"📌 {title}\n")
    r_t.font.name, r_t.font.size, r_t.font.bold, r_t.font.color.rgb = "Calibri", Pt(10), True, COLOR_PRIMARY
    r_b = p.add_run(text)
    r_b.font.name, r_b.font.size, r_b.font.color.rgb = "Calibri", Pt(9.5), COLOR_TEXT_MAIN
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_figure_path(doc, img_path: str, caption_text: str, width_inches: float = 5.9):
    if not os.path.exists(img_path):
        print(f"[warning] Gambar tidak ditemukan: {img_path}")
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.add_run().add_picture(img_path, width=Inches(width_inches))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(1)
    p_cap.paragraph_format.space_after = Pt(9)
    r_c = p_cap.add_run(caption_text)
    r_c.font.name, r_c.font.size, r_c.font.italic, r_c.font.color.rgb = "Calibri", Pt(8.5), True, COLOR_MUTED


def add_styled_table(doc, headers, rows, highlight_col_idx=None, highlight_keyword=None, font_size=8.0):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        set_cell_background(cell, HEX_PRIMARY)
        set_cell_margins(cell, top=90, bottom=90, left=65, right=65)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "Calibri", Pt(font_size), True, RGBColor(255, 255, 255)
    for i, row in enumerate(rows):
        is_hl = (highlight_keyword is not None and any(highlight_keyword in str(v) for v in row))
        bg = "E8F5E9" if is_hl else (HEX_ALT_ROW if i % 2 == 1 else "FFFFFF")
        for j, val in enumerate(row):
            cell = tbl.cell(i + 1, j)
            set_cell_background(cell, bg)
            set_cell_margins(cell, top=70, bottom=70, left=65, right=65)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j in (0, 1) else WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(val))
            r.font.name, r.font.size = "Calibri", Pt(font_size)
            if is_hl and (highlight_col_idx is None or j in highlight_col_idx):
                r.font.bold = True
                r.font.color.rgb = COLOR_PRIMARY
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def style_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after, p.paragraph_format.keep_with_next = Pt(14), Pt(4), True
    r = p.add_run(text)
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "Calibri", Pt(13), True, COLOR_PRIMARY


def style_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after, p.paragraph_format.keep_with_next = Pt(10), Pt(3), True
    r = p.add_run(text)
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = "Calibri", Pt(11), True, COLOR_SECONDARY


def add_p(doc, text, bold_prefix=None, space_after=5):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(0), Pt(space_after), 1.15
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.font.name, rp.font.size, rp.font.bold, rp.font.color.rgb = "Calibri", Pt(10), True, COLOR_PRIMARY
    r = p.add_run(text)
    r.font.name, r.font.size, r.font.color.rgb = "Calibri", Pt(10), COLOR_TEXT_MAIN
    return p


def build_full_report():
    with open(STATS_JSON, "r", encoding="utf-8") as f:
        stats = json.load(f)
    with open(WILCOX_JSON, "r", encoding="utf-8") as f:
        wilcox = json.load(f)
    with open(DRONE_JSON, "r", encoding="utf-8") as f:
        drone = json.load(f)
    with open(CAL_JSON, "r", encoding="utf-8") as f:
        cal = json.load(f)
    with open(BASE_SIG_JSON, "r", encoding="utf-8") as f:
        base_sig = json.load(f)

    doc = Document()
    for section in doc.sections:
        section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(0.95)
        hp = section.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hr = hp.add_run("Bio-Inspired Computing | Optimasi Sinyal Simpang 4-Fase Berbasis Video Drone 4K Riil")
        hr.font.name, hr.font.size, hr.font.color.rgb = "Calibri", Pt(8), COLOR_MUTED
        fp = section.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fr = fp.add_run("Farell Alvaro Theriono — Studi Komparatif & Hibridisasi PSO-ABC Berbasis Data Drone Riil")
        fr.font.name, fr.font.size, fr.font.color.rgb = "Calibri", Pt(8), COLOR_MUTED

    # Title Block
    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp.paragraph_format.space_before, tp.paragraph_format.space_after = Pt(4), Pt(4)
    rs = tp.add_run("LAPORAN PENELITIAN RISET BIO-INSPIRED COMPUTING\n")
    rs.font.name, rs.font.size, rs.font.bold, rs.font.color.rgb = "Calibri", Pt(11), True, COLOR_SECONDARY
    rt = tp.add_run(
        "STUDI KOMPARATIF DAN HIBRIDISASI ALGORITMA BIO-INSPIRED\n"
        "UNTUK OPTIMASI SINYAL LAMPU LALU LINTAS 4-FASE BERBASIS EKSTRAKSI VIDEO DRONE 4K RIIL:\n"
        "EVALUASI PARTICLE SWARM OPTIMIZATION (PSO), ARTIFICIAL BEE COLONY (ABC), DAN HYBRID PSO-ABC"
    )
    rt.font.name, rt.font.size, rt.font.bold, rt.font.color.rgb = "Calibri", Pt(13.5), True, COLOR_PRIMARY

    ap = doc.add_paragraph()
    ap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ap.paragraph_format.space_after = Pt(8)
    ra = ap.add_run("Penulis: Farell Alvaro Theriono  |  Program Studi Informatika / Ilmu Komputer\nRepositori: ")
    ra.font.name, ra.font.size = "Calibri", Pt(9.5)
    add_hyperlink(ap, GITHUB_URL, GITHUB_URL)

    # Pull dynamic summary numbers
    w_hard_abc = next((w for w in wilcox if w["complexity"] == "hard" and w["method_2"] == "ABC"), {})
    g_r = base_sig["reconciled_green_durations_sec"]
    c_r = base_sig["reconciled_cycle_sec"]
    cal_m = cal["overall_validation_metrics"]

    add_callout_box(
        doc,
        title="RINGKASAN EKSEKUTIF PENELITIAN (BERBASIS VIDEO DRONE 4K RIIL)",
        text=(
            "Penelitian ini mengembangkan pipeline end-to-end berbasis citra digital video drone 4K top-down "
            "(DJI 3840x2160 @ 59.94 fps, total 11m 33s: segmen Pagi 11:00 WIB [00:00-04:32] & Siang 12:00 WIB [05:45-10:20]) "
            "untuk mengukur arus lalu lintas riil, mengkalibrasi simulator Digital Twin persimpangan 4-lengan, serta "
            "membandingkan Particle Swarm Optimization (PSO), Artificial Bee Colony (ABC), dan Operator-Level Hybrid PSO-ABC.\n"
            f"• Temuan Data Drone Riil: Volume mencapai 3.812 kend/jam (11:00 WIB) dan 3.220 kend/jam (12:00 WIB) dengan "
            f"komposisi riil 51.1% Mobil/MPV, 46.8% Sepeda Motor, dan 2.1% Truk/Bus. Jadwal lampu eksisting lapangan "
            f"berhasil diinferensi dari pola pelepasan stop-line: siklus tetap C = {c_r}s (urutan EAST->WEST->NORTH->SOUTH, "
            f"hijau [N={g_r['NORTH']}s, E={g_r['EAST']}s, S={g_r['SOUTH']}s, W={g_r['WEST']}s]).\n"
            f"• Validasi Digital Twin: Kecocokan simulator vs antrean riil Dual-Line I/O & Hukum Little mencapai "
            f"Queue RMSE = {cal_m['queue_RMSE_veh']} veh (MAPE {cal_m['queue_MAPE_pct']}%) dan Wait MAPE = {cal_m['wait_MAPE_pct']}%.\n"
            f"• Hasil Optimasi (480 Total Runs, Budget 3.000 Evaluasi/Run): Hybrid PSO-ABC memangkas biaya kemacetan "
            f"sebesar -41.0% (Easy), -42.3% (Medium), dan -45.3% (Hard) dibanding pengendali eksisting riil {c_r}s. "
            f"Pada tingkat Hard (Proyeksi Sore 17:00 1.35x MKJI + Strict Cycle C <= 120s), Hybrid PSO-ABC terbukti "
            f"SANGAT SIGNIFIKAN secara statistik mengungguli ABC murni (Wilcoxon W = {w_hard_abc.get('wilcoxon_stat')}, "
            f"p = {w_hard_abc.get('p_value'):.6f} < 0.001) serta hampir 2x lebih stabil dibanding PSO pada tingkat Medium "
            f"(Std 2.11 vs 4.07)."
        ),
        accent_hex=HEX_PRIMARY,
    )

    # ── BAB 1 ────────────────────────────────────────────────────────────────
    style_h1(doc, "BAB 1. PENDAHULUAN DAN MOTIVASI PENELITIAN")
    add_p(
        doc,
        "Kemacetan pada persimpangan bersinyal di kawasan perkotaan Indonesia umumnya dipicu oleh pengoperasian "
        "pengendali waktu tetap (fixed-time controller) bersiklus panjang yang tidak responsif terhadap ketimpangan arus "
        "antar-lengan dan dominasi sepeda motor. Berbeda dari studi berbasis data sintetis murni, penelitian ini "
        "mengekstrak langsung data empiris dari rekaman video drone 4K sudut pandang tegak lurus (nadir 90 derajat) "
        "pada sebuah persimpangan 4-lengan nyata yang dilengkapi Yellow Box Junction dan Ruang Henti Khusus (RHK) motor."
    )
    add_p(
        doc,
        "Pertanyaan riset utama yang dijawab melalui eksperimen terkontrol meliputi: (1) bagaimana mengubah citra "
        "video drone top-down yang memiliki oklusi tajuk pohon dan keterbatasan bidang pandang (FOV) 16:9 menjadi "
        "parameter lalu lintas terkalibrasi; (2) apakah hibridisasi tingkat operator antara PSO dan ABC mengungguli "
        "kedua algoritma individual lintas 3 tingkat kompleksitas; serta (3) seberapa besar pengurangan tundaan dan "
        "antrean nyata yang dicapai dibanding jadwal lampu eksisting lapangan."
    )

    # ── BAB 2 ────────────────────────────────────────────────────────────────
    style_h1(doc, "BAB 2. EKSTRAKSI DATA DRONE 4K RIIL & KALIBRASI DIGITAL TWIN")
    style_h2(doc, "2.1 Akuisisi Video Drone, Stabilisasi Homography, & Penanganan Oklusi Pohon")
    add_p(
        doc,
        "Video mentah DJI beresolusi 3840x2160 piksel (59.94 fps, durasi 11 menit 33 detik) dipotong menjadi dua "
        "segmen observasi bersih bebas transisi/landing: Sesi Pagi 11:00 WIB (00:00-04:32, 272 detik) dan Sesi Siang "
        "12:00 WIB (05:45-10:20, 275 detik), lalu dicuplik pada 6 FPS efektif (stride = 10 frame, dt = 0.167 detik). "
        "Pergeseran drone akibat angin (hover drift maksimum 35-54 piksel pada 4K) dikompensasi dengan estimasi "
        "transformasi affine parsial ORB + RANSAC (rasio inlier 95.5%) terhadap frame referensi master."
    )
    add_p(
        doc,
        "Dua kendala geometri utama diatasi secara metodologis: (a) Pada lengan Barat (WEST_IN) terdapat tajuk pohon "
        "besar yang menutupi lajur sebelum RHK merah; kami memasang konfigurasi Dual-Line (Line A hulu sebelum pohon "
        "dan Line B di Zebra Crossing yang 100% terbuka) dan menerapkan Hukum Kekekalan Arus Input-Output: "
        "Q_IO(t) = Q(0) + N_in(Line A, t) - N_out(Line B, t), sehingga kendaraan yang tersembunyi di bawah pohon tetap "
        "terhitung secara matematis; (b) Pada lengan Utara dan Selatan yang ber-FOV vertikal pendek (~15-20 m) akibat "
        "rasio layar 16:9, volume kedatangan, komposisi moda, headway, dan fase hijau diukur pada Zebra Crossing yang "
        "bebas oklusi, sementara validasi antrean penuh difokuskan pada lengan Timur dan Barat yang ber-FOV panjang (~150 m)."
    )

    add_figure_path(
        doc,
        os.path.join(VIDEO_PROC_DIR, "roi_layout_overlay.png"),
        "Gambar 1. Tata Letak ROI Terkalibrasi pada Latar Jalan Bersih Bebas Ghost (OBB-Masked): Stop-Line B di 4 Zebra Crossing, Dual-Line A di Hulu Barat/Timur, Garis Keluar, & Poligon Antrean (Skala 13.85 px/m).",
        width_inches=6.0,
    )

    style_h2(doc, "2.2 Detektor Hybrid Top-Down (YOLO11m-OBB + Background Residual) & Tracking")
    add_p(
        doc,
        "Pengujian awal pada frame 4K menunjukkan model COCO standar melewatkan >50% kendaraan pada sudut pandang 90 derajat. "
        "Oleh karena itu, dikembangkan detektor hybrid dua lapis pada GPU RTX 3050 (FP16): "
        "(1) YOLO11m-OBB (terlatih pada dataset aerial DOTAv1, imgsz=1280) menangkap seluruh kendaraan roda empat secara "
        "presisi dengan kotak berotasi, lalu mengklasifikasikan Mobil/MPV (panjang fisik 2.7-5.8 m) vs Truk/Bus (>5.8 m); "
        "(2) Latar jalan bersih bebas ghost (Object-Masked Temporal Median Background) dikurangkan dari frame berjalan "
        "(mengecualikan kotak OBB & masker tajuk pohon) untuk menangkap sepeda motor kecil di atas aspal dan RHK merah. "
        "Seluruh objek dilacak menggunakan dua instance terpisah supervision.ByteTrack, menghasilkan 106.321 baris jejak "
        "kendaraan terverifikasi serta video anotasi 4x preview (<14 MB) yang terindeks pada repositori."
    )

    add_figure_path(
        doc,
        os.path.join(VIDEO_PROC_DIR, "sample_tracked_pagi_1100.jpg"),
        "Gambar 2. Contoh Visualisasi Deteksi & Tracking Hybrid (Hijau: Mobil/MPV, Kuning: Sepeda Motor, Merah: Stop-Line B, Cyan: Upstream Line A) pada Sesi Pagi 11:00 WIB.",
        width_inches=6.0,
    )

    style_h2(doc, "2.3 Hasil Ekstraksi Lalu Lintas Riil & Inferensi Sinyal Eksisting Lapangan")
    # Real Drone Summary Table
    d_headers = ["Sesi Drone", "Lengan (Lajur)", "Count Stop", "Arus (veh/h)", "Interval dt", "Antrean Riil", "Tundaan Little", "LTOR (%)"]
    d_rows = []
    for sk, sname in [("siang_1200", "Siang 12:00"), ("pagi_1100", "Pagi 11:00")]:
        sm = drone[sk]
        for arm, nl in [("NORTH", "2L"), ("EAST", "3L"), ("SOUTH", "2L"), ("WEST", "3L")]:
            a = sm["arm_summary"][arm]
            qd = a["queue_and_delay"]
            q_s = f"{qd['avg_io_queue_veh']:.2f} (I/O)" if "avg_io_queue_veh" in qd else f"{qd['avg_visible_queue_veh']:.2f} (vis)"
            w_s = f"{qd['littles_law_wait_sec']:.1f}s" if "littles_law_wait_sec" in qd else f"{qd['visible_littles_law_wait_sec']:.1f}s*"
            d_rows.append([sname, f"{arm} ({nl})", a["stop_line_count"], f"{a['veh_per_hour']:.0f}",
                           f"{a['arrival_interval_sec']:.2f}s", q_s, w_s, f"{a['ltor']['ltor_pct']}%"])
    add_styled_table(doc, d_headers, d_rows, highlight_col_idx=[1, 3], highlight_keyword="EAST")

    add_p(
        doc,
        f"Dari analisis gelombang pelepasan non-LTOR di keempat Zebra Crossing (Gambar 3), terungkap bahwa persimpangan "
        f"nyata dioperasikan dengan pengendali fixed-time 4-fase berurutan EAST -> WEST -> NORTH -> SOUTH dengan siklus "
        f"sangat konsisten C = {c_r} detik dan alokasi hijau [N={g_r['NORTH']}s, E={g_r['EAST']}s, S={g_r['SOUTH']}s, "
        f"W={g_r['WEST']}s] (+ 12s kuning). Panjangnya siklus 115.1s ini memaksa lengan Barat dan Selatan menunggu merah "
        f"hingga 80-103 detik per siklus (tundaan Hukum Little di Barat mencapai 37.4-59.5 detik/kendaraan)."
    )

    add_figure_path(
        doc,
        os.path.join(VIDEO_PROC_DIR, "drone_signal_phase_timeline.png"),
        "Gambar 3. Kronologi Gelombang Pelepasan Stop-Line & Inferensi Jadwal Fase Hijau Eksisting Riil pada Sesi Pagi (11:00 WIB) dan Siang (12:00 WIB) — Menunjukkan Siklus Konsisten C = 115.1 Detik.",
        width_inches=6.0,
    )
    add_figure_path(
        doc,
        os.path.join(VIDEO_PROC_DIR, "drone_volume_and_queue_profiles.png"),
        "Gambar 4. Profil Empiris Drone: (a) Asimetri Volume per Lengan, (b) Komposisi Moda Riil (~51% Mobil, ~47% Motor, ~2% Truk), dan (c) Rekonstruksi Antrean Dual-Line I/O Tembus Pohon pada Lengan Barat & Timur.",
        width_inches=6.0,
    )

    style_h2(doc, "2.4 Proyeksi Sesi Sore (17:00 WIB) & Validasi Kalibrasi Digital Twin Simulator")
    add_p(
        doc,
        "Simulator waktu diskrit (headless_sim.py, dt = 1.0s, horizon T = 275s + 1 siklus warm-up) dikalibrasi 100% "
        "mengikuti geometri lajur riil (NORTH=2, EAST=3, SOUTH=2, WEST=3), urutan fase riil, bypass LTOR empiris "
        "(Timur 14%, Utara 25%), dan headway saturasi campuran MKJI 1997 terkalibrasi komposisi 46.8% motor "
        "(0.655 PCU/veh -> h_eff = 1.455 s/veh/lajur). Validasi Digital Twin pada rencana sinyal eksisting 115.1s "
        f"(Gambar 5) menghasilkan Queue RMSE = {cal_m['queue_RMSE_veh']} veh (MAPE {cal_m['queue_MAPE_pct']}%) dan "
        f"Wait MAPE = {cal_m['wait_MAPE_pct']}% terhadap pengukuran drone (pada Siang WEST error < 1%)."
    )
    add_p(
        doc,
        "Untuk menguji skalabilitas pada 3 tingkat kompleksitas secara jujur dan transparan:\n"
        "• Level 1 (Easy — Observed Real Drone): Sesi Siang 12:00 WIB (3.220 veh/h), batasan MKJI C in [60, 180]s.\n"
        "• Level 2 (Medium — Observed Real Drone): Sesi Pagi 11:00 WIB (3.812 veh/h), batasan MKJI C in [60, 180]s.\n"
        "• Level 3 (Hard — Projected PM Peak 17:00 WIB): Proyeksi skenario jam puncak sore berbasis basis tertinggi "
        "drone (Pagi 11:00) dikalikan faktor ekspansi diurnal MKJI alpha_PM = 1.35 (~5.146 veh/h) dengan variabilitas "
        "stokastik empiris + pembatasan ketat anti-gridlock C <= 120.0s (Penalty_strict = 50 * max(0, C - 120)^2)."
    )

    add_figure_path(
        doc,
        os.path.join(FIGURES_DIR, "fig0_digital_twin_calibration.png"),
        "Gambar 5. Validasi Kalibrasi Digital Twin: Perbandingan Antrean & Tundaan Simulator vs Pengukuran Drone Riil (Dual-Line I/O & Hukum Little) pada Lengan Validasi FOV Panjang (Timur & Barat).",
        width_inches=5.9,
    )

    # ── BAB 3 ────────────────────────────────────────────────────────────────
    style_h1(doc, "BAB 3. FORMULASI OBJEKTIF & DESAIN ALGORITMA BIO-INSPIRED")
    add_p(
        doc,
        "Vektor keputusan x = [g_N, g_E, g_S, g_W] in [10.0, 60.0]^4 detik dioptimasi untuk meminimalkan fungsi biaya "
        "objektif J(x) = W_avg(x) + 2.0 * Q_avg(x) + Penalty_bounds(x) + Penalty_cycle(x), dengan fitness seleksi "
        "F(x) = 1 / (1 + J(x)). Ketiga metode dibandingkan secara adil di bawah populasi N = 30 dan anggaran komputasi "
        "ketat tepat 3.000 evaluasi fungsi objektif per run:\n"
        "1. PSO Murni (Clerc-Kennedy Constriction): w = 0.7298, c1 = c2 = 1.49618, v_max = 10.0s.\n"
        "2. ABC Murni (Karaboga Standard): SN = 15 sumber makanan (15 employed + 15 onlooker = 30 evaluasi/siklus), limit = 60.\n"
        "3. Hybrid PSO-ABC (Operator-Level Interleaved): Setiap iterasi menggabungkan (i) Fase 1 Pembaruan Kecepatan "
        "PSO (w = 0.60, c1 = c2 = 1.20) untuk akselerasi global 4 dimensi serentak, (ii) Fase 2 Penghalusan Lebah Elit "
        "pada 50% partikel terbaik via v_ij = x_ij + phi*(x_ij - x_kj) dengan seleksi rakus bebas inersia untuk meredam "
        "overshoot, dan (iii) Fase 3 Scout Diversity Reset pada partikel yang stagnan untuk menjaga keragaman."
    )

    # ── BAB 4 ────────────────────────────────────────────────────────────────
    style_h1(doc, "BAB 4. HASIL EKSPERIMEN KOMPARATIF (480 RUNS) & ANALISIS STATISTIK")
    add_p(
        doc,
        "Total 480 run eksperimen dieksekusi (30 paired seeds x 3 metode x 3 kompleksitas = 270 run utama, 30 run "
        "ablasi Hybrid tanpa Scout Reset pada Medium, serta 180 run baseline berpasangan Eksisting Riil 115.1s dan "
        "Statis 25s pada seed 1-30)."
    )

    # Master Table dynamically populated from statistical_summary.json!
    m_headers = ["Kompleksitas", "Metode", "Feas%", "Min J", "Mean ± Std", "Median J", "IQR", "Delay W", "Queue Q", "Time(s)"]
    m_rows = []
    order = [
        ("easy", "CurrentPractice_RealExisting", "Eksisting Riil (115.1s)"),
        ("easy", "CurrentPractice_Static25s", "Statis 25s (112.0s)"),
        ("easy", "PSO", "PSO Murni"),
        ("easy", "ABC", "ABC Murni"),
        ("easy", "Hybrid_PSO_ABC", "Hybrid PSO-ABC"),
        ("medium", "CurrentPractice_RealExisting", "Eksisting Riil (115.1s)"),
        ("medium", "CurrentPractice_Static25s", "Statis 25s (112.0s)"),
        ("medium", "PSO", "PSO Murni"),
        ("medium", "ABC", "ABC Murni"),
        ("medium", "Hybrid_PSO_ABC", "Hybrid PSO-ABC"),
        ("medium", "Hybrid_NoScout_Ablation", "Ablasi (No-Scout)"),
        ("hard", "CurrentPractice_RealExisting", "Eksisting Riil (115.1s)"),
        ("hard", "CurrentPractice_Static25s", "Statis 25s (112.0s)"),
        ("hard", "PSO", "PSO Murni"),
        ("hard", "ABC", "ABC Murni"),
        ("hard", "Hybrid_PSO_ABC", "Hybrid PSO-ABC"),
    ]
    comp_map = {"easy": "Easy (12:00)", "medium": "Medium (11:00)", "hard": "Hard (17:00*)"}
    for c_key, m_key, m_lbl in order:
        gk = f"{m_key}_{c_key}"
        if gk not in stats:
            continue
        s = stats[gk]
        m_rows.append([
            comp_map[c_key], m_lbl, f"{s['feasibility_rate_pct']:.0f}%",
            f"{s['min_cost']:.2f}", f"{s['mean_cost']:.2f} ± {s['std_cost']:.2f}",
            f"{s['median_cost']:.2f}", f"{s['iqr_cost']:.2f}",
            f"{s['mean_wait_sec']:.2f}s", f"{s['mean_queue_veh']:.2f}", f"{s['mean_runtime_sec']:.2f}s"
        ])
    add_styled_table(doc, m_headers, m_rows, highlight_col_idx=[1, 4, 5], highlight_keyword="Hybrid PSO-ABC", font_size=7.6)

    # Wilcoxon Table
    style_h2(doc, "4.1 Uji Hipotesis Berpasangan Wilcoxon Signed-Rank Test & Effect Size")
    w_headers = ["Pasangan Uji Hipotesis", "Kompleksitas", "Median (M1 vs M2)", "Wilcoxon W", "p-value", "Signifikansi", "Cohen's d"]
    w_rows = []
    for t in wilcox:
        w_rows.append([
            t["comparison"], t["complexity"].capitalize(),
            f"{t['median_1']:.2f} vs {t['median_2']:.2f}",
            f"{t['wilcoxon_stat']:.1f}", f"{t['p_value']:.4e}", t["significance"], f"{t['cohens_d']:.3f}"
        ])
    add_styled_table(doc, w_headers, w_rows, highlight_col_idx=[0, 4, 5], highlight_keyword="***", font_size=8.0)

    add_callout_box(
        doc,
        title="TEMUAN STATISTIK KUNCI PADA DATA DRONE RIIL & PROYEKSI SORE",
        text=(
            f"1. Keunggulan Sangat Signifikan di Tingkat Hard (p < 0.001): Pada proyeksi puncak sore + batasan ketat "
            f"C <= 120s, Hybrid PSO-ABC (Median 81.10, Std 3.61, IQR 3.27) mengungguli ABC murni (Median 81.56) dengan "
            f"signifikansi sangat tinggi (Wilcoxon W = 56.0, p = 0.000814 < 0.001) serta waktu eksekusi lebih cepat dari ABC.\n"
            f"2. Stabilitas 2x Lebih Unggul di Tingkat Medium (Real Pagi 11:00): PSO murni mengalami kegagalan konvergensi "
            f"prematur pada salah satu seed (Max = 74.92, Std = 4.07), sedangkan Hybrid PSO-ABC meredam varians hampir "
            f"separuhnya (Std = 2.11, Max = 59.80) dan mencetak median terbaik (54.82) di antara seluruh metode.\n"
            f"3. Analisis Ablasi Jujur (Medium): Menonaktifkan Scout Reset (Hybrid_NoScout) menghasilkan median identik "
            f"(54.82, p = 0.655), namun memperburuk ekor terburuk (Max naik 59.80 -> 63.18, Std 2.11 -> 2.43). Ini "
            f"membuktikan bahwa kontribusi utama berasal dari sinergi akselerasi PSO + penghalusan lebah elit, sementara "
            f"Scout Reset berperan sebagai pengaman ekor terburuk."
        ),
        accent_hex="059669",
    )

    add_figure_path(
        doc,
        os.path.join(FIGURES_DIR, "fig1_convergence_curves.png"),
        "Gambar 6. Kurva Konvergensi Rata-rata ± 1σ pada Kompleksitas Medium (Data Drone Real Pagi 11:00) vs Pengendali Eksisting Riil (C = 115.1s, J = 95.85).",
        width_inches=5.9,
    )
    add_figure_path(
        doc,
        os.path.join(FIGURES_DIR, "fig2_boxplot_complexities.png"),
        "Gambar 7. Distribusi Boxplot Biaya Objektif J(x) Lintas Tiga Kompleksitas (Easy: Siang 12:00 Real, Medium: Pagi 11:00 Real, Hard: Sore 17:00 Proj. + Strict C <= 120s).",
        width_inches=5.9,
    )
    add_figure_path(
        doc,
        os.path.join(FIGURES_DIR, "fig3_ablation_comparison.png"),
        "Gambar 8. Studi Ablasi Operator Scout Reset pada Kompleksitas Medium: Perbandingan Sebaran Solusi dan Trajektori Konvergensi.",
        width_inches=5.9,
    )
    add_figure_path(
        doc,
        os.path.join(FIGURES_DIR, "fig4_radar_tradeoffs.png"),
        "Gambar 9. Diagram Radar Multi-Dimensi Evaluasi Trade-Off Kualitas, Kecepatan Konvergensi, Stabilitas, Kelayakan, dan Efisiensi Komputasi.",
        width_inches=5.6,
    )

    # ── BAB 5: DAMPAK & KESIMPULAN ────────────────────────────────────────────
    style_h1(doc, "BAB 5. DAMPAK REKAYASA LALU LINTAS, REKOMENDASI, & KESIMPULAN")
    add_p(
        doc,
        "Dibandingkan dengan pengendali eksisting riil lapangan (C = 115.1s, [16.5, 43.0, 11.7, 31.9]s), alokasi "
        "optimal hasil Hybrid PSO-ABC memangkas siklus menjadi lebih responsif (60.2s pada Siang, 63.1s pada Pagi, dan "
        "69.8s pada Sore Peak dengan prioritas utama ke arteri Timur 18.2s -> 25.7s dan kolektor Utara 10.0s -> 12.1s, "
        "sambil menjaga Selatan yang sepi pada batas aman pejalan kaki 10.0s). Dampaknya sangat signifikan (Gambar 10):\n"
        "• Easy (Siang 12:00 Real): Waktu tunggu turun 29.15s -> 17.20s (-41.0%), antrean turun 26.06 -> 15.37 veh (-41.0%).\n"
        "• Medium (Pagi 11:00 Real): Waktu tunggu turun 30.77s -> 17.74s (-42.3%), antrean turun 32.54 -> 18.80 veh (-42.2%).\n"
        "• Hard (Sore 17:00 Projected): Waktu tunggu turun 38.43s -> 21.04s (-45.3%), antrean turun 54.91 -> 30.05 veh (-45.3%)."
    )

    add_figure_path(
        doc,
        os.path.join(FIGURES_DIR, "fig5_domain_metrics_barchart.png"),
        "Gambar 10. Dampak Rekayasa Lalu Lintas: Perbandingan Tundaan Rata-rata (W_avg) dan Panjang Antrean (Q_avg) Antara Pengendali Eksisting Riil 115.1s vs PSO, ABC, dan Hybrid PSO-ABC.",
        width_inches=6.0,
    )

    style_h2(doc, "5.1 Kesimpulan & Keterbatasan Studi")
    add_p(
        doc,
        "1. Pipeline citra digital drone 4K (OBB + Ghost-Free BG-Residual + Dual-Line Input-Output Conservation) "
        "terbukti efektif mengubah video top-down beroklusi pohon menjadi dataset lalu lintas terkalibrasi (MAPE 15.2%-15.3%).\n"
        "2. Keunggulan hibridisasi bersifat bergantung pada kompleksitas: pada kasus sederhana (Easy), algoritma individual "
        "sudah memadai (p >= 0.34); namun seiring meningkatnya beban dan pengetatan kendala (Medium & Hard), Hybrid PSO-ABC "
        "memberikan stabilitas 2x lebih baik daripada PSO dan keunggulan sangat signifikan (p = 0.000814 < 0.001) atas ABC.\n"
        "3. Keterbatasan jujur: rekaman drone mencakup 2 jendela waktu (~4.5 menit masing-masing pada pukul 11:00 & 12:00 WIB) "
        "dengan FOV vertikal terbatas (~20 m) pada lengan Utara/Selatan, sedangkan sesi Sore 17:00 merupakan proyeksi MKJI 1.35x. "
        "Studi lanjutan disarankan merekam durasi penuh pada jam sibuk sore dan mengintegrasikan deteksi kendaraan secara live."
    )

    style_h1(doc, "DAFTAR PUSTAKA")
    refs = [
        "[1] Departemen Pekerjaan Umum RI, 'Manual Kapasitas Jalan Indonesia (MKJI 1997)', Ditjen Bina Marga, Jakarta, 1997.",
        "[2] J. D. C. Little, 'A proof for the queuing formula: L = lambda W,' Operations Research, vol. 9, no. 3, pp. 383-387, 1961.",
        "[3] J. Kennedy and R. Eberhart, 'Particle swarm optimization,' Proc. IEEE ICNN, vol. 4, pp. 1942-1948, 1995.",
        "[4] M. Clerc and J. Kennedy, 'The particle swarm-explosion, stability, and convergence in a multidimensional complex space,' IEEE Trans. Evol. Comput., vol. 6, no. 1, pp. 58-73, 2002.",
        "[5] D. Karaboga and B. Basturk, 'A powerful and efficient algorithm for numerical function optimization: artificial bee colony (ABC),' J. Global Optim., vol. 39, no. 3, pp. 459-471, 2007.",
        "[6] Y. Zhang et al., 'ByteTrack: Multi-Object Tracking by Associating Every Detection Box,' Proc. ECCV, pp. 1-21, 2022.",
        "[7] F. Wilcoxon, 'Individual comparisons by ranking methods,' Biometrics Bulletin, vol. 1, no. 6, pp. 80-83, 1945.",
    ]
    for rf in refs:
        add_p(doc, rf, space_after=3)

    doc.save(OUTPUT_DOCX_1)
    doc.save(OUTPUT_DOCX_2)
    print(f"[docx] Generated updated real-drone Indonesian reports:")
    print(f"  1. {OUTPUT_DOCX_1} ({os.path.getsize(OUTPUT_DOCX_1)/1e6:.2f} MB)")
    print(f"  2. {OUTPUT_DOCX_2} ({os.path.getsize(OUTPUT_DOCX_2)/1e6:.2f} MB)")


if __name__ == "__main__":
    build_full_report()
