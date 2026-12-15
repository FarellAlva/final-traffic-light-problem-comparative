"""
generate_supplementary_v9.py
Generates the companion Supplementary Material (DOCX) for the JUTI v9 manuscript:
  "Analytical Webster timing versus bio-inspired metaheuristics for
   mixed-traffic signal optimization: A UAV-based comparative study"

Contains:
  - Table S1: Workstation & Complete Dev-12 vs. Unseen-12 CV Audit (427/424 GT + 60 moving crossings)
  - Table S2: Pre-Optimization Five-Case Fitness Sanity Audit
  - Table S3: Equal-Compute (3,000 Simulator Calls/Run) Variance & Validation Re-Ranking Ablations
  - Table S4a & S4b: Local |dJ/dg| Quantization Sensitivity & Multi-Margin TOST Robustness
  - Table S5: Structural Parameter Sensitivity & Dual 2-D (Y, L) Operating Regime Highlights
  - Table S6a, S6b & S6c: Full Webster-1D & Nelder-Mead, Hard alpha_eq Pareto Sweep (N = 30, 95% CIs & Paired Tests)
              + Per-Approach Splits, and Complete T = 1,800 s Verification (RealExisting, 275 s Transfer,
              Compressed 240x2 [0.86M eval-s] & Expanded 600x2 [2.16M eval-s] Budget Sensitivity + Paired TOST)
  - Table S7a & S7b: Complete Unmerged 275 s Benchmark Archive (all 12 J_eq solvers & 9 W_avg solvers, SD_seed vs SD_run)
  - Algorithm S1: Matched-Coefficient Interleaved Hybrid PSO-ABC Pseudocode
  - Figs. S1–S3: Pipeline, Field Discharge Waves, and Domain Delay / Non-Green Wait Spans
"""

import csv
import json
import re
import statistics
from pathlib import Path
import numpy as np
from lxml import etree
from docx import Document
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
FIG_DIR = BASE / "paper_juti" / "figures"
OUT_DOCX = BASE / "paper_juti" / "Supplementary_Material_JUTI_v9.docx"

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


def add_p(doc, text, bold=False, italic=False, sz=20, align="both", before="40", after="75", keep_next=False):
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pPr.append(w_el("spacing", before=before, after=after, line="250", lineRule="auto"))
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
    pPr.append(w_el("spacing", before="120", after="50", line="235", lineRule="auto"))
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
    for side, wv in (("top", "30"), ("left", "52"), ("bottom", "30"), ("right", "52")):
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
        pp.append(w_el("spacing", after="0", line="220", lineRule="auto"))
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
    add_p(doc, "", before="0", after="50", sz=8)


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
    add_p(doc, "", before="0", after="70", sz=8)


def add_figure(doc, label, img_path, caption, width_in=6.45):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pPr = p_img._p.get_or_add_pPr()
    pPr.append(w_el("keepNext"))
    pPr.append(w_el("spacing", before="85", after="35"))
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    pcap = doc.add_paragraph()
    pPr_c = pcap._p.get_or_add_pPr()
    pPr_c.append(w_el("spacing", before="20", after="100", line="230", lineRule="auto"))
    pPr_c.append(w_el("jc", val="center"))
    pcap._p.append(make_run(f"{label}. ", bold=True, sz_halfpt=17))
    pcap._p.append(make_run(caption, sz_halfpt=17))


def fmt_p_labeled(label, val):
    if val is None:
        return f"{label}=\u2014"
    v = float(val)
    if v < 0.0001:
        return f"{label}<0.0001"
    return f"{label}={v:.4f}"


def fmt_p_eq(val):
    return fmt_p_labeled("p", val)


