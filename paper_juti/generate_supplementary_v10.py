"""
generate_supplementary_v10.py
Generates the companion Supplementary Material (DOCX) for the JUTI v10 manuscript:
  "Comparative evaluation of analytical Webster timing, bio-inspired metaheuristics,
   and Hybrid PSO-ABC for mixed-traffic signal control using UAV video"

Preserves ALL frozen v9 content verbatim (Tables S1-S7, Algorithm S1, Figs. S1-S3)
and appends the complete preregistered v10 experimental archive:
  - Table S8:  Step 1c/1d Complete Hybrid-vs-DE TOST & ABC Across All Regimes (N = 50, 275 s)
  - Table S9:  Step 1a/1f N = 20 vs. N = 30 Expansion, Global Holm-Bonferroni Survival &
               Forensic Audit (NM Early-Stop & Webster-1D C* = 114 s) on T = 1,800 s
  - Table S10a & S10b: Experiment E5 Full 27-Configuration Hybrid Validation Grid + Blind Test vs. CMA-ES
  - Table S11a & S11b: Experiment E2 Full Scalarized alpha_eq Equity Sweep (Hard/Med/Easy) +
                       Multi-Objective Hypervolume, IGD, and Cost Ratio (MOPSO / NSGA-II / Webster-(C, beta))
  - Table S12: Experiment E1 Complete 7 x 5 x 3 x 2 Webster-Informed Factorial Matrix (N = 30)
  - Table S13: Experiment E3a Cross-Session Transfer & E3b Synthetic +/-15% Perturbation Robustness
  - Table S14a & S14b: Experiment E4 Extended Synthetic Spaces (12-D Carryover & Constrained FOV Caps) +
                       Experiment E6 Complete T = 1,800 s Transfer, Rank-Reversal & Direct 600x2 Ledger
  - Algorithm S1: Matched-Coefficient Interleaved Hybrid PSO-ABC Pseudocode (with E5 colony reset)
  - Figs. S1-S4: Pipeline, Field Waves, Domain Impact, and PSO Seed-3 1,800 s Oversaturation Diagnosis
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
V10_DIR = BASE / "results_v10"
V10_TBL_DIR = V10_DIR / "tables_v10"
OUT_DOCX = BASE / "paper_juti" / "Supplementary_Material_JUTI_v10.docx"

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


def add_booktabs_table(doc, label, caption, headers, rows, col_widths_dxa, alignments=None, cell_sz=16, footnote=None):
    pcap = doc.add_paragraph()
    pPr = pcap._p.get_or_add_pPr()
    pPr.append(w_el("keepNext"))
    pPr.append(w_el("spacing", before="110", after="45", line="230", lineRule="auto"))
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
    for side, wv in (("top", "28"), ("left", "44"), ("bottom", "28"), ("right", "44")):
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
        pp.append(w_el("spacing", after="0", line="215", lineRule="auto"))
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
    if footnote:
        add_p(doc, footnote, italic=True, sz=15, align="left", before="20", after="65")
    else:
        add_p(doc, "", before="0", after="45", sz=8)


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
            p.append(make_run(ln[:m.end()], bold=True, sz_halfpt=15, font_name="Consolas"))
            p.append(make_run(ln[m.end():], sz_halfpt=15, font_name="Consolas"))
        else:
            p.append(make_run(ln, sz_halfpt=15, font_name="Consolas"))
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


def clean_verdict(v):
    """Shorten long preregistration verdict tokens cleanly for narrow booktabs columns."""
    s = str(v).strip()
    repl = [
        ("MINOR_LEAD_Webster_1D_transfer+EQUIV", "Web-1D lead (Eq)"),
        ("MINOR_LEAD_Webster_1D_1800s+EQUIV", "Web-1D lead (Eq)"),
        ("MINOR_LEAD_Webster_1D_1220+EQUIV", "Web-1D lead (Eq)"),
        ("MINOR_LEAD_Webster_1D+EQUIV", "Web-1D lead (Eq)"),
        ("MINOR_LEAD_Webster_1D_1800s", "Web-1D lead"),
        ("MINOR_LEAD_Webster_1D", "Web-1D lead"),
        ("MINOR_LEAD_WebBeta+EQUIV", "Web-\u03b2 lead (Eq)"),
        ("MINOR_LEAD_WebBeta", "Web-\u03b2 lead"),
        ("MINOR_LEAD_Webster_C_beta", "Web-\u03b2 lead"),
        ("MINOR_LEAD_Hybrid_Tuned+EQUIV", "Hyb-T lead (Eq)"),
        ("MINOR_LEAD_DE+EQUIV", "DE lead (Eq)"),
        ("MINOR_LEAD_CMA_ES+EQUIV", "CMA lead (Eq)"),
        ("MINOR_LEAD_NelderMead_WebWarm_600eval+EQUIV", "NM-W lead (Eq)"),
        ("MINOR_LEAD_Robust_Webster_1D_CVaR85", "Rob-Web lead"),
        ("WIN_Robust_Webster_1D_CVaR85", "**Rob-Web WIN**"),
        ("WIN_Robust_WebsterBeta_CVaR85", "**Rob-Web WIN**"),
        ("WIN_Webster_1D_transfer", "**Web-1D WIN**"),
        ("WIN_Webster_1D_1800s", "**Web-1D WIN**"),
        ("WIN_Webster_1D", "**Web-1D WIN**"),
        ("WIN_Webster_C_beta", "**Web-\u03b2 WIN**"),
        ("WIN_WebBeta", "**Web-\u03b2 WIN**"),
        ("WIN_Carryover_Web3D", "**Web-3D WIN**"),
        ("WIN_Constr_Web1D_1800s", "**Web-1D WIN**"),
        ("WIN_NelderMead_WebWarm_600eval", "**NM-W WIN**"),
        ("WIN_Constrained_NelderMead", "**NM-C WIN**"),
        ("WIN_Hybrid_Tuned", "**Hyb-T WIN**"),
        ("WIN_Hybrid_v9", "**Hyb-v9 WIN**"),
        ("WIN_CMA_ES", "**CMA-ES WIN**"),
        ("WIN_PSO", "**PSO WIN**"),
        ("WIN_ABC", "**ABC WIN**"),
        ("WIN_DE", "**DE WIN**"),
        ("EQUIVALENT", "Equiv"),
        ("INCONCLUSIVE", "Inconcl"),
        ("Analytical 2-P", "2-P Ref"),
        ("Analytical Ref", "Ref"),
        ("Reference", "Ref"),
        ("Baseline", "Base"),
    ]
    for old, new in repl:
        s = s.replace(old, new)
    return s


def parse_md_table(path, section_prefix=None):
    """Extract markdown table rows from a verified results_v10 .md file."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    in_sec = section_prefix is None
    rows = []
    header_seen = False
    for ln in lines:
        s = ln.strip()
        if section_prefix is not None:
            if s.startswith("## "):
                if in_sec and header_seen:
                    break
                in_sec = s.startswith(section_prefix)
                continue
        if not in_sec:
            continue
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s[1:-1].split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                header_seen = True
                continue
            if not header_seen:
                continue
            rows.append(cells)
        elif header_seen and rows:
            break
    return rows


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

    doc = Document()
    for sec in doc.sections:
        sec.page_width = Inches(8.27)
        sec.page_height = Inches(11.69)
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)

    # =========================================================================
    # COVER BANNER (v10)
    # =========================================================================
    add_p(doc, "SUPPLEMENTARY MATERIAL", bold=True, sz=22, align="center", before="0", after="40")
    add_p(
        doc,
        "Comparative evaluation of analytical Webster extensions, bio-inspired metaheuristics, "
        "and Hybrid PSO\u2013ABC for mixed-traffic signal control using UAV video",
        bold=True, sz=24, align="center", before="20", after="40"
    )
    add_p(
        doc,
        "Farell Alvaro Theriono*, Mickhael Niklas, Handri Santoso  \u2014  "
        "Department of Informatics Program, Universitas Pradita, Tangerang, Indonesia",
        italic=True, sz=18, align="center", before="0", after="100"
    )
    add_p(
        doc,
        "This companion document archives all frozen baseline audits (Tables S1\u2013S7, preserved verbatim "
        "without renumbering) together with the preregistered v10 experimental extension (Tables S8\u2013S14), "
        "the matched-coefficient hybrid pseudocode (Algorithm S1), and supporting figures (Figs. S1\u2013S4). "
        "Sections S1\u2013S7 archive computing specifications, three-tier CV validation, pre-optimization checks, "
        "equal-compute ablations, multi-margin TOST tables, parametric sweeps, and full 275 s / 1,800 s baselines. "
        "Section S8 archives the complete v10 audit closure (Hybrid-vs-DE TOST, ABC Easy/Medium, N = 30 Holm "
        "expansion), E5 27-configuration validation grid & CMA-ES, E2 equity sweep & MOO hypervolume, "
        "E1 7\u00d75\u00d73\u00d72 Webster-informed factorial, E3 transfer & \u00b115% perturbation robustness, "
        "E4 synthetic 12-D & FOV queue-cap spaces, and E6 full 1,800 s rank-reversal verification.",
        sz=18, before="0", after="90"
    )

    # =========================================================================
    # FROZEN v9 SECTIONS S1-S7 (PRESERVED VERBATIM, ZERO RENUMBERING)
    # =========================================================================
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
        "Multi-margin TOST robustness matrix across +/-3%, +/-5% (primary threshold), and absolute +/-1.0/1.5/2.0 s bounds (N = 50 runs on 275 s; N = 20 v9 baseline on 1,800 s; see Table S9 for N = 30 v10 expansion).",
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

    add_p(
        doc,
        "S6. Complete Webster-1D, Nelder\u2013Mead, Multi-Weight Pareto (95% CIs & Paired Tests), Splits, and 1,800 s Baseline Verification",
        bold=True, sz=21, before="65", after="35", keep_next=True
    )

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

    doc.add_page_break()
    e4 = v8["exp4_long_horizon_1800s"]
    p1 = v9["part1_real_existing_1800s"]
    p2 = v9["part2_hard_1800s_600eval_sensitivity"]
    s6c_rows = []
    for lk, lbl in [("easy", "Easy"), ("medium", "Med"), ("hard", "Hard")]:
        re_d = p1[lk]["RealExisting"]
        s6c_rows.append([
            f"{lbl} 1,800 s Field",
            "RealExisting (C=115.1\u00a0s)",
            f"{re_d['oos_mean_J']:.2f} \u00b1 {re_d['oos_sd_seed_J']:.2f} (s)",
            f"[{re_d['oos_ci95_J'][0]:.2f}, {re_d['oos_ci95_J'][1]:.2f}]",
            f"{re_d['oos_mean_W']:.2f} / {re_d['oos_mean_W_max']:.2f}",
            f"Web-1D {p1[lk]['pct_change_Web1D_vs_Real']:+.1f}% (p<0.0001); Clamp {p1[lk]['pct_change_ClampedWeb_vs_Real']:+.1f}%",
        ])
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
            "Matched 61\u00d720 val sims (2.20M\u00a0s)",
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
        "Baseline steady-state T = 1,800 s (+300 s warm-up, 50 unseen test seeds 6000\u20136049): RealExisting paired audit, 275 s transfers, compressed 240x2 (0.86M eval-s), and 600x2 budget sensitivity (N = 20; see Table S9 for N = 30 expansion & global Holm audit).",
        ["Mode / Budget", "Solver / Plan", "1,800 s Mean \u00b1 SD*", "95% CI (J)", "W_avg / W_max", "Paired Test / Budget Summary"],
        s6c_rows,
        [1360, 2060, 1460, 1280, 1180, 2260],
        ["center", "left", "center", "center", "center", "left"],
        cell_sz=14
    )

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

    # =========================================================================
    # NEW v10 SECTION S8: TABLES S8-S14 (PREREGISTERED EXTENDED ARCHIVE)
    # =========================================================================
    doc.add_page_break()
    add_p(
        doc,
        "S8. Extended v10 Audit Closure and Preregistered Regime Archive (Tables S8\u2013S14)",
        bold=True, sz=21, before="40", after="40", keep_next=True
    )
    add_p(
        doc,
        "All v10 supplementary tables below begin at Table S8 so that frozen baseline Tables S1\u2013S7 "
        "remain strictly untouched. Every number is parsed directly from the preregistered v10 experimental "
        "outputs archived under results_v10/ (manifest_v10.json). Abbreviations used in compact verdict columns: "
        "Equiv = +/-5% TOST equivalence (p_TOST < 0.05); WIN = preregistered win (>=5% shift, 95% CI excludes 0, "
        "Holm p < 0.05); lead = statistically significant shift <5%; Inconcl = inconclusive.",
        sz=17, before="0", after="55"
    )

    # Table S8: Step 1c & 1d
    sup_md = V10_DIR / "Supplementary_Tables_S8_plus_v10.md"
    t_s8_raw = parse_md_table(sup_md, "## Table S8")
    add_booktabs_table(
        doc, "Table S8",
        "Step 1c/1d audit closure: complete Hybrid-vs-DE +/-5% TOST equivalence and canonical ABC performance across Easy, Medium, and Hard regimes (N = 50 paired runs, 100 unseen 275 s test seeds).",
        ["Obj", "Regime", "Hyb vs DE HL", "95% CI (s)", "p_Wilc", "p_TOST (5%)", "ABC Mean\u00b1SD", "ABC vs PSO", "ABC vs W-1D"],
        t_s8_raw,
        [660, 820, 1140, 1340, 860, 1040, 1260, 1200, 1280],
        ["center", "center", "center", "center", "center", "center", "center", "center", "center"],
        cell_sz=14
    )

    # Table S9: Step 1f N=20 vs N=30 + Global Holm + Step 1a forensic note
    t_s9_raw = parse_md_table(sup_md, "## Table S9")
    t_s9_fmt = []
    cond_map = {
        "240x2_medium_equity_delay": "240\u00d72 Med J_eq",
        "240x2_medium_mean_wait_only": "240\u00d72 Med W_avg",
        "240x2_hard_equity_delay": "240\u00d72 Hard J_eq",
        "240x2_hard_mean_wait_only": "240\u00d72 Hard W_avg",
        "600x2_hard_equity_delay": "600\u00d72 Hard J_eq",
        "600x2_hard_mean_wait_only": "600\u00d72 Hard W_avg",
    }
    for r in t_s9_raw:
        r0 = cond_map.get(r[0], r[0])
        t_s9_fmt.append([r0] + r[1:])
    add_booktabs_table(
        doc, "Table S9",
        "Step 1f audit: N = 20 vs. N = 30 run expansion and family-wise Holm\u2013Bonferroni survival (6-test Hybrid-vs-PSO family and 30-test global 1,800 s family) on T = 1,800 s (+300 s warm-up, 50 test seeds 6000\u20136049).",
        ["1,800 s Condition", "N=20 PSO/Hyb", "N=20 p/Holm30", "N=30 PSO/Hyb", "N=30 HL", "N=30 p", "Holm-6", "Holm-30", "p_TOST (5%)"],
        t_s9_fmt,
        [1580, 1220, 1220, 1220, 820, 860, 860, 880, 940],
        ["left", "center", "center", "center", "center", "center", "center", "center", "center"],
        cell_sz=13,
        footnote=(
            "Forensic Step 1a note: Nelder-Mead 1,800 s Hard rows are identical across 240x2 and 600x2 because the simplex "
            "naturally terminates early upon convergence tolerance (229-245 mean evals, xatol = 0.1 s, fatol = 0.05 s). "
            "Webster-1D rows are identical because both validation sweeps (610 and 1,220 sims) select the exact same "
            "deterministic optimum C* = 114 s. Forensic Step 1b note: PSO 600x2 Hard W_avg mean (31.12 +/- 11.23 s at "
            "N = 30; 32.30 +/- 13.71 s at N = 20) vs. Hybrid (29.25 +/- 2.53 s) exhibits a near-zero HL shift (+0.07%) "
            "because a single oversaturated Seed-3 outlier (C = 85.6 s, g_EAST = 39.6 s, W_avg = 89.90 s) inflates the "
            "mean and SD while 28/30 runs cluster tightly near ~28.6 s (medians 28.56 vs. 28.68 s; Fig. S4)."
        )
    )

    # Table S10a & S10b: E5 27-config grid + E5b blind test vs CMA-ES
    doc.add_page_break()
    t_s10a_raw = parse_md_table(sup_md, "## Table S10")
    add_booktabs_table(
        doc, "Table S10a",
        "Experiment E5a: full 27-configuration Hybrid PSO\u2013ABC hyperparameter grid (bee_ratio x stag_limit x abc_limit) evaluated exclusively on validation seeds 4000\u20134019 using disjoint tuning seeds 101\u2013110 (N = 10 runs/config).",
        ["Rank", "bee_ratio", "stag", "abc_lim", "Med Val J_eq", "Med Rk", "Hard Val J_eq", "Hard Rk", "Mean Rk", "Restarts"],
        t_s10a_raw,
        [1240, 860, 620, 760, 1340, 740, 1340, 780, 920, 1000],
        ["center", "center", "center", "center", "center", "center", "center", "center", "center", "center"],
        cell_sz=13
    )

    t_e5_raw = parse_md_table(V10_TBL_DIR / "table_E5_hybrid_tuning_cmaes.md")
    t_e5_fmt = []
    for r in t_e5_raw:
        t_e5_fmt.append(r[:9] + [clean_verdict(r[9])])
    add_booktabs_table(
        doc, "Table S10b",
        "Experiment E5b: blind 100-seed out-of-sample test comparison (275 s, N = 30 paired runs, 3,000 sims/run) of frozen Hybrid-Tuned (bee_ratio=0.50, stag_limit=4, abc_limit=60) and Hansen CMA-ES against canonical PSO, Hybrid-v9, and Webster-1D.",
        ["Obj", "Regime", "Web-1D", "PSO (v9)", "Hybrid (v9)", "Hyb-Tuned", "CMA-ES", "HT vs PSO HL", "CMA vs W-1D", "Verdict (HT/CMA)"],
        t_e5_fmt,
        [560, 700, 680, 940, 940, 940, 920, 1260, 1240, 1420],
        ["center", "center", "center", "center", "center", "center", "center", "center", "center", "center"],
        cell_sz=13
    )

    # Table S11a & S11b: E2 scalarized sweep + E2c MOO Hypervolume
    doc.add_page_break()
    t_s11a_raw = parse_md_table(sup_md, "## Table S11")
    t_s11a_fmt = []
    for r in t_s11a_raw:
        t_s11a_fmt.append(r[:6] + [clean_verdict(r[6])])
    add_booktabs_table(
        doc, "Table S11a",
        "Experiment E2a/E2b: complete scalarized alpha_eq equity sweep across Hard, Medium, and Easy regimes comparing Webster-1D (beta=1.0), two-parameter analytical Webster-(C, beta), and the best stochastic 4-D solver (N = 30 runs, 100 test seeds).",
        ["Regime", "\u03b1_eq", "Webster-1D (J/W/Wm)", "Webster-(C,\u03b2) (\u03b2*, C*, J/W/Wm)", "Best 4-D Solver (J/W/Wm)", "vs Web-\u03b2 HL", "Verdict"],
        t_s11a_fmt,
        [720, 560, 1600, 2320, 2300, 960, 1140],
        ["center", "center", "center", "center", "left", "center", "center"],
        cell_sz=13
    )

    t_e2_raw = parse_md_table(V10_TBL_DIR / "table_E2_equity_pareto_hypervolume.md")
    t_e2_fmt = []
    for r in t_e2_raw:
        t_e2_fmt.append([r[0].replace("_", " ")] + r[1:8] + [clean_verdict(r[8])])
    add_booktabs_table(
        doc, "Table S11b",
        "Experiment E2c: multi-objective W_avg vs. W_max Pareto frontier benchmark on Hard (C <= 120 s, reference point (40.0, 75.0) s, 100 unseen test seeds, N = 30 runs for stochastic methods).",
        ["Method (Hard C <= 120 s)", "Sims", "Cost", "Pts", "Hypervolume", "95% CI (HV)", "IGD (s)", "vs Web-\u03b2 HL", "Verdict"],
        t_e2_fmt,
        [2180, 680, 620, 480, 1260, 1340, 1060, 920, 1060],
        ["left", "center", "center", "center", "center", "center", "center", "center", "center"],
        cell_sz=13,
        footnote="Webster-(C, beta) evaluates 15 beta x 61 cycles x 50 validation seeds = 45,750 sims once deterministically. MOPSO_3k matches Webster-(C, beta) hypervolume within +/-5% TOST at 1/15th the simulation budget (3,000 sims)."
    )

    # Table S12: E1 7x5x3x2 Factorial
    doc.add_page_break()
    t_e1_raw = parse_md_table(V10_TBL_DIR / "table_E1_webster_informed_factorial.md")
    dom_map = {
        "Random_4D": "Rand-4D",
        "W_seeded": "W-seed",
        "W_box_pm5": "Box \u00b15s",
        "W_box_pm10": "Box \u00b110s",
        "W_box_pm15": "Box \u00b115s",
    }
    t_e1_fmt = []
    for r in t_e1_raw:
        dom = dom_map.get(r[3], r[3])
        best_s = clean_verdict(r[11]).replace("Hybrid_Tuned", "Hyb-T").replace("Hybrid_v9", "Hyb-v9").replace("RandomSearch", "Rand").replace("CMA_ES", "CMA")
        t_e1_fmt.append([r[0], r[1][:3] if r[1] == "Medium" else r[1], r[2], dom] + r[4:11] + [best_s])
    add_booktabs_table(
        doc, "Table S12",
        "Experiment E1: complete 7-method x 5-domain x 3-regime x 2-objective Webster-informed search factorial matrix (out-of-sample Mean +/- SD_run across 100 unseen 275 s test seeds, N = 30 runs, 3,000 sims/run).",
        ["Obj", "Reg", "W-1D", "Domain", "PSO", "ABC", "Hyb-v9", "Hyb-T", "DE", "CMA-ES", "Rand", "Best vs W-1D (Verdict)"],
        t_e1_fmt,
        [520, 480, 520, 740, 820, 820, 820, 820, 820, 820, 820, 1600],
        ["center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "center", "left"],
        cell_sz=12,
        footnote="Webster-1D deterministic search uses 6,050 sims (Easy/Med) and 3,050 sims (Hard). Every search cell uses strictly 3,000 sims/run (0.825M eval-s)."
    )

    # Table S13: E3a & E3b
    doc.add_page_break()
    t_e3_raw = parse_md_table(V10_TBL_DIR / "table_E3_robustness_transfer.md")
    t_e3_fmt = []
    for r in t_e3_raw:
        sc = r[0].replace("E3a Morning\u2192Midday", "E3a Morn\u2192Mid").replace("E3a Midday\u2192Morning", "E3a Mid\u2192Morn").replace("E3b \u00b115% Perturb [SYNTH]", "E3b \u00b115% [SYNTH]")
        m = r[1].replace("_", " ").replace("NelderMead WebWarm", "NM WebWarm").replace("Robust Webster 1D", "Rob Web-1D").replace("Robust WebsterBeta", "Rob Web-\u03b2")
        t_e3_fmt.append([sc, m, r[2], r[3], r[4], r[5].replace("CVaR=", "CV="), r[6], r[7], clean_verdict(r[8])])
    add_booktabs_table(
        doc, "Table S13",
        "Experiment E3: cross-session transfer between Morning (11:00) and Midday (12:00) UAV sessions (E3a, 100 test seeds) and synthetic +/-15% per-arm arrival/saturation perturbation robustness across 50 unseen Hard scenarios (E3b, N = 30 runs).",
        ["Scenario", "Method", "Mode", "Mean J_eq", "95% CI (s)", "CVaR_85 / P90", "Degrad.", "vs Ref HL", "Verdict"],
        t_e3_fmt,
        [1360, 1480, 620, 960, 1200, 1340, 860, 740, 1040],
        ["left", "left", "center", "center", "center", "center", "center", "center", "center"],
        cell_sz=12,
        footnote="E3b is explicitly labeled SYNTHETIC. Robust Webster-1D selects C* on the exact 50 training perturbation scenarios (3,050 sims), matching metaheuristic training parity (3,000 sims/run)."
    )

    # Table S14a & S14b: E4 & E6
    doc.add_page_break()
    t_e4_raw = parse_md_table(V10_TBL_DIR / "table_E4_extended_synthetic_spaces.md")
    t_e4_fmt = []
    for r in t_e4_raw:
        sc = r[0].replace("E4a 12-D Multi-Period [SYNTH]", "E4a 12-D [SYNTH]").replace("E4b Tightly Constrained [SYNTH]", "E4b FOV Cap [SYNTH]")
        m = r[1].replace("_", " ").replace("NelderMead WebWarm", "NM WebWarm").replace("Constrained ", "Constr ")
        t_e4_fmt.append([sc, m, r[2], r[3], r[4], r[5], r[6], r[7], clean_verdict(r[8])])
    add_booktabs_table(
        doc, "Table S14a",
        "Experiment E4: extended SYNTHETIC decision spaces\u201412-D multi-period queue carryover (E4a, K = 3 periods of 275 s) and tightly constrained per-arm G_min = [15,20,15,18] s + hard FOV queue caps Q_EAST <= 22.0, Q_WEST <= 19.0 veh (E4b, N = 30 runs, 100 unseen test seeds).",
        ["Synthetic Benchmark", "Method", "Sims", "Feas.", "OOS J_eq (s)", "95% CI (s)", "W_max or Q_E/Q_W", "vs Ref HL", "Verdict"],
        t_e4_fmt,
        [1360, 1520, 620, 560, 1020, 1200, 1360, 860, 1100],
        ["left", "left", "center", "center", "center", "center", "center", "center", "center"],
        cell_sz=12
    )

    doc.add_page_break()
    t_e6_raw = parse_md_table(V10_TBL_DIR / "table_E6_horizon_1800s_verification.md")
    t_e6_fmt = []
    for r in t_e6_raw:
        blk = r[0].replace(" Transfer", " Trans.").replace("Direct 1,800 s", "Direct 1.8k")
        sc = r[1].replace("__equity_delay", " J_eq").replace("__mean_wait_only", " W_avg").replace("medium_to_easy", "Morn\u2192Mid").replace("easy_to_medium", "Mid\u2192Morn")
        m = r[2].replace("_", " ").replace("NelderMead WebWarm", "NM WebWarm").replace("RandomSearch", "Rand")
        vs = clean_verdict(r[5])
        t_e6_fmt.append([blk, sc, m, r[3], r[4], vs, r[6]])
    add_booktabs_table(
        doc, "Table S14b",
        "Experiment E6: complete steady-state horizon verification (T = 1,800 s + 300 s warm-up, 50 unseen test seeds 6000\u20136049, N = 30 stochastic runs) across top-3 plans from E1\u2013E4 plus direct 600x2 Hard re-optimization.",
        ["Block", "Scenario", "Method / Plan", "Short (275/825s)", "Steady (1,800 s)", "vs Ref (1,800 s)", "Rev?"],
        t_e6_fmt,
        [1240, 1320, 1860, 960, 1540, 1980, 700],
        ["left", "center", "left", "center", "center", "left", "center"],
        cell_sz=12,
        footnote="Rank reversal compares nominal top-3 ordering between short-horizon optimization (275 s or 825 s for E4a) and 30-min steady state (1,800 s). Hard E1 J_eq, Hard E2 equity, Midday->Morning E3a, E4a carryover, and E4b FOV queue-cap feasibility all reverse at 1,800 s."
    )

    # =========================================================================
    # SECTION S9: ALGORITHM S1 (PRESERVED + v10 HYBRID-TUNED NOTE)
    # =========================================================================
    doc.add_page_break()
    add_p(doc, "S9. Matched-Coefficient Hybrid PSO\u2013ABC Pseudocode", bold=True, sz=21, before="40", after="35", keep_next=True)
    add_algo_box(doc, "Algorithm S1: Matched-Coefficient Interleaved Hybrid PSO\u2013ABC (Hybrid-v9 & Validation-Tuned E5 Hybrid-Tuned)", [
        "Input:  R=5 CRN evaluator (120s warm-up + 275s eval, dt=0.5s), N=30, E_max=600 (3,000 sims), w=0.7298, c1=c2=1.49618",
        "        Bounds [G_min, G_max]^4, bee_ratio=0.50 (Top-50% elites), stag_lim=4, abc_limit=60 (Hybrid-Tuned; Inf in v9)",
        "Output: Feasible optimal timing plan gbest = [g_N, g_E, g_S, g_W] and objective value",
        "01: Sample N positions uniformly in [G_min, G_max]^4 (or Webster-1D seeded/box in E1), velocities in [-10, 10]^4; evals = N",
        "02: while evals < E_max do",
        "03:   Phase 1 (PSO Momentum, <= 30 evals): update x_i, v_i via Eq. (11); clamp to active box & 0.1 s",
        "04:   Evaluate R=5 CRN objective; update feasibility-first pbest_i, gbest, agent stag_i, and global no_improve counter",
        "05:   if enable_bee: Phase 2 (Elite ABC Refinement, <= bee_ratio*N evals): sort ascending, refine top elites",
        "06:     for each elite i: perturb single coord j via Eq. (12); accept if strictly improved or feasible",
        "07:   if enable_scout and max_i(stag_i) >= stag_lim: Phase 3 (Scout Reset, 1 eval): re-sample most stagnant agent",
        "08:   if no_improve >= abc_limit (Hybrid-Tuned E5): re-initialize non-gbest colony half to escape local plateaus",
        "09: return gbest, score(gbest)",
    ])

    # =========================================================================
    # SECTION S10: SUPPORTING FIGURES S1-S4
    # =========================================================================
    add_p(doc, "S10. Supporting Pipeline, Field Observation, Domain Impact, and Forensic Figures", bold=True, sz=21, before="55", after="35", keep_next=True)
    add_figure(
        doc, "Fig. S1", FIG_DIR / "fig1_research_framework.png",
        "Seven-stage research workflow linking 4K nadir UAV tracking, three-tier CV auditing, Morning-to-Midday MKJI 1997 "
        "calibration, dual-objective benchmarking (Webster-1D, Webster-(C, beta), Nelder\u2013Mead, CMA-ES, MOO), "
        "simulator-derived +/-5% TOST equivalence, extended E1\u2013E6 regimes, and 1,800 s steady-state verification.",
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
    doc.add_page_break()
    add_figure(
        doc, "Fig. S4", FIG_DIR / "figS4_v10_1800s_outlier_diagnosis.png",
        "Forensic Step 1b distribution audit for T = 1,800 s Hard W_avg under the 600x2 budget: "
        "(a) per-run 50-seed OOS W_avg distribution across PSO (N = 20 v9 and N = 30 v10), Hybrid-v9 (N = 20 and N = 30), "
        "and warm-started Nelder\u2013Mead (N = 30) against Webster-1D (28.12 s), pinpointing the single PSO Seed-3 "
        "oversaturation outlier (89.90 s, C = 85.6 s, g_EAST = 39.6 s); (b) paired per-seed differences (Hybrid - PSO) "
        "across Seeds 1..30 showing why one -61.2 s spike inflates the arithmetic mean gap while the Hodges\u2013Lehmann "
        "median shift remains +0.021 s (+0.07% at N = 30; +0.015 s at N = 20).",
        width_in=6.50
    )

    doc.save(str(OUT_DOCX))
    print(f"[SUCCESS] Supplementary Material v10 saved to: {OUT_DOCX}")


if __name__ == "__main__":
    main()
