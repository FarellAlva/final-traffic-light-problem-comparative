"""
generate_juti_paper.py
Generates the publication-ready JUTI (Jurnal Ilmiah Teknologi Informasi, ITS) journal manuscript (v5)
in English, cloned from the official JUTI template with:
  - Exact JUTI A4 layout, headers/footers, JUTI banner logo, clickable green ORCID badges
  - Three authors: Farell Alvaro Theriono (*), Mickhael Niklas, Handri Santoso (Universitas Pradita)
  - 100% Native Mendeley Word XML inline citations (ADDIN CSL_CITATION {...})
  - 100% Native Mendeley Word XML bibliography block (ADDIN Mendeley Bibliography CSL_BIBLIOGRAPHY)
  - Preserved docProps/custom.xml Mendeley document metadata (IEEE style)
  - 39 verified references (37 CrossRef/DataCite DOIs + 2 primary manuals MKJI 1997 & Webster 1958) in order [1]..[39]
  - 8 English 300-DPI figures, 12 JUTI booktabs tables, 12 native OMML equations, Algorithm 1
"""

import copy
import json
import re
import shutil
import zipfile
from pathlib import Path
from lxml import etree
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from PIL import Image

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
SAMPLE_DOCX = BASE / "contoh_jurnal" / "JUTI_Theriono_SLM_University_Information_Assistants.docx"
REFS_JSON = BASE / "paper_juti" / "verified_references_39.json"
FIG_DIR = BASE / "paper_juti" / "figures"
OUT_DOCX = BASE / "paper_juti" / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v6.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
XML_NS = "http://www.w3.org/XML/1998/namespace"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

PAPER_TITLE = (
    "Comparative evaluation of hybrid PSO\u2013ABC, metaheuristics, and Webster "
    "signal optimization via drone-calibrated simulation"
)

KEYWORDS = [
    "Artificial Bee Colony",
    "Comparative Optimization",
    "Equivalence Testing",
    "Mixed Traffic",
    "Particle Swarm Optimization",
    "Traffic Signal Control",
    "UAV Monitoring",
    "Webster Timing",
]

ABSTRACT_TEXT = (
    "Fixed-time traffic controllers on motorcycle-dense Southeast Asian arterials experience substantial "
    "delays under directional asymmetry, yet many metaheuristic signal benchmarks rely on synthetic flows, "
    "alter operator parameters asymmetrically inside hybrid variants, omit physical lost times, or confuse "
    "small in-sample margins with practical improvement. We build a 4K nadir unmanned aerial vehicle (UAV) "
    "extraction pipeline across Morning (3,812 veh/h) and Midday (3,220 veh/h) recordings (106,321 "
    "detections) audited on development frames, disjoint unseen frames (four-wheeler F1 = 0.981), and 60 "
    "moving crossings (95.0% recall). Calibrating per-approach Indonesian Highway Capacity Manual (MKJI 1997) "
    "saturation flows exclusively on Morning sustained waves yields 8.69% blind Midday saturation error "
    "(1.79% on the dominant eastbound arterial; robust across 1.5\u20132.5 s headway thresholds) and 34.43% "
    "matched-FOV delayed-queue error (eastbound +52.8%, westbound +16.0%), alongside independent main-lane "
    "trajectory delay validation with ByteTrack canopy attrition explicitly quantified. Evaluating 50 paired "
    "common-random-number (CRN) runs over 100 unseen test seeds under relative equivalence margins (\u00b13% "
    "and \u00b15%) derived from local simulator green-time sensitivity, two one-sided tests show that "
    "unconfounded Hybrid PSO\u2013ABC with active bee and scout operators is equivalent to canonical PSO and "
    "Differential Evolution within \u00b13% across all regimes (p \u2264 0.0011). At equal 3,000-call compute "
    "budgets, R = 5 CRN paired with Top-10 validation re-ranking suppresses stochastic overfitting and narrows "
    "median PSO equity-delay cost within 0.13 s of a leakage-free 4-D reference grid, cutting simulated field "
    "equity-delay cost by 17.9%\u201323.7%. Under high cycle-constrained load (cycle \u2264 120 s), "
    "metaheuristics and clamped Webster occupy distinct non-dominated points on the delay\u2013equity Pareto "
    "frontier rather than unilateral dominance: equity-penalized PSO lowers worst-arm wait by 6.91 s at "
    "+0.80 s higher mean delay, whereas delay-only ABC lowers mean delay by 1.43 s (24.56 vs. 25.99 s) while "
    "raising worst-arm wait by 2.47 s."
)


def w_el(tag, **attrs):
    el = etree.Element(f"{{{W_NS}}}{tag}")
    for k, v in attrs.items():
        if k.startswith("xml_"):
            el.set(f"{{{XML_NS}}}{k[4:]}", str(v))
        else:
            el.set(f"{{{W_NS}}}{k}", str(v))
    return el


def m_el(tag, **attrs):
    el = etree.Element(f"{{{M_NS}}}{tag}")
    for k, v in attrs.items():
        el.set(f"{{{M_NS}}}{k}", str(v))
    return el


def format_ieee_citation_label(indices):
    """Format integer citation numbers into strict IEEE bracket style: [1], [1], [2], [5]–[7]."""
    nums = sorted(set(indices))
    if not nums:
        return ""
    # Group consecutive runs
    groups = []
    start = prev = nums[0]
    for n in nums[1:]:
        if n == prev + 1:
            prev = n
        else:
            groups.append((start, prev))
            start = prev = n
    groups.append((start, prev))

    parts = []
    for a, b in groups:
        if b - a >= 2:
            parts.append(f"[{a}]\u2013[{b}]")
        elif b - a == 1:
            parts.append(f"[{a}], [{b}]")
        else:
            parts.append(f"[{a}]")
    return ", ".join(parts)


class MendeleyCitationEngine:
    """Generates native Mendeley Word XML fields & audits sequential citation compliance."""

    def __init__(self, refs_list):
        self.refs = {r["index"]: r for r in refs_list}
        self.first_seen_order = []
        self.citation_field_count = 0
        self.cited_set = set()

    def build_csl_runs(self, indices):
        for idx in indices:
            if idx not in self.refs:
                raise ValueError(f"Unknown reference index {idx}")
            if idx not in self.cited_set:
                self.cited_set.add(idx)
                self.first_seen_order.append(idx)

        label = format_ieee_citation_label(indices)
        citation_items = []
        for pos, idx in enumerate(indices, start=1):
            ref = self.refs[idx]
            item_data = copy.deepcopy(ref["itemData"])
            item_id = f"ITEM-{pos}"
            item_data["id"] = item_id
            citation_items.append({
                "id": item_id,
                "itemData": item_data,
                "uris": [ref["uri"]],
            })

        payload = {
            "citationItems": citation_items,
            "mendeley": {
                "formattedCitation": label,
                "plainTextFormattedCitation": label,
                "previouslyFormattedCitation": label,
            },
            "properties": {"noteIndex": 0},
            "schema": "https://github.com/citation-style-language/schema/raw/master/csl-citation.json",
        }
        instr = "ADDIN CSL_CITATION " + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        self.citation_field_count += 1

        runs = []
        r_beg = w_el("r")
        r_beg.append(w_el("fldChar", fldCharType="begin", fldLock="1"))
        runs.append(r_beg)

        r_ins = w_el("r")
        it = w_el("instrText", xml_space="preserve")
        it.text = instr
        r_ins.append(it)
        runs.append(r_ins)

        r_sep = w_el("r")
        r_sep.append(w_el("fldChar", fldCharType="separate"))
        runs.append(r_sep)

        r_txt = w_el("r")
        t = w_el("t")
        t.text = label
        r_txt.append(t)
        runs.append(r_txt)

        r_end = w_el("r")
        r_end.append(w_el("fldChar", fldCharType="end"))
        runs.append(r_end)
        return runs

    def append_bibliography_block(self, doc):
        """Appends exact Mendeley Bibliography CSL_BIBLIOGRAPHY field block for all 38 refs."""
        body = doc.element.body
        ordered_refs = [self.refs[i] for i in sorted(self.refs.keys())]

        for pos, ref in enumerate(ordered_refs):
            p = w_el("p")
            pPr = w_el("pPr")
            pPr.append(w_el("widowControl", val="0"))
            pPr.append(w_el("autoSpaceDE", val="0"))
            pPr.append(w_el("autoSpaceDN", val="0"))
            pPr.append(w_el("adjustRightInd", val="0"))
            pPr.append(w_el("spacing", after="40", line="240", lineRule="auto"))
            pPr.append(w_el("ind", left="640", hanging="640"))
            rPr_p = w_el("rPr")
            rPr_p.append(w_el("noProof"))
            rPr_p.append(w_el("sz", val="16"))
            pPr.append(rPr_p)
            p.append(pPr)

            # Open Mendeley Bibliography field on first reference paragraph
            if pos == 0:
                for kind, text in [
                    ("begin", None),
                    ("instr", "ADDIN Mendeley Bibliography CSL_BIBLIOGRAPHY "),
                    ("separate", None),
                ]:
                    r = w_el("r")
                    rPr = w_el("rPr")
                    rPr.append(w_el("sz", val="16"))
                    rPr.append(w_el("szCs", val="16"))
                    r.append(rPr)
                    if kind == "begin":
                        r.append(w_el("fldChar", fldCharType="begin", fldLock="1"))
                    elif kind == "instr":
                        it = w_el("instrText", xml_space="preserve")
                        it.text = text
                        r.append(it)
                    else:
                        r.append(w_el("fldChar", fldCharType="separate"))
                    p.append(r)

            # Reference index [k] + tab
            r_num = w_el("r")
            rPr_n = w_el("rPr")
            rPr_n.append(w_el("noProof"))
            rPr_n.append(w_el("sz", val="16"))
            r_num.append(rPr_n)
            t_num = w_el("t")
            t_num.text = f"[{ref['index']}]"
            r_num.append(t_num)
            p.append(r_num)

            # First segment starts with <w:tab/>
            for s_idx, (seg_text, is_italic) in enumerate(ref["ieee_segments"]):
                r_seg = w_el("r")
                rPr_s = w_el("rPr")
                if is_italic:
                    rPr_s.append(w_el("i"))
                    rPr_s.append(w_el("iCs"))
                rPr_s.append(w_el("noProof"))
                rPr_s.append(w_el("sz", val="16"))
                r_seg.append(rPr_s)
                if s_idx == 0:
                    r_seg.append(w_el("tab"))
                t_seg = w_el("t", xml_space="preserve")
                t_seg.text = seg_text
                r_seg.append(t_seg)
                p.append(r_seg)

            append_to_body(doc, p)

        # Closing paragraph with fldChar end (matching sample XML [174])
        p_end = w_el("p")
        r_e = w_el("r")
        rPr_e = w_el("rPr")
        rPr_e.append(w_el("sz", val="16"))
        rPr_e.append(w_el("szCs", val="16"))
        r_e.append(rPr_e)
        r_e.append(w_el("fldChar", fldCharType="end"))
        p_end.append(r_e)
        append_to_body(doc, p_end)


# ==============================================================================
# DOCX BUILDER HELPERS (Matching Exact JUTI Template XML)
# ==============================================================================
def append_to_body(doc, el):
    """Safely inserts element into w:body immediately BEFORE the trailing w:sectPr."""
    body = doc.element.body
    sectPr = body.find(f"{{{W_NS}}}sectPr")
    if sectPr is not None:
        sectPr.addprevious(el)
    else:
        body.append(el)


TOKEN_RE = re.compile(r"(\[\[cite:[0-9,\s]+\]\]|\*\*[^*]+\*\*|\*[^*]+\*|__[^_]+__|\^\^[^^]+\^\^)")


def make_text_run(text, bold=False, italic=False, sz_halfpt=None, font_name=None, sup=False, sub=False):
    r = w_el("r")
    rPr = w_el("rPr")
    has_rPr = False
    if font_name:
        rPr.append(w_el("rFonts", ascii=font_name, eastAsia=font_name, hAnsi=font_name, cs=font_name))
        has_rPr = True
    if bold:
        rPr.append(w_el("b"))
        has_rPr = True
    if italic:
        rPr.append(w_el("i"))
        has_rPr = True
    if sz_halfpt is not None:
        rPr.append(w_el("sz", val=str(sz_halfpt)))
        rPr.append(w_el("szCs", val=str(sz_halfpt)))
        has_rPr = True
    if sup:
        rPr.append(w_el("vertAlign", val="superscript"))
        has_rPr = True
    elif sub:
        rPr.append(w_el("vertAlign", val="subscript"))
        has_rPr = True
    if has_rPr:
        r.append(rPr)
    t = w_el("t", xml_space="preserve")
    t.text = text
    r.append(t)
    return r


def append_rich_text(p_el, text, cite_engine, sz_halfpt=None, bold=False, italic=False):
    pos = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > pos:
            p_el.append(make_text_run(text[pos:m.start()], bold=bold, italic=italic, sz_halfpt=sz_halfpt))
        tok = m.group(0)
        if tok.startswith("[[cite:"):
            raw_nums = tok[7:-2]
            nums = [int(x.strip()) for x in raw_nums.split(",") if x.strip()]
            for run in cite_engine.build_csl_runs(nums):
                p_el.append(run)
        elif tok.startswith("**"):
            append_rich_text(p_el, tok[2:-2], cite_engine, sz_halfpt=sz_halfpt, bold=True, italic=italic)
        elif tok.startswith("*"):
            append_rich_text(p_el, tok[1:-1], cite_engine, sz_halfpt=sz_halfpt, bold=bold, italic=True)
        elif tok.startswith("__"):
            p_el.append(make_text_run(tok[2:-2], bold=bold, italic=italic, sub=True, sz_halfpt=sz_halfpt))
        elif tok.startswith("^^"):
            p_el.append(make_text_run(tok[2:-2], bold=bold, italic=italic, sup=True, sz_halfpt=sz_halfpt))
        pos = m.end()
    if pos < len(text):
        p_el.append(make_text_run(text[pos:], bold=bold, italic=italic, sz_halfpt=sz_halfpt))


def add_h1(doc, title_text):
    p = w_el("p")
    pPr = w_el("pPr")
    pPr.append(w_el("pStyle", val="Heading1"))
    pPr.append(w_el("keepNext"))
    pPr.append(w_el("spacing", before="160", after="60", line="264", lineRule="auto"))
    p.append(pPr)
    p.append(make_text_run(title_text, sz_halfpt=20, font_name="Times New Roman"))
    append_to_body(doc, p)


def add_h2(doc, title_text):
    p = w_el("p")
    pPr = w_el("pPr")
    pPr.append(w_el("pStyle", val="Heading2"))
    pPr.append(w_el("keepNext"))
    pPr.append(w_el("spacing", before="100", after="60", line="264", lineRule="auto"))
    p.append(pPr)
    r = w_el("r")
    rPr = w_el("rPr")
    rPr.append(w_el("rFonts", ascii="Times New Roman", eastAsia="Times New Roman",
                    hAnsi="Times New Roman", cs="Times New Roman"))
    rPr.append(w_el("b", val="0"))
    rPr.append(w_el("i"))
    rPr.append(w_el("sz", val="20"))
    r.append(rPr)
    t = w_el("t")
    t.text = title_text
    r.append(t)
    p.append(r)
    append_to_body(doc, p)


def add_body_p(doc, text, cite_engine, indent=True, after="80"):
    p = w_el("p")
    pPr = w_el("pPr")
    pPr.append(w_el("spacing", after=after))
    if indent:
        pPr.append(w_el("ind", firstLine="425"))
    pPr.append(w_el("jc", val="both"))
    p.append(pPr)
    append_rich_text(p, text, cite_engine)
    append_to_body(doc, p)


def add_numbered_item(doc, num_label, text, cite_engine):
    p = w_el("p")
    pPr = w_el("pPr")
    tabs = w_el("tabs")
    tabs.append(w_el("tab", val="left", pos="482"))
    pPr.append(tabs)
    pPr.append(w_el("spacing", after="40"))
    pPr.append(w_el("ind", left="482", hanging="340"))
    pPr.append(w_el("jc", val="both"))
    p.append(pPr)
    p.append(make_text_run(num_label))
    r_tab = w_el("r")
    r_tab.append(w_el("tab"))
    p.append(r_tab)
    append_rich_text(p, text, cite_engine)
    append_to_body(doc, p)


# ==============================================================================
# NATIVE OFFICE MATH (OMML) EQUATION BUILDER (Matching JUTI Table [60])
# ==============================================================================
def om_run(text, plain=False, bold=False):
    r = m_el("r")
    if plain or bold:
        mrPr = m_el("rPr")
        mrPr.append(m_el("sty", val="b" if bold else "p"))
        r.append(mrPr)
    wrPr = w_el("rPr")
    wrPr.append(w_el("rFonts", ascii="Cambria Math", hAnsi="Cambria Math"))
    r.append(wrPr)
    t = m_el("t")
    t.text = text
    r.append(t)
    return r


def om_sub(base_nodes, sub_nodes):
    ss = m_el("sSub")
    e = m_el("e")
    for n in base_nodes:
        e.append(n)
    s = m_el("sub")
    for n in sub_nodes:
        s.append(n)
    ss.append(e)
    ss.append(s)
    return ss


def om_sup(base_nodes, sup_nodes):
    ss = m_el("sSup")
    e = m_el("e")
    for n in base_nodes:
        e.append(n)
    s = m_el("sup")
    for n in sup_nodes:
        s.append(n)
    ss.append(e)
    ss.append(s)
    return ss


def om_subsup(base_nodes, sub_nodes, sup_nodes):
    ss = m_el("sSubSup")
    e = m_el("e")
    for n in base_nodes:
        e.append(n)
    sb = m_el("sub")
    for n in sub_nodes:
        sb.append(n)
    sp = m_el("sup")
    for n in sup_nodes:
        sp.append(n)
    ss.append(e)
    ss.append(sb)
    ss.append(sp)
    return ss


