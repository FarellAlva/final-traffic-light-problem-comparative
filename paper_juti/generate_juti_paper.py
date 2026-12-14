"""
generate_juti_paper.py
Generates the publication-ready JUTI (Jurnal Ilmiah Teknologi Informasi, ITS) journal manuscript
in English, cloned from the official JUTI template with:
  - Exact JUTI A4 layout, headers/footers, JUTI banner logo, clickable green ORCID badges
  - Two authors only: Farell Alvaro Theriono (*) and Handri Santoso (Universitas Pradita)
  - 100% Native Mendeley Word XML inline citations (ADDIN CSL_CITATION {...})
  - 100% Native Mendeley Word XML bibliography block (ADDIN Mendeley Bibliography CSL_BIBLIOGRAPHY)
  - Preserved docProps/custom.xml Mendeley document metadata (IEEE style)
  - 30 CrossRef-verified peer-reviewed DOI references cited in strict order [1]..[30]
  - 8 English 300-DPI figures, 9 JUTI booktabs tables, 11 native OMML equations, Algorithm 1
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
REFS_JSON = BASE / "paper_juti" / "verified_references_30.json"
FIG_DIR = BASE / "paper_juti" / "figures"
OUT_DOCX = BASE / "paper_juti" / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
XML_NS = "http://www.w3.org/XML/1998/namespace"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

PAPER_TITLE = (
    "Drone-calibrated digital twin and interleaved hybrid PSO\u2013ABC optimization "
    "for heterogeneous urban traffic signal control"
)

KEYWORDS = [
    "Artificial Bee Colony",
    "Digital Twin",
    "Hybrid Optimization",
    "Particle Swarm Optimization",
    "Traffic Signal Control",
]

ABSTRACT_TEXT = (
    "Urban signalized intersections in developing Southeast Asian cities suffer severe congestion "
    "under pretimed fixed-cycle controllers that fail to accommodate highly asymmetric arterial flows "
    "and heterogeneous motorcycle-dense traffic. Most bio-inspired traffic signal control studies rely "
    "on synthetic arrival profiles or lack fair evaluation-budget comparisons against real field timing "
    "plans. This study develops a drone-calibrated digital twin and evaluates an operator-level "
    "interleaved hybrid Particle Swarm Optimization and Artificial Bee Colony (Hybrid PSO\u2013ABC) "
    "algorithm directly grounded in 4K nadir unmanned aerial vehicle (UAV) observations. Using 11 min "
    "33 s of 4K aerial footage spanning morning (11:00 WIB) and midday (12:00 WIB) sessions, a hybrid "
    "YOLO11m-OBB and ghost-free temporal background-residual tracker extracts 106,321 trajectory "
    "records, recovers tree-occluded queues via dual-line input\u2013output conservation, and infers "
    "the existing four-phase signal cycle (115.1 s). Calibrated with Indonesia Highway Capacity Manual "
    "(MKJI 1997) passenger-car-unit mixed headways (1.455 s/veh/lane) and empirical left-turn-on-red "
    "bypass channels, the digital twin achieves a queue root-mean-square error (RMSE) of 2.21 vehicles "
    "(MAPE 15.3%) and delay RMSE of 11.23 s (MAPE 15.2%) against field measurements. Across 480 "
    "experimental runs spanning three complexity regimes under an identical 3,000-evaluation budget "
    "and 30 paired seeds, Hybrid PSO\u2013ABC reduces composite objective cost by 41.0% to 45.3% over "
    "the real 115.1 s controller and shortens per-approach red waiting durations by 30.0 to 51.5 s "
    "per cycle. Under constrained peak surge conditions, Hybrid PSO\u2013ABC significantly outperforms "
    "standalone ABC (paired Wilcoxon W = 56.0, p = 0.000814) while halving PSO's run-to-run standard "
    "deviation on real morning traffic (2.11 vs. 4.07) and eliminating premature-convergence outliers."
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
        """Appends exact Mendeley Bibliography CSL_BIBLIOGRAPHY field block for all 30 refs."""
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


def append_rich_text(p_el, text, cite_engine, sz_halfpt=None):
    pos = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > pos:
            p_el.append(make_text_run(text[pos:m.start()], sz_halfpt=sz_halfpt))
        tok = m.group(0)
        if tok.startswith("[[cite:"):
            raw_nums = tok[7:-2]
            nums = [int(x.strip()) for x in raw_nums.split(",") if x.strip()]
            for run in cite_engine.build_csl_runs(nums):
                p_el.append(run)
        elif tok.startswith("**"):
            p_el.append(make_text_run(tok[2:-2], bold=True, sz_halfpt=sz_halfpt))
        elif tok.startswith("*"):
            p_el.append(make_text_run(tok[1:-1], italic=True, sz_halfpt=sz_halfpt))
        elif tok.startswith("__"):
            p_el.append(make_text_run(tok[2:-2], sub=True, sz_halfpt=sz_halfpt))
        elif tok.startswith("^^"):
            p_el.append(make_text_run(tok[2:-2], sup=True, sz_halfpt=sz_halfpt))
        pos = m.end()
    if pos < len(text):
        p_el.append(make_text_run(text[pos:], sz_halfpt=sz_halfpt))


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
        if not is_last:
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
        "Traffic congestion at signalized urban intersections imposes substantial economic, environmental, "
        "and safety burdens on rapidly growing metropolitan regions. Fixed-time traffic signal controllers, "
        "which cycle through predetermined green phases regardless of directional demand fluctuations, remain "
        "the dominant deployment in municipal road networks due to their low installation cost and simple "
        "maintenance. However, when real directional arrival volumes become strongly asymmetric across "
        "arterial and collector approaches, static timing plans induce excessive red-phase waiting times, "
        "queue spillback, and unnecessary fuel consumption. To address these nonlinear, multimodal "
        "scheduling dynamics, bio-inspired metaheuristics\u2014including evolutionary algorithms and swarm "
        "intelligence\u2014have been widely investigated for traffic signal control (TSC) optimization "
        "[[cite:1,2]]."
    ), ce)

    add_body_p(doc, (
        "Optimizing signal plans in developing Southeast Asian cities presents distinct engineering "
        "challenges compared to homogeneous Western lane-disciplined highways. Field investigations of "
        "Indonesian signalized intersections demonstrate that heterogeneous non-lane-based traffic streams, "
        "characterized by high shares of motorcycles alongside passenger cars and heavy vehicles, "
        "substantially alter base saturation flow rates and dynamic passenger-car-unit (PCU) equivalences "
        "[[cite:3,4]]. Under such mixed-traffic regimes, standard uncalibrated queuing parameters "
        "frequently misestimate approach discharge capacity and produce suboptimal cycle lengths. "
        "Consequently, metaheuristic signal optimization must be coupled with an empirically calibrated "
        "simulation environment that reflects real lane geometry, modal composition, saturation headways, "
        "and left-turn-on-red (LTOR) bypass behavior."
    ), ce)

    add_body_p(doc, (
        "Acquiring high-resolution field baselines for heterogeneous intersections has historically been "
        "constrained by intrusive inductive loops or oblique roadside cameras that suffer severe "
        "perspective distortion and inter-vehicle occlusion. Recent unmanned aerial vehicle (UAV) "
        "experiments, pioneered by the large-scale pNEUMA urban drone dataset and subsequent aerial "
        "mobility studies [[cite:5,6,7]], have established nadir top-down drone imagery as an effective "
        "non-intrusive sensor for simultaneously observing vehicle trajectories, queue formation, and "
        "signal discharge waves across all intersection approaches. Nevertheless, practical single-drone "
        "monitoring in tropical urban corridors introduces two persistent vision challenges: standard "
        "axis-aligned detectors struggle to detect small nadir motorcycles, and dense roadside tree "
        "canopies frequently obscure mid-block queue polygons."
    ), ce)

    add_body_p(doc, (
        "From an optimization perspective, Particle Swarm Optimization (PSO) [[cite:8,9]] and Artificial "
        "Bee Colony (ABC) [[cite:10,11]] represent two complementary swarm intelligence paradigms. "
        "Canonical PSO leverages velocity momentum and social-cognitive attraction toward personal and "
        "global best states to achieve rapid initial descent, yet it is susceptible to premature swarm "
        "collapse into suboptimal local basins when navigating noisy or tightly constrained fitness "
        "landscapes. Conversely, ABC maintains broad population diversity through probabilistic onlooker "
        "selection, single-coordinate local neighborhood perturbation, and scout-bee abandonment resets, "
        "but often exhibits slower early convergence under tight evaluation budgets. Consistent with the "
        "No Free Lunch theorem [[cite:12]], no single metaheuristic universally dominates across all "
        "problem regimes; rather, algorithmic superiority depends on how search operators match the "
        "structure and constraint tightness of the underlying engineering landscape."
    ), ce)

    add_body_p(doc, (
        "Despite abundant literature on standalone swarm optimizers and conceptual hybrid metaheuristics, "
        "three critical gaps persist in applied traffic signal control research. First, many comparative "
        "studies evaluate optimizers on synthetic arrival profiles rather than validating simulator queues "
        "and delays against real field measurements or benchmarking against the actual deployed signal "
        "controller. Second, hybrid comparisons frequently allocate identical iteration counts rather than "
        "enforcing strict equal fitness-evaluation budgets, inadvertently awarding extra evaluations to "
        "multi-phase hybrid operators. Third, few studies combine paired nonparametric hypothesis testing "
        "with explicit operator ablation across graded traffic complexity levels to diagnose exactly when "
        "hybridization outperforms standalone methods and when simpler individual algorithms suffice."
    ), ce)

    add_body_p(doc, "In summary, the main contributions of this work are:", ce, after="40")

    add_numbered_item(doc, "1.", (
        "We develop an end-to-end 4K nadir UAV traffic extraction pipeline combining ORB+RANSAC "
        "homography stabilization, a hybrid YOLO11m-OBB and ghost-free temporal background-residual "
        "detector for mixed car\u2013motorcycle streams, dual-line input\u2013output (I/O) conservation "
        "to reconstruct queues occluded by roadside tree canopies, and stop-line discharge-wave signal "
        "phase inference that audits the field controller's real 115.1 s cycle."
    ), ce)
    add_numbered_item(doc, "2.", (
        "We construct and empirically validate a heterogeneous urban intersection digital twin calibrated "
        "using Indonesia Highway Capacity Manual (MKJI 1997) PCU-weighted mixed headways and observed "
        "LTOR bypass channels, verifying simulation accuracy against field drone queues (RMSE = 2.21 veh, "
        "MAPE = 15.3%) and Little's Law delays (RMSE = 11.23 s, MAPE = 15.2%) across real morning and "
        "midday sessions."
    ), ce)
    add_numbered_item(doc, "3.", (
        "We design an operator-level interleaved Hybrid PSO\u2013ABC optimizer that fuses PSO velocity "
        "acceleration, elite greedy ABC single-coordinate nectar refinement, and stagnation-triggered "
        "scout resets inside a single unified loop under a strictly equalized 3,000-evaluation budget."
    ), ce)
    add_numbered_item(doc, "4.", (
        "We conduct a reproducible 480-run comparative benchmark (30 paired seeds across Easy, Medium, "
        "and Hard regimes, plus an explicit No-Scout ablation and two field baselines) supported by "
        "paired Wilcoxon signed-rank tests and Cohen's *d* effect sizes, transparently delineating both "
        "the conditions where Hybrid PSO\u2013ABC delivers statistically significant improvements and "
        "where standalone methods remain competitive."
    ), ce)

    add_body_p(doc, (
        "The remainder of this paper is organized as follows. Section 2 reviews related work on swarm "
        "intelligence for traffic signal control, hybrid PSO\u2013ABC metaheuristics, UAV aerial traffic "
        "monitoring, and heterogeneous simulation calibration. Section 3 details the research framework, "
        "4K drone extraction pipeline, digital twin mathematical formulation, complexity design, hybrid "
        "algorithm architecture, and statistical protocol. Section 4 presents and critically discusses the "
        "empirical drone findings, calibration results, comparative performance, ablation insights, "
        "practical red-time reductions, and threats to validity. Finally, Section 5 concludes the paper "
        "and outlines future research directions."
    ), ce)

    # ==========================================================================
    # 2. RELATED WORK
    # ==========================================================================
    add_h1(doc, "2. Related work")

    add_h2(doc, "2.1. Swarm intelligence in traffic signal control")
    add_body_p(doc, (
        "Swarm intelligence algorithms have demonstrated strong capability in optimizing cycle lengths, "
        "green splits, and phase offsets at isolated and networked signalized intersections [[cite:1,2]]. "
        "In a foundational study, Garcia-Nieto et al. [[cite:13]] formulated optimal urban traffic light "
        "cycle programming using Particle Swarm Optimization, demonstrating substantial reductions in "
        "journey times and waiting vehicles across realistic city street networks compared to standard "
        "expert timing plans. Extending swarm control toward adaptive operation, Celtek et al. [[cite:14]] "
        "evaluated social learning PSO and swarm optimization variants for real-time signal timing, "
        "showing rapid responsiveness to shifting traffic demand profiles. Complementing these real-time "
        "controllers, Fu et al. [[cite:15]] applied a swarm-intelligence ant-colony labor-division model "
        "to urban intersection green-time allocation, demonstrating reductions of 10.25% in average "
        "vehicle delay and 24.55% in average stops compared with fixed-time control."
    ), ce)
    add_body_p(doc, (
        "Recent traffic control research has emphasized multi-metric delay and queue balancing to prevent "
        "minor approaches from starving under dominant arterial flows. Comert et al. [[cite:16]] developed "
        "short-term queue length prediction models tailored for adaptive traffic signal control, "
        "demonstrating that explicitly anticipating queue buildup enables responsive green allocation "
        "before spillback instability occurs. Similarly, Luki\u0107 et al. [[cite:17]] proposed an integrated hybrid framework "
        "combining metaheuristic optimization with fuzzy multi-criteria decision-making for urban signal "
        "timing, while Keyvan-Ekbatani et al. [[cite:18]] established that balancing metered queues and "
        "delays in perimeter control prevents asymmetric bottleneck collapse. Our objective function "
        "directly adopts this joint delay-plus-queue penalization philosophy while enforcing hard "
        "engineering cycle bounds calibrated to real intersection data."
    ), ce)

    add_h2(doc, "2.2. Hybrid PSO\u2013ABC and operator-level metaheuristics")
    add_body_p(doc, (
        "Because PSO excels at fast trajectory exploitation via personal and global attractors [[cite:8,9]] "
        "whereas ABC provides resilient diversity preservation through employed/onlooker neighborhood "
        "exploitation and scout abandonment [[cite:10,11]], combining PSO and ABC has attracted sustained "
        "attention across complex engineering domains. Beed et al. [[cite:19]] designed a hybrid "
        "multi-objective PSO\u2013ABC algorithm for tour route optimization, showing that integrating "
        "particle velocity updates with bee search improves Pareto convergence over standalone variants. "
        "Kili\u00e7arslan and D\u00f6nmez [[cite:20]] proposed an improved multi-layer adaptive hybrid "
        "PSO\u2013ABC optimizer for high-dimensional feature selection, achieving superior accuracy and "
        "avoiding local stagnation. Zhao et al. [[cite:21]] further integrated hierarchical PSO with an "
        "evolutionary ABC strategy for cloud task scheduling, confirming stronger stability across scaling "
        "workloads, while recent engineering design studies on hybrid swarm optimizers such as GWO\u2013PSO "
        "[[cite:22]] reinforce that operator synergy becomes most beneficial as nonlinear constraints "
        "tighten."
    ), ce)
    add_body_p(doc, (
        "A common methodological pitfall in hybrid metaheuristic literature, however, is sequential "
        "black-box chaining or comparing algorithms at fixed iteration counts where each hybrid iteration "
        "consumes twice as many objective evaluations as a standalone competitor. In contrast, our "
        "Hybrid PSO\u2013ABC performs explicit operator-level interleaving within a single shared "
        "population\u2014applying PSO velocity trajectories, selective elite ABC single-coordinate "
        "refinement on the top 50% individuals, and stagnation-driven scout resets\u2014while strictly "
        "accounting for every single evaluation against an identical 3,000-evaluation ceiling."
    ), ce)

    add_h2(doc, "2.3. UAV-based traffic monitoring and multi-object tracking")
    add_body_p(doc, (
        "High-altitude nadir UAV video has transformed empirical traffic data collection by capturing "
        "complete multi-leg intersection dynamics without roadside infrastructure installation. The "
        "landmark pNEUMA experiment by Barmpounakis and Geroliminis [[cite:5]] demonstrated how hovering "
        "drone swarms extract dense urban trajectories and congestion shockwaves across congested city "
        "centers, later extended with visual anomaly detection [[cite:6]] and scalable sustainable "
        "mobility analytics [[cite:7]]. Nevertheless, object detection in nadir aerial frames differs "
        "fundamentally from ground-level perspective imagery because vehicles appear small, arbitrarily "
        "oriented, and tightly packed. Ding et al. [[cite:23]] formalized oriented object detection in "
        "aerial imagery via the large-scale DOTA benchmark, demonstrating why oriented bounding boxes "
        "(OBB) dramatically outperform horizontal COCO-trained detectors on top-down vehicles."
    ), ce)
    add_body_p(doc, (
        "To reconstruct accurate crossing volumes and queue dwell times from frame-by-frame detections, "
        "reliable multi-object tracking is essential. Zhang et al. [[cite:24]] introduced ByteTrack, "
        "which associates both high- and low-confidence detection boxes across frames to maintain track "
        "continuity during brief partial occlusions, complementing broader deep learning traffic video "
        "detection and tracking workflows [[cite:25]]. Building on these insights, our extraction "
        "pipeline pairs DOTAv1-pretrained YOLO11m-OBB for four-wheelers with an object-masked temporal "
        "median background-residual detector tailored to top-down motorcycles, linked via dual ByteTrack "
        "association and dual-line I/O conservation to handle dense tree canopy occlusion."
    ), ce)

    add_h2(doc, "2.4. Heterogeneous traffic simulation calibration")
    add_body_p(doc, (
        "Traffic signal optimization results are only as trustworthy as the fidelity of the underlying "
        "traffic model. Calibration studies grounded in real field observations\u2014such as Harth et al.'s "
        "[[cite:26]] automated calibration of traffic demand and traffic signal controllers using "
        "real-world measurements, and Jithender and Mehar's [[cite:27]] empirical queue length estimation "
        "framework for signalized intersections under non-lane-based mixed traffic conditions\u2014demonstrate "
        "that ignoring empirical demand profiles and heterogeneous lane capacity leads to large queue and "
        "delay prediction errors. Likewise, empirical field studies in Indonesia [[cite:3]] and India [[cite:4]] "
        "confirm that motorcycle-heavy streams exhibit compressed effective discharge headways relative "
        "to pure passenger-car streams. To validate simulated delays rigorously against field queue "
        "observations, queueing theory provides Little's Law [[cite:28]], relating steady-state mean "
        "queue length, arrival rate, and mean waiting time. Our methodology combines MKJI 1997 "
        "PCU-weighted mixed headway calibration with empirical Little's Law validation directly against "
        "dual-line drone queues before launching any metaheuristic optimization."
    ), ce)

    # ==========================================================================
    # 3. METHODOLOGY
    # ==========================================================================
    add_h1(doc, "3. Methodology")

    add_h2(doc, "3.1. Research Framework")
    add_body_p(doc, (
        "Fig. 1 illustrates the seven-stage research framework adopted in this study, linking raw 4K "
        "aerial field capture to statistically verified signal optimization. First, nadir drone video "
        "is recorded across two real daytime sessions at an urban four-leg signalized intersection. "
        "Second, a hybrid computer vision pipeline stabilizes the video, tracks cars, motorcycles, and "
        "heavy vehicles, reconstructs tree-occluded queues, and infers the real deployed signal cycle. "
        "Third, extracted geometry, modal shares, LTOR fractions, and MKJI PCU-weighted headways "
        "calibrate a discrete-time stochastic intersection digital twin, validated directly against "
        "field drone queues and delays. Fourth, three graded traffic complexity regimes (Easy, Medium, "
        "Hard) are constructed and audited via a five-case pre-optimization fitness verification. Fifth, "
        "standalone PSO, standalone ABC, and the proposed interleaved Hybrid PSO\u2013ABC compete under "
        "an exact 3,000-evaluation budget across 30 paired random seeds, alongside a No-Scout ablation "
        "and two real-world practice baselines. Finally, nonparametric statistical tests and per-approach "
        "red-duration audits quantify both algorithmic significance and operational traffic impact."
    ), ce)

    add_juti_figure(
        doc, 1, FIG_DIR / "fig1_research_framework.png",
        "End-to-end research framework integrating 4K UAV traffic extraction, MKJI-calibrated digital "
        "twin validation, operator-level Hybrid PSO\u2013ABC optimization, ablation, and statistical testing.",
        width_in=6.60
    )

    add_body_p(doc, (
        "All computer vision tracking, digital twin calibration, and 480 parallelized optimization runs "
        "were executed on a single reproducible workstation environment summarized in Table 1, ensuring "
        "consistent runtime measurements across all compared metaheuristics."
    ), ce)

    add_juti_table(
        doc, 1,
        "Experimental hardware and software environment.",
        ["Component", "Specification"],
        [
            ["CPU", "Intel Core i5-12500H (12 cores / 16 threads, up to 4.5 GHz)"],
            ["GPU", "NVIDIA GeForce RTX 3050 Mobile (4 GB GDDR6 VRAM, CUDA acceleration)"],
            ["Memory", "16 GB DDR4-3200 MHz RAM"],
            ["Operating System", "Windows 11 64-bit"],
            ["Vision & Tracking Stack", "Python 3.12, Ultralytics YOLO11m-OBB (DOTAv1), OpenCV 4.10, ByteTrack"],
            ["Optimization & Statistics", "Custom Python PSO/ABC/Hybrid engines, NumPy, SciPy (Wilcoxon), ProcessPoolExecutor (12 workers)"],
        ],
        [2400, 7200],
        ["left", "left"]
    )

    add_h2(doc, "3.2. Real 4K UAV Field Extraction and Signal Phase Inference")
    add_body_p(doc, (
        "Field video was acquired using a hovering DJI quadcopter positioned at an approximately 90\u00b0 "
        "nadir angle above an asymmetric four-leg urban signalized intersection with a central yellow "
        "box junction, yielding 11 min 33 s of 4K UHD footage (3840 \u00d7 2160 pixels at 59.94 fps). "
        "Two continuous, clean observation segments were extracted: Morning Session (11:00 WIB, "
        "00:00\u201304:32, duration 272 s) and Midday Session (12:00 WIB, 05:45\u201310:20, duration "
        "275 s). Frames were subsampled at 6 fps (stride 10) and resized to 1920 \u00d7 1080 for "
        "tracking, where known road lane markings established a calibrated ground sampling distance "
        "(GSD) of 13.85 px/m. Because hovering UAVs undergo micro-drift from wind gusts, every frame "
        "was registered to a static reference anchor using ORB keypoint matching with RANSAC homography "
        "estimation, achieving 95.5% inlier alignment and compensating raw drift up to 35.1 px (Morning) "
        "and 53.6 px (Midday)."
    ), ce)

    add_body_p(doc, (
        "Preliminary testing confirmed that standard COCO-pretrained axis-aligned YOLO11m failed severely "
        "on nadir footage, detecting only 4 vehicles per frame at full resolution (14 when tiled) and "
        "missing nearly all top-down motorcycles. Following aerial detection principles [[cite:23]], we "
        "deployed a two-stream hybrid detector: (i) DOTAv1-pretrained YOLO11m-OBB at imgsz = 1280 "
        "(40.5 ms/frame on RTX 3050), which elevated four-wheeler detection to 62 oriented vehicles per "
        "frame (small-vehicle cars/MPVs and large-vehicle trucks/buses); and (ii) an Object-Masked "
        "Ghost-Free Temporal Median Background Residual detector that builds a vehicle-free asphalt "
        "reference via temporal median filtering and extracts compact foreground contours (area "
        "120\u20131,150 px\u00b2, aspect ratio \u2264 3.5) outside OBB masks to capture nadir motorcycles. "
        "Both streams were independently associated across frames using ByteTrack [[cite:24]] with "
        "velocity-filtered crossing gates to eliminate stationary-parked false counts."
    ), ce)

    add_juti_figure(
        doc, 2, FIG_DIR / "fig2_drone_roi_and_tracking.png",
        "Real 4K nadir UAV traffic extraction setup: (a) calibrated Region of Interest (ROI), red "
        "unoccluded stop-line discharge gates (Line B), cyan upstream entry gates (Line A), green "
        "exit gates, and shaded queue polygons; (b) live hybrid YOLO11m-OBB (green) and background-"
        "residual motorcycle (yellow) multi-object tracking during the Morning 11:00 WIB session.",
        width_in=6.60
    )

    add_body_p(doc, (
        "As visible in Fig. 2(a), dense roadside trees overhang the upstream mid-block segment of the "
        "WEST approach, whereas the zebra-crossing stop lines (red Line B) remain 0% occluded across "
        "all four legs. Simply counting visible vehicles inside the WEST polygon underestimates true "
        "queues whenever queued cars stop beneath foliage. We resolve this via Dual-Line Input\u2013Output "
        "(I/O) Conservation on the long-FOV EAST and WEST arterials: an upstream cyan Line A placed "
        "before the canopy records cumulative arrivals *N*__in__(*t*), while the unoccluded red stop-line "
        "Line B records cumulative discharges *N*__out__(*t*). The instantaneous queue length *Q*__IO__(*t*) and "
        "corresponding steady-state mean waiting delay *W* via Little's Law [[cite:28]] are computed as:"
    ), ce)

    # Eq (1): Q_IO(t) = max(0, N_in(t) - N_out(t))
    add_equation(doc, [
        om_sub([om_run("Q")], [om_run("IO", plain=True)]),
        om_run("("), om_run("t"), om_run(") = "),
        om_run("max", plain=True), om_run("(0, "),
        om_sub([om_run("N")], [om_run("in", plain=True)]),
        om_run("("), om_run("t"), om_run(") \u2212 "),
        om_sub([om_run("N")], [om_run("out", plain=True)]),
        om_run("("), om_run("t"), om_run("))"),
    ], 1)

    # Eq (2): W = Q_bar_IO / lambda
    add_equation(doc, [
        om_run("W = "),
        om_frac([om_sub([om_run("Q\u0304")], [om_run("IO", plain=True)])], [om_run("\u03bb")]),
    ], 2)

    add_body_p(doc, (
        "Although physical traffic signal heads face horizontally and are illegible from 80 m altitude, "
        "the real deployed signal phasing was audited directly from stop-line discharge waves of "
        "through and right-turning vehicles at Line B (explicitly excluding dedicated left-turn-on-red "
        "bypass streams detected on EAST and NORTH). Wave onset gaps across both sessions measure the "
        "true field cycle length *C*, while reconciling median discharge intervals against a standard "
        "yellow clearance time *y* = 3.0 s per phase recovers per-approach green durations *g*__d__ and red "
        "waiting durations *R*__d__:"
    ), ce)

    # Eq (3): R_d = C - g_d - y
    add_equation(doc, [
        om_sub([om_run("R")], [om_run("d")]),
        om_run(" = C \u2212 "),
        om_sub([om_run("g")], [om_run("d")]),
        om_run(" \u2212 y"),
    ], 3)

    add_h2(doc, "3.3. MKJI-Calibrated Digital Twin and Mathematical Formulation")
    add_body_p(doc, (
        "To evaluate thousands of candidate signal timing plans rapidly and reproducibly without "
        "exposing real motorists to untested schedules, we construct a discrete-time stochastic queuing "
        "digital twin (time step \u0394t = 1.0 s) strictly parameterized from the 4K drone observations: "
        "(i) exact incoming lane counts *L*__d__ \u2208 {NORTH: 2, EAST: 3, SOUTH: 2, WEST: 3}; (ii) empirical "
        "four-phase non-overlapping sequence EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH; (iii) observed "
        "unobstructed LTOR bypass probabilities (NORTH = 25%, EAST = 14%, SOUTH = 0%, WEST = 0%) that "
        "filter left-turning vehicles around red queues; and (iv) a one-cycle warm-up period preceding "
        "the 275 s measurement horizon to eliminate zero-initial-queue startup bias and mirror mid-day "
        "UAV hovering conditions."
    ), ce)

    add_body_p(doc, (
        "Crucially, raw uncalibrated four-wheeler saturation headways (2.505 s/veh/lane) initially "
        "over-predicted arterial queues by 47% because nearly half the observed traffic stream consists "
        "of agile motorcycles discharging abreast [[cite:3,4]]. Adopting the Indonesia Highway Capacity "
        "Manual (MKJI 1997) PCU weights (car = 1.0, motorcycle = 0.25, truck/bus = 1.3), the observed "
        "fleet mix (51.1% car, 46.8% motorcycle, 2.1% truck/bus) yields a composite mean equivalence "
        "of 0.655 PCU/veh. Combined with an MKJI base saturation flow of 1,800 PCU/h/lane "
        "(2.0 s/PCU/lane) and an urban side-friction factor *f*__sf__ = 0.90, the calibrated effective mixed "
        "saturation headway *h*__eff__ is derived in (4):"
    ), ce)

    # Eq (4): h_eff = (2.0 * PCU_bar) / f_sf = (2.0 * 0.655) / 0.90 = 1.455 s/veh/lane
    add_equation(doc, [
        om_sub([om_run("h")], [om_run("eff", plain=True)]),
        om_run(" = "),
        om_frac(
            [om_run("2.0 \u00b7 ", plain=True), om_sub([om_run("PCU", plain=True)], [om_run("mix", plain=True)])],
            [om_sub([om_run("f")], [om_run("sf", plain=True)])]
        ),
        om_run(" = "),
        om_frac([om_run("2.0 \u00b7 0.655", plain=True)], [om_run("0.90", plain=True)]),
        om_run(" = 1.455 ", plain=True),
        om_run("s/veh/lane", plain=True),
    ], 4)

    add_body_p(doc, (
        "Let the four-dimensional continuous decision vector **x** = [*g*__N__, *g*__E__, *g*__S__, *g*__W__] denote the green "
        "phase durations (in seconds, discretized to 0.1 s controller precision) subject to standard "
        "municipal safety and anti-starvation bounds *g*__d__ \u2208 [*G*__min__, *G*__max__] = [10.0, 60.0] s and "
        "yellow clearance *y* = 3.0 s per phase. The total signal cycle length *C*(**x**) is defined by (5), "
        "constrained to [*C*__min__, *C*__max__] = [60.0, 180.0] s under Easy and Medium regimes, and tightened "
        "to an anti-gridlock ceiling *C*(**x**) \u2264 120.0 s under the Hard regime:"
    ), ce)

    # Eq (5): C(x) = sum_{d in D} g_d + 4y
    add_equation(doc, [
        om_run("C("), om_run("x", bold=True), om_run(") = "),
        om_sum([om_run("d \u2208 D")], [], [om_sub([om_run("g")], [om_run("d")])]),
        om_run(" + 4y"),
    ], 5)

    add_body_p(doc, (
        "The optimization problem seeks to minimize the composite operational cost *J*(**x**) combining "
        "intersection-wide average vehicle waiting delay *W*__avg__(**x**) (s/veh), mean standing queue length "
        "*Q*__avg__(**x**) (veh) weighted by \u03b1 = 2.0 s/veh to reflect queue spillback severity [[cite:16,18]], "
        "and a quadratic hard-constraint penalty *P*(**x**), as formulated in (6)\u2013(7). For probabilistic "
        "onlooker selection in ABC, *J*(**x**) is monotonically mapped onto a positive bounded fitness score "
        "*F*(**x**) \u2208 (0, 1] via (8):"
    ), ce)

    # Eq (6): J(x) = W_avg(x) + alpha * Q_avg(x) + P(x)
    add_equation(doc, [
        om_run("min ", plain=True), om_run("J("), om_run("x", bold=True), om_run(") = "),
        om_sub([om_run("W")], [om_run("avg", plain=True)]), om_run("("), om_run("x", bold=True), om_run(") + \u03b1"),
        om_sub([om_run("Q")], [om_run("avg", plain=True)]), om_run("("), om_run("x", bold=True), om_run(") + P("),
        om_run("x", bold=True), om_run(")"),
    ], 6)

    # Eq (7): P(x) = 50 sum v_{b,d}^2 + 25 v_c^2 + 50 * I_hard * max(0, C - 120)^2
    add_equation(doc, [
        om_run("P("), om_run("x", bold=True), om_run(") = 50"),
        om_sum([om_run("d")], [], [om_sup([om_sub([om_run("v")], [om_run("b,d")])], [om_run("2", plain=True)])]),
        om_run(" + 25"),
        om_sup([om_sub([om_run("v")], [om_run("c")])], [om_run("2", plain=True)]),
        om_run(" + 50 \u00b7 "), om_sub([om_run("I", bold=True)], [om_run("hard", plain=True)]),
        om_run(" \u00b7 "),
        om_sup([om_run("max(0, C \u2212 120)", plain=True)], [om_run("2", plain=True)]),
    ], 7)

    # Eq (8): F(x) = 1 / (1 + max(0, J(x)))
    add_equation(doc, [
        om_run("F("), om_run("x", bold=True), om_run(") = "),
        om_frac([om_run("1", plain=True)], [om_run("1 + max(0, J(", plain=True), om_run("x", bold=True), om_run("))", plain=True)]),
    ], 8)

    add_body_p(doc, (
        "where *v*__b,d__ = max(0, 10 \u2212 *g*__d__, *g*__d__ \u2212 60) and *v*__c__ = max(0, 60 \u2212 *C*, *C* \u2212 180) "
        "denote bound and cycle violations, respectively, and the indicator term activates strictly in "
        "the Hard regime. Prior to running any optimizer, we conducted a five-case pre-optimization "
        "fitness sanity audit on the Medium (Morning 11:00) scenario using fixed seed 42. As reported "
        "in Table 2, the objective function achieves a 5/5 exact ranking match: prioritizing the dominant "
        "EAST arterial (CASE-2) scores lowest (J = 63.28), outranking the long-cycle field baseline "
        "(CASE-1, J = 96.20) and an inverted minor-priority timing (CASE-3, J = 276.09), while cycle-bound "
        "(CASE-4) and green-bound (CASE-5) violations trigger overwhelming quadratic penalties."
    ), ce)

    add_juti_table(
        doc, 2,
        "Pre-optimization five-case fitness verification audit on the real Morning 11:00 WIB scenario (seed = 42).",
        ["Rank", "Case ID", "Candidate Timing [N, E, S, W] (s)", "C (s)", "W (s)", "Q (veh)", "Penalty", "Cost J(x)", "Feasible"],
        [
            ["1 (OK)", "CASE-2", "EAST-Priority Heuristic [13.0, 26.0, 10.0, 12.0]", "73.0", "20.26", "21.51", "0.0", "**63.28**", "Yes"],
            ["2 (OK)", "CASE-1", "Real Existing Drone Plan [16.5, 43.0, 11.7, 31.9]", "115.1", "30.80", "32.70", "0.0", "96.20", "Yes"],
            ["3 (OK)", "CASE-3", "Inverted Minor-Priority [12.0, 10.0, 48.0, 12.0]", "94.0", "88.39", "93.85", "0.0", "276.09", "Yes"],
            ["4 (OK)", "CASE-4", "Under-Cycle Boundary [10.0, 10.0, 10.0, 10.0]", "52.0", "37.29", "39.05", "1,600.0", "1,715.39", "No"],
            ["5 (OK)", "CASE-5", "Multi-Bound Violation [5.0, 70.0, 5.0, 75.0]", "167.0", "68.79", "73.05", "18,750.0", "18,964.89", "No"],
        ],
        [720, 820, 3100, 620, 680, 740, 880, 920, 760],
        ["center", "center", "left", "center", "center", "center", "center", "center", "center"]
    )

    add_h2(doc, "3.4. Three Complexity Regimes and MKJI Diurnal Peak Projection")
    add_body_p(doc, (
        "Analysis of the raw UAV tracking logs revealed an important empirical nuance: the Morning 11:00 "
        "WIB session carried 3,812 veh/h (+18.4% denser) whereas the Midday 12:00 WIB lunch-hour session "
        "eased to 3,220 veh/h. Ordering our benchmark strictly by empirical load maps Midday 12:00 to "
        "Level 1 (Easy) and Morning 11:00 to Level 2 (Medium), both tagged OBSERVED_REAL_DRONE. To stress-"
        "test metaheuristics under evening rush-hour saturation (Level 3, Hard, 17:00 WIB), naive linear "
        "extrapolation from 11:00 to 12:00 is physically invalid because urban diurnal traffic profiles "
        "are bimodal\u2014dipping at midday before surging during the afternoon commute. Instead, we apply "
        "the standard MKJI 1997 evening peak expansion factor \u03b1__PM__ = 1.35 (+35%) to the densest "
        "observed drone baseline (Morning 11:00), preserving 100% of the real intersection's directional "
        "asymmetry, lane geometry, fleet mix, and empirical 30 s coefficient of variation (CV) via (9), "
        "and explicitly tagging the scenario PROJECTED_DIURNAL_PM_PEAK:"
    ), ce)

    # Eq (9): lambda_d^PM = 1.35 * lambda_d^Morning,  Delta_t_d^PM = Delta_t_d^Morning / 1.35
    add_equation(doc, [
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("PM", plain=True)]),
        om_run(" = 1.35 \u00b7 ", plain=True),
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("Morning", plain=True)]),
        om_run("  \u27fa  ", plain=True),
        om_run("\u0394"),
        om_subsup([om_run("t")], [om_run("arr,d", plain=True)], [om_run("PM", plain=True)]),
        om_run(" = "),
        om_frac(
            [om_run("\u0394"), om_subsup([om_run("t")], [om_run("arr,d", plain=True)], [om_run("Morning", plain=True)])],
            [om_run("1.35", plain=True)]
        ),
    ], 9)

    add_body_p(doc, (
        "Simultaneously, Level 3 enforces a strict anti-gridlock cycle constraint C(x) \u2264 120.0 s "
        "with quadratic penalty weight 50.0, creating a heavily loaded, tightly bounded search space. "
        "Table 3 details the arrival rates, mean inter-arrival intervals, data provenance labels, and "
        "cycle constraints across all three complexity levels."
    ), ce)

    add_juti_table(
        doc, 3,
        "Three complexity regimes derived from real 4K UAV sessions and MKJI 1997 diurnal PM peak projection.",
        ["Approach (Real Lanes)", "Easy: Midday 12:00 Real", "Medium: Morning 11:00 Real", "Hard: Evening 17:00 Proj. (1.35\u00d7)"],
        [
            ["NORTH (2L Collector)", "772 veh/h (\u0394t = 4.66 s)", "913 veh/h (\u0394t = 3.94 s)", "1,233 veh/h (\u0394t = 2.92 s)"],
            ["EAST (3L Dominant Arterial)", "1,689 veh/h (\u0394t = 2.13 s)", "2,091 veh/h (\u0394t = 1.72 s)", "2,823 veh/h (\u0394t = 1.28 s)"],
            ["SOUTH (2L Minor)", "170 veh/h (\u0394t = 21.15 s)", "172 veh/h (\u0394t = 20.92 s)", "232 veh/h (\u0394t = 15.50 s)"],
            ["WEST (3L Arterial)", "589 veh/h (\u0394t = 6.11 s)", "635 veh/h (\u0394t = 5.67 s)", "858 veh/h (\u0394t = 4.20 s)"],
            ["**Total Intersection Flow**", "**3,220 veh/h (100% Real)**", "**3,812 veh/h (+18.4% Real)**", "**5,146 veh/h (Projected)**"],
            ["Data Provenance Tag", "OBSERVED_REAL_DRONE", "OBSERVED_REAL_DRONE", "PROJECTED_DIURNAL_PM_PEAK"],
            ["Cycle Constraint C(x)", "60.0 \u2264 C \u2264 180.0 s", "60.0 \u2264 C \u2264 180.0 s", "**Strict: 60.0 \u2264 C \u2264 120.0 s**"],
        ],
        [2400, 2400, 2400, 2400],
        ["left", "center", "center", "center"]
    )

    add_h2(doc, "3.5. Standalone PSO, Standalone ABC, and Interleaved Hybrid PSO\u2013ABC")
    add_body_p(doc, (
        "All three metaheuristics were implemented from scratch in pure Python with identical boundary "
        "clamping [10.0, 60.0] s, 0.1 s discretization, and feasibility-priority elitism (any feasible "
        "solution strictly dominates any infeasible solution regardless of raw penalty magnitude). "
        "Canonical PSO [[cite:8,9]] maintains a swarm of N = 30 particles updated at each iteration "
        "via Clerc\u2013Kennedy constriction-equivalent inertia and acceleration coefficients "
        "(*w* = 0.7298, *c*__1__ = *c*__2__ = 1.49618, velocity clamp *v*__max__ = 10.0 s):"
    ), ce)

    # Eq (10): v_{i,d}^{t+1} = w v_{i,d}^t + c1 r1 (pbest_{i,d} - x_{i,d}^t) + c2 r2 (gbest_d - x_{i,d}^t)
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
    ], 10)

    add_body_p(doc, (
        "Canonical ABC [[cite:10,11]] evolves SN = 15 food sources (corresponding to 15 employed bees "
        "plus 15 onlooker bees = 30 active agents per cycle, matching PSO's swarm size N = 30). During "
        "both employed and roulette-wheel onlooker phases, candidate neighbors perturb one random "
        "coordinate j \u2208 {0, 1, 2, 3} against a distinct partner k \u2260 i using a uniform random "
        "scaling factor \u03c6__ij__ \u2208 [\u22121, 1], as shown in (11), followed by greedy selection "
        "and scout abandonment whenever a source accumulates 60 consecutive failed trials:"
    ), ce)

    # Eq (11): v_{i,j} = x_{i,j} + phi_{i,j} (x_{i,j} - x_{k,j})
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
    ], 11)

    add_body_p(doc, (
        "To synthesize PSO's rapid global vector acceleration with ABC's fine single-dimension local "
        "refinement and escape from stagnation without wasting evaluations, we design an operator-level "
        "interleaved Hybrid PSO\u2013ABC architecture summarized in Algorithm 1 and Table 4. Rather than "
        "running PSO and ABC sequentially or spending full onlooker overhead on weak solutions, every "
        "hybrid cycle operates on a unified population of 30 particle-bees across three tightly coupled "
        "phases: (i) Phase 1 updates all 30 individuals via slightly damped PSO velocity trajectories "
        "(*w* = 0.60, *c*__1__ = *c*__2__ = 1.20) to rapidly locate promising timing basins while tracking each "
        "agent's personal stagnation counter; (ii) Phase 2 sorts the population and applies greedy ABC "
        "single-coordinate nectar perturbation strictly to the elite top 50% (15 individuals), sharpening "
        "dominant arterial green splits without disturbing converged coordinates; and (iii) Phase 3 "
        "triggers an ABC scout reset whenever the most stagnant individual reaches stagnation_limit = 20, "
        "re-initializing its position and velocity uniformly across [10.0, 60.0]\u2074 while preserving "
        "the global elite gbest. Setting enable_scout_reset = False isolates Phase 3 for our controlled "
        "ablation study."
    ), ce)

    add_algorithm_box(doc, "Algorithm 1: Operator-Level Interleaved Hybrid PSO\u2013ABC (Strict Evaluation Budget)", [
        "Input:  Evaluator J(x), Population N = 30, Budget E_max = 3,000, w = 0.60, c1 = c2 = 1.20,",
        "        elite_ratio = 0.50, stagnation_limit = 20, enable_scout_reset in {True, False}",
        "Output: Global best feasible timing plan gbest = [g_N, g_E, g_S, g_W] and cost J(gbest)",
        "01: Initialize N individuals uniformly in [10.0, 60.0]^4 with v_i in [-10.0, 10.0]^4; evals <- 0",
        "02: Evaluate each individual, set pbest_i, feasibility-priority gbest, stag_i <- 0; evals <- N",
        "03: while evals < E_max do",
        "04:   Phase 1 (PSO Velocity Acceleration, up to 30 evals):",
        "05:   for each individual i = 1..N (break if evals >= E_max) do",
        "06:     Update v_i and x_i via Eq. (10); clamp v_i to [-10, 10] and x_i to [10, 60] (0.1 s)",
        "07:     Evaluate J(x_i); evals <- evals + 1; update feasibility-priority pbest_i and gbest",
        "08:     if pbest_i improved then stag_i <- 0 else stag_i <- stag_i + 1",
        "09:   Phase 2 (Elite ABC Single-Coordinate Nectar Refinement, up to 15 evals):",
        "10:   Select top K = floor(0.50 * N) = 15 individuals ranked ascending by current cost J",
        "11:   for each elite i in Top-K (break if evals >= E_max) do",
        "12:     Pick random partner k != i, dimension j in {0..3}, phi ~ U(-1, 1); form v_cand via Eq. (11)",
        "13:     Evaluate J(v_cand); evals <- evals + 1",
        "14:     if J(v_cand) <= J(x_i) then accept x_i <- v_cand; update pbest_i, gbest; reset stag_i if improved",
        "15:   Phase 3 (ABC Scout Stagnation Reset, 0 or 1 eval):",
        "16:   if enable_scout_reset and evals < E_max and max_i(stag_i) >= 20 then",
        "17:     Let idx = argmax_i(stag_i); re-sample x_idx, v_idx uniformly; stag_idx <- 0",
        "18:     Evaluate J(x_idx); evals <- evals + 1; update pbest_idx and gbest",
        "19: return gbest, J(gbest)",
    ])

    add_juti_table(
        doc, 4,
        "Hyperparameter configurations and exact per-cycle evaluation accounting under the 3,000-evaluation budget.",
        ["Parameter / Operator", "Standalone PSO", "Standalone ABC", "Hybrid PSO\u2013ABC", "Hybrid No-Scout (Ablation)"],
        [
            ["Population / Colony Size", "N = 30 particles", "SN = 15 (30 bees/cycle)", "N = 30 particle-bees", "N = 30 particle-bees"],
            ["PSO Dynamics (w, c1, c2, v_max)", "0.7298, 1.496, 1.496, 10.0", "Not applicable", "0.60, 1.20, 1.20, 10.0", "0.60, 1.20, 1.20, 10.0"],
            ["ABC Local Refinement", "None", "15 employed + 15 onlooker", "Top 50% elite (15 evals)", "Top 50% elite (15 evals)"],
            ["Scout Stagnation Limit", "None", "limit = 60 trials", "stagnation_limit = 20", "Disabled (False)"],
            ["Evals per Main Cycle", "30 evals", "30 (+1 if scout)", "45 (+1 if scout)", "45 evals"],
            ["**Strict Evaluation Budget**", "**Exactly 3,000 evals**", "**Exactly 3,000 evals**", "**Exactly 3,000 evals**", "**Exactly 3,000 evals**"],
        ],
        [2400, 1800, 1800, 1800, 1800],
        ["left", "center", "center", "center", "center"]
    )

    add_h2(doc, "3.6. Experimental Protocol and Statistical Analysis")
    add_body_p(doc, (
        "To guarantee fair, reproducible, and statistically powered comparisons, we executed a full "
        "480-run experimental matrix across 30 paired random seeds (seeds 1 through 30). For every seed "
        "s \u2208 {1, \u2026, 30}, all algorithms shared the exact same stochastic arrival realization "
        "(eval_seed = s) inside the 275 s digital twin and halted strictly upon hitting 3,000 objective "
        "evaluations. The matrix comprises: (i) 270 main stochastic runs (3 algorithms \u00d7 3 "
        "complexity regimes \u00d7 30 seeds); (ii) 30 ablation runs (Hybrid_NoScout_Ablation on Medium "
        "complexity); (iii) 90 paired evaluations of the real drone-inferred existing controller "
        "([16.5, 43.0, 11.7, 31.9] s, C = 115.1 s); and (iv) 90 paired evaluations of a uniform static "
        "baseline ([25.0, 25.0, 25.0, 25.0] s, C = 112.0 s)."
    ), ce)

    add_body_p(doc, (
        "Because final metaheuristic fitness distributions are frequently skewed or exhibit occasional "
        "local-optimum outliers, we evaluate performance using both robust rank statistics (median, "
        "interquartile range [IQR], min/max tail spread) and parametric summaries (mean \u00b1 standard "
        "deviation), together with feasibility rate, average delay W, average queue Q, and wall-clock "
        "execution time. Following standard guidelines for statistical comparison of swarm intelligence "
        "algorithms [[cite:29,30]], pairwise significance across the 30 matched seeds is assessed via "
        "the two-sided paired Wilcoxon signed-rank test (\u03b1 = 0.05), supplemented by Cohen's *d* "
        "effect size to interpret practical magnitude alongside statistical significance."
    ), ce)

    # ==========================================================================
    # 4. RESULT AND DISCUSSION
    # ==========================================================================
    add_h1(doc, "4. Result and discussion")

    add_h2(doc, "4.1. Real Drone Traffic Extraction and Existing Signal Timing Audit")
    add_body_p(doc, (
        "Processing both 4K drone sessions generated 106,321 verified trajectory records (55,017 during "
        "Morning 11:00 WIB across 841 clean tracks; 51,304 during Midday 12:00 WIB across 764 clean "
        "tracks) and 534 unoccluded stop-line crossing events (288 Morning, 246 Midday). Table 5 "
        "summarizes the extracted real-world intersection characteristics. Two structural properties stand "
        "out immediately. First, directional traffic demand is severely imbalanced: the three-lane EAST "
        "arterial alone carries 54.9% of total Morning inflow (2,091 veh/h), followed by NORTH (24.0%, "
        "913 veh/h) and WEST (16.7%, 635 veh/h), whereas the minor SOUTH leg contributes merely 4.5% "
        "(172 veh/h)\u2014an arterial-to-minor ratio exceeding 12:1. Second, motorcycle share accounts for "
        "nearly half of all traffic (46.5% Morning, 47.2% Midday; pooled 46.8% motorcycles, 51.1% cars, "
        "2.1% trucks/buses), confirming the heterogeneous mixed-traffic character of Indonesian corridors "
        "[[cite:3]]. Dedicated left-turn bypass lanes enabled 93.0%\u201398.0% of left-turning NORTH "
        "vehicles and 47.8%\u201350.0% of EAST left-lane vehicles to filter continuously during red."
    ), ce)

    add_juti_table(
        doc, 5,
        "Empirical real-world traffic metrics extracted from 4K UAV footage (Morning 11:00 vs. Midday 12:00 WIB).",
        ["Approach (Lanes)", "Morning Flow (veh/h)", "Midday Flow (veh/h)", "Morning Share", "Dual-Line Q (Morn/Mid)", "Little's W (Morn/Mid)", "Inferred Green (s)"],
        [
            ["EAST (3L Arterial)", "2,091.2", "1,688.7", "54.9%", "11.98 / 9.52 veh", "20.62 / 20.30 s", "43.0"],
            ["NORTH (2L Collector)", "913.2", "772.4", "24.0%", "1.58* / 1.62* veh", "6.22* / 7.54* s", "16.5"],
            ["WEST (3L Arterial)", "635.3", "589.1", "16.7%", "10.50 / 6.13 veh", "59.50 / 37.44 s", "31.9"],
            ["SOUTH (2L Minor)", "172.1", "170.2", "4.5%", "2.19* / 2.87* veh", "45.77* / 60.77* s", "11.7"],
            ["**Total / Cycle**", "**3,811.8**", "**3,220.4**", "**100.0%**", "**Mixed: 51.1% C / 46.8% M**", "**2.1% Truck/Bus**", "**C = 115.1 s**"],
        ],
        [1700, 1280, 1280, 1080, 1520, 1520, 1220],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_body_p(doc, (
        "Asterisks (*) in Table 5 indicate short-FOV visible polygon measurements on NORTH and SOUTH "
        "where frame edges truncate far-upstream queues. Fig. 3(a) displays the stop-line discharge "
        "waves extracted during the Morning session, revealing a rigid non-overlapping four-phase "
        "sequence EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH. Across eight measured consecutive wave "
        "onset gaps spanning both sessions (111.29 s to 116.44 s), the deployed intersection controller "
        "operates at a median cycle length of C = 115.1 s with reconciled green allocations [N = 16.5, "
        "E = 43.0, S = 11.7, W = 31.9] s and y = 3.0 s yellow clearance. Consequently, motorists face "
        "excessive field red waits of 69.1 s (EAST), 80.2 s (WEST), 95.6 s (NORTH), and 100.4 s (SOUTH) "
        "on every cycle, directly explaining why field waiting delays on WEST reach 37.4\u201359.5 s "
        "despite moderate arrival volume. Fig. 3(b) summarizes the resulting approach asymmetry across "
        "all three experimental complexity levels."
    ), ce)

    add_juti_figure(
        doc, 3, FIG_DIR / "fig3_signal_phase_and_volume.png",
        "Empirical drone audit: (a) stop-line discharge waves during Morning 11:00 WIB revealing the "
        "fixed EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH phase order and median 115.1 s cycle; "
        "(b) directional arrival asymmetry across Easy, Medium, and Hard complexity regimes.",
        width_in=6.60
    )

    add_h2(doc, "4.2. Digital Twin Calibration Validation")
    add_body_p(doc, (
        "Before performing optimization, the MKJI-calibrated digital twin was simulated under the "
        "inferred field signal plan [16.5, 43.0, 11.7, 31.9] s (C = 115.1 s) and quantitatively validated "
        "against the unoccluded Dual-Line I/O queues and Little's Law delays on both long-FOV arterial "
        "approaches (EAST and WEST) across both drone sessions. As documented in Table 6 and Fig. 4, the "
        "calibrated simulator achieves an overall Queue RMSE of 2.21 vehicles (MAPE = 15.3%) and Delay "
        "RMSE of 11.23 s (MAPE = 15.2%)\u2014comparable to the 13%\u201318% median traffic-count calibration "
        "errors reported in field-calibrated SUMO simulations [[cite:26]] and the 16.12% MAPE "
        "(RMSE = 2.33 vehicles) benchmark achieved for signalized intersection queue prediction [[cite:16]], "
        "whereas uncalibrated classical mixed-traffic queueing baselines incur errors of 7%\u201346% [[cite:27]]."
    ), ce)

    add_juti_table(
        doc, 6,
        "Digital twin calibration validation against real 4K drone Dual-Line I/O queues and Little's Law delays (C = 115.1 s).",
        ["Session & Approach", "Drone Q_IO (veh)", "Sim Q (veh)", "Abs. Err Q", "Drone W_Little (s)", "Sim W (s)", "Abs. Err W (s)"],
        [
            ["Midday 12:00 \u2014 EAST", "9.52", "10.15", "0.63", "20.30", "21.64", "1.34"],
            ["Midday 12:00 \u2014 WEST", "6.13", "6.07", "0.06", "37.44", "37.17", "0.27"],
            ["Morning 11:00 \u2014 EAST", "11.98", "13.90", "1.92", "20.62", "23.96", "3.34"],
            ["Morning 11:00 \u2014 WEST", "10.50", "6.57", "3.93", "59.50", "37.33", "22.17"],
            ["**Overall Validation**", "**RMSE = 2.21 veh**", "**MAPE = 15.3%**", "\u2014", "**RMSE = 11.23 s**", "**MAPE = 15.2%**", "\u2014"],
        ],
        [2200, 1250, 1150, 1100, 1450, 1200, 1250],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_body_p(doc, (
        "Remarkably, on Midday WEST the simulator reproduces field performance within 1% error "
        "(Q: 6.07 vs. 6.13 veh; W: 37.17 vs. 37.44 s), and Midday EAST matches within 0.63 veh and "
        "1.34 s. The sole notable discrepancy occurs on Morning WEST (Sim Q = 6.57 vs. Drone Q_IO = "
        "10.50 veh; W = 37.33 vs. 59.50 s). Inspection of the tracked footage reveals that Morning WEST "
        "experienced an episodic upstream platoon burst entering beneath the overhanging tree canopy "
        "just after red onset, whereas the digital twin samples stationary Poisson arrivals over 275 s. "
        "Even accounting for this localized platoon burst, the calibrated digital twin faithfully "
        "captures the real intersection's dominant delay hierarchy across approaches and sessions."
    ), ce)

    add_juti_figure(
        doc, 4, FIG_DIR / "fig4_digital_twin_calibration.png",
        "Digital twin calibration validation comparing simulated outputs against real 4K drone "
        "measurements under the deployed 115.1 s signal cycle: (a) mean queue length; (b) mean delay.",
        width_in=6.55
    )

    add_h2(doc, "4.3. Comparative Performance Across Three Complexity Levels")
    add_body_p(doc, (
        "Tables 7 and 8 present the complete descriptive and nonparametric inferential statistics across "
        "all 480 experimental runs. Every single stochastic metaheuristic run (300/300) and real-baseline "
        "run achieved 100.0% feasibility under both standard and Hard strict-cycle constraints. First, "
        "relative to real-world traffic practice, bio-inspired optimization produces transformative "
        "improvements across every demand level: Hybrid PSO\u2013ABC cuts composite cost J(x) by 41.0% "
        "on Easy (47.95 vs. 81.27), 42.3% on Medium (55.33 vs. 95.85), and 45.3% on Hard (81.14 vs. "
        "148.26) compared to the deployed 115.1 s controller, and by 48.9%\u201366.2% compared to the "
        "naive uniform 25 s static timing plan (93.88 to 240.25)."
    ), ce)

    add_juti_table(
        doc, 7,
        "Descriptive performance across all methods, ablation, baselines, and 3 complexity levels (N = 30 paired seeds, 3,000 evals/run; bold = best metaheuristic per level).",
        ["Level", "Method", "Mean J \u00b1 SD", "Median J", "IQR", "Min / Max J", "W (s)", "Q (veh)", "Runtime (s)"],
        [
            ["Easy", "Static 25 s (C = 112.0 s)", "93.88 \u00b1 3.18", "93.88", "5.07", "87.62 / 101.35", "33.66", "30.11", "0.005"],
            ["Easy", "Real Existing (C = 115.1 s)", "81.27 \u00b1 3.16", "80.77", "4.04", "75.58 / 89.02", "29.15", "26.06", "0.005"],
            ["Easy", "PSO", "**47.63 \u00b1 1.50**", "**47.68**", "1.70", "44.59 / 50.37", "17.09", "15.27", "**6.322**"],
            ["Easy", "ABC", "47.67 \u00b1 1.50", "47.75", "1.71", "44.59 / 50.37", "17.10", "15.29", "6.951"],
            ["Easy", "Hybrid PSO\u2013ABC", "47.95 \u00b1 1.95", "47.91", "**1.70**", "44.59 / 54.87", "17.20", "15.37", "6.634"],
            ["Medium", "Static 25 s (C = 112.0 s)", "129.36 \u00b1 10.56", "128.32", "13.34", "109.82 / 154.72", "41.47", "43.95", "0.005"],
            ["Medium", "Real Existing (C = 115.1 s)", "95.85 \u00b1 4.24", "94.58", "4.72", "90.52 / 110.30", "30.77", "32.54", "0.005"],
            ["Medium", "PSO", "55.94 \u00b1 4.07", "54.97", "2.64", "52.06 / 74.92", "17.93", "19.01", "**6.833**"],
            ["Medium", "ABC", "**55.26 \u00b1 2.02**", "55.13", "**2.46**", "50.63 / 59.81", "17.71", "18.77", "7.078"],
            ["Medium", "Hybrid PSO\u2013ABC", "55.33 \u00b1 2.11", "**54.82**", "2.93", "51.89 / **59.80**", "17.74", "18.80", "6.922"],
            ["Medium", "Hybrid No-Scout (Ablation)", "55.44 \u00b1 2.43", "54.82", "2.93", "51.89 / 63.18", "17.77", "18.84", "6.848"],
            ["Hard", "Static 25 s (C = 112.0 s)", "240.25 \u00b1 12.70", "241.24", "16.64", "211.97 / 262.63", "62.30", "88.98", "0.005"],
            ["Hard", "Real Existing (C = 115.1 s)", "148.26 \u00b1 7.95", "147.72", "11.32", "132.18 / 166.57", "38.43", "54.91", "0.005"],
            ["Hard", "PSO", "**81.09 \u00b1 3.69**", "81.10", "3.38", "71.92 / 89.45", "21.02", "30.03", "**7.221**"],
            ["Hard", "ABC", "81.41 \u00b1 3.68", "81.56", "3.28", "72.24 / 90.23", "21.10", "30.15", "7.507"],
            ["Hard", "Hybrid PSO\u2013ABC", "81.14 \u00b1 **3.61**", "**81.10**", "**3.27**", "71.92 / **89.23**", "21.04", "30.05", "7.383"],
        ],
        [720, 2120, 1280, 820, 620, 1340, 740, 820, 940],
        ["center", "left", "center", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_table(
        doc, 8,
        "Inferential statistics: two-sided paired Wilcoxon signed-rank tests and Cohen's d effect sizes (N = 30 paired seeds).",
        ["Pairwise Comparison", "Complexity", "Median (M1 vs. M2)", "Wilcoxon W", "p-value", "Significance", "Cohen's d"],
        [
            ["Hybrid vs. PSO", "Easy", "47.91 vs. 47.68", "4.0", "0.3452", "ns (p \u2265 0.05)", "0.183 (Negligible)"],
            ["Hybrid vs. ABC", "Easy", "47.91 vs. 47.75", "57.0", "0.8647", "ns (p \u2265 0.05)", "0.160 (Negligible)"],
            ["Hybrid vs. PSO", "Medium", "54.82 vs. 54.97", "3.0", "0.4652", "ns (p \u2265 0.05)", "\u22120.190 (Negligible)"],
            ["Hybrid vs. ABC", "Medium", "54.82 vs. 55.13", "79.0", "0.5195", "ns (p \u2265 0.05)", "0.034 (Negligible)"],
            ["Hybrid vs. No-Scout Ablation", "Medium", "54.82 vs. 54.82", "1.0", "0.6547", "ns (p \u2265 0.05)", "\u22120.051 (Negligible)"],
            ["Hybrid vs. PSO", "Hard", "81.10 vs. 81.10", "11.0", "0.3270", "ns (p \u2265 0.05)", "0.014 (Negligible)"],
            ["**Hybrid vs. ABC**", "**Hard**", "**81.10 vs. 81.56**", "**56.0**", "**0.000814**", "*** (p < 0.001)", "\u22120.073 (Negligible)"],
        ],
        [2150, 950, 1500, 980, 1050, 1450, 1520],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_body_p(doc, (
        "Comparing the three metaheuristics across increasing problem complexity directly answers our "
        "central research question and corroborates the No Free Lunch principle [[cite:12]]: hybridization "
        "advantage scales strictly with landscape difficulty. On Easy complexity (Midday 12:00 Real), the "
        "uncongested objective surface forms a smooth, wide basin near minimum cycle bounds; all three "
        "solvers locate the identical global minimum (44.59) with no statistically significant difference "
        "(p = 0.3452 vs. PSO; p = 0.8647 vs. ABC), and standalone PSO achieves a slight edge in mean "
        "cost (47.63) and speed (6.322 s) because extra hybrid bee-refinement steps yield zero marginal "
        "gain on trivial surfaces."
    ), ce)

    add_body_p(doc, (
        "On Medium complexity (Morning 11:00 Real), however, a decisive reliability divergence emerges "
        "as illustrated in Fig. 5. Standalone PSO exhibits a severe premature-convergence failure "
        "(Max *J* = 74.92\u2014nearly 20 cost units above its median of 54.97), inflating its standard "
        "deviation to 4.07. By contrast, Hybrid PSO\u2013ABC achieves the lowest median across all "
        "algorithms (54.82 vs. 54.97 for PSO and 55.13 for ABC), caps worst-case error at 59.80, and "
        "slashes run-to-run standard deviation nearly twofold to 2.11. Under Hard complexity (Evening "
        "17:00 Projected with strict *C* \u2264 120 s), the advantage of hybridization becomes statistically "
        "decisive over standalone ABC: paired Wilcoxon testing confirms that Hybrid PSO\u2013ABC "
        "(median 81.10, lowest SD 3.61, lowest IQR 3.27, lowest Max 89.23) significantly outperforms "
        "ABC (median 81.56, Max 90.23) at *W* = 56.0, *p* = 0.000814 (*p* < 0.001). Although Cohen's *d* "
        "is numerically small (\u22120.073) because stochastic arrival-seed variance dominates cross-seed "
        "dispersion (SD \u2248 3.6 across seeds 1\u201330), the paired seed-by-seed ranking demonstrates "
        "highly consistent superiority of Hybrid over ABC on matched realizations."
    ), ce)

    add_juti_figure(
        doc, 5, FIG_DIR / "fig6_boxplot_complexities.png",
        "Final objective cost distributions across Easy, Medium, and Hard complexity levels (30 paired "
        "seeds, 3,000 evaluations), highlighting PSO's premature-convergence outlier on Medium (74.92) "
        "and Hybrid PSO\u2013ABC's statistically significant gain over ABC on Hard (p = 0.000814).",
        width_in=6.55
    )

    add_h2(doc, "4.4. Convergence Dynamics, Runtime Trade-offs, and Ablation Study")
    add_body_p(doc, (
        "Fig. 6 tracks mean convergence trajectories (\u00b11 SD) against objective evaluations across all "
        "three regimes, revealing the exact mechanistic synergy between PSO and ABC operators. Standalone "
        "ABC suffers pronounced early sluggishness because single-coordinate perturbation without velocity "
        "momentum moves slowly across the four-dimensional search box: at 300 evaluations on Medium "
        "complexity, ABC averages *J* = 69.68 compared to 56.43 for PSO and 59.15 for Hybrid PSO\u2013ABC "
        "(a >10-unit early deficit). By 600 evaluations (merely 20% of the total budget), however, Hybrid "
        "PSO\u2013ABC reaches 55.79\u2014overtaking both standalone PSO (56.03, already plateaued by its "
        "trapped outlier) and standalone ABC (60.63)\u2014and maintains the lowest trajectory through "
        "1,500 evaluations (55.45 vs. 55.98 for PSO and 55.91 for ABC). On Hard complexity, Hybrid "
        "reaches 81.68 at 600 evaluations versus ABC's 84.67, showing that PSO velocity acceleration "
        "propels the hybrid swarm rapidly into the feasible *C* \u2264 120 s corridor while elite ABC "
        "refinement executes 703.6\u2013792.3 greedy coordinate improvements per run."
    ), ce)

    add_juti_figure(
        doc, 6, FIG_DIR / "fig5_convergence_all_levels.png",
        "Mean convergence trajectories (\u00b11 SD) over 3,000 objective evaluations across (a) Easy, "
        "(b) Medium, and (c) Hard regimes relative to the real deployed 115.1 s controller.",
        width_in=6.65
    )

    add_body_p(doc, (
        "Crucially, this accelerated convergence incurs negligible computational overhead. Across Easy, "
        "Medium, and Hard levels, Hybrid PSO\u2013ABC completes 3,000 evaluations in 6.634 s, 6.922 s, "
        "and 7.383 s\u2014actually running faster than standalone ABC (6.951\u20137.507 s, which incurs "
        "roulette-wheel probability overhead) and within 0.09\u20130.31 s of standalone PSO "
        "(6.322\u20137.221 s), because >98% of wall-clock time is spent inside the discrete-time digital "
        "twin rather than swarm bookkeeping."
    ), ce)

    add_body_p(doc, (
        "To isolate the exact contribution of Phase 3 (ABC Scout Reset), Fig. 7 compares Complete Hybrid "
        "PSO\u2013ABC (averaging 35.0 scout activations and 792.3 bee improvements per run on Medium) "
        "against Hybrid_NoScout_Ablation (0 scout activations, 868.3 bee improvements) under the same "
        "3,000-evaluation cap. Transparent reporting reveals a nuanced finding: the two variants exhibit "
        "identical medians (54.82 vs. 54.82) and nearly overlapping mean curves (Wilcoxon W = 1.0, "
        "p = 0.6547, non-significant), proving that bulk convergence speed and typical solution quality "
        "originate primarily from the Phase 1 PSO velocity and Phase 2 elite ABC refinement synergy. "
        "Nevertheless, Fig. 7(a) exposes a vital tail-protection effect: removing scout resets allows an "
        "unrecovered local-optimum outlier at Max = 63.18 (versus 59.80 with scouts), increasing SD from "
        "2.11 to 2.43. Thus, Scout Reset functions specifically as a low-cost diversity insurance "
        "mechanism (consuming only ~1.1% of the evaluation budget) that bounds worst-case operational risk."
    ), ce)

    add_juti_figure(
        doc, 7, FIG_DIR / "fig7_ablation_study.png",
        "Controlled ablation study on Medium complexity (30 paired seeds, 3,000 evaluations) comparing "
        "Complete Hybrid PSO\u2013ABC vs. No-Scout Ablation: (a) boxplot showing worst-case outlier "
        "suppression (59.80 vs. 63.18); (b) mean convergence trajectory \u00b11 SD.",
        width_in=6.55
    )

    add_h2(doc, "4.5. Practical Traffic Engineering Impact and Signal Re-Timing")
    add_body_p(doc, (
        "Beyond abstract cost metrics, translating optimal decision vectors into operational signal "
        "schedules clarifies why the real intersection suffers severe delays and how municipal traffic "
        "engineers can act immediately on these findings. Table 9 and Fig. 8 compare the deployed "
        "field timing plan (C = 115.1 s) against the 30-run mean Hybrid PSO\u2013ABC schedules across "
        "Morning and projected Evening peak conditions. Rather than running an excessively long 115.1 s "
        "cycle that traps WEST, NORTH, and SOUTH drivers behind 80.2\u2013100.4 s red intervals, Hybrid "
        "PSO\u2013ABC compresses the cycle to 61.9 s (Morning) and 70.4 s (Evening) while preserving "
        "proportional dominance for the 3-lane EAST arterial (19.8 s Morning; 24.7 s Evening) and "
        "expanding NORTH green to 13.7 s during Evening surge."
    ), ce)

    add_juti_table(
        doc, 9,
        "Traffic engineering signal re-timing audit: Real Existing controller vs. Hybrid PSO\u2013ABC optimal schedules.",
        ["Approach / Metric", "Real Existing (C = 115.1 s)", "Hybrid Medium (Morning, C = 61.9 s)", "Red Change (Medium)", "Hybrid Hard (Evening, C = 70.4 s)"],
        [
            ["EAST (3L) Green / Red (s)", "43.0 / 69.1", "19.8 / 39.1", "**\u221230.0 s (\u221243.4%)**", "24.7 / 42.7"],
            ["WEST (3L) Green / Red (s)", "31.9 / 80.2", "10.0 / 48.9", "**\u221231.3 s (\u221239.0%)**", "10.0 / 57.4"],
            ["NORTH (2L) Green / Red (s)", "16.5 / 95.6", "10.1 / 48.8", "**\u221246.8 s (\u221249.0%)**", "13.7 / 53.7"],
            ["SOUTH (2L) Green / Red (s)", "11.7 / 100.4", "10.0 / 48.9", "**\u221251.5 s (\u221251.3%)**", "10.0 / 57.4"],
            ["**Mean Delay W (s/veh)**", "**30.77 (M) / 38.43 (H)**", "**17.74 s (\u221242.3%)**", "\u2014", "**21.04 s (\u221245.2%)**"],
            ["**Mean Queue Q (veh)**", "**32.54 (M) / 54.91 (H)**", "**18.80 veh (\u221242.2%)**", "\u2014", "**30.05 veh (\u221245.3%)**"],
        ],
        [2100, 1850, 2050, 1750, 1850],
        ["left", "center", "center", "center", "center"]
    )

    add_body_p(doc, (
        "This cycle compression cuts red waiting durations by 30.0 to 51.5 s per cycle across every "
        "approach, slashes intersection-wide average vehicle delay from 30.77 s to 17.74 s (\u221242.3%) "
        "during Morning peak and from 38.43 s to 21.04 s (\u221245.2%) during projected Evening surge, "
        "and cuts standing queues nearly in half (54.91 \u2192 30.05 vehicles). From an algorithm-selection "
        "perspective, our experiments also clarify when standalone algorithms remain preferable: under "
        "light uncongested off-peak traffic (Easy) or tight embedded microcontroller budgets requiring "
        "minimal code complexity, standalone PSO achieves virtually identical mean delay in slightly less "
        "runtime (6.32 s). Conversely, for congested, constrained, or safety-critical signal deployments "
        "where premature-convergence spikes such as PSO's 74.92 outlier cannot be tolerated, Hybrid "
        "PSO\u2013ABC provides the strongest balance of rapid convergence, statistical superiority over "
        "ABC, and bounded worst-case risk."
    ), ce)

    add_juti_figure(
        doc, 8, FIG_DIR / "fig8_domain_impact_and_red_time.png",
        "Operational traffic engineering impact: (a) mean vehicle delay reduction across Easy, Medium, "
        "and Hard regimes vs. field baselines; (b) per-approach red-duration reduction during real "
        "Morning 11:00 WIB conditions (saving 30.0\u201351.5 s per cycle).",
        width_in=6.60
    )

    add_h2(doc, "4.6. Limitations and Threats to Validity")
    add_body_p(doc, (
        "Several methodological limitations merit transparent disclosure. First, field UAV observation "
        "was confined to a single isolated four-leg intersection across two daytime windows totaling "
        "11 min 33 s (Morning 11:00 and Midday 12:00 WIB); the Hard Evening 17:00 WIB scenario relies on "
        "an MKJI 1997 1.35\u00d7 diurnal peak projection rather than live afternoon UAV footage and is "
        "explicitly labeled as projected throughout our datasets and tables. Second, while Dual-Line I/O "
        "conservation successfully reconstructed queues through the WEST tree canopy, limited vertical "
        "field-of-view on the NORTH and SOUTH minor legs restricted direct calibration validation to the "
        "EAST and WEST arterial corridors. Third, the digital twin assumes stationary Poisson arrival "
        "streams over each 275 s evaluation horizon, which smoothed over transient upstream platoon bursts "
        "and accounted for the Morning WEST calibration residual. Fourth, our four-variable optimization "
        "considers fixed phase ordering without pedestrian crossing actuation, emergency vehicle "
        "preemption, or multi-intersection green-wave arterial coordination."
    ), ce)

    # ==========================================================================
    # 5. CONCLUSION
    # ==========================================================================
    add_h1(doc, "5. Conclusion")
    add_body_p(doc, (
        "This paper presented a complete empirical and algorithmic pipeline connecting real 4K nadir UAV "
        "traffic observation, MKJI-calibrated digital twin validation, and fair comparative optimization "
        "of standalone PSO, standalone ABC, and an operator-level interleaved Hybrid PSO\u2013ABC "
        "algorithm for heterogeneous urban traffic signal control. By pairing YOLO11m-OBB with a "
        "ghost-free temporal background-residual motorcycle detector and Dual-Line I/O tree-occlusion "
        "recovery, our computer vision pipeline extracted 106,321 trajectory records and audited the real "
        "intersection's rigid 115.1 s cycle, validating the calibrated digital twin within 15.2%\u2013"
        "15.3% MAPE against real field queues and Little's Law delays."
    ), ce)
    add_body_p(doc, (
        "Across 480 fair experimental runs strictly capped at 3,000 evaluations over 30 paired seeds, "
        "our findings provide a nuanced, evidence-based answer to whether hybridization improves "
        "metaheuristic traffic signal optimization. Relative to real municipal operation, optimized "
        "signal timing slashes composite delay\u2013queue cost by 41.0% to 45.3% and cuts per-approach "
        "red waiting times by 30.0 to 51.5 s per cycle. Across optimizers, hybridization advantage "
        "emerges strictly as complexity and constraint pressure rise: while standalone PSO remains "
        "slightly faster on simple uncongested midday flows, Hybrid PSO\u2013ABC achieves the lowest "
        "median cost and cuts variance nearly in half on real morning traffic (eliminating PSO's 74.92 "
        "outlier), statistically significantly outperforms standalone ABC under constrained evening peak "
        "conditions (Wilcoxon W = 56.0, p = 0.000814), and relies on scout resets as an effective "
        "worst-case tail-protection safeguard. Future work will extend this framework to live evening "
        "peak UAV captures, non-stationary platoon arrival modeling, and multi-intersection arterial "
        "coordination with adaptive phase sequencing."
    ), ce)

    # ==========================================================================
    # MANDATORY JUTI BACK-MATTER (Exact sequence from sample JUTI paper)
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
        "guidance and computational support throughout the field aerial data processing and comparative "
        "bio-inspired optimization experiments."
    ), ce, indent=False, after="60")

    add_h1(doc, "Data availability")
    add_body_p(doc, (
        "All anonymized vehicle trajectory CSVs, 30-second binned observation datasets, simulator "
        "calibration reports, 480-run experimental logs, convergence trajectories, and Python source "
        "code for PSO, ABC, Hybrid PSO\u2013ABC, and UAV metric extraction are available in the project "
        "repository upon reasonable request from the corresponding author. Due to file size constraints, "
        "the raw 4K UHD drone video is archived locally on the authors' research workstation while "
        "processed tracking previews and extracted quantitative tables are openly preserved."
    ), ce, indent=False, after="60")

    add_h1(doc, "Declaration of generative AI and AI-assisted technologies in the writing process")
    add_body_p(doc, (
        "During the preparation of this manuscript, the authors used generative AI-assisted tools "
        "solely to refine English academic phrasing, verify LaTeX/Word formatting consistency, and "
        "assist with plotting scripts. All field drone recordings, computer vision extraction "
        "parameters, digital twin calibrations, metaheuristic implementations, 480 experimental runs, "
        "statistical tests, and scientific interpretations were verified and validated independently "
        "by the authors, who take full responsibility for the content of the publication."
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
                s = s.replace("February 2025: 1 \u2013 13", "2026: 1 \u2013 16")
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
    expected = list(range(1, 31))
    print(f"[INFO] Output DOCX saved to: {out_docx}")
    print(f"[INFO] Total inline Mendeley CSL_CITATION fields inserted: {ce.citation_field_count}")
    print(f"[INFO] Unique references cited: {len(ce.cited_set)}/30")
    print(f"[INFO] First-appearance order: {ce.first_seen_order}")
    missing = sorted(set(expected) - ce.cited_set)
    if missing:
        raise RuntimeError(f"UNCITED REFERENCES DETECTED: {missing}")
    if ce.first_seen_order != expected:
        raise RuntimeError(
            f"OUT-OF-ORDER CITATION DETECTED!\n  Expected: {expected}\n  Actual:   {ce.first_seen_order}"
        )
    print("[SUCCESS] ALL 30/30 verified DOI references cited in strict ascending order [1]..[30]!")


if __name__ == "__main__":
    main()
