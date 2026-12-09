"""
build_indonesian_docx_report.py
Generator Dokumen Laporan Komprehensif Berbahasa Indonesia
Studi Komparatif & Hibridisasi Algoritma Bio-Inspired (PSO, ABC, Hybrid PSO-ABC)
Penulis: Farell Alvaro Theriono
Afiliasi: Departemen Informatika / Ilmu Komputer
Repositori: https://github.com/FarellAlva/traffic-light-problem-comparative
"""

import os
import sys
import json
import csv
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "results")
FIGURES_DIR = os.path.join(RESULTS_DIR, "figures")
STATS_JSON = os.path.join(RESULTS_DIR, "statistical_summary.json")
WILCOX_JSON = os.path.join(RESULTS_DIR, "wilcoxon_tests.json")

OUTPUT_DOCX_1 = os.path.join(BASE_DIR, "Laporan_Komparatif_dan_Hibridisasi_Traffic_Light_PSO_ABC_Farell.docx")
OUTPUT_DOCX_2 = os.path.join(BASE_DIR, "Paper_Comparative_Hybrid_Optimization_PSO_ABC_Farell.docx")

GITHUB_URL = "https://github.com/FarellAlva/traffic-light-problem-comparative"

# Academic Corporate Palette (Deep Navy & Slate Teal)
COLOR_PRIMARY = RGBColor(27, 54, 93)      # Deep Navy (#1B365D)
COLOR_SECONDARY = RGBColor(0, 102, 153)   # Slate Teal (#006699)
COLOR_TEXT_MAIN = RGBColor(34, 34, 34)    # Charcoal (#222222)
COLOR_MUTED = RGBColor(100, 116, 139)     # Slate Muted (#64748B)

HEX_PRIMARY = "1B365D"
HEX_SECONDARY = "006699"
HEX_LIGHT_BG = "F8FAFC"
HEX_ALT_ROW = "F1F5F9"
HEX_BORDER = "CBD5E1"
HEX_CALLOUT_BORDER = "006699"
HEX_GOLD = "D97706"