def om_frac(num_nodes, den_nodes):
    f = m_el("f")
    num = m_el("num")
    for n in num_nodes:
        num.append(n)
    den = m_el("den")
    for n in den_nodes:
        den.append(n)
    f.append(num)
    f.append(den)
    return f


def om_sum(sub_nodes, sup_nodes, expr_nodes):
    nary = m_el("nary")
    pr = m_el("naryPr")
    pr.append(m_el("chr", val="\u2211"))
    nary.append(pr)
    sb = m_el("sub")
    for n in sub_nodes:
        sb.append(n)
    sp = m_el("sup")
    for n in sup_nodes:
        sp.append(n)
    e = m_el("e")
    for n in expr_nodes:
        e.append(n)
    nary.append(sb)
    nary.append(sp)
    nary.append(e)
    return nary


def add_equation(doc, om_nodes, eq_num):
    """Exact 3-column borderless JUTI equation table (850 | 8335 | 850 dxa) with native OMML."""
    tbl = w_el("tbl")
    tblPr = w_el("tblPr")
    tblPr.append(w_el("tblW", w="10035", type="dxa"))
    tblPr.append(w_el("jc", val="center"))
    bdr = w_el("tblBorders")
    for b in ("top", "left", "bottom", "right", "insideH", "insideV"):
        bdr.append(w_el(b, val="nil"))
    tblPr.append(bdr)
    tblPr.append(w_el("tblLayout", type="fixed"))
    cm = w_el("tblCellMar")
    cm.append(w_el("top", w="50", type="dxa"))
    cm.append(w_el("left", w="0", type="dxa"))
    cm.append(w_el("bottom", w="50", type="dxa"))
    cm.append(w_el("right", w="0", type="dxa"))
    tblPr.append(cm)
    tbl.append(tblPr)

    grid = w_el("tblGrid")
    for cw in (850, 8335, 850):
        grid.append(w_el("gridCol", w=str(cw)))
    tbl.append(grid)

    tr = w_el("tr")
    trPr = w_el("trPr")
    trPr.append(w_el("cantSplit"))
    trPr.append(w_el("jc", val="center"))
    tr.append(trPr)

    # Col 1 (empty balancer)
    tc1 = w_el("tc")
    tcPr1 = w_el("tcPr")
    tcPr1.append(w_el("tcW", w="850", type="dxa"))
    tcPr1.append(w_el("vAlign", val="center"))
    tc1.append(tcPr1)
    p1 = w_el("p")
    p1.append(w_el("pPr"))
    tc1.append(p1)
    tr.append(tc1)

    # Col 2 (centered OMML)
    tc2 = w_el("tc")
    tcPr2 = w_el("tcPr")
    tcPr2.append(w_el("tcW", w="8335", type="dxa"))
    tcPr2.append(w_el("vAlign", val="center"))
    tc2.append(tcPr2)
    p2 = w_el("p")
    pPr2 = w_el("pPr")
    pPr2.append(w_el("spacing", after="0", line="240", lineRule="auto"))
    pPr2.append(w_el("jc", val="center"))
    p2.append(pPr2)
    omp = m_el("oMathPara")
    om = m_el("oMath")
    for n in om_nodes:
        om.append(n)
    omp.append(om)
    p2.append(omp)
    tc2.append(p2)
    tr.append(tc2)

    # Col 3 (right-aligned number)
    tc3 = w_el("tc")
    tcPr3 = w_el("tcPr")
    tcPr3.append(w_el("tcW", w="850", type="dxa"))
    tcPr3.append(w_el("vAlign", val="center"))
    tc3.append(tcPr3)
    p3 = w_el("p")
    pPr3 = w_el("pPr")
    pPr3.append(w_el("spacing", after="0", line="240", lineRule="auto"))
    pPr3.append(w_el("jc", val="right"))
    p3.append(pPr3)
    p3.append(make_text_run(f"({eq_num})"))
    tc3.append(p3)
    tr.append(tc3)

    tbl.append(tr)
    append_to_body(doc, tbl)


# ==============================================================================
# JUTI BOOKTABS TABLE & FIGURE BUILDERS
# ==============================================================================
def add_juti_table(doc, table_num, caption_text, headers, rows, col_widths_dxa, alignments=None):
    """Creates an exact JUTI booktabs table with caption above."""
    # Caption paragraph above table
    pcap = w_el("p")
    pPr = w_el("pPr")
    pPr.append(w_el("keepNext"))
    pPr.append(w_el("spacing", before="120", after="80", line="240", lineRule="auto"))
    pPr.append(w_el("jc", val="center"))
    pcap.append(pPr)
    pcap.append(make_text_run(f"Table {table_num}. ", bold=True, sz_halfpt=16))
    pcap.append(make_text_run(caption_text, sz_halfpt=16))
    append_to_body(doc, pcap)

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
    cm.append(w_el("top", w="40", type="dxa"))
    cm.append(w_el("left", w="65", type="dxa"))
    cm.append(w_el("bottom", w="40", type="dxa"))
    cm.append(w_el("right", w="65", type="dxa"))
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
        if is_header or (len(rows) <= 12 and not is_last):
            pp.append(w_el("keepNext"))
        pp.append(w_el("spacing", after="0", line="240", lineRule="auto"))
        if align != "left":
            pp.append(w_el("jc", val=align))
        p.append(pp)

        raw = str(text)
        if is_header:
            p.append(make_text_run(raw.replace("**", ""), bold=True, sz_halfpt=16))
        else:
            # Support full or partial inline **bold** segments inside table cells
            pos = 0
            for bm in re.finditer(r"\*\*([^*]+)\*\*", raw):
                if bm.start() > pos:
                    p.append(make_text_run(raw[pos:bm.start()], sz_halfpt=16))
                p.append(make_text_run(bm.group(1), bold=True, sz_halfpt=16))
                pos = bm.end()
            if pos < len(raw):
                p.append(make_text_run(raw[pos:], sz_halfpt=16))
        tc.append(p)
        return tc

    # Header row
    tr_h = w_el("tr")
    trPr_h = w_el("trPr")
    trPr_h.append(w_el("cantSplit"))
    trPr_h.append(w_el("tblHeader"))
    trPr_h.append(w_el("jc", val="center"))
    tr_h.append(trPr_h)
    for h_txt, cw, al in zip(headers, col_widths_dxa, alignments):
        tr_h.append(make_cell(h_txt, cw, is_header=True, align=al))
    tbl.append(tr_h)

    # Data rows
    for r_idx, row in enumerate(rows):
        is_last = (r_idx == len(rows) - 1)
        tr = w_el("tr")
        trPr = w_el("trPr")
        trPr.append(w_el("cantSplit"))
        trPr.append(w_el("jc", val="center"))
        tr.append(trPr)
        for val, cw, al in zip(row, col_widths_dxa, alignments):
            tr.append(make_cell(val, cw, is_header=False, is_last=is_last, align=al))
        tbl.append(tr)

    append_to_body(doc, tbl)
    # Small spacer after table
    sp = w_el("p")
    spPr = w_el("pPr")
    spPr.append(w_el("spacing", after="60", line="120", lineRule="auto"))
    sp.append(spPr)
    append_to_body(doc, sp)


def add_juti_figure(doc, fig_num, img_path, caption_text, width_in=6.55):
    """Adds centered figure + JUTI bold-label caption below."""
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    # Respect aspect ratio, cap max height so never overflows page
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    aspect = h_px / w_px
    w_use = width_in
    if w_use * aspect > 4.6:
        w_use = 4.6 / aspect
    run.add_picture(str(img_path), width=Inches(w_use))

    pcap = w_el("p")
    pPr = w_el("pPr")
    pPr.append(w_el("spacing", after="160", line="240", lineRule="auto"))
    pPr.append(w_el("jc", val="center"))
    pcap.append(pPr)
    pcap.append(make_text_run(f"Fig. {fig_num}. ", bold=True, sz_halfpt=16))
    pcap.append(make_text_run(caption_text, sz_halfpt=16))
    append_to_body(doc, pcap)


def add_algorithm_box(doc, title, lines):
    """Adds clean IEEE/JUTI-style Algorithm pseudocode block with top/bottom rules."""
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
    cm.append(w_el("top", w="45", type="dxa"))
    cm.append(w_el("left", w="90", type="dxa"))
    cm.append(w_el("bottom", w="45", type="dxa"))
    cm.append(w_el("right", w="90", type="dxa"))
    tblPr.append(cm)
    tbl.append(tblPr)
    grid = w_el("tblGrid")
    grid.append(w_el("gridCol", w="9600"))
    tbl.append(grid)

    # Header row
    tr1 = w_el("tr")
    tr1.append(w_el("trPr"))
    tc1 = w_el("tc")
    tcPr1 = w_el("tcPr")
    tcPr1.append(w_el("tcW", w="9600", type="dxa"))
    cb1 = w_el("tcBorders")
    cb1.append(w_el("top", val="single", sz="10", space="0", color="000000"))
    cb1.append(w_el("bottom", val="single", sz="6", space="0", color="000000"))
    tcPr1.append(cb1)
    tc1.append(tcPr1)
    p_h = w_el("p")
    pp_h = w_el("pPr")
    pp_h.append(w_el("keepNext"))
    pp_h.append(w_el("spacing", after="0", line="240", lineRule="auto"))
    p_h.append(pp_h)
    p_h.append(make_text_run(title, bold=True, sz_halfpt=17))
    tc1.append(p_h)
    tr1.append(tc1)
    tbl.append(tr1)

    # Body row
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
        pp.append(w_el("spacing", after="15", line="230", lineRule="auto"))
        p.append(pp)
        # Bold leading keywords like Input:, Output:, Phase
        m = re.match(r"^(\s*\d+:\s+)?(Input:|Output:|Phase \d+[^:]*:|while|for|if|else|return)", ln)
        if m:
            prefix = ln[:m.end()]
            rest = ln[m.end():]
            p.append(make_text_run(prefix, bold=True, sz_halfpt=16, font_name="Consolas"))
            p.append(make_text_run(rest, sz_halfpt=16, font_name="Consolas"))
        else:
            p.append(make_text_run(ln, sz_halfpt=16, font_name="Consolas"))
        tc2.append(p)

    tr2.append(tc2)
    tbl.append(tr2)
    append_to_body(doc, tbl)
    sp = w_el("p")
    spPr = w_el("pPr")
    spPr.append(w_el("spacing", after="80", line="120", lineRule="auto"))
    sp.append(spPr)
    append_to_body(doc, sp)