def load_full_csv_table(csv_path, method_order, label_map, det_methods):
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    out = []
    for lvl, l_lbl in [("easy", "Easy"), ("medium", "Med"), ("hard", "Hard")]:
        by_m = {}
        for r in rows:
            if r["complexity"] == lvl:
                by_m.setdefault(r["method"], []).append(r)
        for m in method_order:
            if m not in by_m:
                continue
            if lvl != "hard" and m == "Webster_Unclamped":
                continue
            rs = by_m[m]
            tr = np.array([float(x["best_cost"]) for x in rs])
            oo = np.array([float(x["oos_mean_J"]) for x in rs])
            sd_seed = float(np.mean([float(x["oos_sd_J"]) for x in rs]))
            w = float(np.mean([float(x["oos_mean_W"]) for x in rs]))
            wm = float(np.mean([float(x["oos_mean_max_arm_W"]) for x in rs]))
            c = float(np.mean([float(x["cycle_time"]) for x in rs]))
            q25, q50, q75 = np.percentile(oo, [25, 50, 75])
            if m in det_methods:
                sd_str = f"{oo.mean():.2f} \u00b1 {sd_seed:.2f} (s)"
                med_str = f"{q50:.2f}"
            else:
                sd_run = float(oo.std(ddof=1)) if len(oo) > 1 else 0.0
                sd_str = f"{oo.mean():.2f} \u00b1 {sd_run:.2f} (r)"
                med_str = f"{q50:.2f} ({q75 - q25:.2f})"
            tr_sd = float(tr.std(ddof=1)) if len(tr) > 1 else 0.0
            out.append([
                l_lbl,
                label_map.get(m, m),
                f"{tr.mean():.2f} \u00b1 {tr_sd:.2f}",
                sd_str,
                med_str,
                f"{w:.2f}",
                f"{wm:.2f}",
                f"{c:.1f}",
            ])
    return out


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
    v9 = json.loads((BASE / "results" / "v9_verification_experiments.json").read_text(encoding="utf-8"))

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
        sec.page_width = Inches(8.27)
        sec.page_height = Inches(11.69)
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)

    # Header Banner
    add_p(doc, "SUPPLEMENTARY MATERIAL", bold=True, sz=22, align="center", before="0", after="40")
    add_p(
        doc,
        "Comparative evaluation of analytical Webster timing, bio-inspired metaheuristics, "
        "and Hybrid PSO\u2013ABC for mixed-traffic signal control using UAV video",
        bold=True, sz=24, align="center", before="20", after="40"
    )
    add_p(
        doc,
        "Farell Alvaro Theriono*, Mickhael Niklas, Handri Santoso  \u2014  "
        "Department of Informatics Program, Universitas Pradita, Tangerang, Indonesia",
        italic=True, sz=18, align="center", before="0", after="110"
    )
    add_p(
        doc,
        "This companion document archives extended methodological audits, pre-optimization checks, "
        "equal-compute ablations, multi-margin equivalence matrices, parametric sensitivity sweeps, "
        "complete Webster-1D / Nelder\u2013Mead / alpha_eq Pareto (with 95% CIs & paired tests) / 1,800 s "
        "budget-sensitivity tables, the full unmerged 275 s solver tables (Tables S7a\u2013S7b), hybrid "
        "pseudocode (Algorithm S1), and supporting figures (Figs. S1\u2013S3).",
        sz=19, before="0", after="90"
    )

    # S1: Hardware + Full CV Breakdown
    add_p(doc, "S1. Computing Environment and Extended Three-Tier CV Audit", bold=True, sz=21, before="80", after="35", keep_next=True)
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

    # S2: Pre-Optimization 5-Case Sanity Check
    add_p(doc, "S2. Pre-Optimization Five-Case Fitness Sanity Audit", bold=True, sz=21, before="65", after="35", keep_next=True)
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

    # S3: Equal-Compute 3,000-Sim Variance & Re-Ranking Ablation
    add_p(doc, "S3. Equal-Compute Variance Control and Validation Re-Ranking Ablations", bold=True, sz=21, before="65", after="35", keep_next=True)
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

    # S4: Local |dJ/dg| Margin Derivation + Multi-Margin TOST Robustness
    add_p(doc, "S4. Local |dJ/dg| Quantization Sensitivity and Multi-Margin TOST Robustness", bold=True, sz=21, before="65", after="35", keep_next=True)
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
        "Multi-margin TOST robustness matrix across +/-3%, +/-5% (main paper primary simulator-derived threshold), and absolute +/-1.0/1.5/2.0 s bounds (N = 50 runs on 275 s; N = 20 runs on 1,800 s).",
        ["Horizon & Regime: Pair (m)", "HL Shift (% Ref)", "p_Holm / p", "p_TOST (\u00b13%)", "p_TOST (\u00b15%)", "p_TOST (1.0/1.5/2.0 s)"],
        [
            ["275 s Easy J_eq: Hybrid vs. PSO (m=6)", "+0.026 (+0.07%)", "0.5938", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["275 s Easy J_eq: Hybrid vs. DE (m=6)", "\u22120.127 (\u22120.36%)", "0.5938", "**0.0011**", "**0.0008**", "**0.0011 / 0.0010 / 0.0008**"],
            ["275 s Easy J_eq: Hybrid vs. ABC (m=6)", "\u22121.832 (\u22124.83%)", "**0.0055**", "0.9462", "0.4430", "0.94 / 0.77 / 0.34"],
            ["275 s Easy J_eq: Hybrid vs. Webster (m=4)", "+0.393 (+1.14%)", "0.2913", "0.0581", "**0.0043**", "0.060 / **0.008 / 0.002**"],
            ["275 s Med J_eq: Hybrid vs. PSO (m=6)", "+0.045 (+0.11%)", "0.6360", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["275 s Med J_eq: Hybrid vs. DE (m=6)", "\u22120.076 (\u22120.19%)", "0.6360", "**0.0006**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["275 s Med J_eq: Hybrid vs. Webster (m=4)", "+0.788 (+2.05%)", "0.0892", "0.2543", "0.1075", "0.31 / 0.15 / 0.09"],
            ["275 s Hard J_eq: Hybrid vs. PSO (m=6)", "+0.020 (+0.04%)", "1.0000", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["275 s Hard J_eq: Hybrid vs. ABC / DE", "+0.11% / \u22120.11%", "1.0000", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["275 s Hard J_eq: Hybrid vs. Clamped Web", "\u22122.777 (\u22124.90%)", "**<0.0001**", "1.0000", "0.3545", "1.0 / 1.0 / 1.0"],
            ["275 s Hard J_eq: Hybrid vs. Webster-1D", "\u22120.387 (\u22120.71%)", "0.0663", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["275 s Easy W_avg: Hybrid vs. Webster", "+0.754 (+4.29%)", "**<0.0001**", "0.9986", "0.1093", "**0.003 / <0.0001 / <0.0001**"],
            ["275 s Med W_avg: Hybrid vs. Webster", "\u22120.211 (\u22121.11%)", "**0.0032**", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["275 s Hard W_avg: Hybrid vs. Clamped Web", "\u22121.605 (\u22126.17%)", "**<0.0001**", "1.0000", "0.9999", "1.0 / 0.97 / **<0.0001**"],
            ["275 s Hard W_avg: Hybrid vs. Webster-1D", "+0.362 (+1.51%)", "**<0.0001**", "**<0.0001**", "**<0.0001**", "**<0.0001 / <0.0001 / <0.0001**"],
            ["1,800 s Hard J_eq (240\u00d72): Hyb vs. PSO", "+2.774 (+4.10%)", "**0.0484**", "\u2014", "0.4347", "\u2014 (gen-starved)"],
            ["1,800 s Hard J_eq (600\u00d72): Hyb vs. PSO", "+0.084 (+0.14%)", "0.7381", "\u2014", "**0.0028**", "\u2014 (equiv restored)"],
            ["1,800 s Hard W_avg (600\u00d72): Hyb vs. PSO", "+0.015 (+0.05%)", "0.6507", "\u2014", "**0.0004**", "\u2014 (equiv restored)"],
        ],
        [2720, 1460, 940, 1080, 1100, 2300],
        ["left", "center", "center", "center", "center", "center"],
        cell_sz=15
    )

    # S5: Structural Parameter Sensitivity + Dual 2-D Regime Highlights
    doc.add_page_break()
    add_p(doc, "S5. Structural Parameter Sensitivity and Dual 2-D Operating Regime Cells", bold=True, sz=21, before="40", after="35", keep_next=True)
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

    # S6: Full Webster-1D, Nelder-Mead, alpha_eq Pareto w/ 95% CIs & Paired Tests, 1,800 s Budget Sensitivity
    add_p(
        doc,
        "S6. Complete Webster-1D, Nelder\u2013Mead, Multi-Weight Pareto (95% CIs & Paired Tests), Splits, and 1,800 s Verification",
        bold=True, sz=21, before="65", after="35", keep_next=True
    )

    # Table S6a: Webster-1D and Nelder-Mead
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
                f"**{w1d['oos_mean_J']:.2f} \u00b1 {w1d['oos_sd_J']:.2f} (s)**",
                f"{w1d['oos_median_J']:.2f}",
                f"{w1d['oos_mean_W']:.2f} / {w1d['oos_mean_W_max']:.2f}",
                f"vs Hyb: HL {vs_hyb['hl_pct']:+.2f}% (Hyb wins {vs_hyb['meta_wins_of_50']}/50; {fmt_p_labeled('p_T', vs_hyb['p_tost_rel5'])})",
            ])
            s6a_rows.append([
                f"{lbl} ({obj_l})",
                f"NM Web-Warm (C={nm_w['mean_cycle_sec']:.1f}\u00a0s)",
                f"{nm_w['oos_mean_J']:.2f} \u00b1 {nm_w['oos_sd_J']:.2f} (r)",
                f"{nm_w['oos_median_J']:.2f} ({nm_w['oos_iqr_J']:.2f})",
                f"{nm_w['oos_mean_W']:.2f} / {nm_w['oos_mean_W_max']:.2f}",
                f"vs PSO: HL {nm_vs_pso['hl_pct']:+.2f}% ({fmt_p_labeled('p', nm_vs_pso['p_wilcoxon'])}, {fmt_p_labeled('p_T', nm_vs_pso['p_tost_rel5'])})",
            ])
            s6a_rows.append([
                f"{lbl} ({obj_l})",
                f"NM Cold-Start (C={nm_c['mean_cycle_sec']:.1f}\u00a0s)",
                f"{nm_c['oos_mean_J']:.2f} \u00b1 {nm_c['oos_sd_J']:.2f} (r)",
                f"{nm_c['oos_median_J']:.2f} ({nm_c['oos_iqr_J']:.2f})",
                f"{nm_c['oos_mean_W']:.2f} / {nm_c['oos_mean_W_max']:.2f}",
                f"vs PSO: HL {nm_c['vs_baselines']['PSO']['hl_pct']:+.2f}% (NM wins {nm_c['vs_baselines']['PSO']['nm_wins_of_50']}/50)",
            ])
    add_booktabs_table(
        doc, "Table S6a",
        "Complete Webster-1D (ranked on 50 val seeds; 3,050 sims Hard / 6,050 Easy-Med; (s) = SD_seed) and 4-D Nelder\u2013Mead (N = 50 runs, 600 CRN5 = 3,000 sims/run; (r) = SD_run) on 100 unseen test seeds.",
        ["Regime", "Solver / Cycle", "OOS Mean \u00b1 SD*", "OOS Med (IQR)", "W_avg / W_max (s)", "Paired Comparison vs. Metaheuristics"],
        s6a_rows,
        [1020, 1920, 1460, 1200, 1280, 2720],
        ["center", "left", "center", "center", "center", "left"],
        cell_sz=15
    )

    # Table S6b: Hard alpha_eq Pareto Sweep WITH 95% CIs & Paired Policy Tests + Hard Per-Approach Splits
    doc.add_page_break()
    p3 = v9["part3_alpha_pareto_ci_and_tests"]["points"]
    s6b_rows = []
    for ak in ["0.00", "0.25", "0.50", "1.00", "2.00"]:
        blk = p3[ak]
        w1, pr, nm, pt = blk["Webster_1D"], blk["PSO_ReRank"], blk["NelderMead_WebWarm"], blk["paired_tests"]
        s6b_rows.append([
            f"\u03b1={ak}: Webster-1D (C={w1['best_cycle_sec']:.0f}\u00a0s)",
            f"{w1['oos_mean_W']:.2f} [{w1['oos_ci95_W'][0]:.2f},{w1['oos_ci95_W'][1]:.2f}]",
            f"{w1['oos_mean_W_max']:.2f} [{w1['oos_ci95_W_max'][0]:.2f},{w1['oos_ci95_W_max'][1]:.2f}]",
            f"{w1['oos_mean_J']:.2f}",
            f"[{w1['x'][0]:.1f},{w1['x'][1]:.1f},{w1['x'][2]:.1f},{w1['x'][3]:.1f}]",
            "1-D proportional floor",
        ])
        pw = pt["PSO_RR_vs_Web1D_Wmax"]
        pn = pt["PSO_RR_vs_NM_Warm_Wmax"]
        s6b_rows.append([
            f"\u03b1={ak}: PSO-RR (C={pr['mean_cycle_sec']:.1f}\u00a0s)",
            f"{pr['oos_mean_W']:.2f} [{pr['oos_ci95_W'][0]:.2f},{pr['oos_ci95_W'][1]:.2f}]",
            f"**{pr['oos_mean_W_max']:.2f} [{pr['oos_ci95_W_max'][0]:.2f},{pr['oos_ci95_W_max'][1]:.2f}]**",
            f"{pr['oos_mean_J']:.2f}",
            f"[{pr['rep_median_x'][0]:.1f},{pr['rep_median_x'][1]:.1f},{pr['rep_median_x'][2]:.1f},{pr['rep_median_x'][3]:.1f}]",
            f"vsW1 \u0394Wm {pw['hl_shift']:+.2f}s ({fmt_p_eq(pw['p_wilcoxon'])}); vsNM {fmt_p_eq(pn['p_wilcoxon'])}",
        ])
        nw = pt["NM_Warm_vs_Web1D_Wmax"]
        s6b_rows.append([
            f"\u03b1={ak}: NM-Warm (C={nm['mean_cycle_sec']:.1f}\u00a0s)",
            f"{nm['oos_mean_W']:.2f} [{nm['oos_ci95_W'][0]:.2f},{nm['oos_ci95_W'][1]:.2f}]",
            f"{nm['oos_mean_W_max']:.2f} [{nm['oos_ci95_W_max'][0]:.2f},{nm['oos_ci95_W_max'][1]:.2f}]",
            f"{nm['oos_mean_J']:.2f}",
            f"[{nm['rep_median_x'][0]:.1f},{nm['rep_median_x'][1]:.1f},{nm['rep_median_x'][2]:.1f},{nm['rep_median_x'][3]:.1f}]",
            f"vsW1 \u0394Wm {nw['hl_shift']:+.2f}s ({fmt_p_eq(nw['p_wilcoxon'])})",
        ])
    # Per-Approach Hard Splits Summary
    split_specs = [
        ("Hard Split: RealExisting (115.1\u00a0s)", "38.78", "56.89", "67.22", "[15.9,41.3,11.3,30.6]", "Max non-green 103.8 s"),
        ("Hard Split: Clamped Webster (120\u00a0s)", "25.99", "61.46", "56.72", "[11.1,59.8,10.0,23.1]", "Max non-green 110.0 s"),
        ("Hard Split: Val\u2192Test Grid (96\u00a0s)", "27.50", "49.98", "52.49", "[10.0,41.0,10.0,19.0]", "Max non-green 86.0 s"),
        ("Hard Split: PSO J_eq (101.0\u00a0s)", f"{hard_jeq_csv['PSO'][6]:.2f}", f"{hard_jeq_csv['PSO'][7]:.2f}", f"{hard_jeq_csv['PSO'][5]:.2f}", f"[{hard_jeq_csv['PSO'][0]:.1f},{hard_jeq_csv['PSO'][1]:.1f},{hard_jeq_csv['PSO'][2]:.1f},{hard_jeq_csv['PSO'][3]:.1f}]", f"Max non-green {hard_jeq_csv['PSO'][4]-min(hard_jeq_csv['PSO'][:4]):.1f} s"),
        ("Hard Split: Hybrid J_eq (101.4\u00a0s)", f"{hard_jeq_csv['Hybrid_PSO_ABC'][6]:.2f}", f"{hard_jeq_csv['Hybrid_PSO_ABC'][7]:.2f}", f"{hard_jeq_csv['Hybrid_PSO_ABC'][5]:.2f}", f"[{hard_jeq_csv['Hybrid_PSO_ABC'][0]:.1f},{hard_jeq_csv['Hybrid_PSO_ABC'][1]:.1f},{hard_jeq_csv['Hybrid_PSO_ABC'][2]:.1f},{hard_jeq_csv['Hybrid_PSO_ABC'][3]:.1f}]", f"Max non-green {hard_jeq_csv['Hybrid_PSO_ABC'][4]-min(hard_jeq_csv['Hybrid_PSO_ABC'][:4]):.1f} s"),
        ("Hard Split: Web-1D 1,800s (114\u00a0s)", "28.12", "63.01", "59.63", "[10.4,56.0,10.0,21.6]", "Max non-green 104.0 s"),
    ]
    for r in split_specs:
        s6b_rows.append(list(r))
    add_booktabs_table(
        doc, "Table S6b",
        "Complete Hard-regime (C <= 120 s) five-weight alpha_eq Pareto sweep with 95% bootstrap CIs and paired policy Wilcoxon tests (N = 30 runs for PSO-RR and NM-Warm; 100 test seeds), plus representative Hard green splits [g_N, g_E, g_S, g_W].",
        ["Policy / Solver", "W_avg [95% CI]", "W_max [95% CI]", "J (s)", "Splits [N,E,S,W]", "Paired Test / Non-Green"],
        s6b_rows,
        [1920, 1520, 1560, 740, 1480, 2380],
        ["left", "center", "center", "center", "center", "left"],
        cell_sz=14
    )

    # Table S6c: Full 1,800 s Verification (RealExisting + Transfer + Direct 240x2 + Direct 600x2 + Paired TOST)
    doc.add_page_break()
    e4 = v8["exp4_long_horizon_1800s"]
    p1 = v9["part1_real_existing_1800s"]
    p2 = v9["part2_hard_1800s_600eval_sensitivity"]
    s6c_rows = []
    # Part 1: RealExisting paired audit at 1,800 s
    for lk, lbl in [("easy", "Easy"), ("medium", "Med"), ("hard", "Hard")]:
        re_d = p1[lk]["RealExisting"]
        wc_d = p1[lk]["Webster_Clamped"]
        w1_k = "Webster_1D_1800s" if "Webster_1D_1800s" in p1[lk] else "Webster_1D_275s_transfer"
        w1_d = p1[lk][w1_k]
        s6c_rows.append([
            f"{lbl} 1,800 s Field",
            "RealExisting (C=115.1\u00a0s)",
            f"{re_d['oos_mean_J']:.2f} \u00b1 {re_d['oos_sd_seed_J']:.2f} (s)",
            f"[{re_d['oos_ci95_J'][0]:.2f}, {re_d['oos_ci95_J'][1]:.2f}]",
            f"{re_d['oos_mean_W']:.2f} / {re_d['oos_mean_W_max']:.2f}",
            f"Web-1D {p1[lk]['pct_change_Web1D_vs_Real']:+.1f}% (p<0.0001); Clamp {p1[lk]['pct_change_ClampedWeb_vs_Real']:+.1f}%",
        ])
    # Part 2: Key Hard 275 s Transfers
    for pk, pname in [
        ("Webster_Clamped", "Clamped Webster (120\u00a0s)"),
        ("Webster_1D_275s_Jeq", "Webster-1D 275s J_eq (97\u00a0s)"),
        ("Webster_1D_275s_Wavg", "Webster-1D 275s W_avg (107\u00a0s)"),
        ("ValTest_Grid_275s", "Val\u2192Test Grid 275s (96\u00a0s)"),
        ("PSO_275s_MeanPlan", "PSO 275s Mean Plan (101\u00a0s)"),
        ("Hybrid_275s_MeanPlan", "Hybrid 275s Mean Plan (101.4\u00a0s)"),
        ("NM_WebWarm_275s_Wavg", "NM Web-Warm 275s W_avg (107.1\u00a0s)"),
    ]:
        d = e4["cross_horizon_transfer"]["hard"][pk]
        s6c_rows.append([
            "Hard Transfer",
            pname,
            f"{d['oos1800_J_eq']:.2f} \u00b1 {d['oos1800_sd_J']:.2f} (s)",
            "\u2014",
            f"{d['oos1800_W_avg']:.2f} / {d['oos1800_W_max']:.2f}",
            "275 s short-cycle transfer test",
        ])
    # Part 3: Compressed 240x2 (0.86M eval-s) on Medium & Hard
    for lk, lbl in [("medium", "Med"), ("hard", "Hard")]:
        for ok, ol in [("equity_delay", "J_eq"), ("mean_wait_only", "W_avg")]:
            blk = e4["direct_1800s_opt"][lk][ok]
            hp = blk["Hybrid_vs_PSO_1800s"]
            for mk, mname, tag in [
                ("Webster_1D_1800s", "Webster-1D (610/1,210 sims)", "(s)"),
                ("NelderMead_WebWarm_1800s", "NM Web-Warm (240\u00d72, N=20)", "(r)"),
                ("PSO_1800s", "PSO (240\u00d72, N=20)", "(r)"),
                ("Hybrid_1800s", "Hybrid (240\u00d72, N=20)", "(r)"),
            ]:
                d = blk[mk]
                note = f"Hyb vs PSO HL {hp['hl_shift']:+.2f}s ({fmt_p_eq(hp['p_wilcoxon'])}, {fmt_p_labeled('p_T', hp['p_tost_rel5'])})" if mk == "Hybrid_1800s" else f"C = {d.get('best_cycle_sec', d.get('mean_cycle_sec')):.1f} s"
                s6c_rows.append([
                    f"{lbl} 240\u00d72 ({ol})",
                    mname,
                    f"{d['oos_mean_J']:.2f} \u00b1 {d['oos_sd_J']:.2f} {tag}",
                    "\u2014",
                    f"{d['oos_mean_W']:.2f} / {d['oos_mean_W_max']:.2f}",
                    note,
                ])
    # Part 4: Expanded 600x2 (2.16M eval-s) Budget Sensitivity on Hard
    for ok, ol in [("equity_delay", "J_eq"), ("mean_wait_only", "W_avg")]:
        blk = p2[ok]
        pt = blk["paired_tests"]
        w1 = blk["Webster_1D_1220sims"]
        s6c_rows.append([
            f"**Hard 600\u00d72 ({ol})**",
            "**Webster-1D (1,220 sims, C*=114\u00a0s)**",
            f"**{w1['oos_mean_J']:.2f} \u00b1 {w1['oos_sd_seed_J']:.2f} (s)**",
            f"[{w1['oos_ci95_J'][0]:.2f}, {w1['oos_ci95_J'][1]:.2f}]",
            f"{w1['oos_mean_W']:.2f} / {w1['oos_mean_W_max']:.2f}",
            f"Matched 61\u00d720 val sims (2.20M\u00a0s)",
        ])
        for mk, mname, tk in [
            ("NelderMead_WebWarm_600x2", "NM Web-Warm (600\u00d72, N=20)", "NM_vs_Web1D_1220"),
            ("PSO_600x2", "PSO (600\u00d72, N=20)", "PSO_vs_Web1D_1220"),
            ("Hybrid_600x2", "Hybrid (600\u00d72, N=20)", "Hybrid_vs_PSO_600eval"),
        ]:
            d = blk[mk]
            t = pt[tk]
            if mk == "Hybrid_600x2":
                note = f"**vs PSO HL {t['hl_pct']:+.2f}% ({fmt_p_eq(t['p_wilcoxon'])}, {fmt_p_labeled('p_T', t['p_tost_rel5'])})**"
            else:
                note = f"vs Web1D HL {t['hl_pct']:+.2f}% ({fmt_p_eq(t['p_wilcoxon'])}, wins {t['w_t_l'][0]}/20)"
            s6c_rows.append([
                f"Hard 600\u00d72 ({ol})",
                mname,
                f"{d['oos_mean_J']:.2f} \u00b1 {d['oos_sd_J']:.2f} (r)",
                f"[{d['oos_ci95_J'][0]:.2f}, {d['oos_ci95_J'][1]:.2f}]",
                f"{d['oos_mean_W']:.2f} / {d['oos_mean_W_max']:.2f}",
                note,
            ])
    add_booktabs_table(
        doc, "Table S6c",
        "Complete steady-state T = 1,800 s (+300 s warm-up, 50 unseen test seeds 6000\u20136049): RealExisting paired audit, 275 s transfers, compressed 240x2 (0.86M eval-s), and pre-committed 600x2 budget sensitivity (2.16M eval-s; (s) = SD_seed, (r) = SD_run).",
        ["Mode / Budget", "Solver / Plan", "1,800 s Mean \u00b1 SD*", "95% CI (J)", "W_avg / W_max", "Paired Test / Budget Summary"],
        s6c_rows,
        [1360, 2060, 1460, 1280, 1180, 2260],
        ["center", "left", "center", "center", "center", "left"],
        cell_sz=14
    )

    # S7: Complete Unmerged 275 s Benchmark Archive (Tables S7a & S7b)
    doc.add_page_break()
    add_p(doc, "S7. Complete Unmerged Short-Window (275 s) Solver Benchmark Tables", bold=True, sz=21, before="40", after="35", keep_next=True)
    det_set = {"CurrentPractice_RealExisting", "CurrentPractice_Static25s", "Webster_Optimal", "Webster_Unclamped"}
    lmap = {
        "CurrentPractice_RealExisting": "RealExisting (Field)",
        "CurrentPractice_Static25s": "Static 25 s Uniform",
        "Webster_Optimal": "Webster (Analytical / Clamped)",
        "Webster_Unclamped": "Webster (No Cycle Cap, G<=60 s)",
        "PSO": "PSO (Canonical)",
        "ABC": "ABC (Canonical)",
        "DE": "DE/rand/1/bin",
        "GA": "GA (SBX)",
        "RandomSearch": "Random Search",
        "Hybrid_PSO_ABC": "Hybrid PSO\u2013ABC",
        "Hybrid_NoScout_Ablation": "Hybrid No-Scout Ablation",
        "Hybrid_NoBee_Ablation": "Hybrid No-Bee Ablation",
    }
    s7a_rows = load_full_csv_table(
        BASE / "results" / "comparative_experiments.csv",
        ["CurrentPractice_RealExisting", "CurrentPractice_Static25s", "Webster_Optimal", "Webster_Unclamped",
         "DE", "PSO", "ABC", "GA", "RandomSearch", "Hybrid_PSO_ABC", "Hybrid_NoScout_Ablation", "Hybrid_NoBee_Ablation"],
        lmap, det_set,
    )
    add_booktabs_table(
        doc, "Table S7a",
        "Complete unmerged 275 s Equity-Delay (J_eq) benchmark across all 12 methods and 3 demand regimes (100 unseen test seeds, N = 50 runs, R = 5 CRN; (s) = cross-seed SD_seed, (r) = cross-run SD_run).",
        ["Level", "Method", "Train Mean \u00b1 SD", "OOS Mean \u00b1 SD*", "OOS Med (IQR)", "W_avg", "W_max", "C (s)"],
        s7a_rows,
        [620, 2320, 1340, 1620, 1280, 820, 820, 780],
        ["center", "left", "center", "center", "center", "center", "center", "center"],
        cell_sz=14
    )

    doc.add_page_break()
    s7b_rows = load_full_csv_table(
        BASE / "results" / "comparative_wait_only.csv",
        ["CurrentPractice_RealExisting", "CurrentPractice_Static25s", "Webster_Optimal", "Webster_Unclamped",
         "ABC", "DE", "PSO", "GA", "Hybrid_PSO_ABC"],
        lmap, det_set,
    )
    add_booktabs_table(
        doc, "Table S7b",
        "Complete unmerged 275 s Mean-Delay (W_avg) benchmark across all 9 methods and 3 demand regimes (100 unseen test seeds, N = 50 runs, R = 5 CRN; (s) = SD_seed, (r) = SD_run).",
        ["Level", "Method", "Train Mean \u00b1 SD", "OOS Mean \u00b1 SD*", "OOS Med (IQR)", "W_avg", "W_max", "C (s)"],
        s7b_rows,
        [620, 2320, 1340, 1620, 1280, 820, 820, 780],
        ["center", "left", "center", "center", "center", "center", "center", "center"],
        cell_sz=14
    )

    # S8: Algorithm S1
    add_p(doc, "S8. Matched-Coefficient Hybrid PSO\u2013ABC Pseudocode", bold=True, sz=21, before="70", after="35", keep_next=True)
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

    # S9: Supporting Figures S1, S2, S3
    doc.add_page_break()
    add_p(doc, "S9. Supporting Pipeline, Field Observation, and Domain Impact Figures", bold=True, sz=21, before="40", after="35", keep_next=True)
    add_figure(
        doc, "Fig. S1", FIG_DIR / "fig1_research_framework.png",
        "Seven-stage research workflow linking 4K nadir UAV tracking, three-tier CV auditing, Morning-to-Midday MKJI 1997 "
        "calibration, dual-objective benchmarking (Webster-1D & Nelder\u2013Mead), simulator-derived +/-5% TOST equivalence, "
        "multi-weight alpha_eq Pareto analysis with 95% CIs, and 1,800 s budget-sensitivity verification.",
        width_in=6.50
    )
    add_figure(
        doc, "Fig. S2", FIG_DIR / "fig3_signal_phase_and_volume.png",
        "Field stop-line discharge waves establishing the rigid EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH phase order "
        "inside median C = 115.1 s (eight intervals: 111.29\u2013116.44 s), alongside observed Midday/Morning volumes "
        "and the synthetic 1.35x Hard stress regime.",
        width_in=6.50
    )
    doc.add_page_break()
    add_figure(
        doc, "Fig. S3", FIG_DIR / "fig8_domain_impact_and_red_time.png",
        "Domain delay impact and non-green wait spans: (a) 100-seed out-of-sample mean vehicle delay W_avg across "
        "Easy, Medium, and Hard regimes (L = 16 s); (b) per-approach non-green wait spans under Hard stress "
        "comparing deployed field timing (115.1 s), Clamped Webster (120.0 s), and Hybrid PSO\u2013ABC (101.4 s).",
        width_in=6.50
    )

    doc.save(str(OUT_DOCX))
    print(f"[SUCCESS] Supplementary Material v9 saved to: {OUT_DOCX}")


if __name__ == "__main__":
    main()