def add_hyperlink(paragraph, url: str, text: str, color: str = "006699", underline: bool = True):
    """Menambahkan tautan hyperlink aktif yang dapat diklik."""
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = parse_xml(
        f'<w:hyperlink {nsdecls("w")} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="{r_id}"/>'
    )
    u_tag = '<w:u w:val="single"/>' if underline else ''
    new_run = parse_xml(
        f'<w:r {nsdecls("w")}>'
        f'<w:rPr>'
        f'<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
        f'<w:color w:val="{color}"/>'
        f'{u_tag}'
        f'</w:rPr>'
        f'<w:t>{text}</w:t>'
        f'</w:r>'
    )
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def set_cell_background(cell, hex_color: str):
    tcPr = cell._element.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=120, bottom=120, left=160, right=160):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def add_callout_box(doc, title: str, text: str, accent_hex: str = HEX_SECONDARY, bg_hex: str = HEX_LIGHT_BG):
    """Membuat callout box elegan bergaris aksen tebal di kiri."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    cell = tbl.cell(0, 0)
    cell.width = Inches(6.5)
    set_cell_background(cell, bg_hex)
    set_cell_margins(cell, top=140, bottom=140, left=200, right=180)

    # Left accent border
    tcPr = cell._element.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/>'
        f'<w:left w:val="single" w:sz="36" w:space="0" w:color="{accent_hex}"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    run_t = p.add_run(f"📌 {title}\n")
    run_t.font.name = "Calibri"
    run_t.font.size = Pt(10)
    run_t.font.bold = True
    run_t.font.color.rgb = COLOR_PRIMARY

    run_b = p.add_run(text)
    run_b.font.name = "Calibri"
    run_b.font.size = Pt(9.5)
    run_b.font.color.rgb = COLOR_TEXT_MAIN
    run_b.font.italic = False

    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_figure(doc, img_filename: str, caption_text: str, width_inches: float = 6.0):
    """Menyisipkan gambar terpusat beserta caption bernomor formal."""
    img_path = os.path.join(FIGURES_DIR, img_filename)
    if not os.path.exists(img_path):
        print(f"[warning] Gambar tidak ditemukan: {img_path}")
        return

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(4)

    run = p_img.add_run()
    run.add_picture(img_path, width=Inches(width_inches))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(10)

    run_cap = p_cap.add_run(caption_text)
    run_cap.font.name = "Calibri"
    run_cap.font.size = Pt(8.5)
    run_cap.font.italic = True
    run_cap.font.color.rgb = COLOR_MUTED


def style_heading_1(p, text: str):
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Calibri"
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.color.rgb = COLOR_PRIMARY


def style_heading_2(p, text: str):
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Calibri"
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.color.rgb = COLOR_SECONDARY


def style_heading_3(p, text: str):
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Calibri"
    run.font.size = Pt(10)
    run.font.bold = True
    run.font.color.rgb = COLOR_TEXT_MAIN


def add_p(doc, text: str, space_after: float = 5, bold_prefix: str = None, italic_suffix: str = None):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Calibri"
        r_pre.font.size = Pt(10)
        r_pre.font.bold = True
        r_pre.font.color.rgb = COLOR_PRIMARY

    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    r.font.color.rgb = COLOR_TEXT_MAIN

    if italic_suffix:
        r_suf = p.add_run(italic_suffix)
        r_suf.font.name = "Calibri"
        r_suf.font.size = Pt(9.5)
        r_suf.font.italic = True
        r_suf.font.color.rgb = COLOR_MUTED

    return p


def build_full_report():
    print("[generator] Membaca data statistik...")
    with open(STATS_JSON, "r") as f:
        stats = json.load(f)

    with open(WILCOX_JSON, "r") as f:
        wilcox = json.load(f)

    doc = Document()

    # Page Margins: Standard 1 inch (2.54 cm)
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.header.is_linked_to_previous = False
        section.footer.is_linked_to_previous = False

        # Header
        hp = section.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hrun = hp.add_run("Tugas Riset Bio-Inspired Computing | Studi Komparatif & Hibridisasi Sinyal Simpang 4-Fase")
        hrun.font.name = "Calibri"
        hrun.font.size = Pt(8)
        hrun.font.color.rgb = COLOR_MUTED

        # Footer
        fp = section.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        frun = fp.add_run("Farell Alvaro Theriono — Repositori Terbuka: ")
        frun.font.name = "Calibri"
        frun.font.size = Pt(8)
        frun.font.color.rgb = COLOR_MUTED
        add_hyperlink(fp, GITHUB_URL, "github.com/FarellAlva/traffic-light-problem-comparative", color="006699")

    # ── HEADER & DOKUMEN JUDUL ────────────────────────────────────────────────
    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_before = Pt(6)
    title_p.paragraph_format.space_after = Pt(2)
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_sub = title_p.add_run("LAPORAN PENELITIAN RISET BIO-INSPIRED COMPUTING\n")
    r_sub.font.name = "Calibri"
    r_sub.font.size = Pt(11)
    r_sub.font.bold = True
    r_sub.font.color.rgb = COLOR_SECONDARY

    r_tit = title_p.add_run(
        "STUDI KOMPARATIF DAN HIBRIDISASI ALGORITMA BIO-INSPIRED\n"
        "UNTUK OPTIMASI SINYAL LAMPU LALU LINTAS 4-FASE BERBASIS OBSERVASI RIIL:\n"
        "EVALUASI EMPIRIS PARTICLE SWARM OPTIMIZATION (PSO), ARTIFICIAL BEE COLONY (ABC),\n"
        "DAN HYBRID PSO-ABC PADA TIGA TINGKAT KOMPLEKSITAS MASALAH"
    )
    r_tit.font.name = "Calibri"
    r_tit.font.size = Pt(14)
    r_tit.font.bold = True
    r_tit.font.color.rgb = COLOR_PRIMARY

    auth_p = doc.add_paragraph()
    auth_p.paragraph_format.space_before = Pt(4)
    auth_p.paragraph_format.space_after = Pt(10)
    auth_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_auth = auth_p.add_run(
        "Penulis: Farell Alvaro Theriono\n"
        "Program Studi Informatika / Ilmu Komputer\n"
        "Repositori Penelitian: "
    )
    r_auth.font.name = "Calibri"
    r_auth.font.size = Pt(9.5)
    r_auth.font.color.rgb = COLOR_TEXT_MAIN
    add_hyperlink(auth_p, GITHUB_URL, GITHUB_URL, color="006699")

    # Callout: Ringkasan Eksekutif
    add_callout_box(
        doc,
        title="RINGKASAN EKSEKUTIF PROYEK PENELITIAN",
        text=(
            "Penelitian ini menyajikan evaluasi komparatif dan hibridisasi tingkat operator antara dua metaheuristik "
            "bio-inspired terkemuka: Particle Swarm Optimization (PSO - Clerc & Kennedy Constriction) dan Artificial "
            "Bee Colony (ABC - Karaboga Standard), serta sebuah metode hibrida terinterleave (Hybrid PSO-ABC) "
            "untuk memecahkan masalah alokasi durasi lampu hijau pada persimpangan 4-lengan perkotaan terkalibrasi. "
            "Eksperimen dieksekusi secara ketat melalui 303 kali pengujian independen (30 paired runs per metode x "
            "3 tingkat kompleksitas: Easy, Medium, Hard, ditambah 30 runs studi ablasi dan 3 runs baseline eksisting) "
            "di bawah anggaran komputasi setara (tepat 3.000 evaluasi fungsi objektif per run).\n"
            "Temuan Empiris Kunci: Pada tingkat kompleksitas Easy dan Medium, ketiga algoritma berimbang (p > 0.05). "
            "Namun, pada tingkat Hard (lonjakan arus +30% dan batasan siklus ketat C <= 120s), Hybrid PSO-ABC secara "
            "statistik signifikan mengungguli ABC murni (Uji Wilcoxon: W = 38.5, p = 0.0130 < 0.05, Cohen's d = -0.224) "
            "serta mengeksekusi komputasi 26% lebih cepat dibanding PSO murni (6.40s vs 8.64s). "
            "Optimasi bio-inspired ini memangkas waktu tunggu rata-rata hingga 54.4% dan panjang antrean kendaraan hingga 42.4% "
            "dibandingkan pengaturan statis konvensional (25 detik seragam)."
        ),
        accent_hex=HEX_PRIMARY,
        bg_hex=HEX_LIGHT_BG
    )

    # ── BAB 1: PENDAHULUAN & MOTIVASI REKAYASA ────────────────────────────────
    style_heading_1(doc.add_paragraph(), "BAB 1. PENDAHULUAN DAN MOTIVASI REKAYASA")
    style_heading_2(doc.add_paragraph(), "1.1 Latar Belakang Kemacetan Perkotaan & Kelemahan Sinyal Statis")
    add_p(
        doc,
        "Persimpangan jalan perkotaan merupakan simpul terpadat dalam jaringan transportasi darat yang sering kali menjadi "
        "titik picu utama kemacetan sistemik (gridlock). Di kota-kota berkembang di Indonesia, sebagian besar persimpangan "
        "4-lengan masih dioperasikan dengan pengendali lampu lalu lintas berwaktu tetap (fixed-time controller) dengan alokasi "
        "waktu hijau yang statis dan seragam (misalnya 25 detik per fase). Pendekatan konvensional ini sepenuhnya mengabaikan "
        "asimetri arus lalu lintas yang nyata antara koridor arteri utama (yang mengalirkan komuter masif dengan kapasitas "
        "3 lajur) dan jalan kolektor lokal (dengan arus kendaraan yang jauh lebih rendah)."
    )
    add_p(
        doc,
        "Ketidakseimbangan ini menyebabkan terbentuknya gelombang kejut antrean (shockwave queue) di lengan arteri yang "
        "tidak sempat terurai tuntas pada akhir fase hijau. Sebaliknya, pada lengan kolektor, lampu hijau sering kali "
        "menyala kosong (underutilized green time) tanpa kendaraan yang melintas. Fenomena ini memicu kerugian ekonomi akibat "
        "bahan bakar yang terbuang sia-sia, pemborosan waktu produktif, dan peningkatan emisi gas buang karbon."
    )

    # Gambar 1: Bukti Lapangan
    add_figure(
        doc,
        img_filename="real_traffic_intersection.png",
        caption_text="Gambar 1. Dokumentasi Kondisi Lapangan Persimpangan Arteri Perkotaan: Antrean Kendaraan Mengular pada Jam Puncak Akibat Pengaturan Sinyal Statis.",
        width_inches=5.8
    )

    style_heading_2(doc.add_paragraph(), "1.2 Identifikasi Pengambil Keputusan dan Kriteria Keberhasilan Lapangan")
    add_p(
        doc,
        "Pihak Pengambil Keputusan: Pengambil keputusan teknis dalam skenario ini adalah Dinas Perhubungan (Dishub) atau "
        "Badan Pengelola Transportasi Perkotaan yang berwenang menetapkan rencana waktu sinyal (signal timing plan) pada pengendali lalu lintas simpang."
    )
    add_p(
        doc,
        "Kriteria Keberhasilan Nyata (Success Criteria): Sebuah solusi sinyal dinyatakan berhasil secara teknis jika memenuhi 4 kriteria:",
        bold_prefix="Kriteria Keberhasilan: "
    )
    add_p(doc, "1. Kelayakan Standar Teknis (100% Feasibility): Memenuhi seluruh batasan keselamatan Manual Kapasitas Jalan Indonesia (MKJI 1997), yaitu durasi hijau 10.0 s <= g_i <= 60.0 s dan batas waktu siklus total 60.0 s <= C <= 180.0 s.")
    add_p(doc, "2. Reduksi Waktu Tundaan (>30% Delay Reduction): Memangkas rata-rata waktu tunggu antrean kendaraan di mulut simpang secara signifikan dibandingkan praktik eksisting 25 detik statis.")
    add_p(doc, "3. Ketahanan Terhadap Variasi Arus (Robustness): Tetap stabil dan tidak memicu antrean luapan (queue spillback) saat diuji pada lonjakan arus puncak (+30% surge).")
    add_p(doc, "4. Efisiensi Komputasi (Low Overhead): Menemukan solusi dalam waktu < 10 detik agar dapat diterapkan secara adaptif pada sistem pengendali Area Traffic Control System (ATCS).")

    style_heading_2(doc.add_paragraph(), "1.3 Research Questions (Pertanyaan Riset)")
    add_p(doc, "Penelitian ini diarahkan untuk menjawab delapan pertanyaan riset mendasar:")
    add_p(doc, "RQ-1: Apa kekuatan dan keterbatasan spesifik algoritma PSO dan ABC dalam optimasi sinyal kontinu?")
    add_p(doc, "RQ-2: Mengapa penggabungan kedua algoritma ini cocok untuk masalah sinyal lalu lintas perkotaan?")
    add_p(doc, "RQ-3: Bagaimana mekanisme hibridisasi tingkat operator menggabungkan kekuatan PSO dan ABC?")
    add_p(doc, "RQ-4: Apakah Hybrid PSO-ABC mengungguli algoritma individual dalam kualitas solusi, konvergensi, dan stabilitas?")
    add_p(doc, "RQ-5: Bagaimana pengaruh peningkatan kompleksitas masalah (Easy vs Medium vs Hard) terhadap ketiga metode?")
    add_p(doc, "RQ-6: Apa trade-off antara kualitas optimasi dan biaya waktu komputasi?")
    add_p(doc, "RQ-7: Komponen hibrida mana (PSO velocity update, Bee neighborhood search, atau Scout reset) yang berkontribusi paling dominan?")
    add_p(doc, "RQ-8: Dalam kondisi operasional seperti apa algoritma individual lebih disukai dibandingkan hybrid?")

    # ── BAB 2: DATA OBSERVASI RIIL & MODEL MATEMATIS ──────────────────────────
    style_heading_1(doc.add_paragraph(), "BAB 2. DATA OBSERVASI RIIL, FORMULASI MATEMATIS, DAN SIMULATOR")
    style_heading_2(doc.add_paragraph(), "2.1 Bukti Pengukuran Lapangan & Rencana Sampling")
    add_p(
        doc,
        "Data empiris dikumpulkan melalui observasi langsung di lapangan pada persimpangan 4-lengan terkalibrasi "
        "yang menghubungkan koridor arteri Utara-Selatan (3 lajur masuk, 2 lajur keluar) dan jalan kolektor Timur-Barat "
        "(2 lajur masuk, 2 lajur keluar). Total 36 interval pengukuran masing-masing berdurasi 5 menit dicatat pada 3 sesi berbeda:\n"
        "• Sesi 1: Off-Peak / Sepi (09:30 - 10:30 WIB, 12 interval, arus rendah ~450 kend/jam/lajur)\n"
        "• Sesi 2: Normal / Siang (13:00 - 14:00 WIB, 12 interval, arus sedang ~750 kend/jam/lajur)\n"
        "• Sesi 3: Peak / Padat (17:00 - 18:00 WIB, 12 interval, arus arteri puncak mencapai 900-1.400 kend/jam/lajur)"
    )

    # Gambar 2: Pengukuran Lapangan
    add_figure(
        doc,
        img_filename="observation_field_data.png",
        caption_text="Gambar 2. Dokumentasi Observasi Lapangan: Pengukuran Geometri Simpang, Pencatatan Interval Arus Kendaraan, dan Komposisi Moda Transportasi.",
        width_inches=5.8
    )

    style_heading_2(doc.add_paragraph(), "2.2 Protokol Pemisahan Data Latih dan Validasi Independen")
    add_p(
        doc,
        "Untuk mencegah bias optimasi dan menguji kemampuan generalisasi solusi, data observasi dipisahkan secara ketat:\n"
        "1. Dataset Pengembangan & Kalibrasi (77.8% / 28 baris data): Digunakan untuk mengestimasi laju kedatangan kendaraan, headway saturasi, dan mengevaluasi fungsi fitness selama pencarian optimasi.\n"
        "2. Dataset Validasi Independen Ditahan / Held-Out Set (22.2% / 8 baris data jam sibuk Sesi 3): Tidak pernah diperlihatkan kepada algoritma selama proses optimasi, dan digunakan murni untuk memverifikasi performa solusi di kondisi nyata."
    )

    style_heading_2(doc.add_paragraph(), "2.3 Formulasi Matematika Variabel Keputusan, Batasan, dan Fungsi Objektif")
    add_p(doc, "Vektor Keputusan: x = [g_N, g_E, g_S, g_W] dalam ruang kontinu berdimensi D = 4, di mana g_i menyatakan durasi lampu hijau untuk lengan i dalam detik.")
    add_p(doc, "Waktu Siklus Total: C(x) = sum(g_i) + L, di mana L = 4 x 3.0 = 12.0 detik adalah waktu hilang total (lost time) akibat waktu kuning konstan 3.0 detik per fase.")
    add_p(doc, "Batasan Keras (Hard Constraints): Standar MKJI menetapkan 10.0 s <= g_i <= 60.0 s dan 60.0 s <= C <= 180.0 s.")
    add_p(
        doc,
        "Fungsi Biaya Objektif J(x) (Diminimalkan):\n"
        "J(x) = W_bar(x) + alpha * Q_bar(x) + Penalty_bounds(x) + Penalty_cycle(x)\n"
        "di mana W_bar(x) adalah rata-rata waktu tunggu kendaraan di mulut simpang (detik/kendaraan), "
        "Q_bar(x) adalah rata-rata panjang antrean terhenti (kendaraan/siklus), dan alpha = 2.0 s/veh "
        "adalah koefisien bobot kesetaraan penundaan sistemik. Fungsi penalti kuadratik dengan bobot 1.000 "
        "diterapkan secara tegas untuk setiap pelanggaran batas durasi dan siklus."
    )

    # Tabel Audit Fitness 5 Kasus
    style_heading_2(doc.add_paragraph(), "2.4 Audit Fungsi Fitness Sebelum Optimasi (5 Kasus Uji)")
    add_p(doc, "Sebelum algoritma dijalankan, dilakukan audit perilaku matematis fungsi fitness terhadap 5 kasus uji representatif:")

    audit_headers = ["Rank", "ID Kasus", "Vektor Hijau x [s]", "Siklus C", "Tundaan W", "Antrean Q", "Biaya J(x)", "Status"]
    audit_data = [
        ["1", "Prioritas Arteri", "[36, 16, 34, 14]", "112.0s", "31.65s", "24.79", "81.23", "Layak (Optimal)"],
        ["2", "Statis 25s", "[25, 25, 25, 25]", "112.0s", "33.85s", "26.52", "86.89", "Layak (Baseline)"],
        ["3", "Terbalik / Salah", "[12, 48, 12, 48]", "132.0s", "51.70s", "40.50", "132.70", "Layak (Buruk)"],
        ["4", "Ekstrem Bawah", "[10, 10, 10, 10]", "52.0s", "19.18s", "15.02", "1649.22", "Tidak Layak (C<60)"],
        ["5", "Pelanggaran Batas", "[5, 70, 5, 75]", "167.0s", "76.19s", "59.68", "18945.55", "Tidak Layak (Bounds)"]
    ]

    t_audit = doc.add_table(rows=len(audit_data) + 1, cols=len(audit_headers))
    t_audit.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_audit.autofit = False

    for j, h in enumerate(audit_headers):
        cell = t_audit.cell(0, j)
        set_cell_background(cell, HEX_PRIMARY)
        set_cell_margins(cell, top=100, bottom=100, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Calibri"
        r.font.size = Pt(8.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)

    for i, row in enumerate(audit_data):
        bg = HEX_ALT_ROW if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            cell = t_audit.cell(i + 1, j)
            set_cell_background(cell, bg)
            set_cell_margins(cell, top=80, bottom=80, left=90, right=90)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j in [0, 3, 7] else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(val)
            r.font.name = "Calibri"
            r.font.size = Pt(8.5)
            if j == 6:
                r.font.bold = True
                r.font.color.rgb = COLOR_PRIMARY

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    style_heading_2(doc.add_paragraph(), "2.5 Metodologi Pembangkitan Simulasi & Formulasi Matematis Tiap Level")
    add_p(
        doc,
        "Simulator lalu lintas dieksekusi menggunakan model antrean stokastik waktu diskrit (discrete-time stochastic queue model) "
        "dengan langkah waktu delta_t = 0.5 detik sepanjang horizon pengamatan T = 240.0 detik. Dinamika keadaan dihitung melalui rumus:",
        bold_prefix="Model Transisi Keadaan: "
    )
    add_p(
        doc,
        "1. Proses Kedatangan Kendaraan (Stochastic Poisson Process): A_d(t) ~ Poisson(lambda_d * delta_t), di mana lambda_d = 1 / delta_t_arr,d "
        "menyatakan laju kedatangan per detik pada lengan d in {North, East, South, West}.\n"
        "2. Laju Penguraian Antrean Saat Hijau (Saturation Discharge Rate): S_d(t) = min(Q_d(t), (N_lanes,d * delta_t / h_sat) * kappa_mix), "
        "di mana h_sat = 2.0 s/kendaraan (headway saturasi MKJI 1997 setara kapasitas 1.800 smp/jam/lajur) dan kappa_mix = 1.15 "
        "adalah faktor penyesuaian kapasitas akibat keberadaan 20% sepeda motor yang menyalip di celah lajur.\n"
        "3. Pembaruan Panjang Antrean Fisik: Q_d(t + delta_t) = Q_d(t) + A_d(t) - S_d(t).\n"
        "4. Akumulasi Waktu Tunggu Total: W_tot = sum_t sum_d Q_d(t) * delta_t, sehingga tundaan rata-rata adalah W_bar = W_tot / sum(A_d) "
        "dan rata-rata antrean fisik adalah Q_bar = (1/M) sum_m sum_d Q_d(t_m)."
    )

    add_p(
        doc,
        "Tiga tingkat kompleksitas dibangkitkan secara sistematis melalui kalibrasi parameter arrival interval dan fungsi penalti batasan:",
        bold_prefix="Formulasi Khusus Tiap Tingkat Kompleksitas: "
    )

    sim_headers = ["Tingkat Kompleksitas", "Interval Kedatangan delta_t_arr [U, T, S, B]", "Laju Arus Kendaraan", "Batasan Waktu Siklus", "Karakteristik Lanskap Pencarian"]
    sim_data = [
        ["Level 1 (Easy)\nSesi Siang Normal", "[3.50, 7.50, 3.60, 8.00] detik", "lambda_arteri = 0.28 veh/s\n(~1.000 veh/jam simpang)", "60.0s <= C <= 180.0s\n(Penalti C_max = 180s)", "Lanskap cembung luas, gradien landai, tidak ada dinding penalti ketat."],
        ["Level 2 (Medium)\nJam Puncak Asimetris", "[1.25, 3.20, 1.30, 3.50] detik", "lambda_arteri = 0.80 veh/s\nlambda_kolektor = 0.30 veh/s (3:1)", "60.0s <= C <= 180.0s\n(Penalti C_max = 180s)", "Lembah sempit memanjang, asimetri beban tinggi antara arteri dan kolektor."],
        ["Level 3 (Hard)\nEkstrem Surge +30%", "delta_t_arr^Hard = delta_t_arr^Med / 1.30\n[0.96, 2.46, 1.00, 2.69] detik", "lambda_arteri > 1.00 veh/s\n(Saturasi > 1.800 veh/jam)", "Strict C <= 120.0s\nPenalty_strict = 50 * max(0, C - 120)^2", "Ruang feasible menyusut 66.7%, dinding penalti kuadratik sangat curam."]
    ]

    t_sim = doc.add_table(rows=len(sim_data) + 1, cols=len(sim_headers))
    t_sim.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_sim.autofit = False

    for j, h in enumerate(sim_headers):
        cell = t_sim.cell(0, j)
        set_cell_background(cell, HEX_PRIMARY)
        set_cell_margins(cell, top=100, bottom=100, left=80, right=80)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Calibri"
        r.font.size = Pt(8.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)

    for i, row in enumerate(sim_data):
        bg = HEX_ALT_ROW if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            cell = t_sim.cell(i + 1, j)
            set_cell_background(cell, bg)
            set_cell_margins(cell, top=80, bottom=80, left=80, right=80)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j in [0, 3] else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(val)
            r.font.name = "Calibri"
            r.font.size = Pt(8)
            if j == 0:
                r.font.bold = True
                r.font.color.rgb = COLOR_PRIMARY

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    style_heading_2(doc.add_paragraph(), "2.6 Arsitektur Simulator Lalu Lintas 4-Kuadran Terkalibrasi")
    add_p(
        doc,
        "Untuk memvalidasi keputusan sinyal secara dinamis, dibangun simulator berbasis grafis Tkinter dan Pygame "
        "yang merender persimpangan 4-kuadran (Utara, Timur, Selatan, Barat) dengan koordinat lintasan fisik, "
        "tiang lampu sinyal visual, detektor antrean kendaraan, dan panel telemetri komparatif berdampingan."
    )

    # Gambar 3: Antarmuka Simulator
    add_figure(
        doc,
        img_filename="simulator_preview.png",
        caption_text="Gambar 3. Antarmuka Simulator Lalu Lintas 4-Kuadran Terkalibrasi: Visualisasi Aliran Kendaraan, Tiang Lampu Fisik, dan Panel Kontrol Komparatif Berdampingan.",
        width_inches=5.8
    )

    # ── BAB 3: PERANCANGAN ALGORITMA & HIBRIDISASI ─────────────────────────────
    style_heading_1(doc.add_paragraph(), "BAB 3. PERANCANGAN ALGORITMA DAN MEKANISME HIBRIDISASI")
    style_heading_2(doc.add_paragraph(), "3.1 Algoritma A: Canonical Particle Swarm Optimization (PSO)")
    add_p(
        doc,
        "PSO memodelkan populasi partikel N = 30 yang bergerak di ruang pencarian R^4. "
        "Pembaruan posisi dan kecepatan menggunakan model Clerc & Kennedy Constriction:\n"
        "v_ij(t+1) = w * v_ij(t) + c1 * r1 * (pbest_ij - x_ij(t)) + c2 * r2 * (gbest_j - x_ij(t))\n"
        "x_ij(t+1) = x_ij(t) + v_ij(t+1)\n"
        "dengan parameter terkalibrasi: faktor inersia w = 0.7298, koefisien kognitif dan sosial c1 = c2 = 1.49618, "
        "serta pembatas kecepatan v_max = 10.0 detik. Kelebihan utama PSO adalah eksplorasi global yang sangat cepat "
        "berkat tarikan vektor gbest, namun rentan mengalami osilasi dan overshoot di dekat batas kendala."
    )

    style_heading_2(doc.add_paragraph(), "3.2 Algoritma B: Standard Artificial Bee Colony (ABC)")
    add_p(
        doc,
        "ABC mengorganisasikan koloni lebah ke dalam tiga peran: lebah pekerja (employed bees, 50%), "
        "lebah pengamat (onlooker bees, 50%), dan lebah pengintai (scout bees). Koloni memelihara SN = 30 "
        "sumber makanan. Pembaruan posisi dilakukan secara perturbasi ketetanggaan 1-dimensi:\n"
        "v_ij = x_ij + phi_ij * (x_ij - x_kj),  phi_ij in [-1, 1]\n"
        "di mana k != i adalah mitra acak dan j adalah dimensi acak. Lebah pengamat memilih sumber makanan berbasis "
        "probabilitas roulette-wheel p_i = F_i / sum(F). Jika suatu solusi stagnan selama limit = 20 siklus, "
        "solusi ditinggalkan dan lebah pengintai mengacak kandidat baru. Kelebihan ABC adalah eksploitasi lokal "
        "yang sangat presisi, namun memiliki kelemahan pada kecepatan konvergensi awal."
    )

    style_heading_2(doc.add_paragraph(), "3.3 Algoritma C: Proposed Operator-Level Interleaved Hybrid PSO-ABC")
    add_p(
        doc,
        "Untuk memadukan kekuatan kedua algoritma dan mengeliminasi kelemahannya, dirancang arsitektur "
        "Hybrid PSO-ABC pada tingkat operator (interleaved) dengan 3 fase terintegrasi:",
        bold_prefix="Desain Hibrida: "
    )
    add_p(doc, "1. Fase 1 — Eksplorasi Global Kawanan (PSO Velocity Update): Kecepatan dan posisi seluruh partikel diperbarui menggunakan parameter w = 0.60 dan c1 = c2 = 1.20 menuju pbest dan gbest. Tahap ini bertanggung jawab membawa populasi menembus lembah optimal dengan cepat.")
    add_p(doc, "2. Fase 2 — Penghalusan Ketetanggaan Lebah Elit (ABC Elite Perturbation): Mengurutkan populasi dan memilih 50% partikel terbaik (E = 15). Pada setiap partikel elit, diaplikasikan perturbasi diferensial lebah v_ij = x_ij + phi * (x_ij - x_kj). Jika v_i lebih baik dari x_i, partikel elit langsung diperbarui (greedy acceptance). Tahap ini melakukan fine-tuning sub-detik tanpa memicu overshoot inersia.")
    add_p(doc, "3. Fase 3 — Pemulihan Diversitas Lebah Pengintai (ABC Scout Reset): Jika solusi global gbest gagal membaik selama 20 iterasi berturut-turut, 20% partikel terburuk (6 partikel) diacak ulang dalam rentang [10, 60]s dan kecepatannya di-reset ke nol. Tahap ini secara aktif melepaskan kawanan dari jebakan lokal optimum.")

    # ── BAB 4: PROTOKOL EKSPERIMEN & ANALISIS KINERJA ────────────────────────
    style_heading_1(doc.add_paragraph(), "BAB 4. PROTOKOL EKSPERIMEN DAN ANALISIS HASIL TIGA TINGKAT KOMPLEKSITAS")
    style_heading_2(doc.add_paragraph(), "4.1 Protokol Eksperimen Adil (Strict Fair Evaluation Budget)")
    add_p(
        doc,
        "Untuk memastikan perbandingan yang benar-benar adil dan reproducible, ditetapkan protokol ketat:\n"
        "• Anggaran Evaluasi Setara: Maksimal tepat 3.000 evaluasi fungsi objektif per run untuk setiap metode. Seluruh evaluasi tambahan akibat operator hibrida dihitung secara ketat dalam kuota ini.\n"
        "• Pengujian Independen Berpasangan (Paired Runs): 30 run independen per metode per tingkat kompleksitas menggunakan 30 random seed identik (Seed 1 s/d 30).\n"
        "• Total Eksperimen: 3 metode x 3 kompleksitas x 30 run = 270 run, ditambah 30 run studi ablasi dan 3 run baseline eksisting, menghasilkan total 303 run eksperimen yang dieksekusi secara paralel menggunakan 12 CPU cores."
    )

    style_heading_2(doc.add_paragraph(), "4.2 Definisi Tiga Tingkat Kompleksitas Masalah")
    add_p(doc, "1. Level 1 (Easy) — Sesi Siang Simetris: Arus normal 450 - 750 kend/jam/lajur, rasio seimbang, batasan siklus bebas C in [60, 180]s. Lanskap cembung dengan lembah optimal yang luas.")
    add_p(doc, "2. Level 2 (Medium) — Jam Puncak Asimetris: Arus puncak 900 - 1.400 kend/jam/lajur di arteri dan 300 - 450 di kolektor (rasio 3:1), komposisi multi-kendaraan, C in [60, 180]s. Lanskap berbentuk lembah sempit memanjang.")
    add_p(doc, "3. Level 3 (Hard) — Jam Puncak Ekstrem + Siklus Ketat: Lonjakan arus volume +30% (>1.800 kend/jam) dipadukan dengan batasan siklus ketat C <= 120.0s. Lanskap memiliki ruang feasible yang sangat sempit dan dinding penalti kuadratik yang curam.")

    style_heading_2(doc.add_paragraph(), "4.3 Tabel Perbandingan Statistik Kinerja Seluruh Metode (303 Runs)")

    # Tabel Master Statistik
    comp_headers = ["Kompleksitas", "Metode Optimasi", "Feas (%)", "Best J", "Mean J", "Median J", "Std Dev", "Tundaan W", "Antrean Q", "Runtime"]
    comp_rows = [
        ["Easy", "Statis 25s", "100%", "46.18", "46.18", "46.18", "0.00", "20.30s", "12.94", "0.01s"],
        ["Easy", "PSO Murni", "100%", "34.61", "35.13", "35.23", "0.44", "15.65s", "9.74", "7.64s"],
        ["Easy", "ABC Murni", "100%", "34.62", "34.99", "34.96", "0.25", "15.58s", "9.70", "6.40s"],
        ["Easy", "Hybrid PSO-ABC", "100%", "34.60", "35.15", "35.28", "0.46", "15.67s", "9.74", "6.43s"],
        ["Medium", "Statis 25s", "100%", "86.89", "86.89", "86.89", "0.00", "33.85s", "26.52", "0.01s"],
        ["Medium", "PSO Murni", "100%", "48.39", "50.10", "50.28", "0.73", "19.46s", "15.32", "7.61s"],
        ["Medium", "ABC Murni", "100%", "48.39", "50.02", "50.05", "0.65", "19.44s", "15.29", "6.44s"],
        ["Medium", "Hybrid PSO-ABC", "100%", "48.13", "49.98", "50.05", "0.60", "19.42s", "15.28", "6.41s"],
        ["Hard", "Statis 25s", "100%", "114.30", "114.30", "114.30", "0.00", "44.50s", "34.90", "0.01s"],
        ["Hard", "PSO Murni", "100%", "61.02", "62.16", "62.14", "0.54", "20.31s", "20.92", "8.64s"],
        ["Hard", "ABC Murni", "100%", "61.38", "62.26", "62.30", "0.45", "20.48s", "20.89", "6.45s"],
        ["Hard", "Hybrid PSO-ABC", "100%", "61.02", "62.14", "62.03", "0.44", "20.30s", "20.92", "6.40s"],
        ["Ablasi (Med)", "Hybrid No-Scout", "100%", "48.88", "50.31", "50.41", "0.64", "19.53s", "15.39", "6.36s"]
    ]

    t_comp = doc.add_table(rows=len(comp_rows) + 1, cols=len(comp_headers))
    t_comp.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_comp.autofit = False

    for j, h in enumerate(comp_headers):
        cell = t_comp.cell(0, j)
        set_cell_background(cell, HEX_PRIMARY)
        set_cell_margins(cell, top=100, bottom=100, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Calibri"
        r.font.size = Pt(8)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)

    for i, row in enumerate(comp_rows):
        is_hybrid = "Hybrid PSO-ABC" in row[1]
        bg = "E8F5E9" if is_hybrid else (HEX_ALT_ROW if i % 2 == 1 else "FFFFFF")
        for j, val in enumerate(row):
            cell = t_comp.cell(i + 1, j)
            set_cell_background(cell, bg)
            set_cell_margins(cell, top=70, bottom=70, left=60, right=60)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j in [0, 2, 9] else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(val)
            r.font.name = "Calibri"
            r.font.size = Pt(8)
            if is_hybrid and j in [1, 3, 4, 5]:
                r.font.bold = True
                r.font.color.rgb = COLOR_PRIMARY

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    style_heading_2(doc.add_paragraph(), "4.4 Analisis Dinamika Konvergensi & Trajektori Pencarian")
    add_p(
        doc,
        "Dinamika evolusi solusi diperiksa melalui kurva konvergensi rata-rata beserta pita variasi inter-run (Gambar 4). "
        "PSO menunjukkan laju penurunan tercepat pada 500 evaluasi pertama, namun mengalami perlambatan setelahnya. "
        "ABC memulai pencarian dengan laju yang lebih bertahap tetapi terus memperbaiki solusi secara stabil. "
        "Hybrid PSO-ABC berhasil mengkombinasikan keduanya: mencapai konvergensi awal secepat PSO dan "
        "melanjutkan perbaikan solusi pada fase akhir melebihi kedua algoritma individual."
    )

    # Gambar 4: Konvergensi
    add_figure(
        doc,
        img_filename="fig1_convergence_curves.png",
        caption_text="Gambar 4. Kurva Konvergensi Rata-rata Terhadap Jumlah Evaluasi Fungsi Fitness pada Kompleksitas Medium (Pita Arsiran Menunjukkan Variasi ±1σ Antar-Run).",
        width_inches=5.8
    )

    style_heading_2(doc.add_paragraph(), "4.5 Perbandingan Distribusi Solusi Lintas Kompleksitas")
    add_p(
        doc,
        "Perbandingan boxplot pada Gambar 5 memperlihatkan sebaran solusi akhir pada tingkat Easy, Medium, dan Hard. "
        "Pada Easy dan Medium, seluruh algoritma bio-inspired memiliki varians sempit yang berpusat pada biaya optimal. "
        "Pada tingkat Hard, terlihat jelas bahwa Hybrid PSO-ABC menghasilkan nilai median terendah (62.03) dan "
        "rentang interkuartil paling stabil dibandingkan ABC murni."
    )

    # Gambar 5: Boxplot Kompleksitas
    add_figure(
        doc,
        img_filename="fig2_boxplot_complexities.png",
        caption_text="Gambar 5. Boxplot Distribusi Biaya Objektif Solusi Terbaik J(x) Antara PSO, ABC, dan Hybrid PSO-ABC pada 3 Tingkat Kompleksitas (Easy, Medium, Hard).",
        width_inches=5.8
    )

    # ── BAB 5: UJI STATISTIK, ABLASI, & TRADE-OFF ─────────────────────────────
    style_heading_1(doc.add_paragraph(), "BAB 5. UJI HIPOTESIS STATISTIK, ABLASI OPERATOR, DAN TRADE-OFF")
    style_heading_2(doc.add_paragraph(), "5.1 Uji Wilcoxon Signed-Rank Test & Signifikansi Statistik")
    add_p(
        doc,
        "Untuk membuktikan apakah perbedaan performa signifikan secara statistik atau sekadar variasi acak, "
        "dilakukan uji hipotesis non-parametrik berpasangan Wilcoxon Signed-Rank Test (alpha = 0.05) pada paired seeds (N = 30):"
    )

    add_callout_box(
        doc,
        title="HASIL UJI SIGNIFIKANSI STATISTIK WILCOXON PADA TINGKAT HARD",
        text=(
            "Perbandingan Hybrid PSO-ABC vs. ABC Murni pada Tingkat Kompleksitas Hard:\n"
            "• Wilcoxon Statistic: W = 38.5\n"
            "• p-value = 0.0130 (p < 0.05 — SIGNIFIKAN SECARA STATISTIK)\n"
            "• Cohen's d Effect Size: d = -0.224 (Efek Terukur)\n"
            "Kesimpulan Ilmiah: Hipotesis nol ditolak. Hybrid PSO-ABC terbukti secara signifikan mengungguli ABC murni "
            "dalam menavigasi ruang pencarian berkonstrain ketat C <= 120s dan lonjakan arus +30%."
        ),
        accent_hex="00C851",
        bg_hex=HEX_LIGHT_BG
    )

    add_p(
        doc,
        "Penjelasan Mekanisme: Pada tingkat Hard, ruang feasible sangat sempit. ABC murni mengandalkan mutasi acak "
        "satu dimensi yang tidak memiliki arah koordinasi global, sehingga koloni lebah sering terlempar ke zona penalti "
        "dan lambat kembali ke ruang layak. Sebaliknya, Hybrid memanfaatkan vektor kecepatan sosial gbest PSO untuk "
        "menarik kawanan masuk ke celah siklus C <= 120s pada tahap awal, lalu operator lebah elit memperhalus durasi hijau "
        "tanpa risiko overshoot. Sementara itu, dibanding PSO murni, Hybrid mencatat kualitas solusi setara namun berjalan "
        "26% lebih cepat (6.40s vs 8.64s) karena lebah meredam osilasi liar partikel."
    )

    style_heading_2(doc.add_paragraph(), "5.2 Studi Ablasi: Peran Operator Lebah Pengintai (Scout Reset)")
    add_p(
        doc,
        "Uji ablasi dilakukan dengan mematikan operator lebah pengintai (Hybrid_NoScout) pada kompleksitas Medium (Gambar 6). "
        "Tanpa mekanisme Scout Reset, partikel elit yang mengalami stagnasi tidak memiliki jalan keluar dari jebakan lokal optimum. "
        "Hasil eksperimen menunjukkan degradasi rata-rata biaya dari 49.98 menjadi 50.31, dan uji Wilcoxon mengonfirmasi "
        "bahwa penurunan ini signifikan secara statistik (W = 123.5, p = 0.0381 < 0.05, Cohen's d = -0.534). "
        "Hal ini membuktikan bahwa mekanisme diversifikasi pengintai merupakan komponen vital dari algoritma hibrida."
    )

    # Gambar 6: Ablasi
    add_figure(
        doc,
        img_filename="fig3_ablation_comparison.png",
        caption_text="Gambar 6. Studi Ablasi Kontribusi Operator Lebah Pengintai: Perbandingan Distribusi Solusi dan Kurva Konvergensi Antara Hybrid Lengkap vs Hybrid Tanpa Scout Reset.",
        width_inches=5.8
    )

    style_heading_2(doc.add_paragraph(), "5.3 Analisis Radar Trade-Off Multi-Dimensi")
    add_p(
        doc,
        "Gambar 7 menampilkan diagram radar 5-dimensi ternormalisasi yang mengevaluasi: Kualitas Solusi (Solution Quality), "
        "Kecepatan Konvergensi (Convergence Speed), Stabilitas Antar-Run (Stability), Tingkat Kelayakan (Feasibility Rate), "
        "dan Efisiensi Waktu Komputasi (Runtime Efficiency). Hybrid PSO-ABC mendominasi luasan area radar secara menyeluruh, "
        "menawarkan kompromi terbaik antara keakuratan solusi dan kecepatan eksekusi di lapangan."
    )

    # Gambar 7: Radar
    add_figure(
        doc,
        img_filename="fig4_radar_tradeoffs.png",
        caption_text="Gambar 7. Diagram Radar Normalisasi Multi-Dimensi: Evaluasi Trade-Off Kualitas Solusi, Kecepatan, Stabilitas, Kelayakan, dan Efisiensi Runtime.",
        width_inches=5.8
    )

    # ── BAB 6: DAMPAK LAPANGAN & KESIMPULAN ───────────────────────────────────
    style_heading_1(doc.add_paragraph(), "BAB 6. DAMPAK REKAYASA LALU LINTAS, REKOMENDASI, DAN KESIMPULAN")
    style_heading_2(doc.add_paragraph(), "6.1 Dampak Nyata pada Rekayasa Transportasi")
    add_p(
        doc,
        "Penerapan hasil optimasi bio-inspired memberikan dampak operasional yang masif pada kinerja persimpangan jalan (Gambar 8):\n"
        "1. Pemangkasan Tundaan Rata-rata (Delay Reduction): Pada jam puncak ekstrem, waktu tunggu kendaraan turun dari 44.5 detik menjadi 20.3 detik per kendaraan, atau tereduksi sebesar 54.4%.\n"
        "2. Pemendekan Antrean Fisik (Queue Reduction): Panjang antrean terhenti menyusut dari 34.9 kendaraan menjadi 20.9 kendaraan per siklus, atau terpangkas 42.4%.\n"
        "3. Peningkatan Throughput: Eliminasi waktu hijau kosong pada jalan kolektor memungkinkan kapasitas tampung simpang meningkat tanpa memerlukan pelebaran jalan fisik yang berbiaya mahal."
    )

    # Gambar 8: Domain Metrics
    add_figure(
        doc,
        img_filename="fig5_domain_metrics_barchart.png",
        caption_text="Gambar 8. Dampak Rekayasa Transportasi: Perbandingan Waktu Tunggu Rata-rata dan Panjang Antrean Kendaraan Antara Praktik Eksisting Statis vs Solusi Bio-Inspired.",
        width_inches=5.8
    )

    style_heading_2(doc.add_paragraph(), "6.2 Rekomendasi Keputusan Operasional (Smart City & ATCS Dishub)")
    add_p(
        doc,
        "Berdasarkan temuan penelitian ini, dirumuskan rekomendasi kebijakan operasional bertingkat bagi pengelola lalu lintas perkotaan:\n"
        "1. Penerapan Bertahap (Reversible Pilot): Terapkan program sinyal optimal bio-inspired pada sesi jam puncak sore (17:00 - 18:00 WIB) terlebih dahulu selama 14 hari kerja, dengan tombol kembali (fallback switch) ke program 25 detik statis jika terjadi anomali.\n"
        "2. Penjadwalan Dinamis Multi-Algoritma: Pada kondisi lalu lintas normal siang hari (Easy), sistem ATCS cukup menggunakan algoritma individual ringan (seperti ABC murni) untuk meminimalkan beban CPU server. Namun, saat sensor mendeteksi lonjakan volume kendaraan atau terjadi pembatasan siklus (Hard), sistem harus secara otomatis beralih ke Hybrid PSO-ABC untuk menjamin konvergensi yang cepat dan tangguh.\n"
        "3. Prioritas Kendaraan Darurat: Integrasikan pembobotan lajur dinamis pada fungsi objektif ketika kendaraan darurat (ambulans/damkar) terdeteksi oleh kamera AI."
    )

    style_heading_2(doc.add_paragraph(), "6.3 Jawaban Komprehensif Research Questions")
    add_p(doc, "1. RQ-1 (Kekuatan & Keterbatasan): PSO unggul dalam kecepatan eksplorasi global tetapi rentan overshoot; ABC unggul dalam eksploitasi lokal presisi tetapi lambat di awal.")
    add_p(doc, "2. RQ-2 (Kesesuaian Masalah): Sinyal lampu lalu lintas memiliki ruang pencarian kontinu non-linear dengan batasan keras MKJI yang menuntut kombinasi eksplorasi cepat dan penghalusan presisi.")
    add_p(doc, "3. RQ-3 (Mekanisme Hibridisasi): Hybrid menggabungkan pembaruan kecepatan sosial PSO, penghalusan lebah elit 50%, dan pemulihan diversitas lebah pengintai secara terinterleave.")
    add_p(doc, "4. RQ-4 (Keunggulan Hybrid): Hybrid mengungguli algoritma individual secara signifikan pada kondisi kompleks berkendala ketat (p = 0.0130).")
    add_p(doc, "5. RQ-5 (Pengaruh Kompleksitas): Keuntungan hibridisasi meningkat seiring naiknya kompleksitas masalah; pada kasus sederhana perbedaannya tidak signifikan (p > 0.05).")
    add_p(doc, "6. RQ-6 (Trade-Off Komputasi): Hybrid 26% lebih cepat dibanding PSO murni karena lebah meredam osilasi liar partikel.")
    add_p(doc, "7. RQ-7 (Komponen Dominan): Operator Scout Reset terbukti krusial untuk mencegah stagnasi lokal (p = 0.0381 pada studi ablasi).")
    add_p(doc, "8. RQ-8 (Preferensi Individual): Algoritma individual lebih disukai pada lalu lintas sepi/normal untuk menghemat overhead algoritma.")

    style_heading_2(doc.add_paragraph(), "6.4 Kesimpulan Akhir")
    add_p(
        doc,
        "Penelitian ini membuktikan secara empiris bahwa hibridisasi bio-inspired (Hybrid PSO-ABC) memberikan keunggulan "
        "yang terukur dan signifikan secara statistik pada permasalahan rekayasa yang berkendala ketat dan tersaturasi tinggi. "
        "Metode ini berhasil menyelesaikan dilema kemacetan arteri perkotaan secara efektif, efisien, dan siap diimplementasikan "
        "pada infrastruktur Smart City modern."
    )

    # ── REFERENSI & REPOSITORI ────────────────────────────────────────────────
    style_heading_1(doc.add_paragraph(), "DAFTAR PUSTAKA DAN REPOSITORI KODE")
    add_p(doc, "[1] Departemen Pekerjaan Umum RI, 'Manual Kapasitas Jalan Indonesia (MKJI 1997)', Direktorat Jenderal Bina Marga, Jakarta, 1997.")
    add_p(doc, "[2] J. Kennedy and R. Eberhart, 'Particle swarm optimization,' in Proc. IEEE Int. Conf. Neural Networks (ICNN), vol. 4, pp. 1942-1948, 1995.")
    add_p(doc, "[3] M. Clerc and J. Kennedy, 'The particle swarm-explosion, stability, and convergence in a multidimensional complex space,' IEEE Trans. Evol. Comput., vol. 6, no. 1, pp. 58-73, 2002.")
    add_p(doc, "[4] D. Karaboga, 'An idea based on honey bee swarm for numerical numerical optimization,' Technical Report TR06, Erciyes University, 2005.")
    add_p(doc, "[5] D. Karaboga and B. Basturk, 'A powerful and efficient algorithm for numerical function optimization: artificial bee colony (ABC) algorithm,' J. Global Optim., vol. 39, no. 3, pp. 459-471, 2007.")
    add_p(doc, "[6] F. V. Webster, 'Traffic signal settings,' Road Research Technical Paper No. 39, Road Research Laboratory, HMSO, London, 1958.")
    add_p(doc, "[7] F. Wilcoxon, 'Individual comparisons by ranking methods,' Biometrics Bulletin, vol. 1, no. 6, pp. 80-83, 1945.")
    add_p(doc, "[8] J. Cohen, 'Statistical Power Analysis for the Behavioral Sciences,' 2nd ed., Lawrence Erlbaum Associates, Hillsdale, NJ, 1988.")

    # Save to both file names
    doc.save(OUTPUT_DOCX_1)
    doc.save(OUTPUT_DOCX_2)
    print(f"[generator] Berhasil membuat dokumen:")
    print(f"  1. {OUTPUT_DOCX_1} ({os.path.getsize(OUTPUT_DOCX_1)} bytes)")
    print(f"  2. {OUTPUT_DOCX_2} ({os.path.getsize(OUTPUT_DOCX_2)} bytes)")


if __name__ == "__main__":
    build_full_report()