# ==============================================================================
# FRONT-MATTER UPDATER (Title, 2 Authors w/ ORCID icons, Affiliation, Table 0)
# ==============================================================================
def update_front_matter(doc):
    body = doc.element.body
    children = list(body)

    # P[0]: Title
    p0 = children[0]
    for r in list(p0.findall(f"{{{W_NS}}}r")):
        p0.remove(r)
    p0.append(make_text_run(PAPER_TITLE, bold=True, sz_halfpt=32))

    # P[1]: Authors -> Farell Alvaro Theriono * [ORCID rId8], Handri Santoso [ORCID rId10], Mickhael Niklas [ORCID rId11]
    p1 = children[1]
    # Collect the 3 existing green ORCID drawing runs directly from the JUTI template
    orcid_runs = [el for el in list(p1) if el.tag.split("}")[-1] == "r" and el.find(f".//{{{W_NS}}}drawing") is not None]
    assert len(orcid_runs) == 3, f"Expected 3 ORCID badge runs in template P[1], found {len(orcid_runs)}"
    # Clear all non-pPr children and rebuild cleanly with exact 12pt bold author formatting
    for el in list(p1):
        if el.tag.split("}")[-1] != "pPr":
            p1.remove(el)

    def make_author_run(txt, bold=True, sup=False):
        r = w_el("r")
        rPr = w_el("rPr")
        if bold:
            rPr.append(w_el("b"))
        else:
            rPr.append(w_el("bCs"))
        rPr.append(w_el("color", val="000000"))
        rPr.append(w_el("sz", val="24"))
        rPr.append(w_el("szCs", val="24"))
        if sup:
            rPr.append(w_el("vertAlign", val="superscript"))
        r.append(rPr)
        t = w_el("t", xml_space="preserve")
        t.text = txt
        r.append(t)
        return r

    p1.append(make_author_run("Farell Alvaro Theriono "))
    p1.append(make_author_run("*", bold=False, sup=True))
    p1.append(make_text_run(" "))
    p1.append(orcid_runs[0])
    p1.append(make_author_run(", Mickhael Niklas "))
    p1.append(orcid_runs[1])
    p1.append(make_author_run(", Handri Santoso "))
    p1.append(orcid_runs[2])

    # P[2]: Affiliation (keep clean Universitas Pradita address, strip proofErr)
    p2 = children[2]
    for el in list(p2):
        if el.tag.split("}")[-1] != "pPr":
            p2.remove(el)
    p2.append(make_text_run(
        "Department of Informatics Program, Universitas Pradita, Jl. Gading Serpong Boulevard "
        "No. 1 Tower 1, Kabupaten Tangerang 15810, Banten, Indonesia",
        italic=True, sz_halfpt=16
    ))

    # P[3]: Table 0 (ARTICLE INFO | spacer | ABSTRACT)
    tbl0 = children[3]
    tcs = tbl0.findall(f".//{{{W_NS}}}tc")
    tc_left, tc_mid, tc_right = tcs[0], tcs[1], tcs[2]

    # Rebuild Left Cell (ARTICLE INFO, Keywords, Corresponding Author, Article history)
    for p in list(tc_left.findall(f"{{{W_NS}}}p")):
        tc_left.remove(p)

    def add_info_p(parent, txt, sz=16, italic=True, before=None, after="0"):
        p = w_el("p")
        pPr = w_el("pPr")
        sp_attrs = {"after": after, "line": "264", "lineRule": "auto"}
        if before:
            sp_attrs["before"] = before
        pPr.append(w_el("spacing", **sp_attrs))
        p.append(pPr)
        p.append(make_text_run(txt, italic=italic, sz_halfpt=sz))
        parent.append(p)

    add_info_p(tc_left, "ARTICLE INFO", sz=19, italic=False, after="80")
    add_info_p(tc_left, "Keywords:", sz=16, italic=True, after="0")
    for kw in KEYWORDS:
        add_info_p(tc_left, kw, sz=16, italic=True, after="0")
    add_info_p(tc_left, "* Corresponding author:", sz=16, italic=True, before="160", after="0")
    add_info_p(tc_left, "farell.alvaro@student.pradita.ac.id", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Article history:", sz=16, italic=True, before="160", after="0")
    add_info_p(tc_left, "Received: xxx, xxx", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Revised: xxx, xxx", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Accepted: xxx, xxx", sz=16, italic=True, after="0")
    add_info_p(tc_left, "Available online: xxx, xxx", sz=16, italic=True, after="0")

    # Rebuild Right Cell (ABSTRACT)
    for p in list(tc_right.findall(f"{{{W_NS}}}p")):
        tc_right.remove(p)
    add_info_p(tc_right, "ABSTRACT", sz=19, italic=False, after="80")
    p_abs = w_el("p")
    pPr_a = w_el("pPr")
    pPr_a.append(w_el("spacing", after="0"))
    pPr_a.append(w_el("jc", val="both"))
    p_abs.append(pPr_a)
    p_abs.append(make_text_run(ABSTRACT_TEXT, sz_halfpt=18))
    tc_right.append(p_abs)

    # Remove all body elements after P[4] except <w:sectPr>
    for el in list(body)[5:]:
        if el.tag.split("}")[-1] != "sectPr":
            body.remove(el)


# ==============================================================================
# MAIN MANUSCRIPT BODY COMPOSITION
# ==============================================================================
def populate_manuscript(doc, ce):
    # ==========================================================================
    # 1. INTRODUCTION
    # ==========================================================================
    add_h1(doc, "1. Introduction")

    add_body_p(doc, (
        "Urban traffic congestion at signalized intersections generates chronic commute delays, excess "
        "fuel consumption, and localized emissions along rapidly urbanizing arterial corridors. Fixed-time "
        "municipal controllers repeatedly allocate static green durations regardless of asymmetric directional "
        "demand, accumulating standing queues on dominant arterials while leaving minor legs over-served or "
        "delayed under unnecessarily long cycles. Consequently, bio-inspired metaheuristics\u2014particularly "
        "swarm intelligence and evolutionary computation\u2014have attracted sustained interest as derivative-free "
        "solvers for traffic signal control (TSC) [[cite:1,2]]."
    ), ce)

    add_body_p(doc, (
        "Southeast Asian mixed traffic exhibits physical behaviors fundamentally different from lane-disciplined "
        "Western streams. Under the Indonesian Highway Capacity Manual (IHCM/MKJI 1997) [[cite:3]], high "
        "motorcycle shares filter beside stalled four-wheelers into advanced waiting boxes, altering "
        "approach-width saturation flow rates and passenger-car-unit (PCU) equivalences, while classical "
        "Webster analytical formulas determine delay-minimizing cycles strictly as functions of critical flow "
        "ratios and physical lost time [[cite:4]]. Recent Indonesian empirical studies quantify local base "
        "saturation flow departures and dynamic PCUs [[cite:5,6]], whereas simulation and fuzzy-Webster "
        "extensions adapt fixed-time splits using priority metrics [[cite:7,8]]. Although deep reinforcement "
        "learning (DRL) enables step-by-step adaptive signal control where inductive loops or connected "
        "sensors exist [[cite:9]], isolated municipal intersections lacking real-time telemetry rely on periodic "
        "pretimed re-optimization over empirically calibrated demand models."
    ), ce)

    add_body_p(doc, (
        "Nadir top-down unmanned aerial vehicles (UAVs) overcome oblique roadside perspective distortion and "
        "inter-vehicle occlusion, enabling simultaneous geometric, modal, and phase-discharge observation as "
        "established by the pNEUMA multi-drone dataset and subsequent urban aerial surveys [[cite:10,11,12]]. "
        "Paired with traffic simulators ranging from microscopic SUMO models [[cite:13]] to discrete-time "
        "point-queue surrogates, overhead UAV captures can parameterize junction capacity directly from the "
        "field. Nonetheless, tropical intersections remain challenging for aerial extraction because compact "
        "motorcycles cluster densely during red phases and overhanging trees obscure mid-block arrival tails."
    ), ce)

    add_body_p(doc, (
        "On the optimization front, population-based solvers navigate low- and moderate-dimensional signal "
        "timing spaces through contrasting search mechanics. Canonical Particle Swarm Optimization (PSO) "
        "with Clerc\u2013Kennedy constriction updates continuous velocity momentum toward personal and global "
        "attractors [[cite:14,15]]. Artificial Bee Colony (ABC) applies probabilistic onlookers and single-coordinate "
        "perturbations paired with abandonment scout resets [[cite:16,17]]. Differential Evolution (DE/rand/1/bin) "
        "[[cite:18]] exploits vector difference perturbations, whereas real-coded Genetic Algorithms (GA) "
        "recombine continuous chromosomes via simulated binary crossover (SBX) and polynomial mutation [[cite:19]]. "
        "In accordance with the No Free Lunch (NFL) theorem [[cite:20]], hybridizing operators only yields "
        "practical benefit when search landscape multimodality, constraint geometry, and evaluation noise "
        "exploit distinct strengths of both component heuristics rather than being equally solved by either alone."
    ), ce)

    add_body_p(doc, (
        "Scrutinizing swarm TSC, hybrid metaheuristic, and UAV-calibration literature highlights three "
        "recurrent methodological caveats across empirical signal optimization studies. First, several prior "
        "swarm TSC benchmarks [[cite:21,22,23,24]] evaluate against static municipal plans or synthetic "
        "demands without comparing analytical Webster/MKJI timing under its matched objective [[cite:3,4,7,8]], "
        "optimize over a single noise realization, or combine delay and queue linearly despite near-unit "
        "Little's Law proportionality. Second, PSO\u2013ABC hybrid variants studied in routing [[cite:25]], "
        "feature selection [[cite:26]], and task scheduling [[cite:27]] often change swarm inertia weights relative to "
        "standalone PSO [[cite:15]] or leave scout abandonment inactive, leaving open whether hybridization adds "
        "value on smooth 4-D green-split optimization [[cite:20]]. Third, aerial pipelines pairing Ultralytics "
        "YOLO11 OBB [[cite:28,29,30,31]] with ByteTrack trajectory association [[cite:32,33]] rarely verify "
        "out-of-sample frame accuracy, quantify tree-canopy track attrition, or test cross-session MKJI calibration "
        "with cyclostationary arterial arrivals [[cite:34,35]]."
    ), ce)

    add_body_p(doc, "To resolve these gaps with full empirical transparency, this work makes four contributions:", ce, after="40")

    add_numbered_item(doc, "1.", (
        "We develop and audit a 4K nadir UAV extraction pipeline combining ORB+RANSAC homography alignment, "
        "YOLO11m-OBB four-wheeler detection with 18 px spatial deduplication, background-residual motorcycle "
        "extraction, and Dual-Line input\u2013output (I/O) conservation, validated across three ground-truth "
        "tiers: 12 development frames (427 vehicles), 12 disjoint unseen frames (424 vehicles), and 60 moving "
        "stop-line crossings with 95% Wilson confidence intervals, plus explicit ByteTrack survivorship auditing."
    ), ce)
    add_numbered_item(doc, "2.", (
        "We construct and blindly validate a per-arm MKJI 1997 discrete-time point-queue simulator featuring "
        "empirically bounded physical lost time (L = 16.0 s/cycle), full dedicated slip-lane LTOR removal "
        "(EAST 25.4%, NORTH 77.0% aligned to effective width We), Morning-fitted saturation scaling "
        "(F__calib__ = 0.5800), and a 10-decile Morning-fitted cyclostationary upstream platoon clock evaluated "
        "blindly on unseen Midday traffic."
    ), ce)
    add_numbered_item(doc, "3.", (
        "We conduct a unified, unconfounded dual-objective benchmark covering Equity-Penalized Delay "
        "(J__eq__ = W__avg__ + 0.50\u00b7max__d__ W__d__ + P) and Webster-aligned Mean Delay (W__avg__) at "
        "matched T = 275.0 s (\u0394t = 0.5 s), R = 5 CRN replications, identical Clerc\u2013Kennedy coefficients, "
        "active Phase-2/Phase-3 ablations (stagnation threshold 4), equal-compute (3,000 calls/run) overfit "
        "tests (R = 1, R = 5, R = 5 + Top-10 validation re-ranking, and R = 15), proportional-shedding and "
        "unclamped Webster references, and a 25,250-evaluation leakage-free validation-to-test 4-D grid."
    ), ce)
    add_numbered_item(doc, "4.", (
        "We execute six separately accounted experimental suites (1,100 primary J__eq__ runs, 750 W__avg__ runs, "
        "180 compute-matched R = 1 runs, 900 equal-compute re-ranking and R = 15 runs, 1,600 sensitivity runs "
        "across 40 parameter cells, and 1,120 dual J__eq__/W__avg__ 2-D regime-map runs with 95% confidence "
        "intervals), deriving relative equivalence margins (\u00b13% and \u00b15%) from local simulator "
        "|\u2202J/\u2202g| sensitivity and mapping delay\u2013equity Pareto trade-offs against analytical Webster."
    ), ce)

    add_body_p(doc, (
        "The remainder of this paper is organized as follows. Section 2 reviews analytical, DRL, swarm, and "
        "UAV-calibrated TSC literature. Section 3 details the 4K aerial pipeline, three-tier CV accuracy audit, "
        "per-arm MKJI simulator physics, dual-objective optimizer setup, leakage-free grid protocol, and "
        "TOST statistical framework. Section 4 analyzes blind cross-session validation, dual-objective OOS "
        "benchmarks, R = 1 vs. R = 5 generalization, unconfounded ablations, sensitivity sweeps, and limitations. "
        "Section 5 concludes the study."
    ), ce)

    # ==========================================================================
    # 2. RELATED WORK
    # ==========================================================================
    add_h1(doc, "2. Related work")

    add_h2(doc, "2.1. Analytical, reinforcement learning, and swarm traffic signal control")
    add_body_p(doc, (
        "Classical analytical models remain foundational in isolated fixed-time signal design. Built on "
        "Webster's critical-flow cycle approximation [[cite:4]] and Indonesian Highway Capacity Manual (IHCM/MKJI "
        "1997) adjustment procedures [[cite:3]], analytical green splits balance saturation ratios rapidly when "
        "demand stays comfortably below capacity. Kim et al. [[cite:7]] evaluated Webster-derived fixed plans "
        "against priority metrics inside SUMO simulation [[cite:13]], while Ali et al. [[cite:8]] modified "
        "Webster formulations with fuzzy rules for isolated junctions. Where real-time inductive loops or "
        "V2X infrastructure exist, Saadi et al. [[cite:9]] surveyed RL and DRL agents capable of cycle-free "
        "phase switching. In contrast, municipal fixed-time corridors lacking live controllers require offline "
        "simulation-based optimization [[cite:1,2]]."
    ), ce)
    add_body_p(doc, (
        "Within bio-inspired TSC, Garcia-Nieto et al. [[cite:21]] optimized urban cycle programs using PSO "
        "inside microscopic simulation, outperforming conventional municipal timings. Celtek et al. [[cite:22]] "
        "explored social-learning swarm controllers, Fu et al. [[cite:23]] applied ant-inspired labor division "
        "to reduce simulated urban delays, and Luki\u0107 et al. [[cite:24]] integrated hybrid swarm search with "
        "multi-criteria evaluation for urban signal plans. Because fixed-time splits depend smoothly on critical "
        "flow ratios while stochastic queueing injects seed noise, testing metaheuristics both without and with "
        "active scout resets clarifies true hybridization value; many prior swarm TSC benchmarks [[cite:21,22,23,24]] "
        "also blend delay and queue linearly despite Little's Law proportionality or omit comparisons against "
        "constrained analytical Webster timing under its native mean-delay criterion."
    ), ce)

    add_h2(doc, "2.2. Hybrid PSO\u2013ABC and unconfounded evolutionary benchmarking")
    add_body_p(doc, (
        "Because PSO [[cite:14,15]] provides fast collective velocity tracking toward personal and global best "
        "positions whereas ABC [[cite:16,17]] performs stochastic coordinate perturbations and abandonment "
        "restarts, hybrid PSO\u2013ABC variants have been proposed across diverse non-TSC domains, including "
        "multi-objective tour-route optimization [[cite:25]], adaptive multi-layer feature selection [[cite:26]], "
        "and hierarchical cloud task scheduling [[cite:27]]. However, gains observed on high-dimensional "
        "combinatorial or multimodal landscapes do not automatically transfer to smooth, low-dimensional (4-D) "
        "pretimed green splits [[cite:20]]. Furthermore, omitting competitive continuous baselines such as "
        "DE/rand/1/bin [[cite:18]] and SBX real-coded GA [[cite:19]]\u2014or altering constriction weights between "
        "standalone and hybrid PSO\u2013ABC\u2014confounds mechanism attribution. Matched Clerc\u2013Kennedy "
        "parameters (w = 0.7298, c__1__ = c__2__ = 1.49618) [[cite:15]] paired with operator ablations isolate "
        "true hybridization value."
    ), ce)

    add_h2(doc, "2.3. UAV traffic monitoring, oriented detection, and multi-object tracking")
    add_body_p(doc, (
        "Nadir aerial traffic campaigns pioneered by pNEUMA [[cite:10]] and extended with automated trajectory "
        "anomaly screening and multimodal urban analytics [[cite:11,12]] capture wide intersection geometry "
        "without roadside occlusion. Because rotated top-down vehicles poorly align with axis-aligned boxes, "
        "oriented bounding box (OBB) formulations standardized in DOTA [[cite:29]] and Ultralytics YOLO11 aerial "
        "vehicle implementations [[cite:28,30,31]] improve localized car and heavy-vehicle orientation. "
        "Multi-object trackers such as ByteTrack [[cite:32]] and dual detection\u2013tracking pipelines "
        "[[cite:33]] convert detections into intersection trajectories, yet downstream simulation accuracy "
        "hinges critically on quantifying frame-level precision\u2013recall, moving crossing recall across tree "
        "shadows, trajectory ID attrition, and resulting PCU sensitivity."
    ), ce)

    add_h2(doc, "2.4. Heterogeneous capacity calibration and queuing consistency")
    add_body_p(doc, (
        "Empirical Indonesian intersection surveys [[cite:5,6]] confirm that commercial side friction, narrow "
        "effective widths, and heavy motorcycle shares significantly alter base saturation flows relative to "
        "standardized Western defaults [[cite:3]]. Calibration studies in SUMO [[cite:13,34]] and non-lane mixed "
        "queuing analyses [[cite:35]] further show that realistic intergreen clearance, start-up lost times, and "
        "left-turn bypass flows govern cycle stability. Crucially, when validating a point-queue simulator against "
        "long-segment UAV counts N__in__(t) \u2212 N__out__(t), researchers must strip free-flow moving "
        "occupancy before comparing against point-queue length [[cite:36]], diagnose ID-loss attrition when paired "
        "travel times diverge from segment conservation, and calibrate parameters exclusively on one session "
        "before blind cross-session testing."
    ), ce)

    # ==========================================================================
    # 3. METHODOLOGY
    # ==========================================================================
    add_h1(doc, "3. Methodology")

    add_h2(doc, "3.1. End-to-End Research Framework and Experimental Environment")
    add_body_p(doc, (
        "Fig. 1 presents the seven-stage methodology connecting 4K nadir UAV recordings to statistically "
        "verified signal timing optimization. Stage 1 captures daytime UAV hover footage and eliminates wind "
        "drift via ORB+RANSAC homography registration. Stage 2 extracts four-wheelers via YOLO11m-OBB with "
        "post-track 18 px NMS deduplication and motorcycles via temporal background residuals, audited across "
        "development frames (427 GT), unseen OOS frames (424 GT), moving stop-line crossings (60 GT with 95% "
        "Wilson CIs), and ByteTrack survivorship bias. Stage 3 performs Dual-Line I/O moving decomposition, fits a "
        "Morning-only MKJI capacity scalar (F__calib__ = 0.5800, audited across 1.5\u20132.5 s saturation gaps) "
        "plus a Morning 10-decile cyclostationary arterial feeder, and executes blind Morning-to-Midday "
        "cross-session tests with matched 44 m/38 m FOV truncation and independent main-lane delay intervals. "
        "Stages 4\u20136 run 1,100 primary J__eq__ runs (900 core + 200 active ablations), 750 W__avg__ runs, "
        "180 compute-matched R = 1 runs, 900 equal-compute re-ranking and R = 15 runs, 1,600 sensitivity sweeps "
        "(40 cells incl. uniform vs. cyclostationary arrival invariance), 1,120 dual J__eq__/W__avg__ 2-D "
        "regime-map runs, and a 25,250-evaluation leakage-free validation-to-test 4-D grid. Stage 7 evaluates "
        "every solution blindly over 100 unseen test seeds via k = 5 Friedman, Holm-Wilcoxon, and multi-margin "
        "Wilcoxon TOST (\u00b13% and \u00b15% relative margins grounded in local |\u2202J/\u2202g|, plus \u00b11.0, "
        "\u00b11.5, and \u00b12.0 s). Table 1 lists hardware and software specifications."
    ), ce)

    add_juti_figure(
        doc, 1, FIG_DIR / "fig1_research_framework.png",
        "End-to-end research pipeline connecting 4K nadir UAV visual validation, blind cyclostationary MKJI "
        "point-queue calibration (F_calib = 0.5800, L = 16.0 s, matched FOV truncation), dual-objective R = 5 CRN "
        "and elite re-ranking optimization, multi-margin TOST (+/-3%/+/-5%), paired grid checks, and dual 2-D regime maps.",
        width_in=6.60
    )

    add_juti_table(
        doc, 1,
        "Experimental hardware and software environment.",
        ["Component", "Specification"],
        [
            ["CPU / Parallelization", "Intel Core i5-12500H (12 cores / 16 threads, ProcessPoolExecutor 14 workers)"],
            ["GPU Acceleration", "NVIDIA GeForce RTX 3050 Mobile (4 GB GDDR6 VRAM, CUDA YOLO11m-OBB inference)"],
            ["Memory / OS", "16 GB DDR4-3200 MHz RAM / Windows 11 64-bit"],
            ["Vision & Tracking", "Python 3.12, Ultralytics YOLO11m-OBB [28] (DOTAv1, imgsz = 1280), OpenCV 4.10, ByteTrack [32]"],
            ["Sim / Optimizers / Stats", "Pure Python 3.12 point-queue & metaheuristic kernels; NumPy/SciPy statistical suite"],
        ],
        [2400, 7200],
        ["left", "left"]
    )

    add_h2(doc, "3.2. Real 4K UAV Field Extraction and Three-Tier CV Accuracy Audit")
    add_body_p(doc, (
        "Aerial video was recorded using a hovering quadcopter at nadir perspective over a four-approach "
        "signalized intersection marked with a central yellow box junction (3840 \u00d7 2160 px at 59.94 fps, "
        "11 min 33 s total). Two stable segments\u2014Morning Session (11:00 WIB, 00:00\u201304:32, 272 s) and "
        "Midday Session (12:00 WIB, 05:45\u201310:20, 275 s)\u2014were downsampled to 6 fps (stride 10, "
        "1920 \u00d7 1080 px, calibrated GSD = 13.85 px/m from median 60.9 px sedan length). ORB+RANSAC "
        "registration achieved 95.5% alignment inliers, correcting wind drift up to 35.1 px (Morning) and "
        "53.6 px (Midday). Because standard axis-aligned COCO detectors failed on rotated top-down bikes, we "
        "paired Ultralytics DOTAv1-pretrained YOLO11m-OBB [[cite:28,29,30,31]] for four-wheelers with an object-masked "
        "temporal median background-residual contour detector (120\u20131,150 px\u00b2, aspect ratio \u2264 3.5) for "
        "motorcycles, linked via dual ByteTrack [[cite:32,33]] across calibrated ROI gates (Fig. 2)."
    ), ce)

    add_juti_figure(
        doc, 2, FIG_DIR / "fig2_drone_roi_and_tracking.png",
        "4K UAV extraction and visual audit: (a) stabilized 1080p ROI showing upstream cyan gates (Line A), "
        "unoccluded red stop-line gates (Line B), green exits, and measured crosswalks; (b) live YOLO11m-OBB "
        "(Unseen 4W F1 = 0.981) and background-residual motorcycle (Unseen F1 = 0.886) trajectories.",
        width_in=6.60
    )

    add_body_p(doc, (
        "To prevent post-hoc overfitting of detection post-processing and directly verify traffic flow reliability, "
        "a single human annotator conducted a three-tier computer vision audit (explicitly disclosing single-annotator "
        "ground truthing without multi-rater IRR; Table 2). First, on 12 stratified development frames (Dev-12, "
        "427 GT vehicles), the 18 px centroid NMS deduplication threshold was calibrated, eliminating 9/11 "
        "overlapping YOLO11m-OBB duplicate boxes (4W precision 0.954 \u2192 0.991, F1 = 0.958) while static "
        "motorcycle recall inside densely packed red waiting boxes (Ruang Henti Khusus, RHK) stood at 0.750 "
        "(F1 = 0.826). Second, evaluating the frozen 18 px rule on 12 completely unseen hold-out frames "
        "(Unseen-12, 424 GT vehicles) confirmed zero threshold overfitting: NMS removed 7/7 duplicate 4W false "
        "positives cleanly (4W precision 0.971 \u2192 1.000, recall 0.964, F1 = 0.981, MAE = 0.75 veh/frame), "
        "with motorcycle precision = 0.973, recall = 0.814 (F1 = 0.886), and overall F1 = 0.943."
    ), ce)

    add_body_p(doc, (
        "Third, because intersection flow and capacity depend on moving Line-B crossings rather than static red-box "
        "snapshots, we manually verified 60 live moving vehicles crossing the stop line across all four legs "
        "(Cycle 2 full waves on WEST 157.6\u2013181.0 s, NORTH 185.2\u2013206.9 s, and SOUTH 215.2\u2013227.7 s, "
        "plus a peak EAST RHK discharge flush 114.1\u2013125.6 s). When longitudinal movement separates queued "
        "riders, moving recall reaches 96.4% for four-wheelers (27/28, 95% Wilson CI [82.3%, 99.4%]) and 93.8% "
        "for motorcycles (30/32, 95% Wilson CI [79.9%, 98.3%]; pooled 57/60 = 95.0%, 95% Wilson CI [86.3%, "
        "98.3%], 100.0% precision). Across full session CSVs, ByteTrack gap interpolation occurred on only 1.08% "
        "(547/50,462 steps across 700 clean Morning tracks) and 1.55% (744/48,153 steps across 634 clean Midday "
        "tracks). Propagating these verified detection biases shifts average PCU/vehicle (0.6316 baseline) by "
        "only \u22122.07% under moving crossing recall (0.6186) and at most \u22125.74% (0.5954) under static RHK recall."
    ), ce)

    add_juti_table(
        doc, 2,
        "Three-tier computer vision audit: Dev-12 threshold calibration, Unseen-12 OOS frames, and 4-arm moving crossings (with 95% Wilson CIs).",
        ["Audit Tier & Vehicle Class", "GT", "Det", "TP", "FP", "FN", "Precision", "Recall", "F1-Score", "MAE / Bias / 95% CI"],
        [
            ["Dev-12: 4-Wheeler (Post-18 px NMS)", "247", "231", "229", "2", "18", "**0.991**", "0.927", "**0.958**", "1.33 / \u22126.5% (NMS tuned)"],
            ["Dev-12: Motorcycle / All Post-NMS", "180 / 427", "147 / 378", "135 / 364", "12 / 14", "45 / 63", "0.918 / 0.963", "0.750 / 0.853", "0.826 / 0.904", "4.08 / \u221211.5% (pooled)"],
            ["**Unseen-12 (OOS): 4W Raw \u2192 Post-NMS**", "**247**", "245 \u2192 **238**", "238", "7 \u2192 **0**", "9", "0.971 \u2192 **1.000**", "**0.964**", "0.968 \u2192 **0.981**", "0.75 / \u22123.6% (7/7 FP pruned)"],
            ["Unseen-12 (OOS): Moto / All Post-NMS", "177 / **424**", "148 / 386", "144 / 382", "4 / 4", "33 / 42", "0.973 / **0.990**", "0.814 / **0.901**", "0.886 / **0.943**", "3.17 / \u22129.0% (OOS frames)"],
            ["**Moving Crossings (4 Arms, 95% CI)**", "**60**", "**57**", "**57**", "**0**", "**3**", "**1.000**", "**0.950**", "**0.974**", "**95% CI [86.3%, 98.3%]** (4W 96.4%, MC 93.8%)"],
            ["CSV Track Gap & PCU Shift Audit", "700 / 634 trk", "\u2014", "\u2014", "\u2014", "\u2014", "\u2014", "\u2014", "Gap: 1.08% / 1.55%", "PCU \u0394: \u22122.07% mov / \u22125.74% stat"],
        ],
        [2420, 720, 620, 520, 520, 520, 860, 720, 1000, 1700],
        ["left", "center", "center", "center", "center", "center", "center", "center", "center", "left"]
    )

    add_h2(doc, "3.3. Cyclostationary MKJI 1997 Simulator Physics, LTOR Coherency, and Survivorship Audit")
    add_body_p(doc, (
        "Because overhanging street foliage obscures the mid-block WEST approach while stop-line Line B remains "
        "completely unoccluded on all four approaches (Fig. 2a), Dual-Line I/O conservation N__in__(t) \u2212 "
        "N__out__(t) tracks segment vehicle count on the long-FOV EAST (43.96 m) and WEST (38.22 m) arterials. "
        "To eliminate two inconsistencies in point-queue validation, we decompose raw segment occupancy Q\u0304__IO__ "
        "strictly into delayed standing queues Q\u0302__delayed__ using empirical 10th-percentile free-flow traverse "
        "times \u03c4__free__ (5.50 s Morning / 5.61 s Midday on EAST; 5.14 s / 4.25 s on WEST) via (1), alongside "
        "cycle-closed Q\u0302__del,cc__ removing start-to-end boundary imbalance. Across all approaches, segment "
        "conservation yields all-vehicle control delay W__cons__ = Q\u0302__delayed__ / \u03bb__B__ via Little's "
        "Law [[cite:36]], while trajectory pairing between Line A and Line B measures individual transit excess "
        "W__paired__ via (2), explicitly stratified into main-lane vehicles (W__paired,main__) versus free slip-lane "
        "movers (W__paired,LTOR__) to diagnose ByteTrack ID-loss attrition under tree shadows and stalled queues:"
    ), ce)

    # Eq (1): Q_hat_delayed = max(0, Q_bar_IO - lambda_eff * tau_free)
    add_equation(doc, [
        om_sub([om_run("Q\u0302")], [om_run("delayed", plain=True)]),
        om_run(" = max(0, ", plain=True),
        om_sub([om_run("Q\u0304")], [om_run("IO", plain=True)]),
        om_run(" \u2212 "),
        om_sub([om_run("\u03bb")], [om_run("eff", plain=True)]),
        om_sub([om_run("\u03c4")], [om_run("free", plain=True)]),
        om_run(")"),
    ], 1)

    # Eq (2): W_paired = (1/N_pair) sum (t_B - t_A - tau_free)
    add_equation(doc, [
        om_sub([om_run("W")], [om_run("paired", plain=True)]),
        om_run(" = "),
        om_frac([om_run("1", plain=True)], [om_sub([om_run("N")], [om_run("pair", plain=True)])]),
        om_sum([om_run("k=1", plain=True)], [om_sub([om_run("N")], [om_run("pair", plain=True)])], [
            om_run("("),
            om_sub([om_run("t")], [om_run("B,k", plain=True)]),
            om_run(" \u2212 "),
            om_sub([om_run("t")], [om_run("A,k", plain=True)]),
            om_run(" \u2212 "),
            om_sub([om_run("\u03c4")], [om_run("free", plain=True)]),
            om_run(")", plain=True),
        ]),
    ], 2)

    add_body_p(doc, (
        "To reconcile approach pavement geometry with signal demand coherently, continuous left-turn slip-lane "
        "movements measured directly on stop-line trajectories are excluded from the signal queue on NORTH "
        "(77.0% bypass) and EAST (pooled 25.4%, corresponding to the dedicated bottom slip lane y > 685 px "
        "measuring 28.5% Morning and 21.7% Midday crossings that was subtracted when measuring main-lane effective "
        "width W__e__ = 8.41 m; session-specific EAST LTOR sensitivity is audited in Section 4.1), while SOUTH and "
        "WEST have 0% LTOR. To match camera field-of-view spatial censoring identically during queue validation, "
        "simulated standing queues on EAST (43.96 m corridor) and WEST (38.22 m corridor) are capped at physical "
        "jam capacities of 22 and 19 vehicles (3 lanes at ~6.0 m mixed-traffic jam spacing), respectively. "
        "Discharge wave tracking establishes the "
        "phase order EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH across eight onset gaps spanning 111.29\u2013116.44 s "
        "(median C = 115.1 s; note that without municipal controller logs, mild semi-actuated jitter cannot be "
        "excluded). Across nine discharge waves following green initiation, empirical start-up headway excess above "
        "sustained saturation averaged 1.18 s (median 0.84 s), grounding start-up lost time at l__s__ = 1.0 s. "
        "Paired with 3.0 s yellow, 1.0 s all-red clearance (r__all__ = 1.0 s), and 1.0 s usable yellow end-gain "
        "(e__g__ = 1.0 s), total physical lost time equals L = 4(3.0 + 1.0 + 1.0 \u2212 1.0) = 16.0 s/cycle "
        "(4.0 s effective intergreen per phase). Reconciled inside C = 115.1 s, the deployed field plan yields "
        "display greens g__real__ = [15.88, 41.32, 11.28, 30.62] s for [NORTH, EAST, SOUTH, WEST] (Fig. 3), "
        "with non-green red-plus-intergreen wait span defined in (3):"
    ), ce)

    # Eq (3): R_d = C - g_d, where C = sum g_d + L (since l_s = e_g = 1s -> y+r_all = 4s)
    add_equation(doc, [
        om_sub([om_run("R")], [om_run("d")]),
        om_run(" = C("), om_run("x", bold=True), om_run(") \u2212 "),
        om_sub([om_run("g")], [om_run("d")]),
        om_run(",    C("), om_run("x", bold=True), om_run(") = "),
        om_sum([om_run("d \u2208 D")], [], [om_sub([om_run("g")], [om_run("d")])]),
        om_run(" + 4(y + "), om_sub([om_run("r")], [om_run("all", plain=True)]), om_run(")"),
    ], 3)

    add_juti_figure(
        doc, 3, FIG_DIR / "fig3_signal_phase_and_volume.png",
        "Field timing audit and directional asymmetry: (a) stop-line discharge waves establishing the rigid "
        "EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH order inside C = 115.1 s; (b) hourly volumes across Easy "
        "(Midday Real), Medium (Morning Real), and Hard (Parametric 1.35x Stress Surge).",
        width_in=6.60
    )

    add_body_p(doc, (
        "Our discrete-time point-queue simulator implements per-arm MKJI 1997 lane capacity [[cite:3,5,6]]. Measured "
        "non-LTOR stop-line effective widths W__e__ = {NORTH: 6.23, EAST: 8.41, SOUTH: 6.35, WEST: 8.99} m yield "
        "basic saturation flows S__0,d__ = 600W__e,d__ = {3,738; 5,046; 3,810; 5,394} PCU/h. With protected "
        "emp__MC__ = 0.20 and emp__HV__ = 1.30 on observed composition (51.1% car, 46.8% motorcycle, 2.1% "
        "truck/bus \u21d2 0.6316 PCU/veh), fitting the single adjustment scalar F__calib__ strictly to Morning "
        "duration-weighted sustained saturation waves (gaps \u2264 1.8 s: EAST 4,538.0 veh/h, WEST 5,055.7 veh/h) "
        "gives F__calib__ = 0.5800 (leaving Midday completely unseen). Resulting capacities S__d__ = (S__0,d__ "
        "F__calib__ / 0.6316) / 3600 equal {NORTH: 0.9535, EAST: 1.2872, SOUTH: 0.9719, WEST: 1.3759} veh/s "
        "(3,433 to 4,953 veh/h). Furthermore, rather than assuming uniform Poisson arrivals on coordinated "
        "arterials, upstream Line-A timestamps from Morning only are normalized into 10 cycle deciles modulo the "
        "fixed upstream clock C__up__ = 115.1 s (EAST: 0.970, 1.866, 1.493, 0.821, 0.746, 0.970, 0.746, 1.045, "
        "0.746, 0.597; WEST: 0.690, 1.724, 0.345, 1.552, 0.862, 0.690, 1.724, 0.862, 0.517, 1.034), driving "
        "cyclostationary arrivals A__d__(t) after a 120 s warm-up via (4)\u2013(5) while retaining stationary "
        "uniform arrivals in sensitivity checks. Analytical Webster timing [[cite:4]] derives cycles via (6) from "
        "y__d__ = \u03bb__d__(1 \u2212 ltor__d__)/S__d__ and Y = \u2211y__d__, clamping C \u2208 [C__min__, "
        "C__max__] via iterative proportional shedding across ALL legs strictly exceeding G__min__ (preventing "
        "artificial infeasibility when boundary legs saturate at G__max__) alongside an unclamped reference:"
    ), ce)

    # Eq (4): Q_d(t+dt) = max(0, Q_d(t) + A_d(t) - delta_ov,d(t) * S_d)
    add_equation(doc, [
        om_sub([om_run("Q")], [om_run("d")]), om_run("(t + \u0394t) = "),
        om_run("max", plain=True), om_run("(0, "),
        om_sub([om_run("Q")], [om_run("d")]), om_run("(t) + "),
        om_sub([om_run("A")], [om_run("d")]), om_run("(t) \u2212 "),
        om_sub([om_run("\u03b4")], [om_run("ov,d", plain=True)]),
        om_run("(t)"),
        om_sub([om_run("S")], [om_run("d")]),
        om_run("),    "),
        om_sub([om_run("S")], [om_run("d")]),
        om_run(" = "),
        om_frac([om_run("600"), om_sub([om_run("W")], [om_run("e,d", plain=True)]), om_sub([om_run("F")], [om_run("calib", plain=True)])],
                [om_run("3600 \u00b7 "), om_sub([om_run("PCU", plain=True)], [om_run("avg", plain=True)])]),
    ], 4)

    # Eq (5): W_avg = (sum_d sum_t Q_d(t) dt) / V_tot
    add_equation(doc, [
        om_sub([om_run("W")], [om_run("avg", plain=True)]),
        om_run(" = "),
        om_frac(
            [om_sum([om_run("d")], [], [om_sum([om_run("t")], [], [om_sub([om_run("Q")], [om_run("d")]), om_run("(t)\u0394t")])])],
            [om_sub([om_run("V")], [om_run("tot", plain=True)])]
        ),
    ], 5)

    # Eq (6): C_web = (1.5 L + 5) / (1 - Y)
    add_equation(doc, [
        om_sub([om_run("C")], [om_run("web", plain=True)]),
        om_run(" = "),
        om_frac([om_run("1.5L + 5", plain=True)], [om_run("1 \u2212 Y", plain=True)]),
    ], 6)

    add_h2(doc, "3.4. Dual-Objective Formulations, Constraints, and Sanity Audit")
    add_body_p(doc, (
        "Legacy objectives summing delay and queue (W__avg__ + 2Q__avg__) mix units and exhibit near-exact "
        "collinearity via Little's Law [[cite:36]]. We therefore adopt the dimensionally homogeneous Equity-Penalized "
        "Delay J__eq__(x) in pure seconds as primary objective (7)\u2013(8), with ABC fitness mapping F(x) in "
        "(9). Because Webster's formula minimizes mean delay W__avg__ rather than worst-arm equity, "
        "we also execute a separate complete benchmark under single-objective Mean Delay (\u03b1__eq__ = 0.0, "
        "evaluating J = W__avg__ + P) across all five competitive metaheuristics versus Webster. Minimum "
        "green G__min__ = 10.0 s is derived from measured crosswalk widths ({13.36, 12.02, 10.91, 10.41} m "
        "\u21d2 8.7\u201311.1 s pedestrian crossing at 1.2 m/s), capped at G__max__ = 60.0 s at 0.1 s controller "
        "granularity:"
    ), ce)

    # Eq (7): min J_eq(x)
    add_equation(doc, [
        om_sub([om_run("J")], [om_run("eq", plain=True)]),
        om_run("("), om_run("x", bold=True), om_run(") = "),
        om_sub([om_run("W")], [om_run("avg", plain=True)]), om_run("("), om_run("x", bold=True), om_run(") + "),
        om_sub([om_run("\u03b1")], [om_run("eq", plain=True)]),
        om_sub([om_run("max", plain=True)], [om_run("d \u2208 D")]), om_run(" "),
        om_sub([om_run("W")], [om_run("d")]), om_run("("), om_run("x", bold=True), om_run(") + P("),
        om_run("x", bold=True), om_run(")"),
    ], 7)

    # Eq (8): P(x)
    add_equation(doc, [
        om_run("P("), om_run("x", bold=True), om_run(") = 50"),
        om_sum([om_run("d")], [], [om_sup([om_sub([om_run("v")], [om_run("b,d")])], [om_run("2", plain=True)])]),
        om_run(" + 25"),
        om_sup([om_sub([om_run("v")], [om_run("c")])], [om_run("2", plain=True)]),
        om_run(" + 50 \u00b7 "), om_sub([om_run("I", bold=True)], [om_run("hard", plain=True)]),
        om_run(" \u00b7 "),
        om_sup([om_run("max(0, C \u2212 120)", plain=True)], [om_run("2", plain=True)]),
    ], 8)

    # Eq (9): F(x) = 1 / (1 + max(0, J_eq(x)))
    add_equation(doc, [
        om_run("F("), om_run("x", bold=True), om_run(") = "),
        om_frac([om_run("1", plain=True)], [om_run("1 + max(0, ", plain=True),
                om_sub([om_run("J")], [om_run("eq", plain=True)]), om_run("(", plain=True),
                om_run("x", bold=True), om_run("))", plain=True)]),
    ], 9)

    add_body_p(doc, (
        "Here v__b,d__ = max(0, G__min__ \u2212 g__d__, g__d__ \u2212 G__max__) and v__c__ = max(0, 60 \u2212 C, "
        "C \u2212 180) enforce feasibility, with I__hard__ tightening C \u2264 120 s on Hard. Pre-optimization "
        "sanity verification across five canonical candidate plans under the unified T = 275.0 s, \u0394t = 0.5 s "
        "Morning simulator (R = 5 CRN seeds 42\u201346, Table 3) achieves a 5/5 ranking match: EAST-priority "
        "[13, 26, 10, 12] s scores 42.3742 s (W__avg__ = 23.10 s, W__max__ = 38.55 s, Q__avg__ = 24.89 veh) "
        "versus 48.2376 s for Existing field timing and 157.3686 s for an inverted SOUTH-priority schedule, "
        "while infeasible boundary violations escalate penalties monotonically."
    ), ce)

    add_juti_table(
        doc, 3,
        "Pre-optimization five-case sanity check under cyclostationary MKJI capacity and L = 16.0 s (Morning, R = 5 CRN seeds 42-46, T = 275.0 s, dt = 0.5 s).",
        ["Rank", "Case ID", "Candidate Plan [N, E, S, W] (s)", "C (s)", "W_avg (s)", "W_max (s)", "Q_avg (veh)", "Penalty", "Cost J_eq (s)"],
        [
            ["1 (OK)", "CASE-2", "EAST-Priority [13.0, 26.0, 10.0, 12.0]", "77.0", "23.10", "38.55", "24.89", "0.0", "**42.3742**"],
            ["2 (OK)", "CASE-1", "Real Existing [15.88, 41.32, 11.28, 30.62]", "115.1", "25.16", "46.16", "27.09", "0.0", "48.2376"],
            ["3 (OK)", "CASE-3", "Inverted SOUTH [12.0, 10.0, 48.0, 12.0]", "98.0", "87.87", "139.00", "94.25", "0.0", "157.3686"],
            ["4 (OK)", "CASE-4", "Under-Cycle [10.0, 10.0, 10.0, 10.0] (No)", "56.0", "58.46", "95.76", "62.84", "400.0", "506.3416"],
            ["5 (OK)", "CASE-5", "Bound Violation [5.0, 70.0, 5.0, 75.0] (No)", "171.0", "42.74", "143.49", "44.52", "18,750.0", "18,864.4912"],
        ],
        [680, 780, 2860, 620, 760, 780, 840, 860, 1020],
        ["center", "center", "left", "center", "center", "center", "center", "center", "center"]
    )

    add_h2(doc, "3.5. Three Demand Regimes and Constrained Parametric Stress Test")
    add_body_p(doc, (
        "Measured daytime UAV counts assigned Midday 12:00 (3,220 veh/h, MKJI critical flow ratio Y = 0.491) to "
        "Easy and Morning 11:00 (3,812 veh/h, +18.4%, Y = 0.575) to Medium, both tagged OBSERVED_REAL_DRONE. "
        "To examine high-load behavior near saturation, Hard (5,146 veh/h, Y = 0.776, tagged "
        "PROJECTED_DIURNAL_PM_PEAK) multiplies Morning approach rates by a parametric high-load stress factor "
        "k__PM__ = 1.35 via (10) alongside cycle cap C \u2264 120.0 s; this factor is explicitly introduced as a "
        "synthetic stress multiplier preserving daytime asymmetry rather than an empirical evening recording or "
        "prescriptive MKJI constant. Under Y = 0.776 and L = 16.0 s, unconstrained Webster expands to "
        "C__web,raw__ = 129.66 s, strictly activating the Hard C \u2264 120.0 s cycle constraint:"
    ), ce)

    # Eq (10): lambda_d^PM = 1.35 * lambda_d^Morning
    add_equation(doc, [
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("PM", plain=True)]),
        om_run(" = 1.35 \u00b7 ", plain=True),
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("Morning", plain=True)]),
        om_run(",    ", plain=True),
        om_sub([om_run("Y")], [om_run("PM", plain=True)]),
        om_run(" = 0.776,    ", plain=True),
        om_sub([om_run("C")], [om_run("web,raw", plain=True)]),
        om_run(" = 129.66 s > 120 s", plain=True),
    ], 10)

    add_juti_table(
        doc, 4,
        "Three complexity regimes derived from 4K UAV captures plus a parametric 1.35x stress surge.",
        ["Approach (Lanes, We)", "Easy: Midday 12:00 Real", "Medium: Morning 11:00 Real", "Hard: Parametric 1.35x Stress"],
        [
            ["NORTH (2L, 6.23 m)", "772 veh/h (\u0394t = 4.66 s)", "913 veh/h (\u0394t = 3.94 s)", "1,233 veh/h (\u0394t = 2.92 s)"],
            ["EAST (3L, 8.41 m)", "1,689 veh/h (\u0394t = 2.13 s)", "2,091 veh/h (\u0394t = 1.72 s)", "2,823 veh/h (\u0394t = 1.28 s)"],
            ["SOUTH (2L, 6.35 m)", "170 veh/h (\u0394t = 21.15 s)", "172 veh/h (\u0394t = 20.92 s)", "232 veh/h (\u0394t = 15.50 s)"],
            ["WEST (3L, 8.99 m)", "589 veh/h (\u0394t = 6.11 s)", "635 veh/h (\u0394t = 5.67 s)", "858 veh/h (\u0394t = 4.20 s)"],
            ["**Total / Flow Ratio Y**", "**3,220 veh/h (Y = 0.491)**", "**3,812 veh/h (Y = 0.575)**", "**5,146 veh/h (Y = 0.776)**"],
            ["Provenance / C Cap", "OBSERVED_REAL_DRONE / \u2264180 s", "OBSERVED_REAL_DRONE / \u2264180 s", "PARAMETRIC_1.35X / **Strict \u2264120 s**"],
        ],
        [2050, 2350, 2400, 2800],
        ["left", "center", "center", "center"]
    )

    add_h2(doc, "3.6. Unified Horizon Optimizers, R = 5 CRN, Leakage-Free Grid, and TOST Statistics")
    add_body_p(doc, (
        "All metaheuristics use population N = 30 over adaptive bounds [G__min__, G__max__]\u2074 (0.1 s "
        "precision, feasibility-first elitism) inside the unified 275.0 s, \u0394t = 0.5 s simulator matching "
        "evaluation resolution, using R = 5 Common Random Numbers (CRN) replications per candidate evaluation "
        "across a strict budget of 600 candidate evaluations (3,000 simulator calls/run) over N__runs__ = 50 "
        "paired seeds (1\u201350). Both standalone PSO [[cite:14,15]] and Hybrid PSO\u2013ABC share identical "
        "Clerc\u2013Kennedy coefficients (w = 0.7298, c__1__ = c__2__ = 1.49618, v__max__ = 10.0 s) via (11), "
        "while ABC [[cite:16,17]] deploys SN = 15 employed + 15 onlooker bees (limit = 60) via (12):"
    ), ce)

    # Eq (11): PSO update
    add_equation(doc, [
        om_subsup([om_run("v")], [om_run("i,d")], [om_run("t+1")]),
        om_run(" = w"),
        om_subsup([om_run("v")], [om_run("i,d")], [om_run("t")]),
        om_run(" + "), om_sub([om_run("c")], [om_run("1", plain=True)]), om_sub([om_run("r")], [om_run("1", plain=True)]),
        om_run("("), om_sub([om_run("pbest", plain=True)], [om_run("i,d")]), om_run(" \u2212 "),
        om_subsup([om_run("x")], [om_run("i,d")], [om_run("t")]), om_run(") + "),
        om_sub([om_run("c")], [om_run("2", plain=True)]), om_sub([om_run("r")], [om_run("2", plain=True)]),
        om_run("("), om_sub([om_run("gbest", plain=True)], [om_run("d")]), om_run(" \u2212 "),
        om_subsup([om_run("x")], [om_run("i,d")], [om_run("t")]), om_run(")"),
    ], 11)

    # Eq (12): ABC perturbation
    add_equation(doc, [
        om_sub([om_run("v")], [om_run("i,j")]),
        om_run(" = "),
        om_sub([om_run("x")], [om_run("i,j")]),
        om_run(" + "),
        om_sub([om_run("\u03c6")], [om_run("i,j")]),
        om_run("("),
        om_sub([om_run("x")], [om_run("i,j")]),
        om_run(" \u2212 "),
        om_sub([om_run("x")], [om_run("k,j")]),
        om_run(")"),
    ], 12)

    add_body_p(doc, (
        "Algorithm 1 details the interleaved Hybrid PSO\u2013ABC architecture (30 Phase-1 PSO evaluations + 15 "
        "Phase-2 elite coordinate refinements + Phase-3 scout resets triggered at stagnation limit 4 so scout "
        "abandonment activates repeatedly inside the 600-candidate budget alongside explicit No-Bee and No-Scout "
        "ablations). Competitive continuous baselines comprise DE/rand/1/bin (F = 0.5, CR = 0.9) [[cite:18]], "
        "real-coded GA (tournament k = 3, SBX crossover p__c__ = 0.9, \u03b7__c__ = 15, polynomial mutation "
        "p__m__ = 0.25, \u03b7__m__ = 20, 2-elitism) [[cite:19]], Random Search, clamped & unclamped analytical "
        "Webster [[cite:4]], Real Existing, and Static 25 s (Table 5)."
    ), ce)

    add_algorithm_box(doc, "Algorithm 1: Unconfounded Interleaved Hybrid PSO\u2013ABC (Active Scout Threshold = 4, R = 5 CRN)", [
        "Input:  R=5 CRN evaluator (275 s, dt=0.5 s), N = 30, Budget E_max = 600 (3,000 sims), w=0.7298, c1=c2=1.49618",
        "        Bounds [G_min, G_max]^4, elite_ratio = 0.50, stag_lim = 4, flags enable_bee, enable_scout",
        "Output: Feasible optimal timing plan gbest = [g_N, g_E, g_S, g_W] and objective value",
        "01: Sample N positions uniformly in [G_min, G_max]^4, velocities in [-10, 10]^4; evaluate (evals = N)",
        "02: while evals < E_max do",
        "03:   Phase 1 (PSO Momentum, <= 30 evals): update x_i, v_i via Eq. (11); clamp to [G_min, G_max] & 0.1 s",
        "04:   Evaluate R=5 CRN objective; update feasibility-first pbest_i, gbest, and counter stag_i",
        "05:   if enable_bee: Phase 2 (Elite ABC Refinement, <= 15 evals): sort ascending, refine Top-50% elites",
        "06:     for each elite i: perturb single coord j via Eq. (12); accept if improved or feasible",
        "07:   if enable_scout and max_i(stag_i) >= 4: Phase 3 (Scout Reset, 1 eval): re-sample stagnant agent",
        "08: return gbest, score(gbest)",
    ])

    add_juti_table(
        doc, 5,
        "Unconfounded optimizer settings under matched N = 30, unified 275 s horizon, R = 5 CRN, and 600-candidate budget.",
        ["Optimizer / Baseline", "Core Operators & Unconfounded Coefficients", "Population / Eval Budget"],
        [
            ["PSO (Canonical)", "Clerc\u2013Kennedy w = 0.7298, c1 = c2 = 1.49618, v_max = 10.0 s", "N = 30 / 600 CRN5 (3,000 sims)"],
            ["ABC (Canonical)", "Employed (15) + roulette Onlooker (15), Eq. (12), limit = 60", "SN = 15 / 600 CRN5 (3,000 sims)"],
            ["DE (DE/rand/1/bin)", "Differential weight F = 0.50, binomial crossover CR = 0.90", "N = 30 / 600 CRN5 (3,000 sims)"],
            ["GA (Real-Coded)", "Tournament k = 3, SBX (pc = 0.9, \u03b7c = 15), Poly-Mut (pm = 0.25, \u03b7m = 20), 2-elites", "N = 30 / 600 CRN5 (3,000 sims)"],
            ["Hybrid PSO\u2013ABC", "Matched w = 0.7298, c1 = c2 = 1.49618 + Top-50% ABC + Active Scout = 4", "N = 30 / 600 CRN5 (3,000 sims)"],
            ["Ablations (NoBee / NoScout / R=1)", "Disable Bee or Scout; compute-matched R = 1 (3,000 evals) vs. R = 5 (600 evals)", "3,000 sims/run parity"],
            ["Random & Deterministic Baselines", "Uniform [10, 60]^4 (600 evals); Clamped/Unclamped Webster; Real Existing; Static 25 s", "Deterministic = 1 analytic eval"],
        ],
        [2400, 5000, 2200],
        ["left", "left", "center"]
    )

    add_body_p(doc, (
        "Experimental suites are accounted separately to preserve complete workload transparency: (i) 1,100 primary "
        "J__eq__ runs (900 core across 6 solvers \u00d7 3 regimes \u00d7 50 seeds + 200 active M/H ablations), (ii) "
        "750 secondary single-objective W__avg__ runs (5 competitive solvers \u00d7 3 regimes \u00d7 50 seeds), (iii) "
        "180 compute-matched R = 1 runs (3,000 candidates \u00d7 1 sim = 3,000 sim calls/run matching R = 5), (iv) "
        "900 equal-compute overfit-mitigation runs across Easy/Medium/Hard (3 solvers \u00d7 50 seeds comparing R = 5 "
        "@ 560 + Top-10 distinct elite re-ranking on 20 independent validation seeds 4000\u20134019 = 3,000 sims vs. "
        "R = 15 @ 200 = 3,000 sims), (v) 1,600 parametric sensitivity runs (40 cells \u00d7 10 seeds \u00d7 4 "
        "optimizers, including uniform vs. cyclostationary invariance), and (vi) 1,120 dual 2-D regime-map runs "
        "(28 grid points over Y, L, and G__min__ \u00d7 2 objectives J__eq__ and W__avg__ \u00d7 20 paired runs). "
        "Every main and re-ranked solution is evaluated blindly over 100 unseen test seeds (5000\u20135099; 50 OOS "
        "seeds for sensitivity and regime maps). Our leakage-free coarse-to-fine grid (25,250 evals: 9,313 + 9,313 + "
        "4,824 3 s lattice + 495/585/720 1 s refinement) ranks candidates strictly on 50 held-out validation seeds "
        "(4000\u20134049) before testing validation winners once blindly on 5000\u20135099 alongside paired 100-seed "
        "comparisons against Webster. Statistical testing [[cite:37,38]] applies k = 5 Friedman and Iman\u2013Davenport "
        "omnibus tests over competitive metaheuristics (excluding RandomSearch), Holm-adjusted paired Wilcoxon "
        "signed-rank tests (family size m), Hodges\u2013Lehmann shift [95% CI], paired Cohen's d__z__, "
        "Brown\u2013Forsythe variance p-values, and multi-margin Wilcoxon TOST equivalence [[cite:39]]. Rather than "
        "fixing an ad-hoc absolute margin in seconds across disparate baseline scales (17.6 s Easy W__avg__ to "
        "56.7 s Hard J__eq__), we derive scale-invariant relative equivalence bounds (\u00b13% and \u00b15% of the "
        "reference cost) directly from local finite-difference simulator sensitivity |\u2202J/\u2202g| to \u00b10.5 s "
        "green-time quantization, and report sensitivity across five margins (\u00b11.0 s, \u00b11.5 s, \u00b12.0 s, "
        "\u00b13%, and \u00b15%)."
    ), ce)

    # ==========================================================================
    # 4. RESULT AND DISCUSSION
    # ==========================================================================
    add_h1(doc, "4. Result and discussion")

    add_h2(doc, "4.1. Drone Dynamics, Matched-FOV Validation, and ByteTrack Survivorship")
    add_body_p(doc, (
        "Across both recordings, 106,321 detections and 534 stop-line crossings capture pronounced directional "
        "and modal asymmetry (Table 6): 3L EAST carries 54.9% of Morning flow (2,091 veh/h) versus 2L SOUTH "
        "(172 veh/h, 4.5%), with 46.8% motorcycles, 51.1% cars, and 2.1% heavy vehicles (0.6316 PCU/veh). Fitting "
        "F__calib__ = 0.5800 exclusively to Morning sustained saturation waves (gaps \u2264 1.8 s on non-LTOR lanes) "
        "fits Morning saturation within **2.07% MAPE** (EAST 4,634 vs. 4,538.0 veh/h; WEST 4,953 vs. 5,055.7 veh/h) "
        "and transfers **blindly** to unseen Midday saturation at **8.69% EW MAPE**, including **1.79% error** on "
        "EAST (4,634 vs. 4,552.3 veh/h; reverse Midday\u2192Morning fit F__mid__ = 0.536 gives 7.55% blind Morning "
        "MAPE). Auditing threshold sensitivity across \u0394t__gap__ \u2208 {1.5, 1.8, 2.0, 2.5} s shifts Morning-fitted "
        "F__calib__ across {0.6606, 0.5800, 0.5435, 0.4859}, yet blind Midday EAST error remains bounded at "
        "1.44%\u20132.51% and blind EW MAPE stays within 5.55%\u20138.69% (1.8 s being the most conservative blind "
        "EW error)."
    ), ce)

    add_body_p(doc, (
        "To compare point-queue outputs on the same spatial support as field observations, Table 7 and Fig. 4a "
        "apply matched 43.96 m EAST (22 veh) and 38.22 m WEST (19 veh) FOV truncation across 50 simulation seeds "
        "(95% bootstrap CIs). Replacing stationary uniform arrivals with the Morning 10-decile cyclostationary "
        "feeder reduces matched-FOV Q__delayed__ MAPE from 32.97% to 25.77% in Morning calibration and from "
        "39.94% to 34.43% on the two blind Midday points (uncapped: 41.31%\u219228.63% Morning; 46.49%\u219236.99% "
        "blind). However, two limitations must be stated plainly. First, improvement stems entirely from EAST, "
        "which still over-predicts field Q__delayed__ by +27.4% in Morning (11.19 [10.67, 11.76] vs. 8.78 veh) "
        "and **+52.8% (1.53\u00d7) in blind Midday** (10.53 [10.07, 10.98] vs. 6.89 veh; session-specific EAST "
        "LTOR of 28.5% Morning / 21.7% Midday shifts matched-FOV EAST to 10.34 Morning and 11.50 blind Midday). "
        "Second, on sparse WEST, the 10-decile feeder **degrades** accuracy in both sessions (blind error rising "
        "from 8.66% uniform to 16.02% cyclostationary; Morning from 20.4% to 24.1%) because only ~5.8 upstream "
        "vehicles fall per decile bin (\u00b141.5% Poisson sampling noise), and the feeder assumes C__up__ = 115.1 s "
        "with unchanged inter-session phase alignment."
    ), ce)

    add_body_p(doc, (
        "Because conservation delay W__cons__ = Q\u0302__delayed__/\u03bb__in__ repeats Q\u0302__delayed__ by "
        "identity, we adopt independent paired main-lane trajectory delay W__paired,main__ (with 95% bootstrap "
        "CIs, Table 7 and Fig. 4b) as the primary independent delay check, subject to explicit ByteTrack attrition "
        "disclosure. On EAST, 51.3%\u201356.6% of crossings pair continuously (48 main-lane + 33 LTOR Morning; "
        "54 main-lane + 19 LTOR Midday); independent field W__paired,main__ measures 17.95 s [11.49, 25.11] "
        "(Morning) and 18.13 s [11.55, 25.78] (blind Midday) versus simulated cyclostationary main-lane delay of "
        "25.71 s [24.54, 26.84] and 28.96 s [27.82, 30.13] (uniform: 32.78 and 36.13 s). Notably, green-onset "
        "attrition occurs on **both** arterials: surviving EAST tracks cross later into green (+22.7 vs. +13.6 s "
        "Morning; +17.7 vs. +10.9 s Midday), while tree-occluded WEST retains only 25.0% (12/48) and 28.9% "
        "(13/45) of tracks, with Midday survivors entering green +11.74 s later (+20.35 vs. +8.61 s), yielding "
        "downward-biased W__paired,main__ = 12.51 s [3.04, 25.33] versus simulated 39.21 s [37.81, 40.52]. "
        "Consequently, simulated delay magnitudes should be interpreted as calibrated surrogate outputs rather "
        "than exact field delay measurements."
    ), ce)

    add_juti_table(
        doc, 6,
        "Per-arm 4K UAV observations, MKJI 1997 effective widths (We), calibrated capacities (F_calib = 0.5800), LTOR ratios, and field splits.",
        ["Approach (Lanes, We)", "MKJI S0 / Calib Sat", "LTOR Bypass", "Flow Morn / Mid", "Tau_free / W_paired,m", "Q_del (cc) M / Mid", "Reconciled G / R (s)"],
        [
            ["EAST (3L, 8.41 m)", "5,046 / 4,634 veh/h", "25.4% (28.5/21.7)", "2,091 / 1,689", "5.50 s / 18.0\u201318.1 s", "8.78 (3.79) / 6.89 (4.36)", "41.32 / 73.78"],
            ["WEST (3L, 8.99 m)", "5,394 / 4,953 veh/h", "0.0%", "635 / 589", "5.14 s / 30.3\u201312.5 s", "9.59 (7.20) / 5.43 (4.76)", "30.62 / 84.48"],
            ["NORTH (2L, 6.23 m)", "3,738 / 3,433 veh/h", "77.0%", "913 / 772", "Short FOV", "1.58* / 1.62* (vis)", "15.88 / 99.22"],
            ["SOUTH (2L, 6.35 m)", "3,810 / 3,499 veh/h", "0.0%", "172 / 170", "Short FOV", "2.19* / 2.87* (vis)", "11.28 / 103.82"],
            ["**Summary (F_calib=0.5800)**", "**Morning Fit 2.07%**", "**51.1% C / 46.8% M**", "**3,812 / 3,220**", "**2.1% HV (0.6316 PCU)**", "**L = 16.0 s/cyc**", "**C = 115.1 s**"],
        ],
        [1640, 1500, 1080, 1140, 1440, 1560, 1240],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_table(
        doc, 7,
        "Cross-session Morning calibration (F_calib = 0.5800) and blind Midday test with matched 44 m/38 m FOV truncation, independent W_paired,main [95% CI], and attrition diagnostics (50 seeds).",
        ["Session & Approach", "Dense Sat Obs vs. Sim", "Field Q_del (cc)", "Sim Q FOV Unif / Cyclo [95% CI]", "Field W_paired,m [95% CI]", "Sim Cyclo W_main [95% CI]", "Paired % & Green Offset"],
        [
            ["Morning EAST (Calib)", "4,538.0 vs. 4,634", "8.78 (3.79)", "12.72 / 11.19 [10.7, 11.8]", "17.95 [11.5, 25.1] (n=48)", "25.71 [24.5, 26.8]", "51.3% (+22.7 vs +13.6s)"],
            ["Morning WEST (Calib)", "5,055.7 vs. 4,953", "9.59 (7.20)", "7.57 / 7.28 [7.0, 7.6]", "30.27 [15.7, 46.8] (n=12)", "41.73 [40.4, 43.2]", "25.0% (+13.2 vs +8.8s)"],
            ["Midday EAST (Blind)", "**4,552.3 vs. 4,634 (1.8%)**", "6.89 (4.36)", "11.81 / 10.53 [10.1, 11.0]", "18.13 [11.6, 25.8] (n=54)", "28.96 [27.8, 30.1]", "56.6% (+17.7 vs +10.9s)"],
            ["Midday WEST (Blind)", "4,285.1 vs. 4,953", "5.43 (4.76)", "5.89 / 6.30 [6.0, 6.6]", "12.51 [3.0, 25.3] (n=13)", "39.21 [37.8, 40.5]", "**28.9% (+20.4 vs +8.6s)**"],
            ["**Audit Summary**", "**Blind 8.69% (1.5-2.5s: 5.6-8.7%)**", "**Rev. Mid 7.55%**", "**FOV MAPE 33\u219226% / 40\u219234%**", "**EAST +53% / WEST +16% blind**", "**Sess LTOR E: 10.3/11.5**", "**WEST bin CV = \u00b141.5%**"],
        ],
        [1520, 1340, 960, 1580, 1520, 1320, 1360],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 4, FIG_DIR / "fig4_calibration_and_holdout.png",
        "Cross-session calibration and blind Midday test (F_calib = 0.5800, L = 16.0 s, 50 seeds): "
        "(a) matched 44 m/38 m FOV-truncated standing queue validation with 95% CIs (Morning 25.8%, blind Midday 34.4% MAPE); "
        "(b) independent paired main-lane delay W_paired,main (95% bootstrap CIs) versus simulated main-lane delay with attrition caveats.",
        width_in=6.60
    )

    add_h2(doc, "4.2. Dual-Objective Out-of-Sample Benchmarks, Grid vs. Webster, and Delay\u2013Equity Trade-Off")
    add_body_p(doc, (
        "Table 8 (primary J__eq__), Table 9 (Webster-aligned W__avg__), Fig. 5, and Fig. 6 report 100-seed unseen "
        "test outcomes (5000\u20135099) across N = 50 paired runs under T = 275.0 s (\u0394t = 0.5 s) and R = 5 CRN. "
        "Using primary J__eq__ consistently as the headline metric, continuous metaheuristics reduce simulated "
        "network cost by **17.9%\u201323.7%** relative to the deployed 115.1 s field timing (Easy: 35.57\u201336.17 vs. "
        "47.40 s; Medium: 39.96\u201340.17 vs. 48.78 s; Hard: 54.04\u201354.14 vs. 67.22 s) and outperform Static 25 s "
        "(73.72\u2013119.24 s), Random Search (44.04\u201364.26 s), and GA (40.59\u201354.90 s) at 4.7\u201310.7 s "
        "runtime versus 0.01 s for deterministic Webster."
    ), ce)

    add_body_p(doc, (
        "A direct paired 100-seed Wilcoxon test between the leakage-free Val\u2192Test reference grid and analytical "
        "Webster clarifies the relationship between global landscape optima and stochastic optimization noise. On "
        "J__eq__, the validation-selected grid beats Webster on **all three regimes**: Easy 33.85 vs. 34.57 s "
        "(63/100 seeds, HL = \u22120.430 s [\u22120.773, \u22120.183], \u22121.25%, p = 0.00033), Medium 37.38 vs. "
        "38.50 s (61/100, HL = \u22120.825 s [\u22121.445, \u22120.303], \u22122.14%, p = 0.00456), and Hard 52.49 "
        "vs. 56.72 s (70/100, HL = \u22123.619 s [\u22125.222, \u22122.044], \u22126.38%, p = 0.000018). Crucially, "
        "however, on every single regime the grid lowers J__eq__ by **trading higher mean delay W__avg__** "
        "(+0.254 s Easy, p = 0.00030; +0.596 s Medium, p = 0.000011; +1.446 s Hard, p = 0.000008) for lower "
        "worst-arm wait W__max__. Furthermore, Webster's lead over raw R = 5 metaheuristics on Easy/Medium J__eq__ "
        "reflects **residual stochastic overfitting** rather than landscape optimality: raw R = 5 train\u2192OOS "
        "gaps span +2.31 to +2.98 s on Easy/Medium and +4.63 to +5.19 s on Hard (Table 8), exceeding typical "
        "inter-method margins."
    ), ce)

    add_body_p(doc, (
        "Comparing Table 8 and Table 9 on Hard load (Y = 0.776, C__web,raw__ = 129.66 s > 120 s) establishes a "
        "clean **non-dominated delay\u2013equity Pareto trade-off** rather than unilateral dominance. Under J__eq__, "
        "PSO/Hybrid lower cost by \u22122.78 to \u22122.95 s (\u22124.9% to \u22125.2%) relative to clamped Webster "
        "(56.72 s; unclamped 59.16 s at C = 123.4 s) entirely by reducing worst-arm W__max__ from 61.46 s to "
        "54.55\u201354.66 s while conceding +0.80 s higher W__avg__ (26.79\u201326.80 vs. 25.99 s). Conversely, under "
        "Webster's native W__avg__ objective (Table 9 and Fig. 6b), Webster leads Easy W__avg__ by 4.3% (17.59 vs. "
        "18.28\u201318.83 s), matches metaheuristics on Medium (18.98 vs. 18.83\u201318.98 s), and already cuts "
        "simulated Hard field delay by 33.0% (25.99 vs. 38.78 s); optimizing W__avg__ directly lets ABC reach "
        "24.56 \u00b1 0.45 s (\u221236.7% vs. field, adding 3.7 percentage points over Webster; Hybrid/PSO HL = "
        "\u22121.60 s, 48/50 wins), but at the explicit cost of increasing worst-arm W__max__ to 63.93\u201365.29 s "
        "(+12.4% above field and +4.0% above clamped Webster). Neither plan dominates across both metrics."
    ), ce)

    add_juti_table(
        doc, 8,
        "Primary 100-seed out-of-sample Equity-Delay benchmarks (J_eq = W_avg + 0.5*W_max, N = 50 paired runs, R = 5 CRN, unified 275 s horizon).",
        ["Level", "Method", "Train Mean \u00b1 SD", "OOS Mean \u00b1 SD", "OOS Med (IQR)", "W_avg (s)", "W_max (s)", "Cycle C (s)"],
        [
            ["Easy", "RealExisting", "46.89 \u00b1 2.13", "47.40 \u00b1 0.00", "47.40 (0.00)", "22.00", "50.81", "115.1"],
            ["Easy", "Static25s", "72.80 \u00b1 4.69", "73.72 \u00b1 0.00", "73.72 (0.00)", "43.57", "60.30", "116.0"],
            ["Easy", "**Webster_Optimal**", "35.06 \u00b1 1.75", "**34.57 \u00b1 0.00**", "**34.57 (0.00)**", "**17.59**", "33.96", "71.1"],
            ["Easy", "Val\u2192Test Grid [10,23,10,12]", "33.20 (Val50)", "33.85 \u00b1 4.25", "33.73 (4.51)", "17.86", "31.98", "71.0"],
            ["Easy", "RandomSearch", "42.99 \u00b1 2.84", "44.04 \u00b1 2.91", "44.01 (3.99)", "22.49", "43.09", "97.2"],
            ["Easy", "GA (SBX / Poly-Mut)", "38.02 \u00b1 4.80", "40.59 \u00b1 4.71", "43.11 (8.71)", "19.91", "41.35", "94.6"],
            ["Easy", "DE (rand/1/bin)", "33.27 \u00b1 2.31", "35.57 \u00b1 2.14", "35.30 (1.71)", "18.37", "34.41", "75.7"],
            ["Easy", "PSO (Canonical)", "33.37 \u00b1 2.91", "36.08 \u00b1 3.86", "34.90 (1.68)", "18.56", "35.04", "77.2"],
            ["Easy", "ABC (Canonical)", "35.96 \u00b1 3.58", "37.92 \u00b1 3.40", "36.90 (4.10)", "19.48", "36.88", "81.6"],
            ["Easy", "Hybrid_PSO_ABC", "33.50 \u00b1 2.95", "36.17 \u00b1 3.77", "34.77 (1.81)", "18.63", "35.08", "77.5"],
            ["Med", "RealExisting", "49.28 \u00b1 2.70", "48.78 \u00b1 0.00", "48.78 (0.00)", "23.79", "49.99", "115.1"],
            ["Med", "Static25s", "93.95 \u00b1 6.67", "93.67 \u00b1 0.00", "93.67 (0.00)", "55.00", "77.33", "116.0"],
            ["Med", "**Webster_Optimal**", "38.70 \u00b1 2.90", "**38.50 \u00b1 0.00**", "**38.50 (0.00)**", "**18.98**", "39.05", "78.3"],
            ["Med", "Val\u2192Test Grid [10,28,10,13]", "37.37 (Val50)", "37.38 \u00b1 5.18", "36.40 (5.76)", "19.61", "35.54", "77.0"],
            ["Med", "RandomSearch", "46.13 \u00b1 3.51", "47.38 \u00b1 2.88", "47.49 (3.39)", "23.74", "47.29", "103.8"],
            ["Med", "GA (SBX / Poly-Mut)", "40.19 \u00b1 4.20", "42.62 \u00b1 3.40", "43.66 (5.62)", "20.52", "44.18", "97.0"],
            ["Med", "DE (rand/1/bin)", "37.71 \u00b1 2.82", "39.96 \u00b1 2.90", "38.95 (2.74)", "20.12", "39.67", "84.8"],
            ["Med", "PSO (Canonical)", "37.39 \u00b1 3.35", "40.17 \u00b1 3.27", "38.59 (3.41)", "19.96", "40.42", "85.6"],
            ["Med", "ABC (Canonical)", "39.12 \u00b1 3.00", "41.19 \u00b1 2.76", "40.21 (5.35)", "20.75", "40.89", "86.6"],
            ["Med", "Hybrid_PSO_ABC", "37.13 \u00b1 2.86", "40.11 \u00b1 3.24", "38.84 (3.19)", "19.98", "40.27", "85.0"],
            ["Med", "Hybrid NoScout (Abl.)", "37.12 \u00b1 2.87", "39.89 \u00b1 3.10", "38.65 (2.70)", "19.84", "40.11", "84.8"],
            ["Med", "Hybrid NoBee (Abl.)", "37.65 \u00b1 4.33", "40.38 \u00b1 4.08", "38.76 (2.98)", "20.04", "40.68", "86.4"],
            ["Hard", "RealExisting", "65.68 \u00b1 4.01", "67.22 \u00b1 0.00", "67.22 (0.00)", "38.78", "56.89", "115.1"],
            ["Hard", "Static25s", "118.14 \u00b1 5.22", "119.24 \u00b1 0.00", "119.24 (0.00)", "69.00", "100.49", "116.0"],
            ["Hard", "Webster_Optimal (Clamped)", "56.06 \u00b1 4.40", "56.72 \u00b1 0.00", "56.72 (0.00)", "25.99", "61.46", "120.0"],
            ["Hard", "Webster_Unclamped", "58.33 \u00b1 4.49", "59.16 \u00b1 0.00", "59.16 (0.00)", "27.22", "63.89", "123.4"],
            ["Hard", "Val\u2192Test Grid [10,41,10,19]", "51.53 (Val50)", "52.49 \u00b1 8.46", "50.13 (8.93)", "27.50", "49.98", "96.0"],
            ["Hard", "RandomSearch", "61.17 \u00b1 6.03", "64.26 \u00b1 6.40", "64.20 (8.52)", "33.77", "60.99", "108.2"],
            ["Hard", "GA (SBX / Poly-Mut)", "50.72 \u00b1 5.55", "54.90 \u00b1 3.57", "53.66 (1.60)", "28.12", "53.56", "100.3"],
            ["Hard", "DE (rand/1/bin)", "49.49 \u00b1 3.03", "54.11 \u00b1 1.17", "53.84 (1.05)", "26.81", "54.61", "102.2"],
            ["Hard", "PSO (Canonical)", "48.89 \u00b1 2.90", "54.07 \u00b1 1.50", "53.63 (1.16)", "26.79", "54.55", "101.0"],
            ["Hard", "**ABC (Canonical)**", "49.43 \u00b1 2.86", "**54.04 \u00b1 1.39**", "**53.55 (1.22)**", "27.05", "**53.98**", "100.7"],
            ["Hard", "Hybrid_PSO_ABC", "48.95 \u00b1 2.82", "54.14 \u00b1 1.31", "53.81 (1.55)", "26.80", "54.66", "101.4"],
            ["Hard", "Hybrid NoScout (Abl.)", "48.93 \u00b1 2.84", "54.28 \u00b1 1.59", "53.71 (1.60)", "26.85", "54.85", "101.5"],
            ["Hard", "Hybrid NoBee (Abl.)", "48.87 \u00b1 2.87", "54.12 \u00b1 1.62", "53.65 (1.44)", "27.05", "54.15", "100.3"],
        ],
        [560, 2120, 1340, 1380, 1360, 940, 940, 960],
        ["center", "left", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_table(
        doc, 9,
        "Single-objective Mean-Delay (W_avg) benchmarks aligned directly to analytical Webster 1958 (100 unseen test seeds, N = 50 runs, R = 5 CRN).",
        ["Level", "Method", "OOS W_avg Mean \u00b1 SD", "OOS Med (IQR)", "OOS W_max (s)", "Cycle C (s)"],
        [
            ["Easy", "RealExisting", "22.00 \u00b1 0.00", "22.00 (0.00)", "50.81", "115.1"],
            ["Easy", "**Webster_Optimal**", "**17.59 \u00b1 0.00**", "**17.59 (0.00)**", "**33.96**", "71.1"],
            ["Easy", "DE (rand/1/bin)", "18.28 \u00b1 0.55", "18.51 (0.82)", "44.34", "91.4"],
            ["Easy", "Hybrid_PSO_ABC", "18.37 \u00b1 0.55", "18.50 (0.74)", "45.75", "93.8"],
            ["Easy", "PSO (Canonical)", "18.42 \u00b1 0.55", "18.53 (0.83)", "46.83", "95.7"],
            ["Easy", "ABC (Canonical)", "18.50 \u00b1 0.59", "18.53 (0.80)", "43.93", "90.7"],
            ["Easy", "GA (SBX / Poly-Mut)", "18.83 \u00b1 0.86", "18.71 (0.48)", "48.70", "101.6"],
            ["Med", "RealExisting", "23.79 \u00b1 0.00", "23.79 (0.00)", "49.99", "115.1"],
            ["Med", "Webster_Optimal", "18.98 \u00b1 0.00", "18.98 (0.00)", "**39.05**", "78.3"],
            ["Med", "**Hybrid_PSO_ABC**", "**18.83 \u00b1 0.38**", "**18.71 (0.40)**", "51.51", "101.7"],
            ["Med", "GA (SBX / Poly-Mut)", "18.90 \u00b1 0.40", "18.81 (0.47)", "51.11", "102.9"],
            ["Med", "DE (rand/1/bin)", "18.92 \u00b1 0.44", "18.79 (0.44)", "50.72", "101.4"],
            ["Med", "PSO (Canonical)", "18.93 \u00b1 0.82", "18.70 (0.46)", "52.98", "102.9"],
            ["Med", "ABC (Canonical)", "18.98 \u00b1 0.52", "18.81 (0.53)", "51.94", "103.8"],
            ["Hard", "RealExisting", "38.78 \u00b1 0.00", "38.78 (0.00)", "**56.89**", "115.1"],
            ["Hard", "Webster_Optimal (Clamped)", "25.99 \u00b1 0.00", "25.99 (0.00)", "61.46", "120.0"],
            ["Hard", "Webster_Unclamped", "27.22 \u00b1 0.00", "27.22 (0.00)", "63.89", "123.4"],
            ["Hard", "**ABC (Canonical)**", "**24.56 \u00b1 0.45**", "24.39 (0.44)", "63.93", "107.1"],
            ["Hard", "Hybrid_PSO_ABC", "24.63 \u00b1 1.29", "**24.32 (0.44)**", "65.29", "107.3"],
            ["Hard", "PSO (Canonical)", "24.65 \u00b1 1.28", "24.37 (0.41)", "65.28", "107.3"],
            ["Hard", "DE (rand/1/bin)", "24.88 \u00b1 1.06", "24.54 (0.60)", "64.00", "106.8"],
            ["Hard", "GA (SBX / Poly-Mut)", "25.22 \u00b1 2.32", "24.49 (0.74)", "63.58", "106.2"],
        ],
        [700, 2600, 1900, 1750, 1350, 1300],
        ["center", "left", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 5, FIG_DIR / "fig5_convergence_all_levels.png",
        "Unified R = 5 CRN convergence curves (600 candidates = 3,000 simulator calls/run, mean +/- 1 SD over 50 runs) "
        "on (a) Easy, (b) Medium, and (c) Hard regimes relative to analytical Webster.",
        width_in=6.60
    )

    add_h2(doc, "4.3. Friedman Ranks, Multi-Margin TOST, Active Ablations, and Equal-Compute Re-Ranking")
    add_body_p(doc, (
        "Fig. 5 shows faster early descent for PSO and Hybrid PSO\u2013ABC under Clerc\u2013Kennedy momentum, whereas GA "
        "converges more slowly with wider spread. Across k = 5 Friedman omnibus tests (excluding Random Search), "
        "canonical PSO ranks first on Easy J__eq__ (\u03c7\u00b2__F__ = 57.54, p = 9.52 \u00d7 10\u207b\u00b9\u00b2; "
        "PSO 2.16 vs. Hybrid 2.39, p__Holm__ = 0.467 ns) and Medium (\u03c7\u00b2__F__ = 33.21, p = 1.08 \u00d7 "
        "10\u207b\u2076; PSO 2.33 vs. Hybrid 2.52, p__Holm__ = 0.548 ns), while on Hard (\u03c7\u00b2__F__ = 1.74, "
        "p = 0.784 ns) all five continuous optimizers are statistically indistinguishable (ranks 2.79\u20133.11)."
    ), ce)

    add_juti_figure(
        doc, 6, FIG_DIR / "fig6_boxplot_complexities.png",
        "100-seed out-of-sample distributions (N = 50 runs) across (a) Equity-Delay J_eq vs. Webster and leakage-free "
        "Val->Test grid, and (b) single-objective W_avg illustrating the Hard delay-equity Pareto trade-off.",
        width_in=6.60
    )

    add_body_p(doc, (
        "To ground equivalence testing in simulator physics rather than an arbitrary constant, local finite-difference "
        "evaluation of |\u2202J/\u2202g| over 100 unseen test seeds shows that a single-arm \u00b10.5 s controller "
        "quantization step shifts J__eq__ and W__avg__ by 0.61%\u20132.12% (0.16\u20130.71 s), while worst-case "
        "joint 4-arm \u00b10.5 s rounding shifts cost by 1.12%\u20135.82% (0.29\u20131.97 s). Accordingly, Table 10 "
        "reports scale-invariant relative TOST bounds at **\u00b13%** (tight quantization band) and **\u00b15%** "
        "(joint rounding band) alongside absolute \u00b11.0, \u00b11.5, and \u00b12.0 s sensitivity [[cite:39]]. "
        "**Hybrid PSO\u2013ABC is equivalent to canonical PSO and DE across all five margins** (HL shifts within "
        "\u22120.67% to +0.23%, p__TOST__ \u2264 0.0011 even at \u00b13% and \u00b11.0 s). With stagnation limit 4, "
        "Phase-3 scouts genuinely trigger 4.9 resets/run on Medium (113.4 accepted bee updates) and 4.8 resets/run "
        "on Hard (112.5 bee updates), yet disabling either mechanism (NoScout or NoBee) remains equivalent within "
        "\u00b13% and \u00b11.0 s (p__TOST__ \u2264 0.0001). Against Webster, multi-margin sensitivity removes "
        "threshold ambiguity: Medium W__avg__ (\u22121.11%) is equivalent under all five margins, Easy W__avg__ "
        "(+4.29% favoring Webster) exceeds \u00b13% (p = 0.999) and \u00b15% (p = 0.109), and Hard W__avg__ "
        "(\u22121.605 s, \u22126.17%) lies outside \u00b13% (0.78 s) and \u00b15% (1.30 s, p = 0.9999) yet flips "
        "to equivalent at absolute \u00b12.0 s (p = 0.0000)."
    ), ce)

    add_body_p(doc, (
        "Equal-compute variance and overfitting ablations (3,000 simulator calls/run across N = 50 runs, Fig. 7a) "
        "isolate the true source of generalization quality. Upgrading from R = 1 (3,000 candidates) to R = 5 CRN "
        "(600 candidates) cuts Medium OOS cost by \u22123.23 s (PSO) and \u22122.44 s (Hybrid) and Hard OOS cost "
        "by \u22121.69 to \u22121.76 s with 50%\u201368% lower SD. Re-allocating 200 of those 3,000 calls to **Top-10 "
        "Elite Validation Re-Ranking** (R = 5 @ 560 + 10 distinct elites evaluated on 20 held-out validation seeds "
        "4000\u20134019 = 3,000 sims) further reduces residual overfitting across all three regimes: **median PSO "
        "J__eq__ drops from 34.90 (IQR 1.68) to 33.98 s (IQR 0.41) on Easy** (HL = \u22120.541 s, p = 0.00002, "
        "39/50 runs below Webster 34.57 s), **from 38.59 (IQR 3.41) to 37.51 s (IQR 0.94) on Medium** (HL = "
        "\u22120.649 s, p < 0.000001, 38/50 below Webster 38.50 s), and **mean Hard PSO/Hybrid improve to "
        "53.60 \u00b1 1.02 s and 53.55 \u00b1 0.84 s** (49\u201350/50 below Webster; p \u2264 0.0006), bringing "
        "median Easy/Medium PSO within 0.13 s of the 25,250-eval grid while Hybrid remains indistinguishable from "
        "PSO. Conversely, raising CRN to R = 15 @ 200 (3,000 sims) cuts the train\u2013OOS gap to 0.40\u20132.13 s "
        "but starves evolutionary generations (~6.7 generations), degrading DE (+3.91 to +4.60 s) and Hybrid "
        "(+1.17 to +1.78 s)."
    ), ce)

    add_juti_table(
        doc, 10,
        "Paired Holm-Wilcoxon and multi-margin TOST equivalence tests (+/-3% and +/-5% derived from |dJ/dg|, plus +/-1.0/1.5/2.0 s sensitivity; N = 50 runs; bold p_TOST <= 0.05 = equiv.).",
        ["Level / Mode: Pair (Family m)", "W / T / L", "HL Shift (% Ref)", "p_Holm", "p_TOST (\u00b13%)", "p_TOST (\u00b15%)", "p_TOST 1.0/1.5/2.0s", "Inference"],
        [
            ["Easy J_eq: Hybrid vs. PSO (m=6)", "17/5/28", "+0.026 (+0.07%)", "0.5938 (ns)", "**0.0000**", "**0.0000**", "**0.0/0.0/0.0**", "Equiv (all 5)"],
            ["Easy J_eq: Hybrid vs. DE (m=6)", "32/0/18", "\u22120.127 (\u22120.36%)", "0.5938 (ns)", "**0.0011**", "**0.0008**", "**0.001/0.001/0.001**", "Equiv (all 5)"],
            ["Easy J_eq: Hybrid vs. ABC (m=6)", "39/0/11", "\u22121.830 (\u22124.83%)", "**0.0055**", "0.9185", "0.4429", "0.96/0.75/0.37", "Hybrid < ABC"],
            ["Easy J_eq: Hybrid vs. GA (m=6)", "40/0/10", "\u22124.716 (\u221211.6%)", "**<0.0001**", "0.9997", "0.9899", "1.0/1.0/0.99", "Hybrid < GA"],
            ["Easy J_eq: Hybrid vs. Web (m=4)", "23/0/27", "+0.393 (+1.14%)", "0.2913 (ns)", "0.0581", "**0.0043**", "0.06/**0.008/0.002**", "Equiv (\u00b15%)"],
            ["Med J_eq: Hybrid vs. PSO (m=6)", "21/1/28", "+0.043 (+0.11%)", "0.6361 (ns)", "**0.0000**", "**0.0000**", "**0.0/0.0/0.0**", "Equiv (all 5)"],
            ["Med J_eq: Hybrid vs. DE (m=6)", "28/0/22", "\u22120.075 (\u22120.19%)", "0.6361 (ns)", "**0.0006**", "**0.0000**", "**0.001/0.000/0.0**", "Equiv (all 5)"],
            ["Med J_eq: Hybrid vs. Web (m=4)", "21/0/29", "+0.788 (+2.05%)", "0.0892 (ns)", "0.2543", "0.1075", "0.31/0.15/0.09", "Inconclusive (noise)"],
            ["Med J_eq: NoScout / NoBee (m=2)", "25/2/23 | 22/1/27", "+0.00 | +0.05", "0.95 | 0.75", "**0.0000**", "**0.0000**", "**0.0/0.0/0.0**", "Equiv (all 5)"],
            ["Hard J_eq: Hybrid vs. PSO (m=6)", "22/6/22", "+0.019 (+0.04%)", "1.0000 (ns)", "**0.0000**", "**0.0000**", "**0.0/0.0/0.0**", "Equiv (all 5)"],
            ["Hard J_eq: Hybrid vs. ABC/DE (m=6)", "25/0/25 | 27/0/23", "+0.06 | \u22120.06", "1.0 | 1.0", "**0.0000**", "**0.0000**", "**0.0/0.0/0.0**", "All 5 Tied"],
            ["Hard J_eq: NoScout / NoBee (m=2)", "21/3/26 | 23/3/24", "\u22120.04 | +0.03", "0.88 | 0.88", "**0.0000**", "**0.0000**", "**0.0/0.0/0.0**", "Equiv (all 5)"],
            ["**Hard J_eq: Hybrid vs. Web (m=4)**", "**49/0/1**", "**\u22122.777 (\u22124.90%)**", "**<0.0001**", "1.0000", "0.3545", "1.0/1.0/1.0", "Pareto Equity Shift"],
            ["Hard J_eq: Hybrid vs. RealEx (m=4)", "50/0/0", "\u221213.28 (\u221219.8%)", "**<0.0001**", "1.0000", "1.0000", "1.0/1.0/1.0", "Field Reduction"],
            ["Easy W_avg: Hybrid vs. Web (m=4)", "5/0/45", "+0.754 (+4.29%)", "**<0.0001**", "0.9986", "0.1093", "**0.003/0.0/0.0**", "Web Leads (4.3%)"],
            ["Med W_avg: Hybrid vs. Web (m=4)", "39/0/11", "\u22120.211 (\u22121.11%)", "**0.0032**", "**0.0000**", "**0.0000**", "**0.0/0.0/0.0**", "Equiv (all 5)"],
            ["**Hard W_avg: Hybrid vs. Web (m=4)**", "**48/0/2**", "**\u22121.605 (\u22126.17%)**", "**<0.0001**", "1.0000", "0.9999", "1.0/0.97/**0.0**", "Pareto Delay (\u2265\u00b15%)"],
            ["**Hard W_avg: PSO vs. Web (m=4)**", "**48/0/2**", "**\u22121.595 (\u22126.13%)**", "**<0.0001**", "1.0000", "0.9992", "1.0/0.92/**0.0**", "Pareto Delay (\u2265\u00b15%)"],
        ],
        [1920, 880, 1340, 860, 840, 840, 1460, 1460],
        ["left", "center", "center", "center", "center", "center", "center", "left"]
    )

    add_h2(doc, "4.4. Structural Parameter Sensitivity, Dual 2-D Regime Trends, and Engineering Re-Timing")
    add_body_p(doc, (
        "Because comparative margins between analytical Webster and metaheuristics depend directly on physical "
        "model constants (critical flow ratio Y, lost time L, minimum green G__min__, saturation scaling, and "
        "LTOR bypass), Table 11 and Fig. 7b\u2013d report 40 parametric sensitivity sweeps alongside **separate 2-D "
        "(Y, L) operating regime maps for both J__eq__ and W__avg__** (N = 20 paired runs/cell, 95% bootstrap CIs). "
        "Separating the two objectives prevents conflating cycle-constraint activation with equity re-weighting. "
        "At Y = 0.776 and L = 12 s (Fig. 7c\u2013d), raw Webster cycle length is C__web,raw__ = 102.9 s < 120 s "
        "(unclamped): under J__eq__, PSO lowers cost by +1.61 s [+1.02, +2.22] (+3.2%, p = 0.0001) solely via "
        "the 0.5\u00b7W__max__ equity term, whereas under W__avg__ Webster actually leads PSO by \u22120.26 s "
        "[\u22120.44, \u22120.08] (\u22121.2%, p = 0.019). Across all six cycle-clamped cells where C__web,raw__ "
        "> 120 s (* in Fig. 7c\u2013d: Y = 0.661 at L = 24 s; Y = 0.719 at L \u2265 20 s; Y = 0.776 at L \u2265 16 s), "
        "PSO improves both J__eq__ (+2.64 to +4.86 s, +4.1%\u20138.6%, all p < 0.0001) and W__avg__ (+0.50 to "
        "+2.49 s, +1.7%\u201310.1%, all p \u2264 0.0007). Meanwhile, lowering G__min__ from 10.0 to 7.0 s activates "
        "the lower bound strongly (\u22126.2 to \u22127.2 s vs. Webster on Hard), raising pedestrian clearance to "
        "G__min__ = 15.0 s keeps proportional-shedding clamped Webster (61.47 s; unclamped 60.27 s) close to PSO "
        "(60.87 s) and ABC (60.96 s), and replacing cyclostationary waves with uniform Poisson arrivals leaves "
        "algorithmic equivalence and peak rankings invariant (Table 11)."
    ), ce)

    add_juti_figure(
        doc, 7, FIG_DIR / "fig7_ablation_and_sensitivity.png",
        "Equal-compute overfit mitigation, bound sensitivity, and separate dual 2-D regime maps: "
        "(a) 3,000-sim parity comparing R = 5 Base, R = 5 + Top-10 Elite Re-Ranking, and R = 15 (PSO, N = 50); "
        "(b) G_min sweep (7 to 15 s); (c) 2-D J_eq trend and (d) 2-D W_avg trend (Delta = Web - PSO, N = 20; * = C_web > 120 s clamped).",
        width_in=6.60
    )

    add_juti_table(
        doc, 11,
        "Selected parametric sensitivity sweeps (50 OOS seeds) and dual 2-D (Y, L) operating regime highlights (N = 20, 95% CIs).",
        ["Parameter / Regime Cell", "Setting", "Web Clamp (Uncl.)", "PSO OOS", "ABC / Hybrid OOS", "Primary Observation"],
        [
            ["G_min (Hard)", "7.0 s", "57.94 (58.34)", "51.69", "51.31 / 50.70", "Lower bound strongly active"],
            ["G_min (Hard)", "15.0 s", "61.47 (60.27)", "60.87", "60.96 / 62.21", "Clamped Web matches PSO/ABC"],
            ["Arrival Mode (Med)", "Uniform vs. Cyclo", "38.78 vs. 37.42", "39.83 vs. 39.89", "39.81 vs. 40.35 (Hyb)", "Parity invariant to waveform"],
            ["Arrival Mode (Hard)", "Uniform vs. Cyclo", "59.04 vs. 55.75", "54.97 vs. 52.51", "54.59 vs. 52.53 (Hyb)", "Peak gap persists on Uniform"],
            ["sat_scale (Hard)", "0.80x / 1.25x", "80.50 / 42.55", "76.03 / 41.40", "75.73 / 40.52 (ABC)", "Qualitative ranking robust \u00b120%"],
            ["lost_time L (Med)", "12 s / 24 s", "35.31 / 47.51", "36.40 / 46.21", "36.62 / 45.68 (Hyb)", "High L favors swarm search"],
            ["2-D Unclamped (Y=0.776, L=12)", "C_raw = 102.9 s", "J: 50.45 | W: 21.70", "J: 48.84 | W: 21.96", "\u0394J=+1.61 | \u0394W=\u22120.26", "Equity shift only (Web leads W)"],
            ["2-D Clamped (Y=0.776, L=16*)", "C_raw = 129.8 s", "J: 55.76 | W: 25.70", "J: 53.11 | W: 24.16", "\u0394J=+2.64 | \u0394W=+1.54", "Cycle cap shifts both J and W"],
            ["2-D Clamped (Y=0.661, L=24*)", "C_raw = 121.1 s", "J: 56.71 | W: 24.82", "J: 51.85 | W: 22.32", "\u0394J=+4.86 | \u0394W=+2.49", "Largest clamped gap (p<0.0001)"],
        ],
        [2040, 1280, 1480, 1340, 1660, 1800],
        ["left", "center", "center", "center", "center", "left"]
    )

    add_body_p(doc, (
        "Table 12 and Fig. 8 summarize the **model-conditional Hard-regime timing trade-offs** (noting that exact "
        "percentage reductions relative to the 115.1 s field timing depend directly on calibrated F__calib__, L, "
        "and LTOR assumptions). Clamped Webster (C = 120.0 s) reduces simulated W__avg__ from 38.78 to 25.99 s "
        "(\u221233.0%) while raising worst-arm W__max__ from 56.89 to 61.46 s (+8.0%; unclamped C = 123.4 s degrades "
        "both to 27.22 / 63.89 s). Optimizing J__eq__ yields compact ~101 s cycles: PSO ([10.01, 44.63, 10.31, "
        "20.09] s, C = 101.0 s) delivers W__avg__ = 26.79 s (\u221230.9%) while keeping **W__max__ = 54.55 s** "
        "(\u22124.1% below field and \u22126.91 s below clamped Webster; Hybrid C = 101.4 s yields nearly identical "
        "26.80 / 54.66 s). Conversely, optimizing W__avg__ directly lets ABC (C = 107.1 s, [10.09, 51.73, 10.00, "
        "19.30] s) lower mean delay further to 24.56 s (\u221236.7% vs. field, \u22121.43 s vs. clamped Webster), "
        "but pushes worst-arm W__max__ to 63.93 s (+12.4% above field). Selecting between these plans is therefore "
        "an engineering policy choice along the delay\u2013equity Pareto frontier."
    ), ce)

    add_juti_table(
        doc, 12,
        "Model-conditional operational timing trade-offs under Hard 1.35x stress (C <= 120 s, L = 16.0 s, 100-seed OOS; non-dominated Pareto plans).",
        ["Approach / Delay Metric", "Real Existing (115.1\u00a0s)", "Clamp Webster (120.0\u00a0s)", "Uncl. Webster (123.4\u00a0s)", "PSO [J_eq] (101.0\u00a0s)", "ABC [W_avg] (107.1\u00a0s)"],
        [
            ["EAST (3L) Green / Non-Green", "41.32 / 73.78 s", "59.80 / 60.20 s", "60.00 / 63.40 s", "44.63 / 56.41 s", "51.73 / **55.39 s**"],
            ["WEST (3L) Green / Non-Green", "30.62 / 84.48 s", "23.10 / 96.90 s", "25.30 / 98.10 s", "20.09 / **80.95 s**", "19.30 / 87.82 s"],
            ["NORTH (2L) Green / Non-Green", "15.88 / 99.22 s", "11.10 / 108.90 s", "12.10 / 111.30 s", "10.01 / **91.03 s**", "10.09 / 97.03 s"],
            ["SOUTH (2L) Green / Non-Green", "11.28 / 103.82 s", "10.00 / 110.00 s", "10.00 / 113.40 s", "10.31 / **90.73 s**", "10.00 / 97.12 s"],
            ["**OOS W_avg (s/veh)**", "38.78 s", "25.99 s (\u221233.0%)", "27.22 s (\u221229.8%)", "26.79 s (\u221230.9%)", "**24.56 s (\u221236.7%)**"],
            ["**OOS Worst W_max (s/veh)**", "56.89 s", "61.46 s (+8.0%)", "63.89 s (+12.3%)", "**54.55 s (\u22124.1%)**", "63.93 s (+12.4%)"],
        ],
        [1940, 1560, 1540, 1540, 1500, 1520],
        ["left", "center", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 8, FIG_DIR / "fig8_domain_impact_and_red_time.png",
        "Model-conditional operational impact over 100 unseen test seeds: (a) mean intersection delay W_avg across Easy, Medium, "
        "and Hard regimes relative to deployed 115.1 s timing; (b) per-approach non-green wait span under Hard stress surge.",
        width_in=6.60
    )

    add_h2(doc, "4.5. Limitations and Threats to Validity")
    add_body_p(doc, (
        "Six methodological limitations require explicit disclosure. First, field sampling covers 11 min 33 s of "
        "daytime video at a single junction; the Hard regime is a parametric 1.35\u00d7 multiplier preserving "
        "daytime directional shares rather than empirical evening video. Second, wave transitions spanned "
        "111.29\u2013116.44 s across eight intervals without municipal controller logs, leaving open minor "
        "semi-actuated jitter around C = 115.1 s. Third, three-tier manual CV verification reflects a single "
        "annotator without inter-rater agreement scoring, and static RHK motorcycle clusters retain \u221216.4% "
        "frame recall bias (though 93.8% moving crossing recall limits downstream PCU shift to \u22122.07%). "
        "Fourth, blind queue validation rests on two approaches (EAST and WEST) where matched-FOV EAST still "
        "over-predicts by +52.8% (1.53\u00d7), sparse WEST deciles (~5.8 veh/bin, \u00b141.5% Poisson noise) "
        "degrade WEST under the cyclostationary feeder assuming fixed C__up__ = 115.1 s, and ByteTrack attrition "
        "biases paired delays downward on both EAST and canopy-occluded WEST. Fifth, vertical edges truncate "
        "NORTH/SOUTH upstream queues. Sixth, the discrete-time point-queue surrogate has not yet been "
        "cross-validated in a microscopic car-following simulator such as SUMO [[cite:13]]."
    ), ce)

    # ==========================================================================
    # 5. CONCLUSION
    # ==========================================================================
    add_h1(doc, "5. Conclusion")
    add_body_p(doc, (
        "This study developed a reproducible 4K nadir UAV extraction, MKJI 1997 point-queue calibration, and "
        "comparative bio-inspired signal optimization benchmark spanning six separately accounted experimental "
        "suites (1,100 primary J__eq__, 750 W__avg__, 180 R = 1, 900 equal-compute re-ranking and R = 15, "
        "1,600 sensitivity, and 1,120 dual 2-D regime-map runs) plus a 25,250-evaluation validation-to-test "
        "grid. Three-tier CV auditing verified 0.981 unseen four-wheeler F1 and 95.0% [86.3%, 98.3%] moving "
        "crossing recall, while blind Morning\u2192Midday calibration yielded 8.69% saturation MAPE (1.79% EAST; "
        "5.55%\u20138.69% across 1.5\u20132.5 s gap thresholds) and 34.43% matched-FOV delayed-queue MAPE "
        "(disclosing +52.8% residual EAST over-prediction, WEST decile sampling noise, and ByteTrack attrition)."
    ), ce)
    add_body_p(doc, (
        "Evaluating 100 unseen test seeds under simulator-derived relative equivalence bounds (\u00b13% and \u00b15% "
        "from local |\u2202J/\u2202g|, plus \u00b11.0\u20132.0 s sensitivity) supports three empirical conclusions. "
        "First, **Hybrid PSO\u2013ABC is statistically equivalent to canonical PSO and DE across all regimes and "
        "all five margins** (p__TOST__ \u2264 0.0011 even at \u00b13% and \u00b11.0 s), even when Phase-2 bee "
        "updates (112.5\u2013113.4/run) and Phase-3 scout resets (4.8\u20134.9/run) are active. Second, under "
        "equal 3,000-call simulator budgets, **R = 5 CRN paired with Top-10 validation re-ranking** drives "
        "generalization and variance reduction, cutting OOS dispersion relative to R = 1, avoiding generation "
        "starvation seen at R = 15 @ 200, and bringing median Easy/Medium PSO within 0.13 s of the leakage-free "
        "grid (17.9%\u201323.7% simulated J__eq__ reduction vs. deployed timing). Third, under high cycle-constrained "
        "loads (C \u2264 120 s), metaheuristics and clamped Webster offer **distinct non-dominated points on the "
        "delay\u2013equity Pareto frontier**: equity-penalized PSO cuts worst-arm wait by 6.91 s at +0.80 s higher "
        "W__avg__, whereas mean-delay ABC cuts W__avg__ by 1.43 s below clamped Webster at +2.47 s higher W__max__. "
        "Future work will collect multi-period evening UAV footage and cross-validate inside SUMO."
    ), ce)

    # ==========================================================================
    # MANDATORY JUTI BACK-MATTER
    # ==========================================================================
    add_h1(doc, "CRediT authorship contribution statement")
    add_body_p(doc, (
        "**Farell Alvaro Theriono:** Conceptualization, Methodology, Software, Data Curation, Validation, "
        "Formal Analysis, Investigation, Visualization, Writing \u2013 Original Draft, Writing \u2013 "
        "Review & Editing. **Mickhael Niklas:** Investigation, Data Curation, Software, Validation, "
        "Writing \u2013 Review & Editing. **Handri Santoso:** Supervision, Conceptualization, Methodology, "
        "Validation, Writing \u2013 Review & Editing."
    ), ce, indent=False, after="60")

    add_h1(doc, "Declaration of competing interest")
    add_body_p(doc, (
        "The authors declare that they have no known competing financial interests or personal "
        "relationships that could have appeared to influence the work reported in this paper."
    ), ce, indent=False, after="60")

    add_h1(doc, "Acknowledgement")
    add_body_p(doc, (
        "The authors thank the Department of Informatics Program, Universitas Pradita, for academic "
        "guidance and computational support throughout the aerial traffic extraction, simulator "
        "calibration, and comparative bio-inspired optimization experiments."
    ), ce, indent=False, after="60")

    add_h1(doc, "Data availability")
    add_body_p(doc, (
        "Complete Python source code, anonymized trajectory CSVs, 30-second observation bins, three-tier CV "
        "validation audits, calibration sensitivity reports, separate experimental logs (1,100 J__eq__, 750 "
        "W__avg__, 180 R = 1 parity, 900 equal-compute re-ranking and R = 15, 1,600 sensitivity, and 1,120 dual "
        "regime-map runs), leakage-free grid JSONs, and statistical summaries are publicly available at "
        "https://github.com/FarellAlva/final-traffic-light-problem-comparative. Due to storage "
        "limits (~2 GB), the raw 4K UHD UAV MP4 video is archived locally by the corresponding author."
    ), ce, indent=False, after="60")

    add_h1(doc, "Declaration of generative AI and AI-assisted technologies in the writing process")
    add_body_p(doc, (
        "During the preparation of this manuscript, the authors used generative AI-assisted tools solely to "
        "refine English academic phrasing, structure tables, and assist with figure formatting. All aerial "
        "recordings, three-tier CV annotations, per-arm MKJI calibrations, metaheuristic implementations, "
        "experimental runs across all six benchmark suites, nonparametric/TOST statistical tests, and "
        "scientific conclusions were independently executed and verified by the authors, who take full "
        "responsibility for the content of the publication."
    ), ce, indent=False, after="60")

    add_h1(doc, "ORCID")
    for line in [
        "Farell Alvaro Theriono: https://orcid.org/0009-0007-2882-3905",
        "Mickhael Niklas: https://orcid.org/0009-0003-5389-5186",
        "Handri Santoso: https://orcid.org/0000-0002-3265-8179",
    ]:
        p_o = w_el("p")
        pPr_o = w_el("pPr")
        pPr_o.append(w_el("spacing", after="0"))
        p_o.append(pPr_o)
        p_o.append(make_text_run(line))
        append_to_body(doc, p_o)

    add_h1(doc, "References")
    ce.append_bibliography_block(doc)


# ==============================================================================
# ZIP POST-PROCESSING: HEADERS, FOOTERS, CORE METADATA, CLEAN UNUSED MEDIA
# ==============================================================================
def postprocess_docx_zip(docx_path):
    tmp_path = docx_path.with_suffix(".tmp.docx")
    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            name = item.filename
            # Drop leftover SLM paper figures (image2..image5); KEEP image1 (ORCID icon) & image6 (JUTI logo)
            if name in (
                "word/media/image2.png",
                "word/media/image3.png",
                "word/media/image4.png",
                "word/media/image5.png",
            ):
                continue

            data = zin.read(name)

            if name == "word/header1.xml":
                # Update even-page running header cleanly (3 authors -> et al.)
                hdr_xml = (
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                    '<w:p><w:pPr><w:pStyle w:val="Header"/></w:pPr>'
                    '<w:r><w:rPr><w:sz w:val="18"/></w:rPr>'
                    '<w:t xml:space="preserve">F. A. Theriono et al. \u2013 </w:t></w:r>'
                    '<w:r><w:rPr><w:i/><w:sz w:val="18"/></w:rPr>'
                    f'<w:t>{PAPER_TITLE}</w:t></w:r></w:p></w:hdr>'
                )
                data = hdr_xml.encode("utf-8")

            elif name in ("word/header2.xml", "word/header3.xml"):
                s = data.decode("utf-8")
                s = s.replace("February 2025: 1 \u2013 13", "2026: 1 \u2013 18")
                data = s.encode("utf-8")

            elif name == "word/footer3.xml":
                s = data.decode("utf-8")
                s = s.replace("\u00a9 2025 The Authors.", "\u00a9 2026 The Authors.")
                data = s.encode("utf-8")

            elif name == "word/_rels/document.xml.rels":
                root = etree.fromstring(data)
                # Map ORCID hyperlinks in exact author order: rId8=Farell, rId10=Mickhael, rId11=Handri
                # and prune unused rId12..rId15 (old SLM images)
                for rel in list(root):
                    rid = rel.get("Id")
                    if rid == "rId8":
                        rel.set("Target", "https://orcid.org/0009-0007-2882-3905")
                    elif rid == "rId10":
                        rel.set("Target", "https://orcid.org/0009-0003-5389-5186")
                    elif rid == "rId11":
                        rel.set("Target", "https://orcid.org/0000-0002-3265-8179")
                    elif rid in ("rId12", "rId13", "rId14", "rId15"):
                        root.remove(rel)
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

            elif name == "docProps/core.xml":
                root = etree.fromstring(data)
                dc_ns = "http://purl.org/dc/elements/1.1/"
                cp_ns = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
                for tag_ns, tag, val in [
                    (dc_ns, "title", PAPER_TITLE),
                    (dc_ns, "creator", "Farell Alvaro Theriono"),
                    (dc_ns, "subject", "Bio-Inspired Traffic Signal Control Optimization"),
                    (cp_ns, "keywords", ", ".join(KEYWORDS)),
                    (cp_ns, "lastModifiedBy", "Farell Alvaro Theriono"),
                ]:
                    el = root.find(f"{{{tag_ns}}}{tag}")
                    if el is None:
                        el = etree.SubElement(root, f"{{{tag_ns}}}{tag}")
                    el.text = val
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

            zout.writestr(item, data)

    shutil.move(str(tmp_path), str(docx_path))


def main():
    import sys
    out_docx = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_DOCX
    refs_list = json.loads(REFS_JSON.read_text(encoding="utf-8"))
    ce = MendeleyCitationEngine(refs_list)

    # Clone official JUTI template directly
    shutil.copy2(SAMPLE_DOCX, out_docx)
    doc = Document(str(out_docx))

    update_front_matter(doc)
    populate_manuscript(doc, ce)
    doc.save(str(out_docx))
    postprocess_docx_zip(out_docx)

    # Strict Citation Coverage & Sequential Order Verification!
    expected = list(range(1, 40))
    print(f"[INFO] Output DOCX saved to: {out_docx}")
    print(f"[INFO] Total inline Mendeley CSL_CITATION fields inserted: {ce.citation_field_count}")
    print(f"[INFO] Unique references cited: {len(ce.cited_set)}/39")
    print(f"[INFO] First-appearance order: {ce.first_seen_order}")
    missing = sorted(set(expected) - ce.cited_set)
    if missing:
        raise RuntimeError(f"UNCITED REFERENCES DETECTED: {missing}")
    if ce.first_seen_order != expected:
        raise RuntimeError(
            f"OUT-OF-ORDER CITATION DETECTED!\n  Expected: {expected}\n  Actual:   {ce.first_seen_order}"
        )
    print("[SUCCESS] ALL 39/39 verified references cited in strict ascending order [1]..[39]!")


if __name__ == "__main__":
    main()
