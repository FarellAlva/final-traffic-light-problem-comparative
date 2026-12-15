"""
generate_supplementary_v8.py
Generates the companion Supplementary Material (DOCX) for the JUTI v8 manuscript:
  "Analytical Webster timing versus bio-inspired metaheuristics for
   mixed-traffic signal optimization: A UAV-based comparative study"

Contains:
  - Table S1: Experimental Hardware/Software Environment & Complete Dev-12 vs. Unseen-12 CV Breakdown
  - Table S2: Pre-Optimization Five-Case Fitness Sanity Audit (R = 5 CRN, T = 275 s, dt = 0.5 s)
  - Table S3: Equal-Compute (3,000 Simulator Calls/Run) Variance & Overfitting Mitigation Ablations
  - Table S4a & S4b: Local |dJ/dg| Quantization Sensitivity & Multi-Margin TOST Robustness (+/-3%, +/-5%, +/-1.0/1.5/2.0 s)
  - Table S5: Structural Parameter Sensitivity (Gap 1.5-2.5 s, Session LTOR, G_min, sat_scale, L, Uniform/Cyclo)
              & Dual 2-D (Y, L) Operating Regime Cells (J_eq & W_avg, N = 20, 95% CIs)
  - Table S6a, S6b & S6c: Full v8 Verification Suite — Webster-1D & Nelder-Mead (Cold vs. Web-Warm, N = 50),
              Multi-Weight alpha_eq Hard Pareto Sweep & Per-Approach Green/Non-Green Splits, and
              Long Steady-State Horizon Verification (T = 1,800 s + 300 s warm-up, cross-horizon transfer & direct opt)
  - Algorithm S1: Matched-Coefficient Interleaved Hybrid PSO-ABC Pseudocode
  - Fig. S1: Seven-Stage End-to-End Research Pipeline
  - Fig. S2: Field Stop-Line Discharge Waves and Directional Hourly Volumes
  - Fig. S3: Hard-Regime Per-Approach Green Splits and Maximum Non-Green Spans
"""

import csv
import json
import re
import statistics
from pathlib import Path
from lxml import etree
from docx import Document
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
FIG_DIR = BASE / "paper_juti" / "figures"
OUT_DOCX = BASE / "paper_juti" / "Supplementary_Material_JUTI_v8.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"


def w_el(tag, **attrs):
    el = etree.Element(f"{{{W_NS}}}{tag}")
    for k, v in attrs.items():
        if k.startswith("xml_"):
            el.set(f"{{{XML_NS}}}{k[4:]}", str(v))
        else:
            el.set(f"{{{W_NS}}}{k}", str(v))
    return el


def make_run(text, bold=False, italic=False, sz_halfpt=20, font_name="Times New Roman"):
    r = w_el("r")
    rPr = w_el("rPr")
    rPr.append(w_el("rFonts", ascii=font_name, eastAsia=font_name, hAnsi=font_name, cs=font_name))
    if bold:
        rPr.append(w_el("b"))
    if italic:
        rPr.append(w_el("i"))
    rPr.append(w_el("sz", val=str(sz_halfpt)))
    rPr.append(w_el("szCs", val=str(sz_halfpt)))
    r.append(rPr)
    t = w_el("t", xml_space="preserve")
    t.text = text
    r.append(t)
    return r


def add_p(doc, text, bold=False, italic=False, sz=20, align="both", before="40", after="80", keep_next=False):
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pPr.append(w_el("spacing", before=before, after=after, line="252", lineRule="auto"))
    if align != "left":
        pPr.append(w_el("jc", val=align))
    if keep_next:
        pPr.append(w_el("keepNext"))
    pos = 0
    for m in re.finditer(r"\*\*(.+?)\*\*", text):
        if m.start() > pos:
            p._p.append(make_run(text[pos:m.start()], bold=bold, italic=italic, sz_halfpt=sz))
        p._p.append(make_run(m.group(1), bold=True, italic=italic, sz_halfpt=sz))
        pos = m.end()
    if pos < len(text):
        p._p.append(make_run(text[pos:], bold=bold, italic=italic, sz_halfpt=sz))
    return p


