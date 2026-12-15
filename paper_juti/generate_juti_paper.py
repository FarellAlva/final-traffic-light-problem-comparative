"""
generate_juti_paper.py
Generates the publication-ready JUTI (Jurnal Ilmiah Teknologi Informasi, ITS) journal manuscript
in English, cloned from the official JUTI template with:
  - Exact JUTI A4 layout, headers/footers, JUTI banner logo, clickable green ORCID badges
  - Three authors: Farell Alvaro Theriono (*), Mickhael Niklas, Handri Santoso (Universitas Pradita)
  - 100% Native Mendeley Word XML inline citations (ADDIN CSL_CITATION {...})
  - 100% Native Mendeley Word XML bibliography block (ADDIN Mendeley Bibliography CSL_BIBLIOGRAPHY)
  - Preserved docProps/custom.xml Mendeley document metadata (IEEE style)
  - 33 CrossRef-verified peer-reviewed DOI references cited in strict order [1]..[33]
  - 8 English 300-DPI figures, 11 JUTI booktabs tables, 12 native OMML equations, Algorithm 1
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
REFS_JSON = BASE / "paper_juti" / "verified_references_38.json"
FIG_DIR = BASE / "paper_juti" / "figures"
OUT_DOCX = BASE / "paper_juti" / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v4.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
XML_NS = "http://www.w3.org/XML/1998/namespace"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

PAPER_TITLE = (
    "Drone-calibrated point-queue simulator and unconfounded metaheuristic vs. "
    "Webster optimization for heterogeneous urban traffic signal control"
)

KEYWORDS = [
    "Artificial Bee Colony",
    "Differential Evolution",
    "Mixed Traffic",
    "Particle Swarm Optimization",
    "Traffic Signal Control",
    "UAV Monitoring",
]

ABSTRACT_TEXT = (
    "Isolated pretimed traffic signals in Southeast Asian cities frequently accumulate severe delays "
    "under directional demand asymmetry and high motorcycle densities. However, many swarm-based "
    "signal control studies rely on synthetic demands, alter parameters asymmetrically inside hybrids, "
    "omit physical lost times, or test only in-sample seeds against incompatible objectives. We build "
    "a verified 4K nadir unmanned aerial vehicle (UAV) extraction pipeline across Morning (3,812 veh/h) "
    "and Midday (3,220 veh/h) sessions (106,321 detections) audited across development frames, disjoint "
    "unseen frames (four-wheeler F1 = 0.981), and 60 moving stop-line crossings (95.0% recall). "
    "Parameterizing per-arm Indonesian Highway Capacity Manual (MKJI 1997) saturation flows exclusively "
    "from Morning discharges (F_calib = 0.613, physical lost time L = 16.0 s/cycle) achieves 14.60% "
    "blind Midday saturation-flow MAPE and 7.92% blind WEST delayed-queue accuracy while diagnosing "
    "coordinated EAST green-wave platooning. Across 3,470 unified R = 5 common-random-number "
    "optimization runs evaluated blindly over 100 unseen test seeds, Wilcoxon Two One-Sided Tests "
    "(TOST, +/-1.0 s) establish that unconfounded Hybrid PSO-ABC delivers zero out-of-sample gain over "
    "canonical PSO or DE (p_TOST <= 0.0001). While analytical Webster timing matches or outperforms "
    "metaheuristics under moderate daytime flows (p_Holm < 0.0001 on Medium mean delay), swarm "
    "optimization cuts deployed field delay by up to 43.0% and statistically outperforms clamped "
    "Webster under cycle-constrained high load."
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
        "Scrutinizing existing swarm TSC, hybrid metaheuristic, and UAV-calibration literature exposes three "
        "methodological weaknesses that limit scientific reliability. First, prior swarm TSC studies "
        "[[cite:21,22,23,24]] frequently benchmark against static municipal schedules or uncalibrated microsimulations "
        "without testing analytical Webster/MKJI timing under a matched evaluation objective [[cite:3,4,7,8]], "
        "rely on single in-sample noise realizations, or sum average delay and queue length despite near-unit "
        "collinearity. Second, PSO\u2013ABC hybridization designs reported outside signal control\u2014including "
        "tour-route optimization [[cite:25]], feature selection [[cite:26]], and task scheduling [[cite:27]]\u2014often "
        "use altered swarm inertia relative to standalone PSO [[cite:15]] or omit explicit operator ablations, "
        "rendering hybrid superiority claims ambiguous on low-dimensional pretimed TSC. Third, UAV traffic "
        "workflows combining oriented bounding boxes [[cite:28,29,30]] and ByteTrack trajectory association "
        "[[cite:31,32]] seldom verify out-of-sample frame accuracy, stop-line crossing recall under tree canopy, "
        "and blind cross-session MKJI simulator validation [[cite:33,34]] while excluding free-flow moving "
        "occupancy under Little's Law [[cite:35]]."
    ), ce)

    add_body_p(doc, "To resolve these gaps with full empirical transparency, this work makes four contributions:", ce, after="40")

    add_numbered_item(doc, "1.", (
        "We develop and audit a 4K nadir UAV extraction pipeline combining ORB+RANSAC homography alignment, "
        "YOLO11m-OBB four-wheeler detection with 18 px spatial deduplication, background-residual motorcycle "
        "extraction, and Dual-Line input\u2013output (I/O) conservation, validated across three independent "
        "ground-truth tiers: 12 development frames (427 vehicles), 12 disjoint unseen out-of-sample frames "
        "(424 vehicles), and 60 moving stop-line crossings across all four arms, plus ByteTrack continuity checks."
    ), ce)
    add_numbered_item(doc, "2.", (
        "We build and blindly validate a per-arm MKJI 1997 discrete-time point-queue simulator featuring "
        "empirically bounded physical lost time (L = 16.0 s/cycle from 3.0 s yellow, 1.0 s all-red, "
        "1.0 s measured start-up loss, and 1.0 s end-gain), measured left-turn-on-red (LTOR) bypass ratios, "
        "Morning-only scalar capacity fitting (F__calib__ = 0.613), consistent validation strictly against "
        "standing delayed queues Q\u0302__delayed__ and paired approach trajectory delays W__paired__, and "
        "quantitative platoon-ratio diagnosis explaining green-wave departure on coordinated arterials."
    ), ce)
    add_numbered_item(doc, "3.", (
        "We formulate a fair, unconfounded dual-objective comparison covering both Equity-Penalized Delay "
        "(J__eq__ = W__avg__ + 0.50\u00b7max__d__ W__d__ + P, in pure seconds) and Webster-aligned Mean Delay "
        "(W__avg__ alone) across a unified 275 s (\u0394t = 0.5 s) Common Random Numbers (CRN) simulator with "
        "R = 5 replications per evaluation, matched Clerc\u2013Kennedy coefficients across PSO and Hybrid "
        "PSO\u2013ABC, explicit Phase-2/Phase-3 and R = 1 vs. R = 5 ablations, and a leakage-free validation-to-test "
        "4-D grid (25,412 evaluations)."
    ), ce)
    add_numbered_item(doc, "4.", (
        "We execute 3,470 stochastic optimization runs evaluated across 100 unseen out-of-sample test seeds "
        "(1,100 J__eq__ runs, 750 W__avg__ runs, 180 R = 1 overfitting runs, and 1,440 runs across 36 "
        "sensitivity sweeps) analyzed with k = 5 Friedman, Iman\u2013Davenport, Holm-corrected Wilcoxon, and "
        "Wilcoxon Two One-Sided Tests (TOST), rigorously establishing both exact PSO\u2013Hybrid equivalence and "
        "the physical cycle-constraint boundaries where swarm optimization supersedes classical Webster timing."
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
        "multi-criteria evaluation for urban signal plans. Nevertheless, many swarm TSC studies optimize against "
        "a single stochastic seed without out-of-sample testing, blend delay and queue metrics linearly despite "
        "Little's Law proportionality [[cite:35]], or omit direct comparisons against constrained analytical "
        "Webster timing under its native mean-delay criterion."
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
        "oriented bounding box (OBB) formulations standardized in DOTA [[cite:28]] and recent YOLO11 aerial "
        "vehicle benchmarks [[cite:29,30]] markedly improve rotated car and heavy-vehicle localization. "
        "Multi-object trackers such as ByteTrack [[cite:31]] and dual detection\u2013tracking pipelines "
        "[[cite:32]] convert detections into intersection trajectories, yet downstream simulation accuracy "
        "hinges critically on quantifying frame-level precision\u2013recall, moving crossing recall across tree "
        "shadows, and resulting PCU sensitivity."
    ), ce)

    add_h2(doc, "2.4. Heterogeneous capacity calibration and queuing consistency")
    add_body_p(doc, (
        "Empirical Indonesian intersection surveys [[cite:5,6]] confirm that commercial side friction, narrow "
        "effective widths, and heavy motorcycle shares significantly alter base saturation flows relative to "
        "standardized Western defaults [[cite:3]]. Calibration studies in SUMO [[cite:13,33]] and non-lane mixed "
        "queuing analyses [[cite:34]] further show that realistic intergreen clearance, start-up lost times, and "
        "left-turn bypass flows govern cycle stability. Crucially, when validating a point-queue simulator against "
        "long-segment UAV counts N__in__(t) \u2212 N__out__(t), researchers must strip free-flow moving "
        "occupancy before comparing against point-queue length [[cite:35]], independently verify paired "
        "trajectory delays rather than relying solely on Q/\u03bb identities, and calibrate capacity exclusively "
        "on one recording session before blind cross-session testing."
    ), ce)

    # ==========================================================================
    # 3. METHODOLOGY
    # ==========================================================================
    add_h1(doc, "3. Methodology")

    add_h2(doc, "3.1. End-to-End Research Framework and Experimental Environment")
    add_body_p(doc, (
        "Fig. 1 presents the six-stage methodology connecting 4K nadir UAV recordings to statistically "
        "verified signal timing optimization. Stage 1 captures daytime UAV hover footage and eliminates wind "
        "drift via ORB+RANSAC homography registration. Stage 2 extracts four-wheelers via YOLO11m-OBB with "
        "post-track 18 px NMS deduplication and motorcycles via temporal background residuals, audited across "
        "development frames (427 GT), unseen OOS frames (424 GT), moving stop-line crossings (60 GT), and "
        "ByteTrack trajectory gaps. Stage 3 performs Dual-Line I/O moving decomposition, fits a single "
        "Morning-only MKJI capacity scalar (F__calib__ = 0.613), and executes blind Morning-to-Midday and "
        "reverse cross-session tests. Stage 4 runs 3,470 unified CRN optimization tasks (T = 275.0 s, "
        "\u0394t = 0.5 s, R = 5 CRN per eval) across both primary equity-delay J__eq__ (1,100 runs) and "
        "Webster-aligned mean delay W__avg__ (750 runs), supported by 180 R = 1 ablation runs, 1,440 "
        "sensitivity runs, and a 25,412-evaluation leakage-free validation-to-test 4-D grid. Stage 5 evaluates "
        "every solution blindly over 100 unseen test seeds via k = 5 Friedman, Holm-Wilcoxon, and Wilcoxon "
        "TOST equivalence testing. Table 1 lists hardware and software specifications."
    ), ce)

    add_juti_figure(
        doc, 1, FIG_DIR / "fig1_research_framework.png",
        "End-to-end research pipeline connecting 4K nadir UAV visual validation, blind cross-session MKJI "
        "point-queue calibration (L = 16.0 s), dual-objective R = 5 CRN optimization, 100-seed out-of-sample "
        "TOST statistical analysis, leakage-free reference grid, and 36-cell sensitivity analysis.",
        width_in=6.60
    )

    add_juti_table(
        doc, 1,
        "Experimental hardware and software environment.",
        ["Component", "Specification"],
        [
            ["CPU / Parallelization", "Intel Core i5-12500H (12 cores / 16 threads, ProcessPoolExecutor 12 workers)"],
            ["GPU Acceleration", "NVIDIA GeForce RTX 3050 Mobile (4 GB GDDR6 VRAM, CUDA YOLO11m-OBB inference)"],
            ["Memory / OS", "16 GB DDR4-3200 MHz RAM / Windows 11 64-bit"],
            ["Vision & Tracking", "Python 3.12, Ultralytics YOLO11m-OBB (DOTAv1, imgsz = 1280), OpenCV 4.10, ByteTrack"],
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
        "paired DOTAv1-pretrained YOLO11m-OBB [[cite:28,29,30]] for four-wheelers with an object-masked temporal "
        "median background-residual contour detector (120\u20131,150 px\u00b2, aspect ratio \u2264 3.5) for "
        "motorcycles, linked via dual ByteTrack [[cite:31,32]] across calibrated ROI gates (Fig. 2)."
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
        "riders, moving recall rose to 96.4% for four-wheelers (27/28) and 93.8% for motorcycles (30/32; pooled "
        "57/60 = 95.0% recall, 100.0% precision). Across full session CSVs, ByteTrack gap interpolation occurred "
        "on only 1.08% (547/50,462 steps across 700 clean Morning tracks) and 1.55% (744/48,153 steps across "
        "634 clean Midday tracks). Propagating these verified detection biases shifts average PCU/vehicle "
        "(0.6316 baseline) by only \u22122.07% under moving crossing recall (0.6186) and at most \u22125.74% "
        "(0.5954) under extreme static RHK recall."
    ), ce)

    add_juti_table(
        doc, 2,
        "Three-tier computer vision audit: Dev-12 threshold calibration, Unseen-12 OOS frames, and 4-arm moving Line-B crossings.",
        ["Audit Tier & Vehicle Class", "GT", "Det", "TP", "FP", "FN", "Precision", "Recall", "F1-Score", "MAE / Bias or Notes"],
        [
            ["Dev-12: 4-Wheeler (Raw / Post-18 px NMS)", "247", "231*", "229", "2*", "18", "**0.991**", "0.927", "**0.958**", "1.33 / \u22126.5% (NMS tuned)"],
            ["Dev-12: Motorcycle / All Post-NMS", "180 / 427", "147 / 378", "135 / 364", "12 / 14", "45 / 63", "0.918 / 0.963", "0.750 / 0.853", "0.826 / 0.904", "4.08 / \u221211.5% (pooled)"],
            ["**Unseen-12 (OOS): 4W Raw \u2192 Post-NMS**", "**247**", "245 \u2192 **238**", "238", "7 \u2192 **0**", "9", "0.971 \u2192 **1.000**", "**0.964**", "0.968 \u2192 **0.981**", "0.75 / \u22123.6% (7/7 FP pruned)"],
            ["Unseen-12 (OOS): Moto / All Post-NMS", "177 / **424**", "148 / 386", "144 / 382", "4 / 4", "33 / 42", "0.973 / **0.990**", "0.814 / **0.901**", "0.886 / **0.943**", "3.17 / \u22129.0% (OOS frames)"],
            ["**Moving Crossings (WEST/NORTH/SOUTH/EAST)**", "**60**", "**57**", "**57**", "**0**", "**3**", "**1.000**", "**0.950**", "**0.974**", "4W 27/28 (96.4%), MC 30/32 (93.8%)"],
            ["CSV Track Gap & PCU Shift Audit", "700 / 634 trk", "\u2014", "\u2014", "\u2014", "\u2014", "\u2014", "\u2014", "Gap: 1.08% / 1.55%", "PCU \u0394: \u22122.07% mov / \u22125.74% stat"],
        ],
        [2480, 720, 620, 520, 520, 520, 880, 760, 1020, 1560],
        ["left", "center", "center", "center", "center", "center", "center", "center", "center", "left"]
    )

    add_h2(doc, "3.3. Per-Arm MKJI 1997 Simulator Physics, Lost Time, and Blind Cross-Session Validation")
    add_body_p(doc, (
        "Because overhanging street foliage obscures the mid-block WEST approach while stop-line Line B remains "
        "completely unoccluded on all four approaches (Fig. 2a), Dual-Line I/O conservation N__in__(t) \u2212 "
        "N__out__(t) tracks segment vehicle count on the long-FOV EAST (43.96 m) and WEST (38.22 m) arterials. "
        "To eliminate two inconsistencies in point-queue validation, we decompose raw segment occupancy Q\u0304__IO__ "
        "strictly into delayed standing queues Q\u0302__delayed__ using empirical 10th-percentile free-flow traverse "
        "times \u03c4__free__ (5.50 s Morning / 5.61 s Midday on EAST; 5.14 s / 4.25 s on WEST) via (1), and we "
        "also compute a cycle-closed delayed estimate Q\u0302__del,cc__ removing start-to-end boundary imbalance. "
        "Rather than inferring delay solely from Q\u0304__IO__/\u03bb (which algebraically duplicates Q under Little's "
        "Law [[cite:35]]), we measure independent trajectory approach delay W__paired__ directly across tracked "
        "vehicles observed crossing both Line A and Line B via (2):"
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
        "Excluding continuous left-turn-on-red (LTOR) slip movements measured directly on stop-line trajectories "
        "(77% on minor NORTH bypass, 14% on EAST, 0% on SOUTH and WEST), discharge wave tracking establishes the "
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
        "To eliminate constant-headway overestimation on narrower minor legs, our discrete-time point-queue "
        "simulator implements per-arm MKJI 1997 lane capacity [[cite:3,5,6]]. Measured non-LTOR stop-line "
        "effective widths W__e__ = {NORTH: 6.23, EAST: 8.41, SOUTH: 6.35, WEST: 8.99} m produce basic "
        "saturation flows S__0,d__ = 600W__e,d__ = {3,738; 5,046; 3,810; 5,394} PCU/h. With protected "
        "emp__MC__ = 0.20 and emp__HV__ = 1.30 on observed composition (51.1% car, 46.8% motorcycle, 2.1% "
        "truck/bus \u21d2 0.6316 PCU/veh), fitting the single combined MKJI environment/side-friction adjustment "
        "scalar F__calib__ strictly to Morning dense saturation discharge (EAST 4,922 veh/h, WEST 5,214 veh/h) "
        "gives F__calib__ = 0.613 (leaving Midday completely unseen for blind cross-session testing). Each leg's "
        "discharge rate S__d__ = (S__0,d__ F__calib__ / 0.6316) / 3600 equals {NORTH: 1.0078, EAST: 1.3604, "
        "SOUTH: 1.0272, WEST: 1.4542} veh/s (3,628 to 5,235 veh/h). After a 120 s warm-up, Poisson thinned "
        "queued arrivals A__d__(t) \u223c Poisson(\u03bb__d__(1 \u2212 ltor__d__)\u0394t) and continuous sub-step "
        "green overlap \u03b4__ov,d__(t) over [t__start__ + 1.0, t__start__ + g__d__ + 1.0] update point queues "
        "and mean intersection delay via (4)\u2013(5). Analytical Webster timing [[cite:4]] derives cycles via "
        "(6) from critical flow ratios y__d__ = \u03bb__d__(1 \u2212 ltor__d__)/S__d__ and Y = \u2211y__d__, "
        "clamping C \u2208 [C__min__, C__max__] and projecting g__d__ onto [G__min__, G__max__] without "
        "starving minor phases:"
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
        "collinearity via Little's Law [[cite:35]]. We therefore adopt the dimensionally homogeneous Equity-Penalized "
        "Delay J__eq__(x) in pure seconds as primary objective (7)\u2013(8), with ABC fitness mapping F(x) in "
        "(9). Crucially, because Webster's formula minimizes mean delay W__avg__ rather than worst-arm equity, "
        "we ALSO execute a separate complete benchmark under single-objective Mean Delay (\u03b1__eq__ = 0.0, "
        "evaluating J = W__avg__ + P) across all five competitive metaheuristics versus Webster. Minimum "
        "green G__min__ = 10.0 s is justified from measured crosswalk widths ({13.36, 12.02, 10.91, 10.41} m "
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
        "sanity verification across five canonical candidate plans (fitness.py, 900 s Morning scenario, seed 42, "
        "Table 3) achieves an exact 5/5 ranking match: EAST-priority [13, 26, 10, 12] s scores 42.9650 s versus "
        "55.3020 s for Existing field timing and 194.2950 s for an inverted SOUTH-priority schedule, while "
        "infeasible bounds escalate costs monotonically."
    ), ce)

    add_juti_table(
        doc, 3,
        "Pre-optimization five-case sanity check under per-arm MKJI capacity and L = 16.0 s (Morning, seed = 42, 900 s).",
        ["Rank", "Case ID", "Candidate Plan [N, E, S, W] (s)", "C (s)", "W_avg (s)", "Q_avg (veh)", "Penalty", "Cost J_eq (s)", "Feasible"],
        [
            ["1 (OK)", "CASE-2", "EAST-Priority [13.0, 26.0, 10.0, 12.0]", "77.0", "25.91", "26.86", "0.0", "**42.9650**", "Yes"],
            ["2 (OK)", "CASE-1", "Real Existing [15.88, 41.32, 11.28, 30.62]", "115.1", "26.69", "27.66", "0.0", "55.3020", "Yes"],
            ["3 (OK)", "CASE-3", "Inverted SOUTH [12.0, 10.0, 48.0, 12.0]", "98.0", "103.68", "107.45", "0.0", "194.2950", "Yes"],
            ["4 (OK)", "CASE-4", "Under-Cycle [10.0, 10.0, 10.0, 10.0]", "56.0", "72.23", "74.86", "400.0", "537.7500", "No"],
            ["5 (OK)", "CASE-5", "Bound Violation [5.0, 70.0, 5.0, 75.0]", "171.0", "43.01", "44.10", "18,750.0", "18,899.5900", "No"],
        ],
        [720, 820, 3100, 620, 760, 820, 840, 1000, 720],
        ["center", "center", "left", "center", "center", "center", "center", "center", "center"]
    )

    add_h2(doc, "3.5. Three Demand Regimes and Constrained Parametric Stress Test")
    add_body_p(doc, (
        "Measured daytime UAV counts assigned Midday 12:00 (3,220 veh/h, MKJI critical flow ratio Y = 0.504) to "
        "Easy and Morning 11:00 (3,812 veh/h, +18.4%, Y = 0.593) to Medium, both tagged OBSERVED_REAL_DRONE. "
        "To examine high-load behavior near saturation, Hard (5,146 veh/h, Y = 0.801, tagged "
        "PROJECTED_DIURNAL_PM_PEAK) multiplies Morning approach rates by a parametric high-load stress factor "
        "k__PM__ = 1.35 via (10) alongside cycle cap C \u2264 120.0 s; this factor is explicitly introduced as a "
        "synthetic stress multiplier preserving daytime asymmetry rather than an empirical evening recording or "
        "prescriptive MKJI constant. Crucially, under Y = 0.801 and L = 16.0 s, unconstrained Webster expands "
        "to C__web,raw__ = 145.16 s, cleanly triggering the Hard C \u2264 120.0 s constraint:"
    ), ce)

    # Eq (10): lambda_d^PM = 1.35 * lambda_d^Morning
    add_equation(doc, [
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("PM", plain=True)]),
        om_run(" = 1.35 \u00b7 ", plain=True),
        om_subsup([om_run("\u03bb")], [om_run("d")], [om_run("Morning", plain=True)]),
        om_run(",    ", plain=True),
        om_sub([om_run("Y")], [om_run("PM", plain=True)]),
        om_run(" = 0.801,    ", plain=True),
        om_sub([om_run("C")], [om_run("web,raw", plain=True)]),
        om_run(" = 145.16 s > 120 s", plain=True),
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
            ["**Total / Flow Ratio Y**", "**3,220 veh/h (Y = 0.504)**", "**3,812 veh/h (Y = 0.593)**", "**5,146 veh/h (Y = 0.801)**"],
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
        "Phase-2 elite coordinate refinements + optional scout reset at stagnation 20; note that under "
        "E__max__ = 600 candidate evaluations with R = 5 CRN, 45 evals/generation spans \u224813\u201315 "
        "generations so stagnation 20 never activates, isolating Phase 2 cleanly alongside No-Bee and No-Scout "
        "flags). Competitive continuous baselines comprise DE/rand/1/bin (F = 0.5, CR = 0.9) [[cite:18]], "
        "real-coded GA (tournament k = 3, SBX crossover p__c__ = 0.9, \u03b7__c__ = 15, polynomial mutation "
        "p__m__ = 0.25, \u03b7__m__ = 20, 2-elitism) [[cite:19]], Random Search, deterministic Webster [[cite:4]], "
        "Real Existing, and Static 25 s (Table 5)."
    ), ce)

    add_algorithm_box(doc, "Algorithm 1: Unconfounded Interleaved Hybrid PSO\u2013ABC (Unified R = 5 CRN Cap)", [
        "Input:  R=5 CRN evaluator (275 s, dt=0.5 s), N = 30, Budget E_max = 600 (3,000 sims), w=0.7298, c1=c2=1.49618",
        "        Bounds [G_min, G_max]^4, elite_ratio = 0.50, stag_lim = 20, flags enable_bee, enable_scout",
        "Output: Feasible optimal timing plan gbest = [g_N, g_E, g_S, g_W] and objective value",
        "01: Sample N positions uniformly in [G_min, G_max]^4, velocities in [-10, 10]^4; evaluate (evals = N)",
        "02: while evals < E_max do",
        "03:   Phase 1 (PSO Momentum, <= 30 evals): update x_i, v_i via Eq. (11); clamp to [G_min, G_max] & 0.1 s",
        "04:   Evaluate R=5 CRN objective; update feasibility-first pbest_i, gbest, and counter stag_i",
        "05:   if enable_bee: Phase 2 (Elite ABC Refinement, <= 15 evals): sort ascending, refine Top-50% elites",
        "06:     for each elite i: perturb single coord j via Eq. (12); accept if improved or feasible",
        "07:   if enable_scout and max_i(stag_i) >= 20: Phase 3 (Scout Reset, 1 eval): re-sample stagnant agent",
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
            ["Hybrid PSO\u2013ABC", "Matched w = 0.7298, c1 = c2 = 1.49618 + Top-50% ABC + Scout=20", "N = 30 / 600 CRN5 (3,000 sims)"],
            ["Ablations (NoBee / NoScout / R=1)", "Toggle enable_bee=False / enable_scout=False; plus R = 1 CRN overfitting test", "N = 30 / 600 evals (Med & Hard)"],
            ["Random & Deterministic Baselines", "Uniform [10, 60]^4 (600 evals); Webster Eq. (6); Real Existing; Static 25 s", "Deterministic = 1 analytic eval"],
        ],
        [2400, 5000, 2200],
        ["left", "left", "center"]
    )

    add_body_p(doc, (
        "All 3,470 stochastic optimizer outputs (1,100 J__eq__ runs, 750 W__avg__ runs, 180 R = 1 runs, and "
        "1,440 sensitivity sweeps) were evaluated blindly out-of-sample across 100 unseen test seeds (5000\u20135099, "
        "and 50 OOS test seeds for sensitivity sweeps). Separately, our leakage-free coarse-to-fine heuristic grid "
        "(3 s lattice: 9,313 Easy/Med + 4,824 Hard feasible points; 1 s local refinement: 522/675/765 points; "
        "25,412 total evals) ranked candidates strictly on a separate 50-seed validation set (4000\u20134049) before "
        "scoring the validation winner once blindly on unseen test seeds 5000\u20135099. Nonparametric statistical "
        "analysis [[cite:36,37]] applies k = 5 Friedman and Iman\u2013Davenport omnibus tests exclusively over the five "
        "competitive metaheuristics (excluding RandomSearch to avoid trivial omnibus inflation), followed by "
        "Holm-adjusted paired Wilcoxon signed-rank tests reporting Win/Tie/Loss (W/T/L), explicit Holm family "
        "sizes m, Hodges\u2013Lehmann shift [95% CI], paired Cohen's d__z__, Brown\u2013Forsythe variance p-values, "
        "and Wilcoxon Two One-Sided Tests (TOST) equivalence verification [[cite:38]] with practical equivalence "
        "bound \u0394__eq__ = \u00b11.0 s."
    ), ce)

    # ==========================================================================
    # 4. RESULT AND DISCUSSION
    # ==========================================================================
    add_h1(doc, "4. Result and discussion")

    add_h2(doc, "4.1. Drone Dynamics and Blind Cross-Session Simulator Validation")
    add_body_p(doc, (
        "Across both recordings, 106,321 detections and 534 stop-line crossings establish strong modal and "
        "directional heterogeneity (Table 6): 3L EAST handles 54.9% of Morning traffic (2,091 veh/h) versus "
        "2L SOUTH (172 veh/h, 4.5%), with 46.8% motorcycles, 51.1% cars, and 2.1% heavy vehicles. Reconciling "
        "per-arm MKJI 1997 capacity via F__calib__ = 0.613 fitted solely on Morning dense saturation flows fits "
        "Morning WEST and EAST saturation within 0.45% MAPE (4,897 vs. 4,922 and 5,235 vs. 5,214 veh/h) and "
        "generalizes **blind** to unseen Midday saturation rates at 14.60% EW MAPE (Table 7; reverse "
        "Midday\u2192Morning calibration F__mid__ = 0.537 yields 12.44% blind Morning saturation MAPE)."
    ), ce)

    add_body_p(doc, (
        "Evaluating point-queue fidelity strictly against delayed queues Q\u0302__delayed__ and independent paired "
        "trajectory delays W__paired__ (Fig. 4, Table 7) reveals a clean empirical dichotomy between approaches. "
        "On WEST, blind Midday uniform Poisson prediction matches Q\u0302__delayed__ within **7.92%** (5.86 vs. "
        "5.43 veh; 23.11% vs. closed-cycle 4.76 veh) and Morning WEST closely brackets field delayed queues "
        "(7.56 vs. 9.59 veh). On NORTH and SOUTH, short 15\u201320 m camera coverage agrees reasonably with minor "
        "simulated standing queues (1.58\u20132.87 vs. 2.02\u20132.48 veh). Conversely, on heavy-platoon EAST "
        "(1,689\u20132,091 veh/h), stationary uniform Poisson arrivals over-predict standing delayed queues "
        "(17.79 vs. 8.78 Morning; 16.24 vs. 6.89 blind Midday) and paired approach delays (30.40 vs. 11.37 s "
        "Morning; 34.16 vs. 13.68 s Midday), raising pooled unadjusted Uniform Q__delayed__ MAPE to 61.89% "
        "(Morning) and 71.81% (blind Midday). We quantify two exact physical causes from the UAV data: first, "
        "FOV spatial censoring across the 43.96 m upstream corridor caps observable EAST queues (clipping uniform "
        "predictions to 14.70 / 14.04 veh); second, upstream coordinated signals deliver vehicles in favorable green "
        "waves (measured empirical Platoon Ratios R__p__ = 1.15 on Morning EAST and 1.35 on Midday EAST; applying "
        "Morning R__p__ narrows blind Midday EAST predictions to 14.52 veh and 30.27 s). Disclosing this "
        "61.9%\u201371.8% delayed-queue discrepancy honestly establishes that point-queue surrogates with "
        "uniform arrivals provide conservative upper bounds on coordinated arterials."
    ), ce)

    add_juti_table(
        doc, 6,
        "Per-arm 4K UAV observations, MKJI 1997 widths (We), calibrated capacities, LTOR ratios, and field splits.",
        ["Approach (Lanes, We)", "MKJI S0 / Calib Sat", "LTOR Bypass", "Flow Morn / Mid", "Tau_free / W_paired", "Q_del (cc) M / Mid", "Reconciled G / R (s)"],
        [
            ["EAST (3L, 8.41 m)", "5,046 / 4,897 veh/h", "14%", "2,091 / 1,689", "5.50 s / 11.4\u201313.7 s", "8.78 (3.79) / 6.89 (4.36)", "41.32 / 73.78"],
            ["WEST (3L, 8.99 m)", "5,394 / 5,235 veh/h", "0%", "635 / 589", "5.14 s / 30.3\u201312.5 s", "9.59 (7.20) / 5.43 (4.76)", "30.62 / 84.48"],
            ["NORTH (2L, 6.23 m)", "3,738 / 3,628 veh/h", "77%", "913 / 772", "Short FOV", "1.58* / 1.62* (vis)", "15.88 / 99.22"],
            ["SOUTH (2L, 6.35 m)", "3,810 / 3,698 veh/h", "0%", "172 / 170", "Short FOV", "2.19* / 2.87* (vis)", "11.28 / 103.82"],
            ["**Summary (F_calib=0.613)**", "**Morning Fit 0.45%**", "**51.1% C / 46.8% M**", "**3,812 / 3,220**", "**2.1% Heavy Veh**", "**L = 16.0 s/cyc**", "**C = 115.1 s**"],
        ],
        [1680, 1540, 880, 1180, 1460, 1600, 1260],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_table(
        doc, 7,
        "Cross-session calibration (Morning fit, F_calib = 0.613) and blind Midday test against Q_delayed and W_paired (50 seeds).",
        ["Session & Approach (Role)", "Dense Sat Obs / Sim", "Field Q_del (Closed-Cyc)", "Sim Q_unif / FOV / Rp", "Field W_paired (N)", "Sim W_unif / Platoon Rp", "Session Platoon Rp"],
        [
            ["Morning 11:00 \u2014 EAST (Calib)", "4,922 / 4,897 veh/h", "8.78 (3.79)", "17.79 / 14.70 / 16.48", "11.37 s (n=81)", "30.40 s / 27.47 s", "1.15 (fav. green wave)"],
            ["Morning 11:00 \u2014 WEST (Calib)", "5,214 / 5,235 veh/h", "9.59 (7.20)", "7.56 / 7.56 / 7.19", "30.27 s (n=12)", "42.61 s / 41.70 s", "1.41 (burst arrival)"],
            ["Midday 12:00 \u2014 EAST (Blind)", "4,007 / 4,897 veh/h", "6.89 (4.36)", "16.24 / 14.04 / 14.52", "13.68 s (n=73)", "34.16 s / 30.27 s", "1.35 (fav. green wave)"],
            ["**Midday 12:00 \u2014 WEST (Blind)**", "4,894 / 5,235 veh/h", "5.43 (4.76)", "**5.86 (7.9% Err)** / 4.85", "12.51 s (n=13)", "34.34 s / 30.76 s", "1.53 (fav. green wave)"],
            ["**Cross-Session Summary**", "**Blind Sat MAPE 14.6%**", "**Reverse Sat 12.4%**", "**Unif Q_del MAPE 61.9/71.8%**", "**FOV+Rp 56.4%**", "**Platoon Wave Confirmed**", "**Unbiased Zero-Leakage**"],
        ],
        [1850, 1400, 1280, 1480, 1200, 1340, 1050],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 4, FIG_DIR / "fig4_calibration_and_holdout.png",
        "Cross-session calibration and blind Midday test (L = 16.0 s, 50 seeds): (a) MKJI point-queue validation "
        "strictly against delayed standing queues Q_delayed (7.9% blind Midday WEST error); (b) independent "
        "paired Line-A to Line-B trajectory delays W_paired demonstrating green-wave platooning on EAST.",
        width_in=6.60
    )

    add_h2(doc, "4.2. Dual-Objective Out-of-Sample Benchmarks and Leakage-Free Grid")
    add_body_p(doc, (
        "Table 8, Fig. 5, and Fig. 6 synthesize both experimental objectives across N = 50 paired runs evaluated on "
        "100 unseen test seeds under unified horizon T = 275 s (\u0394t = 0.5 s) and R = 5 CRN. On the primary "
        "equity objective J__eq__, three clear conclusions emerge. First, EVERY continuous optimizer (PSO, Hybrid "
        "PSO\u2013ABC, DE, ABC) cuts network cost drastically versus deployed field timing (Easy \u221225.4% vs. "
        "51.51 s; Medium \u221225.8% vs. 56.62 s; Hard \u221233.9% vs. 88.24 s) and Static 25 s schedules "
        "(96.76\u2013146.94 s). Second, canonical PSO (38.16 \u00b1 1.65 s Easy; 58.37 \u00b1 0.67 s Hard), DE "
        "(42.01 \u00b1 1.68 s Medium), ABC (39.57\u201358.75 s), and Hybrid PSO\u2013ABC (38.51, 42.56, 58.45 s) "
        "converge within ~0.8\u20132.1 s of the leakage-free Val\u2192Test brute-force grid winners (37.58 s "
        "[10, 24, 10, 11]; 40.43 s [10, 32, 10, 12]; 57.57 s [10, 50, 10, 19]) while beating Random Search "
        "(46.99\u201374.17 s) and GA (42.12\u201359.90 s). Third, under baseline G__min__ = 10.0 s and L = 16.0 s, "
        "analytical Webster achieves 38.65 s (Easy), **41.91 s (best Medium OOS)**, and 58.30 s (Hard), matching "
        "swarm mean quality within \u00b10.79 s."
    ), ce)

    add_body_p(doc, (
        "Testing single-objective Mean Delay (W__avg__, Table 8 bottom and Fig. 6b) cleanly isolates WHY analytical "
        "versus metaheuristic timing diverges under active cycle constraints. Under uncongested Easy demand "
        "(Y = 0.504, C__web__ = 71.9 s), Webster (20.314 s) is statistically indistinguishable from DE (20.288 s), "
        "PSO (20.331 s), ABC (20.366 s), and Hybrid PSO\u2013ABC (20.378 s; k = 5 Friedman p = 0.5687 ns). Under "
        "Medium load (Y = 0.593, C__web__ = 81.5 s), **analytical Webster (20.996 s) significantly beats every "
        "metaheuristic** (21.205\u201321.505 s; Hybrid vs. Webster HL = +0.196 s, p__Holm__ < 0.0001) because "
        "unconstrained Webster solves its exact continuous target without stochastic noise. Under Hard surge "
        "(Y = 0.801), however, Webster's raw 145.16 s cycle breaches C \u2264 120.0 s and must clamp to 117.5 s "
        "(W__avg__ = 29.969 s); **continuous swarm search genuinely beats clamped Webster on its own metric**, "
        "with ABC reaching **29.510 \u00b1 0.284 s**, PSO 29.726 s, and Hybrid 29.748 s via balanced ~109 s cycles "
        "(40/50 seeds won, HL = \u22120.450 to \u22120.466 s, p__Holm__ < 0.0001)."
    ), ce)

    add_juti_table(
        doc, 8,
        "Unified 100-seed out-of-sample (OOS) benchmarks across Equity-Delay J_eq (top) and Mean-Delay W_avg (bottom) (N = 50 runs, R = 5 CRN).",
        ["Level", "Method (Objective Mode)", "Train Mean \u00b1 SD", "OOS Mean \u00b1 SD", "OOS Med (IQR)", "OOS W_avg / W_max", "Cycle C (s)", "Time (s)"],
        [
            ["Easy", "Real Existing / Static 25 s (J_eq)", "51.80 / 93.81", "51.51 / 96.76", "51.51 / 96.76", "27.45 / 48.12", "115.1 / 116", "0.01"],
            ["Easy", "Webster Optimal (C=71.9 s)", "37.54 \u00b1 2.07", "38.65 \u00b1 0.00", "38.65 (0.00)", "20.31 / 36.66", "71.9", "0.01"],
            ["Easy", "Val\u2192Test Grid [10, 24, 10, 11]", "36.45 (Val50)", "37.58 \u00b1 5.89*", "36.28 (5.28)", "20.76 / 33.64", "71.0", "25k eval*"],
            ["Easy", "RandomSearch / GA (SBX)", "45.36 / 39.54", "46.99 / 42.12", "46.47 / 40.00", "25.09 / 21.82", "97.5 / 90.9", "5.37 / 4.69"],
            ["Easy", "**PSO** / ABC / DE (J_eq)", "34.7 / 37.1 / 35.8", "**38.16** / 39.57 / 39.25", "**37.75** / 39.25 / 38.40", "20.77 / 34.78", "74.5 / 81.5", "6.63"],
            ["Easy", "Hybrid PSO\u2013ABC (J_eq)", "34.97 \u00b1 2.35", "38.51 \u00b1 2.99", "37.74 (0.78)", "20.91 / 35.21", "75.3", "4.88"],
            ["Med", "Real Existing / **Webster Optimal**", "58.59 / 42.16", "56.62 / **41.91**", "56.62 / **41.91**", "**21.00 / 41.83**", "115.1 / 81.5", "0.01"],
            ["Med", "Val\u2192Test Grid [10, 32, 10, 12]", "39.59 (Val50)", "40.43 \u00b1 5.59*", "39.67 (5.43)", "21.56 / 37.75", "80.0", "25k eval*"],
            ["Med", "PSO / ABC / **DE** / GA (J_eq)", "40.5 / 41.4 / 39.9 / 42.8", "42.79 / 43.00 / **42.01** / 44.52", "41.39 / 42.60 / 41.53", "22.29 / 22.15 / 22.05", "87.3 / 85.3", "5.06\u20136.19"],
            ["Med", "Hybrid / NoScout / NoBee (J_eq)", "39.98 / 39.98 / 40.50", "42.56 / 42.56 / 42.79", "41.46 / 41.46 / 41.39", "22.18 / 40.76", "86.4 / 87.3", "4.99"],
            ["Hard", "Real Existing / Clamped Webster", "88.45 / 58.63", "88.24 / **58.30**", "88.24 / 58.30", "29.97 / 56.66", "115.1 / 117.5", "0.01"],
            ["Hard", "Val\u2192Test Grid [10, 50, 10, 19]", "57.53 (Val50)", "57.57 \u00b1 8.24*", "56.46 (9.49)", "30.38 / 54.38", "105.0", "25k eval*"],
            ["Hard", "RandomSearch / GA (J_eq)", "73.49 / 57.46", "74.17 / 59.90", "73.65 / 58.67", "42.02 / 32.49", "109.0 / 101.8", "6.74 / 5.08"],
            ["Hard", "**PSO** / ABC / DE (J_eq)", "55.3 / 56.2 / 56.0", "**58.37** / 58.75 / 58.80", "**58.27** / 58.37 / 58.55", "30.81 / 55.14", "106.1 / 104.3", "7.62"],
            ["Hard", "Hybrid / NoScout / NoBee (J_eq)", "55.37 / 55.37 / 55.26", "58.45 / 58.45 / 58.37", "58.28 / 58.28 / 58.27", "30.79 / 55.33", "107.1 / 106.1", "4.92"],
            ["W_avg", "Easy: Webster / DE / PSO / Hyb", "\u2014", "20.31 / **20.29** / 20.33 / 20.38", "20.31 / 20.21 / 20.21", "W_max ~36.7\u201342", "71.9 / 83.2\u201384.9", "5\u20137s"],
            ["W_avg", "Med: **Webster** / DE / Hyb / PSO", "\u2014", "**21.00** / 21.21 / 21.28 / 21.40", "**21.00** / 21.18 / 21.17", "Webster sig. best", "81.5 / 93.4\u201394.3", "5\u20137s"],
            ["W_avg", "Hard: Clamp Web / **ABC** / PSO / Hyb", "\u2014", "29.97 / **29.51** / 29.73 / 29.75", "29.97 / **29.42** / 29.41", "Swarm beats Web (sig.)", "117.5 / 108.8\u2013109.2", "5\u20137s"],
        ],
        [620, 2000, 1280, 1460, 1340, 1240, 960, 700],
        ["center", "left", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 5, FIG_DIR / "fig5_convergence_all_levels.png",
        "Unified CRN (R = 5 replications/eval, 600 candidates) convergence curves (mean +/- 1 SD across 50 runs) "
        "on (a) Easy, (b) Medium, and (c) Hard regimes relative to analytical Webster.",
        width_in=6.60
    )

    add_h2(doc, "4.3. Friedman Ranks, TOST Equivalence, Unconfounded Ablations, and R = 5 CRN Stabilization")
    add_body_p(doc, (
        "Fig. 5 displays training convergence across the 600-candidate budget: PSO and Hybrid PSO\u2013ABC descend "
        "most rapidly in early evaluations via Clerc\u2013Kennedy momentum, whereas GA converges slower with wider "
        "spread. Crucially, the k = 5 Friedman omnibus tests (excluding RandomSearch) and Holm-Wilcoxon + TOST "
        "table (Table 9) decisively prove an **honest null result for Hybrid PSO\u2013ABC**. On Easy J__eq__ "
        "(\u03c7\u00b2__F__ = 71.23, p = 1.25 \u00d7 10\u207b\u00b9\u2074), PSO ranks best (1.86 vs. Hybrid 2.27, "
        "p__Holm__ = 0.219 ns); on Medium (\u03c7\u00b2__F__ = 27.95, p = 1.28 \u00d7 10\u207b\u2075), Hybrid (2.45) "
        "and PSO (2.51) tie mathematically (HL = 0.000 s, W/T/L = 22/6/22, p__Holm__ = 0.949 ns); on Hard "
        "(\u03c7\u00b2__F__ = 26.95, p = 2.04 \u00d7 10\u207b\u2075), **canonical PSO outperforms Hybrid PSO\u2013ABC** "
        "(rank 2.19 vs. 2.76, W/T/L = 16/4/30, HL = +0.054 s in PSO's favor, p__Holm__ = 0.044*)."
    ), ce)

    add_juti_figure(
        doc, 6, FIG_DIR / "fig6_boxplot_complexities.png",
        "100-seed out-of-sample distributions (N = 50 runs) across (a) primary J_eq vs. Webster and leakage-free "
        "Val->Test grid, and (b) single-objective W_avg demonstrating clamped Webster inferiority under Hard surge.",
        width_in=6.60
    )

    add_body_p(doc, (
        "Applying Wilcoxon TOST equivalence bounds (\u0394__eq__ = \u00b11.0 s [[cite:38]], Table 9) establishes "
        "**strict statistical equivalence** rather than merely failing to reject the null: Hybrid PSO\u2013ABC "
        "and PSO are TOST-equivalent at every complexity level in both J__eq__ (p__TOST__ \u2264 0.0001) and "
        "W__avg__ (p__TOST__ < 0.0001), as are Hybrid vs. DE on Medium/Hard (p__TOST__ \u2264 0.0029) and "
        "Hybrid vs. ABC on Hard (p__TOST__ < 0.0001). Component ablations (Fig. 7a) explain why: Phase-3 "
        "NoScout produces 50/50 exact ties with Complete Hybrid (stagnation \u2265 20 never reached in \u226415 "
        "hybrid generations), while disabling Phase-2 elite bee search (NoBee, removing 114\u2013116 accepted "
        "coordinate perturbations) leaves OOS performance statistically equivalent to Complete Hybrid (Med HL = "
        "0.000 s, p__TOST__ = 0.0001; Hard HL = +0.054 s favoring NoBee/PSO, p__TOST__ < 0.0001). Conversely, "
        "upgrading from R = 1 to R = 5 CRN replications per candidate evaluation cuts 100-seed OOS J__eq__ "
        "overfitting substantially (\u22122.28 to \u22123.06 s on Medium; \u22122.18 to \u22122.23 s on Hard) while "
        "slashing Hard PSO/Hybrid run-to-run SD by 76%\u201379% (3.66 \u2192 0.78 s; 3.58 \u2192 0.85 s)."
    ), ce)

    add_juti_table(
        doc, 9,
        "Friedman (k = 5 excl. Random), Holm-corrected Wilcoxon (family m), and Wilcoxon TOST (+/-1.0 s) across N = 50 runs (bold p_Holm = sig., bold p_TOST = equiv.).",
        ["Level / Mode: Pair (Family m)", "W / T / L (M1)", "HL Shift [95% CI]", "p_Holm", "Paired d_z", "BF Var p", "p_TOST (1.0 s)", "Stat. Inference"],
        [
            ["Easy J_eq: Hybrid vs. PSO (m=6)", "14 / 13 / 23", "+0.023 [-0.002, +0.123]", "0.2189 (ns)", "+0.103", "0.443", "**<0.0001**", "Equivalent (ns)"],
            ["Easy J_eq: Hybrid vs. ABC (m=6)", "40 / 0 / 10", "-1.230 [-1.857, -0.721]", "**<0.0001**", "-0.344", "0.377", "0.824", "Hybrid > ABC"],
            ["Easy J_eq: Hybrid vs. DE / GA (m=6)", "33/1/16 | 42/1/7", "-0.526 | -3.248", "**0.0024** | **0.0**", "-0.18 | -0.62", "0.40 | 0.00", "**0.0177** | 0.998", "Hyb > DE (Equiv), GA"],
            ["Easy J_eq: Hybrid vs. Webster (m=3)", "42 / 0 / 8", "-0.787 [-0.952, -0.510]", "**0.0002**", "-0.045", "0.014", "**0.0058**", "Hyb > Web (Within 1s)"],
            ["Med J_eq: Hybrid vs. PSO (m=6)", "22 / 6 / 22", "+0.000 [-0.130, +0.123]", "0.9488 (ns)", "-0.077", "0.662", "**0.0001**", "Exact Parity (Equiv)"],
            ["Med J_eq: Hybrid vs. ABC / DE (m=6)", "34/0/16 | 32/0/18", "-0.757 | -0.133", "0.128 | 0.798", "-0.14 | +0.17", "0.53 | 0.10", "0.213 | **0.0029**", "Hyb \u2248 DE (Equiv)"],
            ["Med J_eq: Hybrid vs. Webster (m=3)", "28 / 0 / 22", "+0.035 [-0.477, +0.542]", "1.0000 (ns)", "+0.240", "0.000", "**0.0028**", "Equivalent to Web"],
            ["Med J_eq: NoScout / NoBee (m=2)", "0/50/0 | 22/6/22", "0.000 | 0.000", "1.000 | 1.000", "0.00 | -0.08", "1.00 | 0.66", "**0.0** | **0.0001**", "Zero Ablation Effect"],
            ["Hard J_eq: Hybrid vs. PSO (m=6)", "16 / 4 / 30", "+0.054 [+0.006, +0.129]", "**0.0441** (PSO)", "+0.232", "0.551", "**<0.0001**", "PSO Edges & Equiv"],
            ["Hard J_eq: Hybrid vs. ABC / DE (m=6)", "27/0/23 | 32/0/18", "-0.096 | -0.202", "0.241 | **0.009**", "-0.20 | -0.40", "0.30 | 0.18", "**<0.0001**", "Equiv Across Solvers"],
            ["Hard J_eq: Hybrid vs. Webster (m=3)", "26 / 0 / 24", "+0.039 [-0.082, +0.173]", "1.0000 (ns)", "+0.199", "0.000", "**<0.0001**", "Equiv on Baseline"],
            ["Hard J_eq: Hybrid vs. RealEx (m=3)", "50 / 0 / 0", "-29.908 [-30.03, -29.77]", "**<0.0001**", "**-38.25**", "0.000", "1.000", "-33.9% Field Cut"],
            ["Hard J_eq: NoScout / NoBee (m=2)", "0/50/0 | 16/4/30", "0.000 | +0.054", "1.000 | **0.044**", "0.00 | +0.23", "1.00 | 0.55", "**<0.0001**", "NoBee Matches/Beats"],
            ["W_avg Med: Hybrid vs. Webster (m=3)", "12 / 0 / 38", "+0.196 [+0.111, +0.328]", "**<0.0001** (Web)", "+0.440", "0.000", "**<0.0001**", "Webster Beats Hyb"],
            ["**W_avg Hard: Hybrid vs. Webster (m=3)**", "**40 / 0 / 10**", "**-0.450 [-0.573, -0.283]**", "**<0.0001** (Hyb)", "**-0.441**", "0.000", "**<0.0001**", "Swarm Beats Clamped Web"],
            ["**W_avg Hard: PSO vs. Webster (m=3)**", "**40 / 0 / 10**", "**-0.466 [-0.587, -0.312]**", "**<0.0001** (PSO)", "**-0.483**", "0.000", "**<0.0001**", "PSO Beats Clamped Web"],
        ],
        [2040, 960, 1580, 1020, 760, 720, 880, 1640],
        ["left", "center", "center", "center", "center", "center", "center", "left"]
    )

    add_h2(doc, "4.4. Multi-Parameter Sensitivity and Engineering Re-Timing Analysis")
    add_body_p(doc, (
        "All 36 parametric sensitivity sweeps (10 paired runs \u00d7 50 OOS seeds each = 1,440 optimizer runs, "
        "Table 10 and Fig. 7b) isolate the physical regimes that favor swarm timing over Webster. Crucially, "
        "fixing the optimizer bound bug confirms genuine sensitivity to active minimum green bounds: lowering "
        "G__min__ from 10.0 to 7.0 s enables metaheuristics to compress Hard J__eq__ from 58.23 to 53.53\u2013"
        "53.61 s (vs. Webster 58.94 s) and Medium from 42.13 to 36.10 s, because optimal SOUTH/NORTH splits "
        "genuinely lie on G__min__. Conversely, raising pedestrian clearance to G__min__ = 15.0 s on Hard causes "
        "clamped Webster's cycle projection to break down violently (J__eq__ surging to **107.36 s**), while PSO "
        "and Hybrid hold **69.80\u201370.05 s (\u221237.6 s failure rescue)**. Across capacity perturbations "
        "(sat_scale \u2208 [0.80\u00d7, 1.25\u00d7], conservatively bracketing CV and side-friction errors) and "
        "lost-time sweeps (L \u2208 [12, 24] s), analytical Webster holds slight advantage at moderate loads unless "
        "L \u2265 24 s (Medium Webster 50.25 vs. Hybrid 47.35 s) or peak constraints activate on Hard."
    ), ce)

    add_juti_figure(
        doc, 7, FIG_DIR / "fig7_ablation_and_sensitivity.png",
        "Ablations and active-bound sensitivity: (a) R = 5 vs. R = 1 CRN overfitting suppression and "
        "TOST-equivalent NoScout/NoBee ablations; (b) G_min sweep (7 to 15 s) with active optimizer bounds "
        "showing Hard Webster surge (107.36 s) vs. stable PSO/Hybrid (69.8-70.1 s) at G_min = 15.0 s.",
        width_in=6.60
    )

    add_juti_table(
        doc, 10,
        "Multi-parameter sensitivity audit (36 sweeps x 10 paired runs x 50 OOS seeds; active G_min/sat_scale/L bounds).",
        ["Sweep Parameter", "Tested Value", "Regime", "Webster OOS", "PSO OOS", "ABC OOS", "Hybrid OOS", "Key Insight"],
        [
            ["G_min_sec", "7.0 / 10.0 / 12.0 s", "Hard", "58.9 / 57.7 / 61.1", "53.5 / 58.2 / 61.8", "54.2 / 58.3 / 62.1", "53.6 / 58.2 / 61.6", "True lower bound active at 7s"],
            ["**G_min_sec**", "**15.0 s (Pedestrian)**", "Med / **Hard**", "50.31 / **107.36**", "49.60 / **70.05**", "50.44 / 70.48", "49.83 / **69.80**", "Swarm rescues Web failure (-37.6 s)"],
            ["alpha_eq", "0.0 / 0.25 / 1.0", "Hard", "29.7 / 43.7 / 85.7", "30.0 / 44.3 / 85.0", "29.4 / 44.0 / 85.3", "30.5 / 44.2 / 85.2", "Parity holds across equity weights"],
            ["legacy W+2Q", "alpha_Q = 2.0", "Med / Hard", "64.49 / 114.13", "66.98 / 115.39", "66.54 / 113.04", "66.03 / 115.56", "Little's Law collinearity verified"],
            ["sat_scale", "0.80x / 1.00x / 1.25x", "Med", "54.3 / 41.5 / 35.1", "53.2 / 42.1 / 34.3", "53.3 / 41.8 / 36.0", "53.0 / 43.2 / 34.3", "Swarm beats Web at 0.80x & 1.25x"],
            ["sat_scale", "0.80x / 1.15x / 1.25x", "Hard", "83.6 / 49.8 / 43.8", "84.6 / 48.2 / 43.9", "84.8 / 47.9 / 43.1", "84.5 / 49.5 / 43.1", "Qualitative findings robust to CV error"],
            ["lost_time_L", "12 / 16 / 20 / 24 s", "Med", "37.8 / 41.5 / 44.3 / 50.3", "38.9 / 42.1 / 45.5 / 48.6", "37.7 / 41.8 / 45.0 / 49.2", "37.2 / 43.2 / 44.6 / **47.4**", "Swarm beats Web when L = 24 s"],
        ],
        [1140, 1480, 800, 1280, 1140, 1140, 1160, 1460],
        ["left", "center", "center", "center", "center", "center", "center", "left"]
    )

    add_body_p(doc, (
        "Table 11 and Fig. 8 convert Hard stress results into operational engineering guidelines. Against the "
        "deployed 115.1 s field controller (OOS mean wait W__avg__ = 51.78 s, worst-arm W__max__ = 72.92 s, "
        "J__eq__ = 88.24 s), both clamped Webster (C = 117.5 s, W__avg__ = 29.97 s) and metaheuristics under "
        "J__eq__ mode (Hybrid C = 107.1 s, PSO C = 106.1 s, ABC C = 104.3 s) reduce total intersection delay "
        "by ~40.5%\u201342.1%, while compressing minor-leg red wait spans (Fig. 8b) and holding W__max__ lower "
        "than Webster (54.89\u201355.33 s vs. 56.66 s). When minimizing W__avg__ directly, **ABC (C = 109.2 s, "
        "[10.00, 56.20, 10.00, 17.02] s)** lowers mean delay to **29.51 s (\u221243.0% vs. field)**, beating clamped "
        "Webster's 29.97 s statistically. Practically, engineers can deploy analytical Webster timing for light "
        "unconstrained daytime traffic (Easy/Medium), and switch to swarm optimization (canonical PSO or ABC "
        "with R \u2265 5 CRN) whenever cycle caps or high pedestrian G__min__ bounds force Webster clamping."
    ), ce)

    add_juti_table(
        doc, 11,
        "Operational engineering timing comparison under Hard 1.35x stress (C <= 120 s, L = 16.0 s, 100-seed OOS).",
        ["Approach / Delay Metric", "Real Existing (115.1 s)", "Clamp Webster (117.5 s)", "PSO [J_eq] (106.1 s)", "Hybrid [J_eq] (107.1 s)", "ABC [W_avg] (109.2 s)"],
        [
            ["EAST (3L) Green / Non-Green", "41.32 / 73.78 s", "60.00 / 57.50 s", "51.01 / 55.11 s", "51.72 / 55.35 s", "56.20 / **53.03 s**"],
            ["WEST (3L) Green / Non-Green", "30.62 / 84.48 s", "21.30 / 96.20 s", "19.10 / **87.02 s**", "19.36 / 87.71 s", "17.02 / 92.21 s"],
            ["NORTH (2L) Green / Non-Green", "15.88 / 99.22 s", "10.20 / 107.30 s", "10.00 / **96.12 s**", "10.00 / 97.07 s", "10.00 / 99.23 s"],
            ["SOUTH (2L) Green / Non-Green", "11.28 / 103.82 s", "10.00 / 107.50 s", "10.00 / **96.12 s**", "10.00 / 97.07 s", "10.00 / 99.23 s"],
            ["**OOS W_avg (s/veh)**", "51.78 s", "29.97 s (\u221242.1%)", "30.81 s (\u221240.5%)", "30.79 s (\u221240.5%)", "**29.51 s (\u221243.0%)**"],
            ["**OOS Worst W_max (s/veh)**", "72.92 s", "56.66 s (\u221222.3%)", "**55.14 s (\u221224.4%)**", "55.33 s (\u221224.1%)", "64.82 s (W_avg only)"],
        ],
        [2000, 1520, 1520, 1520, 1520, 1520],
        ["left", "center", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 8, FIG_DIR / "fig8_domain_impact_and_red_time.png",
        "Operational impact over 100 unseen test seeds: (a) mean intersection delay W_avg across Easy, Medium, "
        "and Hard regimes relative to deployed 115.1 s timing; (b) per-approach non-green wait span (red + 4.0 s "
        "intergreen) under Hard surge showing compressed balanced wait relative to field and clamped Webster plans.",
        width_in=6.60
    )

    add_h2(doc, "4.5. Limitations and Threats to Validity")
    add_body_p(doc, (
        "Six methodological limitations require explicit disclosure. First, field sampling covers 11 min 33 s of "
        "daytime recording at a single junction; our Hard regime is a parametric 1.35\u00d7 multiplier preserving "
        "daytime proportions rather than measured evening video (which could reverse arterial asymmetry). Second, "
        "field wave gaps spanned 111.29\u2013116.44 s across eight transitions and municipal Dishub timing logs "
        "were unavailable, leaving open possible minor semi-actuation around the ~115.1 s baseline. Third, CV "
        "annotations across all three tiers reflect a single human annotator without multi-rater agreement scoring, "
        "and dense static RHK motorcycle clusters exhibit \u221216.4% OOS frame bias (though verified moving recall "
        "93.8% caps downstream PCU shifts to \u22122.07%). Fourth, uniform Poisson arrivals over-predict standing "
        "delayed queues on coordinated upstream EAST arterials (61.9%\u201371.8% pooled MAPE) because upstream "
        "platoons (R__p__ = 1.15\u20131.53) and 44 m FOV clipping were present in field footage, whereas blind "
        "Midday WEST prediction succeeded within 7.92%. Fifth, vertical FOV edges censored NORTH/SOUTH queues. "
        "Sixth, our discrete-time point-queue simulator has not yet been cross-validated inside microscopic "
        "car-following suites such as SUMO [[cite:13]]."
    ), ce)

    # ==========================================================================
    # 5. CONCLUSION
    # ==========================================================================
    add_h1(doc, "5. Conclusion")
    add_body_p(doc, (
        "This study constructed a reproducible pipeline spanning 4K nadir UAV traffic monitoring, three-tier "
        "computer vision auditing, per-arm MKJI 1997 point-queue calibration (L = 16.0 s physical lost time, "
        "Morning-fitted F__calib__ = 0.613), and 3,470 unified out-of-sample optimization runs across J__eq__ "
        "and Webster-aligned W__avg__ objectives. Three-tier manual verification established 0.981 OOS four-wheeler "
        "F1 (Unseen-12) and 95.0% pooled four-arm moving stop-line crossing recall (57/60) with only "
        "1.08%\u20131.55% ByteTrack interpolation gaps, while blind Morning\u2192Midday validation yielded 14.60% "
        "saturation-flow MAPE and 7.92% blind WEST delayed-queue accuracy while transparently diagnosing green-wave "
        "platooning (R__p__ = 1.15\u20131.53) on coordinated EAST arrivals."
    ), ce)
    add_body_p(doc, (
        "Paired 100-seed out-of-sample tests paired with Wilcoxon TOST (\u00b11.0 s equivalence margin) support "
        "three clear scientific conclusions. First, once Clerc\u2013Kennedy coefficients (w = 0.7298, c = 1.49618), "
        "time resolution (275 s, \u0394t = 0.5 s), and CRN budgets (R = 5) are properly matched, **Hybrid "
        "PSO\u2013ABC does not outperform canonical PSO or DE**, exhibiting statistical TOST equivalence across "
        "all three regimes (p__TOST__ \u2264 0.0001) and zero benefit from Phase-2 bee nudges or Phase-3 scout "
        "resets. Second, variance suppression and out-of-sample generalization stem from R = 5 CRN evaluation "
        "(\u22122.18 to \u22123.06 s OOS improvement and ~78% SD reduction vs. R = 1), not hybridization. Third, "
        "under uncongested daytime regimes analytical Webster timing matches or outperforms metaheuristics "
        "(beating all solvers on Medium W__avg__, 21.00 s vs. 21.21\u201321.51 s, p__Holm__ < 0.0001), whereas "
        "under active constraints (Hard cycle cap C \u2264 120 s or pedestrian G__min__ = 15.0 s), swarm optimizers "
        "cut field delays by up to 43.0% (ABC 29.51 s vs. 51.78 s) and outperform clamped Webster statistically "
        "(p__Holm__ < 0.0001). Future work will incorporate multi-session evening UAV footage, SUMO car-following "
        "cross-validation, and platoon-modulated arrival streams."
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
        "validation audits, blind calibration reports, 3,470 experimental logs, leakage-free validation-to-test "
        "grid JSONs, 36-cell sensitivity sweeps, and manuscript generation scripts are publicly available in our "
        "GitHub repository: https://github.com/FarellAlva/final-traffic-light-problem-comparative. Due to storage "
        "limits (~2 GB), the raw 4K UHD UAV MP4 video is archived locally by the corresponding author."
    ), ce, indent=False, after="60")

    add_h1(doc, "Declaration of generative AI and AI-assisted technologies in the writing process")
    add_body_p(doc, (
        "During the preparation of this manuscript, the authors used generative AI-assisted tools solely to "
        "refine English academic phrasing, structure tables, and assist with plotting and XML formatting scripts. "
        "All aerial recordings, three-tier CV annotations, per-arm MKJI calibrations, metaheuristic implementations, "
        "3,470 optimization runs, nonparametric/TOST statistical tests, and scientific conclusions were independently "
        "executed and verified by the authors, who take full responsibility for the content of the publication."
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
    expected = list(range(1, 39))
    print(f"[INFO] Output DOCX saved to: {out_docx}")
    print(f"[INFO] Total inline Mendeley CSL_CITATION fields inserted: {ce.citation_field_count}")
    print(f"[INFO] Unique references cited: {len(ce.cited_set)}/38")
    print(f"[INFO] First-appearance order: {ce.first_seen_order}")
    missing = sorted(set(expected) - ce.cited_set)
    if missing:
        raise RuntimeError(f"UNCITED REFERENCES DETECTED: {missing}")
    if ce.first_seen_order != expected:
        raise RuntimeError(
            f"OUT-OF-ORDER CITATION DETECTED!\n  Expected: {expected}\n  Actual:   {ce.first_seen_order}"
        )
    print("[SUCCESS] ALL 38/38 verified DOI references cited in strict ascending order [1]..[38]!")


if __name__ == "__main__":
    main()