def add_booktabs_table(doc, label, caption, headers, rows, col_widths_dxa, alignments=None, cell_sz=16):
    pcap = doc.add_paragraph()
    pPr = pcap._p.get_or_add_pPr()
    pPr.append(w_el("keepNext"))
    pPr.append(w_el("spacing", before="130", after="55", line="240", lineRule="auto"))
    pPr.append(w_el("jc", val="center"))
    pcap._p.append(make_run(f"{label}. ", bold=True, sz_halfpt=17))
    pcap._p.append(make_run(caption, sz_halfpt=17))

    total_w = sum(col_widths_dxa)
    tbl = w_el("tbl")
    tblPr = w_el("tblPr")
    tblPr.append(w_el("tblW", w=str(total_w), type="dxa"))
    tblPr.append(w_el("jc", val="center"))
    bdr = w_el("tblBorders")
    for b in ("top", "left", "bottom", "right", "insideH", "insideV"):
        bdr.append(w_el(b, val="nil"))
    tblPr.append(bdr)
    tblPr.append(w_el("tblLayout", type="fixed"))
    cm = w_el("tblCellMar")
    for side, wv in (("top", "34"), ("left", "55"), ("bottom", "34"), ("right", "55")):
        cm.append(w_el(side, w=wv, type="dxa"))
    tblPr.append(cm)
    tbl.append(tblPr)

    grid = w_el("tblGrid")
    for cw in col_widths_dxa:
        grid.append(w_el("gridCol", w=str(cw)))
    tbl.append(grid)

    if alignments is None:
        alignments = ["left"] + ["center"] * (len(headers) - 1)

    def make_cell(text, cw, is_header=False, is_last=False, align="left"):
        tc = w_el("tc")
        tcPr = w_el("tcPr")
        tcPr.append(w_el("tcW", w=str(cw), type="dxa"))
        cb = w_el("tcBorders")
        if is_header:
            cb.append(w_el("top", val="single", sz="8", space="0", color="000000"))
            cb.append(w_el("left", val="nil"))
            cb.append(w_el("bottom", val="single", sz="6", space="0", color="000000"))
            cb.append(w_el("right", val="nil"))
        elif is_last:
            cb.append(w_el("top", val="nil"))
            cb.append(w_el("left", val="nil"))
            cb.append(w_el("bottom", val="single", sz="8", space="0", color="000000"))
            cb.append(w_el("right", val="nil"))
        else:
            for b in ("top", "left", "bottom", "right"):
                cb.append(w_el(b, val="nil"))
        tcPr.append(cb)
        tcPr.append(w_el("vAlign", val="center"))
        tc.append(tcPr)

        p = w_el("p")
        pp = w_el("pPr")
        if is_header:
            pp.append(w_el("keepNext"))
        pp.append(w_el("spacing", after="0", line="225", lineRule="auto"))
        if align != "left":
            pp.append(w_el("jc", val=align))
        p.append(pp)

        raw = str(text)
        if is_header:
            p.append(make_run(raw.replace("**", ""), bold=True, sz_halfpt=cell_sz))
        else:
            pos = 0
            for bm in re.finditer(r"\*\*(.+?)\*\*", raw):
                if bm.start() > pos:
                    p.append(make_run(raw[pos:bm.start()], sz_halfpt=cell_sz))
                p.append(make_run(bm.group(1), bold=True, sz_halfpt=cell_sz))
                pos = bm.end()
            if pos < len(raw):
                p.append(make_run(raw[pos:], sz_halfpt=cell_sz))
        tc.append(p)
        return tc

    tr_h = w_el("tr")
    trPr_h = w_el("trPr")
    trPr_h.append(w_el("cantSplit"))
    trPr_h.append(w_el("tblHeader"))
    trPr_h.append(w_el("jc", val="center"))
    tr_h.append(trPr_h)
    for h_txt, cw, al in zip(headers, col_widths_dxa, alignments):
        tr_h.append(make_cell(h_txt, cw, is_header=True, align=al))
    tbl.append(tr_h)

    for r_idx, r_vals in enumerate(rows):
        is_last = (r_idx == len(rows) - 1)
        tr = w_el("tr")
        trPr = w_el("trPr")
        trPr.append(w_el("cantSplit"))
        trPr.append(w_el("jc", val="center"))
        tr.append(trPr)
        for val, cw, al in zip(r_vals, col_widths_dxa, alignments):
            tr.append(make_cell(val, cw, is_header=False, is_last=is_last, align=al))
        tbl.append(tr)

    body = doc.element.body
    sectPr = body.find(f"{{{W_NS}}}sectPr")
    sectPr.addprevious(tbl)
    add_p(doc, "", before="0", after="55", sz=8)


def add_algo_box(doc, title, lines):
    tbl = w_el("tbl")
    tblPr = w_el("tblPr")
    tblPr.append(w_el("tblW", w="9600", type="dxa"))
    tblPr.append(w_el("jc", val="center"))
    bdr = w_el("tblBorders")
    for b in ("top", "left", "bottom", "right", "insideH", "insideV"):
        bdr.append(w_el(b, val="nil"))
    tblPr.append(bdr)
    tblPr.append(w_el("tblLayout", type="fixed"))
    cm = w_el("tblCellMar")
    for side, wv in (("top", "50"), ("left", "100"), ("bottom", "50"), ("right", "100")):
        cm.append(w_el(side, w=wv, type="dxa"))
    tblPr.append(cm)
    tbl.append(tblPr)
    grid = w_el("tblGrid")
    grid.append(w_el("gridCol", w="9600"))
    tbl.append(grid)

    tr1 = w_el("tr")
    tc1 = w_el("tc")
    tcPr1 = w_el("tcPr")
    tcPr1.append(w_el("tcW", w="9600", type="dxa"))
    cb1 = w_el("tcBorders")
    cb1.append(w_el("top", val="single", sz="10", space="0", color="000000"))
    cb1.append(w_el("bottom", val="single", sz="6", space="0", color="000000"))
    tcPr1.append(cb1)
    tc1.append(tcPr1)
    ph = w_el("p")
    pph = w_el("pPr")
    pph.append(w_el("keepNext"))
    pph.append(w_el("spacing", after="0", line="230", lineRule="auto"))
    ph.append(pph)
    ph.append(make_run(title, bold=True, sz_halfpt=17))
    tc1.append(ph)
    tr1.append(tc1)
    tbl.append(tr1)

    tr2 = w_el("tr")
    trPr2 = w_el("trPr")
    trPr2.append(w_el("cantSplit"))
    tr2.append(trPr2)
    tc2 = w_el("tc")
    tcPr2 = w_el("tcPr")
    tcPr2.append(w_el("tcW", w="9600", type="dxa"))
    cb2 = w_el("tcBorders")
    cb2.append(w_el("bottom", val="single", sz="10", space="0", color="000000"))
    tcPr2.append(cb2)
    tc2.append(tcPr2)
    for ln in lines:
        p = w_el("p")
        pp = w_el("pPr")
        pp.append(w_el("spacing", after="15", line="220", lineRule="auto"))
        p.append(pp)
        m = re.match(r"^(\s*\d+:\s+)?(Input:|Output:|Phase \d+[^:]*:|while|for|if|else|return)", ln)
        if m:
            p.append(make_run(ln[:m.end()], bold=True, sz_halfpt=16, font_name="Consolas"))
            p.append(make_run(ln[m.end():], sz_halfpt=16, font_name="Consolas"))
        else:
            p.append(make_run(ln, sz_halfpt=16, font_name="Consolas"))
        tc2.append(p)
    tr2.append(tc2)
    tbl.append(tr2)

    body = doc.element.body
    sectPr = body.find(f"{{{W_NS}}}sectPr")
    sectPr.addprevious(tbl)
    add_p(doc, "", before="0", after="75", sz=8)


def add_figure(doc, label, img_path, caption, width_in=6.45):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pPr = p_img._p.get_or_add_pPr()
    pPr.append(w_el("keepNext"))
    pPr.append(w_el("spacing", before="90", after="35"))
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    pcap = doc.add_paragraph()
    pPr_c = pcap._p.get_or_add_pPr()
    pPr_c.append(w_el("spacing", before="20", after="110", line="230", lineRule="auto"))
    pPr_c.append(w_el("jc", val="center"))
    pcap._p.append(make_run(f"{label}. ", bold=True, sz_halfpt=17))
    pcap._p.append(make_run(caption, sz_halfpt=17))


def fmt_p_eq(val):
    if val is None:
        return "\u2014"
    v = float(val)
    if v < 0.0001:
        return "p<0.0001"
    return f"p={v:.4f}"


def fmt_p_labeled(label, val):
    if val is None:
        return f"{label}=\u2014"
    v = float(val)
    if v < 0.0001:
        return f"{label}<0.0001"
    return f"{label}={v:.4f}"


def load_hard_csv_means(csv_path, methods):
    out = {}
    with open(csv_path, encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["complexity"] == "hard"]
    by_m = {}
    for r in rows:
        by_m.setdefault(r["method"], []).append(r)
    for m in methods:
        if m in by_m:
            rs = by_m[m]
            gn = statistics.mean(float(r["g_north"]) for r in rs)
            ge = statistics.mean(float(r["g_east"]) for r in rs)
            gs = statistics.mean(float(r["g_south"]) for r in rs)
            gw = statistics.mean(float(r["g_west"]) for r in rs)
            c = statistics.mean(float(r["cycle_time"]) for r in rs)
            j = statistics.mean(float(r["oos_mean_J"]) for r in rs)
            w = statistics.mean(float(r["oos_mean_W"]) for r in rs)
            wm = statistics.mean(float(r["oos_mean_max_arm_W"]) for r in rs)
            out[m] = (gn, ge, gs, gw, c, j, w, wm)
    return out


def main():
    ov = json.loads((BASE / "results" / "overfit_reranking_ablation.json").read_text(encoding="utf-8"))
    r1r5 = json.loads((BASE / "results" / "r1_vs_r5_ablation.json").read_text(encoding="utf-8"))
    eq_m = json.loads((BASE / "results" / "equivalence_margin_derivation.json").read_text(encoding="utf-8"))
    cal = json.loads((BASE / "data" / "simulator_calibration_report.json").read_text(encoding="utf-8"))
    v8 = json.loads((BASE / "results" / "v8_verification_experiments.json").read_text(encoding="utf-8"))

    hard_jeq_csv = load_hard_csv_means(
        BASE / "results" / "comparative_experiments.csv",
        ["PSO", "ABC", "DE", "Hybrid_PSO_ABC"],
    )
    hard_wavg_csv = load_hard_csv_means(
        BASE / "results" / "comparative_wait_only.csv",
        ["PSO", "ABC", "Hybrid_PSO_ABC"],
    )

    doc = Document()
    for sec in doc.sections:
        sec.page_width = Inches(8.27)   # A4
        sec.page_height = Inches(11.69)
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)

    # Header Banner
    add_p(doc, "SUPPLEMENTARY MATERIAL", bold=True, sz=22, align="center", before="0", after="40")
    add_p(
        doc,
        "Analytical Webster timing versus bio-inspired metaheuristics for mixed-traffic signal optimization: "
        "A UAV-based comparative study",
        bold=True, sz=24, align="center", before="20", after="40"
    )
    add_p(
        doc,
        "Farell Alvaro Theriono*, Mickhael Niklas, Handri Santoso  \u2014  "
        "Department of Informatics Program, Universitas Pradita, Tangerang, Indonesia",
        italic=True, sz=18, align="center", before="0", after="120"
    )
    add_p(
        doc,
        "This companion document archives extended methodological audits, pre-optimization verification checks, "
        "equal-compute variance ablations, multi-margin equivalence sensitivity, structural parameter sweeps, "
        "complete Webster-1D / Nelder\u2013Mead / multi-weight Pareto / 1,800 s steady-state verification tables, "
        "hybrid pseudocode, and supporting field figures referenced in the main JUTI manuscript.",
        sz=19, before="0", after="100"
    )

    # ------------------------------------------------------------------
    # S1: Hardware + Full CV Breakdown
    # ------------------------------------------------------------------
    add_p(doc, "S1. Computing Environment and Extended Three-Tier CV Audit", bold=True, sz=21, before="90", after="40", keep_next=True)
    add_booktabs_table(
        doc, "Table S1",
        "Workstation specifications and complete Dev-12 vs. Unseen-12 single-annotator CV audit (427 and 424 GT vehicles, plus 60 moving stop-line crossings).",
        ["Component / Audit Tier", "Specification / Vehicle Class Breakdown", "GT / Det / TP", "FP / FN", "Prec / Rec / F1"],
        [
            ["CPU & Parallel Workers", "Intel Core i5-12500H (12C/16T, ProcessPoolExecutor 14 workers)", "\u2014", "\u2014", "\u2014"],
            ["GPU & Memory / OS", "NVIDIA RTX 3050 Mobile (4 GB VRAM, CUDA); 16 GB DDR4 / Win 11", "\u2014", "\u2014", "\u2014"],
            ["Software Stack", "Python 3.12, Ultralytics YOLO11m-OBB (imgsz=1280), OpenCV 4.10, ByteTrack", "\u2014", "\u2014", "\u2014"],
            ["Dev-12 Raw 4W", "240 cars + 7 truck/bus = 247 four-wheelers (pre-NMS)", "247 / 240 / 229", "11 / 18", "0.954 / 0.927 / 0.941"],
            ["Dev-12 Post-18 px NMS 4W", "18 px centroid NMS calibrated on Dev-12 (prunes 9/11 FP)", "247 / 231 / 229", "2 / 18", "**0.991** / 0.927 / **0.958**"],
            ["Dev-12 Motorcycles / All", "Static RHK clusters + pooled Dev-12 post-NMS", "180 / 147 / 135 (All 427)", "12 / 45", "0.918 / 0.750 / 0.826 (All 0.904)"],
            ["Unseen-12 Raw 4W", "239 cars + 8 truck/bus = 247 four-wheelers (disjoint OOS frames)", "247 / 245 / 238", "7 / 9", "0.971 / 0.964 / 0.968"],
            ["**Unseen-12 Post-NMS 4W**", "Frozen 18 px rule prunes 7/7 duplicate boxes (MAE = 0.75/frame)", "**247 / 238 / 238**", "**0 / 9**", "**1.000 / 0.964 / 0.981**"],
            ["Unseen-12 Moto / All", "Background-residual motorcycles & pooled unseen frames", "177 / 148 / 144 (All 424)", "4 / 33", "0.973 / 0.814 / 0.886 (All **0.943**)"],
            ["**Moving Crossings (4 Arms)**", "27/28 4W (96.4% [82.3,99.4]) + 30/32 MC (93.8% [79.9,98.3])", "**60 / 57 / 57**", "**0 / 3**", "**1.000 / 0.950 / 0.974**"],
        ],
        [1820, 3140, 1740, 900, 2000],
        ["left", "left", "center", "center", "center"]
    )

    # ------------------------------------------------------------------
    # S2: Pre-Optimization 5-Case Sanity Check
    # ------------------------------------------------------------------
    add_p(doc, "S2. Pre-Optimization Five-Case Fitness Sanity Audit", bold=True, sz=21, before="70", after="40", keep_next=True)
    add_booktabs_table(
        doc, "Table S2",
        "Five canonical candidate timing plans verified on Morning cyclostationary MKJI capacity (L = 16.0 s, R = 5 CRN seeds 42\u201346, prepended 120 s warm-up + 275.0 s eval window, dt = 0.5 s).",
        ["Rank", "Case ID", "Candidate Plan [N, E, S, W] (s)", "C (s)", "W_avg (s)", "W_max (s)", "Q_avg (veh)", "Penalty", "Cost J_eq (s)"],
        [
            ["1 (OK)", "CASE-2", "EAST-Priority [13.0, 26.0, 10.0, 12.0]", "77.0", "23.10", "38.55", "24.89", "0.0", "**42.3742**"],
            ["2 (OK)", "CASE-1", "Real Existing [15.88, 41.32, 11.28, 30.62]", "115.1", "25.16", "46.16", "27.09", "0.0", "48.2376"],
            ["3 (OK)", "CASE-3", "Inverted SOUTH [12.0, 10.0, 48.0, 12.0]", "98.0", "87.87", "139.00", "94.25", "0.0", "157.3686"],
            ["4 (OK)", "CASE-4", "Under-Cycle [10.0, 10.0, 10.0, 10.0] (Infeas.)", "56.0", "58.46", "95.76", "62.84", "400.0", "506.3416"],
            ["5 (OK)", "CASE-5", "Bound Violation [5.0, 70.0, 5.0, 75.0] (Infeas.)", "171.0", "42.74", "143.49", "44.52", "18,750.0", "18,864.4912"],
        ],
        [680, 780, 2900, 600, 760, 780, 820, 860, 1020],
        ["center", "center", "left", "center", "center", "center", "center", "center", "center"]
    )

    # ------------------------------------------------------------------
    # S3: Equal-Compute 3,000-Sim Variance & Re-Ranking Ablation
    # ------------------------------------------------------------------
    add_p(doc, "S3. Equal-Compute Variance Control and Validation Re-Ranking Ablations", bold=True, sz=21, before="70", after="40", keep_next=True)
    s3_rows = []
    for lvl_key, lbl in [("medium", "Med"), ("hard", "Hard")]:
        for m in ["PSO", "ABC", "Hybrid_PSO_ABC"]:
            d = r1r5[lvl_key][m]
            s3_rows.append([
                f"{lbl}: {m.replace('_PSO_ABC', '')}",
                "R=1 (3,000) vs. R=5 (600)",
                f"{d['R1_oos100_mean']:.2f} \u00b1 {d['R1_oos100_sd']:.2f}",
                f"{d['R5_oos100_mean']:.2f} \u00b1 {d['R5_oos100_sd']:.2f}",
                f"**{d['oos_gain_R5_minus_R1']:+.2f} s**",
                "50\u201368% lower SD on Hard" if lvl_key == "hard" else "Lower dispersion & gap",
            ])
    for lvl_key, lbl in [("easy", "Easy"), ("medium", "Med"), ("hard", "Hard")]:
        for m in ["PSO", "DE", "Hybrid_PSO_ABC"]:
            c_b = ov["cells"][lvl_key][m]["R5_base_600"]
            c_rr = ov["cells"][lvl_key][m]["R5_rerank10x20"]
            c_15 = ov["cells"][lvl_key][m]["R15_200"]
            s3_rows.append([
                f"{lbl}: {m.replace('_PSO_ABC', '')}",
                "R=5+Top10 vs. R=15@200",
                f"Base {c_b['oos100_median']:.2f} ({c_b['oos100_iqr']:.2f})",
                f"**RR {c_rr['oos100_median']:.2f} ({c_rr['oos100_iqr']:.2f})**",
                f"R15 {c_15['oos100_median']:.2f} ({c_15['oos100_iqr']:.2f})",
                f"RR wins Web {c_rr['wins_vs_webster_of_50']}/50; {fmt_p_eq(c_rr['p_vs_R5_base'])}",
            ])
    add_booktabs_table(
        doc, "Table S3",
        "Complete equal-compute (3,000 simulator calls/run) ablation across R = 1, R = 5 Base, R = 5 + Top-10 Elite Validation Re-Ranking (20 validation seeds 4000\u20134019), and R = 15 @ 200 (100 unseen test seeds, N = 50 runs).",
        ["Regime & Solver", "Budget Split (3,000 sims)", "Baseline OOS [Mean\u00b1SD / Med(IQR)]", "Treatment OOS", "Delta / R=15 Med (IQR)", "Diagnostic Summary"],
        s3_rows,
        [1400, 1700, 1820, 1740, 1340, 1600],
        ["left", "center", "center", "center", "center", "left"]
    )

    # ------------------------------------------------------------------
    # S4: Local |dJ/dg| Margin Derivation + Multi-Margin TOST Robustness
    # ------------------------------------------------------------------
    add_p(doc, "S4. Local |dJ/dg| Quantization Sensitivity and Multi-Margin TOST Robustness", bold=True, sz=21, before="70", after="40", keep_next=True)
    s4_deriv = []
    for lvl_key, lbl in [("easy", "Easy"), ("medium", "Medium"), ("hard", "Hard")]:
        for obj_k, obj_l in [("equity_delay", "J_eq"), ("mean_wait_only", "W_avg")]:
            e = eq_m[lvl_key][obj_k]
            s4_deriv.append([
                f"{lbl} ({obj_l})",
                f"{e['reference_oos100_J']:.2f} s",
                f"{e['max_single_arm_0_5s_dJ_sec']:.2f} s ({e['max_single_arm_0_5s_pct']:.2f}%)",
                f"{e['joint_0_5s_corner_max_dJ_sec']:.2f} s (**{e['joint_0_5s_corner_max_pct']:.2f}%**)",
                f"\u00b1{e['derived_3pct_margin_sec']:.2f} s",
                f"\u00b1{e['derived_5pct_margin_sec']:.2f} s",
            ])
    add_booktabs_table(
        doc, "Table S4a",
        "Local finite-difference simulator sensitivity |dJ/dg| to +/-0.5 s green quantization over 100 test seeds grounding the simulator-derived +/-5% relative equivalence bound (with +/-3% tight sensitivity).",
        ["Regime (Objective)", "Ref Cost", "Max 1-Arm +/-0.5 s Shift", "Worst 4-Arm +/-0.5 s Shift", "+/-3% Equiv (s)", "+/-5% Primary (s)"],
        s4_deriv,
        [1680, 1140, 1880, 2060, 1380, 1460],
        ["left", "center", "center", "center", "center", "center"]
    )

    add_booktabs_table(
        doc, "Table S4b",
        "Multi-margin TOST robustness check across +/-3%, +/-5% (main paper primary simulator-derived threshold), and absolute +/-1.0/1.5/2.0 s bounds (N = 50 runs; p < 0.0001 truncated cleanly).",
        ["Regime & Mode: Pair (m)", "HL Shift (% Ref)", "p_Holm", "p_TOST (\u00b13%)", "p_TOST (\u00b15%)", "p_TOST (1.0/1.5/2.0 s)"],
        [
            ["Easy J_eq: Hybrid vs. PSO (m=6)", "+0.026 (+0.07%)", "0.5938", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["Easy J_eq: Hybrid vs. DE (m=6)", "\u22120.127 (\u22120.36%)", "0.5938", "**0.0011**", "**0.0008**", "**0.0011 / 0.0010 / 0.0008**"],
            ["Easy J_eq: Hybrid vs. Webster (m=4)", "+0.393 (+1.14%)", "0.2913", "0.0581", "**0.0043**", "0.060 / **0.008 / 0.002**"],
            ["Med J_eq: Hybrid vs. PSO / DE (m=6)", "+0.11% / \u22120.19%", "0.636", "**<0.0001 / 0.0006**", "**<0.0001 / <0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["Med J_eq: Hybrid vs. Webster (m=4)", "+0.788 (+2.05%)", "0.0892", "0.2543", "0.1075", "0.31 / 0.15 / 0.09"],
            ["Hard J_eq: Hybrid vs. PSO/ABC/DE (m=6)", "+0.04/+0.11/\u22120.11%", "1.000", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["Hard J_eq: Hybrid vs. Clamped Web (m=4)", "\u22122.777 (\u22124.90%)", "**<0.0001**", "1.0000", "0.3545", "1.0 / 1.0 / 1.0"],
            ["Hard J_eq: Hybrid vs. Webster-1D", "\u22120.387 (\u22120.71%)", "0.0663", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["Easy W_avg: Hybrid vs. Webster (m=4)", "+0.754 (+4.29%)", "**<0.0001**", "0.9986", "0.1093", "**0.003 / <0.0001 / <0.0001**"],
            ["Med W_avg: Hybrid vs. Webster (m=4)", "\u22120.211 (\u22121.11%)", "**0.0032**", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["Hard W_avg: Hybrid vs. Clamped Web (m=4)", "\u22121.605 (\u22126.17%)", "**<0.0001**", "1.0000", "0.9999", "1.0 / 0.97 / **<0.0001**"],
            ["Hard W_avg: Hybrid vs. Webster-1D", "+0.362 (+1.51%)", "**<0.0001**", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
        ],
        [2620, 1460, 940, 1140, 1140, 2300],
        ["left", "center", "center", "center", "center", "center"]
    )

    # ------------------------------------------------------------------
    # S5: Structural Parameter Sensitivity + Dual 2-D Regime Highlights
    # ------------------------------------------------------------------
    doc.add_page_break()
    add_p(doc, "S5. Structural Parameter Sensitivity and Dual 2-D Operating Regime Cells", bold=True, sz=21, before="40", after="40", keep_next=True)
    gap_d = cal["saturation_gap_threshold_sensitivity"]
    s5_rows = []
    for gk in ["1.5s", "1.8s", "2.0s", "2.5s"]:
        g = gap_d[gk]
        s5_rows.append([
            f"Sat Headway Gap <= {gk}",
            f"F_calib = {g['fitted_F_calib_morning']:.4f}",
            f"Morn {g['morning_in_sample_MAPE_pct']:.2f}%",
            f"Mid EAST {g['blind_midday_EAST_err_pct']:.2f}%",
            f"Mid EW {g['blind_midday_MAPE_pct']:.2f}%",
            "1.8 s is conservative default",
        ])
    s5_rows.extend([
        ["Session EAST LTOR (28.5% / 21.7%)", "vs. Pooled 25.4%", "Morn Q: 10.34", "Mid Q: 11.50", "Pooled: 11.19 / 10.53", "Minor directional shift"],
        ["G_min (Hard, 50 OOS seeds)", "7.0 s / 15.0 s", "Web 57.94 / 61.47", "PSO 51.69 / 60.87", "Hyb 50.70 / 62.21", "G_min=7 active; G_min=15 tied"],
        ["Arrival Mode (Med / Hard)", "Uniform vs. Cyclo", "Web 38.8/37.4 | 59.0/55.8", "PSO 39.8/39.9 | 55.0/52.5", "Hyb 39.8/40.4 | 54.6/52.5", "Rankings invariant to waveform"],
        ["sat_scale (Hard, \u00b120%)", "0.80x / 1.25x", "Web 80.50 / 42.55", "PSO 76.03 / 41.40", "ABC 75.73 / 40.52", "Qualitative ranking robust"],
        ["lost_time L (Medium)", "12 s / 24 s", "Web 35.31 / 47.51", "PSO 36.40 / 46.21", "Hyb 36.62 / 45.68", "High L favors swarm search"],
        ["2-D Unclamped (Y=0.776, L=12)", "C_raw = 102.9 s", "J: 50.45 | W: 21.70", "J: 48.84 | W: 21.96", "\u0394J=+1.61 | \u0394W=\u22120.26", "Equity shift only; Web leads W"],
        ["2-D Clamped (Y=0.776, L=16*)", "C_raw = 129.8 s", "J: 55.76 | W: 25.70", "J: 53.11 | W: 24.16", "\u0394J=+2.64 | \u0394W=+1.54", "Cycle cap shifts both J and W"],
        ["2-D Clamped (Y=0.661, L=24*)", "C_raw = 121.1 s", "J: 56.71 | W: 24.82", "J: 51.85 | W: 22.32", "\u0394J=+4.86 | \u0394W=+2.49", "Largest clamped gap (p<0.0001)"],
    ])
    add_booktabs_table(
        doc, "Table S5",
        "Calibration threshold sensitivity, 40-cell parametric sweeps (50 OOS seeds), and dual 2-D (Y, L) operating regime highlights (N = 20 runs/cell, Delta = Clamped Webster - PSO).",
        ["Parameter / Regime Cell", "Setting", "Ref / Web Clamp", "PSO OOS / Mid E", "ABC / Hyb / Delta", "Key Finding"],
        s5_rows,
        [2080, 1260, 1520, 1440, 1560, 1740],
        ["left", "center", "center", "center", "center", "left"]
    )

    # ------------------------------------------------------------------
    # S6: Full Verification Suite (Webster-1D, Nelder-Mead, Pareto, 1800 s)
    # ------------------------------------------------------------------
    add_p(
        doc,
        "S6. Complete Webster-1D, Nelder\u2013Mead, Multi-Weight Pareto, Per-Approach Splits, and 1,800 s Steady-State Verification",
        bold=True, sz=21, before="70", after="40", keep_next=True
    )

    # Table S6a: Webster-1D and Nelder-Mead across all 3 levels x 2 objectives
    s6a_rows = []
    for lvl_k, lbl in [("easy", "Easy"), ("medium", "Med"), ("hard", "Hard")]:
        for obj_k, obj_l in [("equity_delay", "J_eq"), ("mean_wait_only", "W_avg")]:
            w1d = v8["exp1_webster_1d"][lvl_k][obj_k]
            nm_w = v8["exp2_nelder_mead"][lvl_k][obj_k]["NelderMead_WebWarm"]
            nm_c = v8["exp2_nelder_mead"][lvl_k][obj_k]["NelderMead_Cold"]
            vs_hyb = w1d["vs_metaheuristics_50runs"]["Hybrid_PSO_ABC"]
            nm_vs_pso = nm_w["vs_baselines"]["PSO"]
            s6a_rows.append([
                f"{lbl} ({obj_l})",
                f"Webster-1D (C*={w1d['best_cycle_sec']:.0f}\u00a0s)",
                f"**{w1d['oos_mean_J']:.2f} \u00b1 {w1d['oos_sd_J']:.2f}**",
                f"{w1d['oos_median_J']:.2f}",
                f"{w1d['oos_mean_W']:.2f} / {w1d['oos_mean_W_max']:.2f}",
                f"vs Hyb: HL {vs_hyb['hl_pct']:+.2f}% (Hyb wins {vs_hyb['meta_wins_of_50']}/50; {fmt_p_labeled('p_T', vs_hyb['p_tost_rel5'])})",
            ])
            s6a_rows.append([
                f"{lbl} ({obj_l})",
                f"NM Web-Warm (C={nm_w['mean_cycle_sec']:.1f}\u00a0s)",
                f"{nm_w['oos_mean_J']:.2f} \u00b1 {nm_w['oos_sd_J']:.2f}",
                f"{nm_w['oos_median_J']:.2f} ({nm_w['oos_iqr_J']:.2f})",
                f"{nm_w['oos_mean_W']:.2f} / {nm_w['oos_mean_W_max']:.2f}",
                f"vs PSO: HL {nm_vs_pso['hl_pct']:+.2f}% ({fmt_p_labeled('p', nm_vs_pso['p_wilcoxon'])}, {fmt_p_labeled('p_T', nm_vs_pso['p_tost_rel5'])})",
            ])
            s6a_rows.append([
                f"{lbl} ({obj_l})",
                f"NM Cold-Start (C={nm_c['mean_cycle_sec']:.1f}\u00a0s)",
                f"{nm_c['oos_mean_J']:.2f} \u00b1 {nm_c['oos_sd_J']:.2f}",
                f"{nm_c['oos_median_J']:.2f} ({nm_c['oos_iqr_J']:.2f})",
                f"{nm_c['oos_mean_W']:.2f} / {nm_c['oos_mean_W_max']:.2f}",
                f"vs PSO: HL {nm_c['vs_baselines']['PSO']['hl_pct']:+.2f}% (NM wins {nm_c['vs_baselines']['PSO']['nm_wins_of_50']}/50)",
            ])
    add_booktabs_table(
        doc, "Table S6a",
        "Complete Webster-1D (ranked on 50 validation seeds 4000\u20134049) and 4-D Nelder\u2013Mead (N = 50 runs, equal 600 CRN5 = 3,000 sims/run) evaluated on 100 unseen test seeds (5000\u20135099; p_T = +/-5% TOST p-value).",
        ["Regime", "Solver / Cycle", "OOS Mean \u00b1 SD", "OOS Med (IQR)", "W_avg / W_max (s)", "Paired Comparison vs. Metaheuristics"],
        s6a_rows,
        [1060, 1940, 1300, 1220, 1340, 2740],
        ["center", "left", "center", "center", "center", "left"],
        cell_sz=15
    )

    # Table S6b: Hard alpha_eq Pareto Sweep + Hard Per-Approach Green & Non-Green Timing Splits
    doc.add_page_break()
    s6b_rows = []
    # Part A: Complete 5-weight Pareto sweep
    p_pts = v8["exp3_alpha_pareto_hard"]["points"]
    for ak in ["0.00", "0.25", "0.50", "1.00", "2.00"]:
        w1 = p_pts[ak]["Webster_1D"]
        pr = p_pts[ak]["PSO_ReRank"]
        nm = p_pts[ak]["NelderMead_WebWarm"]
        s6b_rows.append([
            f"Pareto \u03b1={ak}: Webster-1D",
            f"[{w1['best_x'][0]:.1f}, {w1['best_x'][1]:.1f}, {w1['best_x'][2]:.1f}, {w1['best_x'][3]:.1f}]",
            f"{w1['best_cycle_sec']:.1f}",
            f"{w1['oos_mean_W']:.2f} / {w1['oos_mean_W_max']:.2f}",
            f"{w1['oos_mean_J']:.2f}",
            f"{w1['best_cycle_sec'] - min(w1['best_x']):.1f} s",
        ])
        s6b_rows.append([
            f"Pareto \u03b1={ak}: PSO-RR / NM-Warm",
            f"PSO [{pr['rep_median_x'][0]:.1f}, {pr['rep_median_x'][1]:.1f}, {pr['rep_median_x'][2]:.1f}, {pr['rep_median_x'][3]:.1f}]",
            f"{pr['mean_cycle_sec']:.1f} / {nm['mean_cycle_sec']:.1f}",
            f"{pr['oos_mean_W']:.2f}/{pr['oos_mean_W_max']:.2f} | {nm['oos_mean_W']:.2f}/{nm['oos_mean_W_max']:.2f}",
            f"{pr['oos_mean_J']:.2f} / {nm['oos_mean_J']:.2f}",
            f"{pr['mean_cycle_sec'] - 10.0:.1f} / {nm['mean_cycle_sec'] - 10.0:.1f} s",
        ])
    # Part B: Hard Per-Approach Splits across canonical solvers (275 s)
    w1_j = v8["exp1_webster_1d"]["hard"]["equity_delay"]
    w1_w = v8["exp1_webster_1d"]["hard"]["mean_wait_only"]
    split_specs = [
        ("Hard Split: RealExisting (Field)", [15.88, 41.32, 11.28, 30.62], 115.1, "38.78 / 56.89", "67.22"),
        ("Hard Split: Clamped Webster", [11.1, 59.8, 10.0, 23.1], 120.0, "25.99 / 61.46", "56.72"),
        ("Hard Split: Val\u2192Test 4-D Grid", [10.0, 41.0, 10.0, 19.0], 96.0, "27.50 / 49.98", "52.49"),
        ("Hard Split: PSO (J_eq / W_avg)", list(hard_jeq_csv["PSO"][:4]), hard_jeq_csv["PSO"][4], f"{hard_jeq_csv['PSO'][6]:.2f} / {hard_jeq_csv['PSO'][7]:.2f}", f"{hard_jeq_csv['PSO'][5]:.2f} (W:{hard_wavg_csv['PSO'][6]:.2f})"),
        ("Hard Split: ABC (J_eq / W_avg)", list(hard_jeq_csv["ABC"][:4]), hard_jeq_csv["ABC"][4], f"{hard_jeq_csv['ABC'][6]:.2f} / {hard_jeq_csv['ABC'][7]:.2f}", f"{hard_jeq_csv['ABC'][5]:.2f} (W:{hard_wavg_csv['ABC'][6]:.2f})"),
        ("Hard Split: Hybrid (J_eq / W_avg)", list(hard_jeq_csv["Hybrid_PSO_ABC"][:4]), hard_jeq_csv["Hybrid_PSO_ABC"][4], f"{hard_jeq_csv['Hybrid_PSO_ABC'][6]:.2f} / {hard_jeq_csv['Hybrid_PSO_ABC'][7]:.2f}", f"{hard_jeq_csv['Hybrid_PSO_ABC'][5]:.2f} (W:{hard_wavg_csv['Hybrid_PSO_ABC'][6]:.2f})"),
        ("Hard Split: Webster-1D (W_avg)", w1_w["best_x"], w1_w["best_cycle_sec"], f"**{w1_w['oos_mean_W']:.2f} / {w1_w['oos_mean_W_max']:.2f}**", f"W_avg **24.02**"),
        ("Hard Split: Webster-1D (1,800 s)", v8["exp4_long_horizon_1800s"]["direct_1800s_opt"]["hard"]["equity_delay"]["Webster_1D_1800s"]["best_x"], 114.0, "28.12 / 63.01", "59.63 (1,800 s)"),
    ]
    for name, gv, cyc, w_str, j_str in split_specs:
        s6b_rows.append([
            name,
            f"[{gv[0]:.1f}, {gv[1]:.1f}, {gv[2]:.1f}, {gv[3]:.1f}]",
            f"{cyc:.1f}",
            w_str,
            j_str,
            f"{cyc - min(gv):.1f} s",
        ])
    add_booktabs_table(
        doc, "Table S6b",
        "Complete Hard-regime (C <= 120 s) five-weight alpha_eq Pareto sweep (N = 30 runs for PSO-RR and NM-Warm, 100 test seeds) and representative per-approach green allocations [g_N, g_E, g_S, g_W] with maximum non-green red spans (C - min g_d).",
        ["Policy / Solver", "Green Splits [N, E, S, W] (s)", "Cycle C (s)", "W_avg / W_max (s)", "Objective J (s)", "Max Non-Green"],
        s6b_rows,
        [2180, 1960, 1060, 1980, 1280, 1140],
        ["left", "center", "center", "center", "center", "center"],
        cell_sz=15
    )

    # Table S6c: Full 1,800 s Steady-State Horizon Verification (Transfer + Direct Opt)
    e4 = v8["exp4_long_horizon_1800s"]
    s6c_rows = []
    tr_keys = [
        ("easy", "Easy", [
            ("RealExisting", "RealExisting (Field)"),
            ("Webster_Clamped", "Webster (Analytical)"),
            ("Webster_1D_275s_Jeq", "Webster-1D (275 s J_eq)"),
            ("ValTest_Grid_275s", "Val\u2192Test Grid (275 s)"),
            ("PSO_275s_MeanPlan", "PSO Mean Plan (275 s)"),
            ("Hybrid_275s_MeanPlan", "Hybrid Mean Plan (275 s)"),
            ("NM_WebWarm_275s_Jeq", "NM Web-Warm (275 s)"),
        ]),
        ("medium", "Med", [
            ("RealExisting", "RealExisting (Field)"),
            ("Webster_Clamped", "Webster (Analytical)"),
            ("Webster_1D_275s_Jeq", "Webster-1D (275 s J_eq)"),
            ("ValTest_Grid_275s", "Val\u2192Test Grid (275 s)"),
            ("PSO_275s_MeanPlan", "PSO Mean Plan (275 s)"),
            ("Hybrid_275s_MeanPlan", "Hybrid Mean Plan (275 s)"),
        ]),
        ("hard", "Hard", [
            ("RealExisting", "RealExisting (Field)"),
            ("Webster_Clamped", "Clamped Webster (120 s)"),
            ("Webster_1D_275s_Jeq", "Webster-1D (275 s J_eq)"),
            ("Webster_1D_275s_Wavg", "Webster-1D (275 s W_avg)"),
            ("ValTest_Grid_275s", "Val\u2192Test Grid (275 s)"),
            ("PSO_275s_MeanPlan", "PSO Mean Plan (275 s)"),
            ("Hybrid_275s_MeanPlan", "Hybrid Mean Plan (275 s)"),
            ("NM_WebWarm_275s_Jeq", "NM Web-Warm (275 s J_eq)"),
            ("NM_WebWarm_275s_Wavg", "NM Web-Warm (275 s W_avg)"),
            ("ABC_275s_Wavg", "ABC Plan (275 s W_avg)"),
        ]),
    ]
    for lk, lbl, items in tr_keys:
        for pk, pname in items:
            d = e4["cross_horizon_transfer"][lk][pk]
            s6c_rows.append([
                f"{lbl} Transfer",
                pname,
                f"{d['cycle_sec']:.1f}",
                f"{d['oos1800_J_eq']:.2f} \u00b1 {d['oos1800_sd_J']:.2f}",
                f"{d['oos1800_W_avg']:.2f}",
                f"{d['oos1800_W_max']:.2f}",
            ])
    # Direct 1,800 s Optimization (Medium & Hard x {J_eq, W_avg})
    for lk, lbl in [("medium", "Med"), ("hard", "Hard")]:
        for ok, ol in [("equity_delay", "J_eq"), ("mean_wait_only", "W_avg")]:
            blk = e4["direct_1800s_opt"][lk][ok]
            for mk, mname in [
                ("Webster_1D_1800s", "Webster-1D (Direct 1,800 s)"),
                ("NelderMead_WebWarm_1800s", "NM Web-Warm (Direct 1,800 s, N=20)"),
                ("PSO_1800s", "PSO (Direct 1,800 s, N=20)"),
                ("Hybrid_1800s", "Hybrid PSO\u2013ABC (Direct 1,800 s, N=20)"),
            ]:
                d = blk[mk]
                cyc = d.get("best_cycle_sec", d.get("mean_cycle_sec"))
                bold_wrap = "**" if mk == "Webster_1D_1800s" else ""
                s6c_rows.append([
                    f"{lbl} Direct ({ol})",
                    f"{bold_wrap}{mname}{bold_wrap}",
                    f"{cyc:.1f}",
                    f"{bold_wrap}{d['oos_mean_J']:.2f} \u00b1 {d['oos_sd_J']:.2f}{bold_wrap}",
                    f"{d['oos_mean_W']:.2f}",
                    f"{d['oos_mean_W_max']:.2f}",
                ])
    add_booktabs_table(
        doc, "Table S6c",
        "Long steady-state horizon verification (T = 1,800 s + 300 s prepended warm-up, dt = 0.5 s, 50 unseen test seeds 6000\u20136049): cross-horizon transfer of 275 s plans (Easy/Med/Hard) and direct 1,800 s optimization (Med/Hard, N = 20 runs).",
        ["Mode / Regime", "Evaluated Plan / Direct 1,800 s Solver", "Cycle C (s)", "1,800 s OOS Mean \u00b1 SD", "W_avg (s)", "W_max (s)"],
        s6c_rows,
        [1500, 2940, 1020, 1820, 1140, 1180],
        ["center", "left", "center", "center", "center", "center"],
        cell_sz=15
    )

    # ------------------------------------------------------------------
    # S7: Algorithm S1
    # ------------------------------------------------------------------
    add_p(doc, "S7. Matched-Coefficient Hybrid PSO\u2013ABC Pseudocode", bold=True, sz=21, before="80", after="40", keep_next=True)
    add_algo_box(doc, "Algorithm S1: Matched-Coefficient Interleaved Hybrid PSO\u2013ABC (Active Scout Threshold = 4, R = 5 CRN)", [
        "Input:  R=5 CRN evaluator (120s warm-up + 275s eval, dt=0.5s), N=30, E_max=600 (3,000 sims), w=0.7298, c1=c2=1.49618",
        "        Bounds [G_min, G_max]^4, elite_ratio=0.50, stag_lim=4, ablation flags enable_bee, enable_scout",
        "Output: Feasible optimal timing plan gbest = [g_N, g_E, g_S, g_W] and objective value",
        "01: Sample N positions uniformly in [G_min, G_max]^4, velocities in [-10, 10]^4; evaluate (evals = N)",
        "02: while evals < E_max do",
        "03:   Phase 1 (PSO Momentum, <= 30 evals): update x_i, v_i via Eq. (11); clamp to [G_min, G_max] & 0.1 s",
        "04:   Evaluate R=5 CRN objective; update feasibility-first pbest_i, gbest, and stagnation counter stag_i",
        "05:   if enable_bee: Phase 2 (Elite ABC Refinement, <= 15 evals): sort ascending, refine Top-50% elites",
        "06:     for each elite i: perturb single coord j via Eq. (12); accept if strictly improved or feasible",
        "07:   if enable_scout and max_i(stag_i) >= 4: Phase 3 (Scout Reset, 1 eval): re-sample most stagnant agent",
        "08: return gbest, score(gbest)",
    ])

    # ------------------------------------------------------------------
    # S8: Figures S1, S2, S3
    # ------------------------------------------------------------------
    add_p(doc, "S8. Supporting Pipeline, Field Observation, and Hard-Split Figures", bold=True, sz=21, before="70", after="40", keep_next=True)
    add_figure(
        doc, "Fig. S1", FIG_DIR / "fig1_research_framework.png",
        "Seven-stage research workflow linking 4K nadir UAV tracking, three-tier CV auditing, Morning-to-Midday MKJI 1997 "
        "calibration, dual-objective R = 5 CRN benchmarking (including Webster-1D and Nelder\u2013Mead), simulator-derived +/-5% "
        "TOST equivalence, multi-weight alpha_eq Pareto analysis, and 1,800 s steady-state verification.",
        width_in=6.50
    )
    doc.add_page_break()
    add_figure(
        doc, "Fig. S2", FIG_DIR / "fig3_signal_phase_and_volume.png",
        "Field stop-line discharge waves establishing the rigid EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH phase order "
        "inside median C = 115.1 s (eight intervals: 111.29\u2013116.44 s), alongside observed Midday/Morning volumes "
        "and the synthetic 1.35x Hard stress regime.",
        width_in=6.50
    )
    add_figure(
        doc, "Fig. S3", FIG_DIR / "fig8_domain_impact_and_red_time.png",
        "Domain delay impact and non-green wait spans: (a) 100-seed out-of-sample mean vehicle delay W_avg across "
        "Easy, Medium, and Hard regimes (L = 16 s); (b) per-approach non-green wait spans under Hard stress "
        "comparing deployed field timing (115.1 s), Clamped Webster (120.0 s), and Hybrid PSO\u2013ABC (101.4 s).",
        width_in=6.50
    )

    doc.save(str(OUT_DOCX))
    print(f"[SUCCESS] Supplementary Material v8 saved to: {OUT_DOCX}")


if __name__ == "__main__":
    main()
