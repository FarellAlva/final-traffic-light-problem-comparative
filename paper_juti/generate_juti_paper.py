"""
generate_juti_paper.py
Generates the publication-ready JUTI (Jurnal Ilmiah Teknologi Informasi, ITS) journal manuscript (v8)
in English, cloned from the official JUTI template with:
  - Exact JUTI A4 layout, headers/footers, JUTI banner logo, clickable green ORCID badges
  - Three authors: Farell Alvaro Theriono (*), Mickhael Niklas, Handri Santoso (Universitas Pradita)
  - 100% Native Mendeley Word XML inline citations (ADDIN CSL_CITATION {...})
  - 100% Native Mendeley Word XML bibliography block (ADDIN Mendeley Bibliography CSL_BIBLIOGRAPHY)
  - Preserved docProps/custom.xml Mendeley document metadata (IEEE style)
  - 39 verified references (37 CrossRef/DataCite DOIs + 2 primary manuals MKJI 1997 & Webster 1958) in order [1]..[39]
  - Streamlined 6 English 300-DPI figures, 7 JUTI booktabs tables, 12 native OMML equations (incl. Webster-1D, Nelder-Mead, α_eq sweep & 1,800s steady-state)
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
OUT_DOCX = BASE / "paper_juti" / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v9.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
XML_NS = "http://www.w3.org/XML/1998/namespace"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

PAPER_TITLE = (
    "Comparative evaluation of analytical Webster timing, bio-inspired metaheuristics, "
    "and Hybrid PSO\u2013ABC for mixed-traffic signal control using UAV video"
)

KEYWORDS = [
    "Artificial Bee Colony",
    "Comparative Optimization",
    "Equivalence Testing",
    "Mixed Traffic",
    "Nelder\u2013Mead",
    "Particle Swarm Optimization",
    "Steady-State",
    "Traffic Signal Control",
    "UAV Monitoring",
    "Webster Timing",
]

ABSTRACT_TEXT = (
    "Pretimed signals at motorcycle-dense Indonesian intersections are often tuned with metaheuristics "
    "compared against weak analytical baselines and evaluated over short horizons. We calibrate an MKJI "
    "1997 point-queue simulator from 4K nadir unmanned aerial vehicle (UAV) video (Morning and Midday "
    "sessions; unseen four-wheeler F1 = 0.981) and benchmark analytical Webster timing, a 1-D cycle-searched "
    "Webster (Webster-1D), Nelder\u2013Mead, PSO, ABC, DE, GA, and a matched-coefficient Hybrid PSO\u2013ABC "
    "over 100 unseen test seeds. Held-out Midday validation shows 1.8% eastbound and 15.6% westbound "
    "saturation error and 34.4% delayed-queue error, so all gains are simulator-internal. Three findings "
    "emerge. First, Hybrid PSO\u2013ABC is equivalent to PSO and DE within \u00b15% across 275 s windows "
    "(p < 0.001) and expanded 600-eval 1,800 s runs (p = 0.0028), while trailing PSO under "
    "generation-starved 240-eval 1,800 s budgets. Second, Webster-1D matches a 25,250-eval 4-D grid on "
    "observed loads (33.84 vs. 33.85 s Easy; 37.48 vs. 37.38 s Medium) and eliminates the swarm lead under "
    "synthetic 1.35\u00d7 stress. Third, 4-D free splits increasingly lower worst-arm wait as equity weight "
    "grows, whereas 275 s-optimized plans degrade at 1,800 s steady state\u2014where Webster-1D leads and "
    "lowers field equity-delay by 26.9%\u201373.0%."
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
            pPr.append(w_el("spacing", after="24", line="232", lineRule="auto"))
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
        pPr_end = w_el("pPr")
        pPr_end.append(w_el("spacing", after="0", line="20", lineRule="exact"))
        p_end.append(pPr_end)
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


TOKEN_RE = re.compile(r"(\[\[cite:[0-9,\s]+\]\]|\*\*(?:(?!\*\*).)+\*\*|\^\^[^^]+\^\^|__[^_]+__|\*[^*]+\*)")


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
    pPr.append(w_el("spacing", before="120", after="45", line="264", lineRule="auto"))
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
    pPr.append(w_el("spacing", before="80", after="45", line="240", lineRule="auto"))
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
    cm.append(w_el("top", w="34", type="dxa"))
    cm.append(w_el("left", w="65", type="dxa"))
    cm.append(w_el("bottom", w="34", type="dxa"))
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
            for bm in re.finditer(r"\*\*(.+?)\*\*", raw):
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
    spPr.append(w_el("spacing", after="30", line="100", lineRule="auto"))
    sp.append(spPr)
    append_to_body(doc, sp)


def add_juti_figure(doc, fig_num, img_path, caption_text, width_in=6.55):
    """Adds centered figure + JUTI bold-label caption below."""
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(3)
    p_img.paragraph_format.space_after = Pt(2)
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
    pPr.append(w_el("spacing", after="95", line="230", lineRule="auto"))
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
        "Fixed-time municipal traffic controllers along asymmetric urban corridors routinely accumulate severe "
        "standing queues on dominant arterials while imposing long red spans on minor approaches. Consequently, "
        "bio-inspired metaheuristics\u2014including swarm intelligence and evolutionary algorithms\u2014have been "
        "widely explored as derivative-free solvers for pretimed traffic signal control (TSC) [[cite:1,2]]. "
        "In Southeast Asian cities, however, mixed streams dominated by motorcycles diverge markedly from "
        "lane-disciplined Western traffic: under the Indonesian Highway Capacity Manual (MKJI 1997) [[cite:3]], "
        "motorcycles filter beside four-wheelers into advanced waiting boxes, altering approach-width saturation "
        "flows and passenger-car-unit (PCU) equivalences, while classical analytical timing follows Webster's "
        "critical-flow cycle formula [[cite:4]]. Empirical Asian studies confirm strong local departures in base "
        "saturation flow and dynamic PCUs [[cite:5,6]], whereas analytical and fuzzy-Webster adaptations adjust "
        "fixed splits using priority rules [[cite:7,8]]. Although deep reinforcement learning (DRL) enables "
        "adaptive phase control where live loop or connected-vehicle sensors exist [[cite:9]], isolated municipal "
        "junctions without real-time telemetry still rely on offline pretimed optimization."
    ), ce)

    add_body_p(doc, (
        "Nadir unmanned aerial vehicle (UAV) video eliminates roadside perspective occlusion, capturing lane "
        "geometry, modal mix, and stop-line discharge simultaneously as demonstrated by pNEUMA and subsequent "
        "urban drone surveys [[cite:10,11,12]]. Coupled with simulators ranging from microscopic SUMO [[cite:13]] "
        "to discrete-time point-queue surrogates, aerial observations ground signal capacity directly in field "
        "data. On the optimization side, canonical Particle Swarm Optimization (PSO) with Clerc\u2013Kennedy "
        "constriction [[cite:14,15]], Artificial Bee Colony (ABC) [[cite:16,17]], Differential Evolution "
        "(DE/rand/1/bin) [[cite:18]], and real-coded Genetic Algorithms (GA) with simulated binary crossover "
        "(SBX) [[cite:19]] represent contrasting continuous search mechanics. By the No Free Lunch theorem "
        "[[cite:20]], combining two heuristics yields practical benefit only when problem multimodality or "
        "constraints exploit complementary operators rather than being equally solved by a single solver\u2014or "
        "by closed-form analytical timing."
    ), ce)

    add_body_p(doc, (
        "Rather than presuming hybrid metaheuristic superiority, this study asks a direct empirical question: "
        "on a 4-D fixed-time Indonesian intersection parameterized from 4K UAV recordings, when do metaheuristics "
        "or a matched-parameter Hybrid PSO\u2013ABC actually improve upon analytical Webster timing? We make "
        "three contributions:"
    ), ce, after="40")

    add_numbered_item(doc, "1.", (
        "We extract and audit traffic dynamics from two daytime 4K nadir UAV sessions using ORB+RANSAC "
        "stabilization, YOLO11m-OBB four-wheeler detection, background-residual motorcycle extraction, and "
        "Dual-Line conservation, reporting three-tier accuracy (including unseen frames and 60 moving crossings) "
        "and cross-session MKJI 1997 capacity and queue validation with explicit attrition disclosure."
    ), ce)
    add_numbered_item(doc, "2.", (
        "We conduct a matched-coefficient comparative study across canonical PSO, ABC, DE, GA, Hybrid PSO\u2013ABC "
        "(with active bee/scout ablations), analytical Webster timing, a 1-D cycle-searched Webster baseline "
        "(Webster-1D), 4-D Nelder\u2013Mead simplex search, and a validation-selected 4-D reference grid under "
        "both Equity-Penalized Delay (J__eq__) and Mean Delay (W__avg__), using 100 unseen test seeds, a single "
        "simulator-derived \u00b15% equivalence margin, a five-weight \u03b1__eq__ Pareto sweep with 95% CIs, "
        "and 1,800 s steady-state verification across both compressed and expanded evaluation budgets."
    ), ce)
    add_numbered_item(doc, "3.", (
        "We establish a clear empirical boundary for 4-D signal metaheuristics: Hybrid PSO\u2013ABC offers no "
        "net gain over PSO or DE on 275 s windows or 600-eval 1,800 s runs (and lags under generation-starved "
        "240-eval 1,800 s budgets); on observed daytime loads, Webster-1D matches the 4-D reference grid within "
        "0.10 s, showing the optimum lies on the proportional-split manifold; and 4-D free splits provide "
        "growing worst-arm equity gains as \u03b1__eq__ rises, while 1-D Webster leads steady-state 1,800 s control."
    ), ce)

    add_body_p(doc, (
        "Section 2 reviews related literature; Section 3 details aerial extraction, simulator calibration, and "
        "benchmark design; Section 4 analyzes validation error, comparative performance, and limitations; and "
        "Section 5 concludes. Supporting audit tables, algorithm pseudocode, and full sensitivity sweeps are "
        "provided in the companion Supplementary Material."
    ), ce)

    # ==========================================================================
    # 2. RELATED WORK
    # ==========================================================================
    add_h1(doc, "2. Related work")

    add_h2(doc, "2.1. Analytical, mixed-traffic, and swarm signal timing")
    add_body_p(doc, (
        "In Indonesian practice, pretimed signal design relies primarily on MKJI 1997 capacity adjustments "
        "[[cite:3]] paired with Webster's analytical cycle formulation [[cite:4]], which balances approach "
        "saturation ratios in closed form whenever flow stays below capacity. Recent Indonesian and South Asian "
        "field surveys show that non-lane motorcycle filtering and commercial side friction reduce realized base "
        "saturation flows relative to standard defaults [[cite:5,6]], while analytical simulation benchmarks "
        "compare Webster timing against priority-based and fuzzy-logic controllers inside SUMO [[cite:7,8,13]]. "
        "Within swarm TSC, Garcia-Nieto et al. [[cite:21]] optimized urban cycle programs with PSO in SUMO "
        "against municipal static plans and random search; Celtek et al. [[cite:22]] compared social-learning "
        "swarm control against fixed-time and actuated controllers; Fu et al. [[cite:23]] applied swarm search "
        "to a weighted delay\u2013queue\u2013stops objective without an analytical Webster baseline; and "
        "Luki\u0107 et al. [[cite:24]] combined metaheuristics with fuzzy multi-criteria ranking. Because few "
        "swarm studies benchmark directly against analytical Webster under its native mean-delay criterion on "
        "motorcycle-dense Indonesian flows, the practical threshold where metaheuristics become worthwhile "
        "remains under-characterized."
    ), ce)

    add_h2(doc, "2.2. Hybrid PSO\u2013ABC and fair comparative benchmarking")
    add_body_p(doc, (
        "Because pretimed green splits [g__N__, g__E__, g__S__, g__W__] form a continuous 4-D decision "
        "vector rather than a discrete graph tour, continuous swarm solvers avoid the discretization and "
        "pheromone-encoding overhead required by discrete heuristics such as Ant Colony Optimization (ACO). "
        "Within continuous bio-inspired computing, PSO [[cite:14,15]] and ABC [[cite:16,17]] offer "
        "theoretically complementary mechanics: PSO delivers rapid global momentum toward personal and "
        "swarm leaders but can stagnate prematurely on noisy landscapes, whereas ABC provides fine "
        "single-coordinate neighborhood exploitation and stagnation-triggered scout resets at the cost of "
        "slower initial convergence. Hybrid PSO\u2013ABC therefore represents a natural mechanistic hypothesis "
        "and has improved high-dimensional route planning [[cite:25]], microarray feature selection [[cite:26]], "
        "and cloud scheduling [[cite:27]], though transfer to smooth 4-D signal timing is not guaranteed "
        "[[cite:20]] and remains scarce. Isolating true hybridization value requires holding Clerc\u2013Kennedy "
        "coefficients (w = 0.7298, c__1__ = c__2__ = 1.49618) [[cite:15]] identical across standalone and "
        "hybrid PSO, verifying active bee and scout triggers, and benchmarking against strong continuous "
        "evolutionary comparators—DE/rand/1/bin [[cite:18]] and SBX GA [[cite:19]]—alongside direct-search "
        "Nelder\u2013Mead and analytical Webster."
    ), ce)

    add_h2(doc, "2.3. UAV traffic monitoring and oriented vehicle tracking")
    add_body_p(doc, (
        "High-altitude nadir UAV surveys such as pNEUMA [[cite:10,11,12]] enable full-intersection observation "
        "without roadside occlusion. Because rotated top-down vehicles fit axis-aligned boxes poorly, Ultralytics "
        "YOLO11 [[cite:28]] paired with oriented bounding box (OBB) formulations from DOTA [[cite:29]], aerial "
        "YOLO11 evaluations [[cite:30]], and dedicated smart-city aerial benchmarks such as UAV-OBB [[cite:31]] "
        "tighten four-wheeler localization across "
        "turning lanes. Pairing OBB detections with multi-object trackers such as ByteTrack [[cite:32]] recovers "
        "crossing trajectories, though dense tropical motorcycle clusters and roadside tree canopies can still "
        "induce recall bias and track fragmentation that must be audited quantitatively."
    ), ce)

    add_h2(doc, "2.4. Mixed-traffic cycle calibration and queuing consistency")
    add_body_p(doc, (
        "Cycle-length optimization for isolated mixed-traffic intersections [[cite:33]] and automated SUMO "
        "calibration studies [[cite:34]] underscore that empirical saturation flows, physical intergreen lost "
        "times, and left-turn slip lanes govern delay predictions. Under non-lane mixed queues [[cite:35]], "
        "comparing point-queue simulators against segment-level UAV counts N__in__(t) \u2212 N__out__(t) "
        "requires removing free-flow traverse occupancy via Little's Law [[cite:36]], matching camera "
        "field-of-view truncation, and testing calibrated constants on held-out sessions."
    ), ce)

    # ==========================================================================
    # 3. METHODOLOGY
    # ==========================================================================
    add_h1(doc, "3. Methodology")

    add_h2(doc, "3.1. 4K UAV Field Extraction, Privacy Protocol, and CV Validation")
    add_body_p(doc, (
        "Aerial footage was recorded from a hovering nadir quadcopter above a four-approach signalized "
        "intersection in Greater Jakarta marked with a central yellow box junction (3840 \u00d7 2160 px at "
        "59.94 fps, 11 min 33 s total; pipeline overview and workstation hardware in Supplementary Fig. S1 "
        "and Table S1). Operations followed local daytime visual-line-of-sight UAV regulations over a public "
        "roadway; at the stabilized 1080p scale (6 fps, calibrated GSD = 13.85 px/m \u2248 7.2 cm/px), "
        "license plates and pedestrian faces are unresolvable, and the raw MP4 file is retained locally by "
        "the corresponding author rather than redistributed publicly. Two stable segments\u2014Morning "
        "(11:00 WIB, 272 s) and Midday (12:00 WIB, 275 s)\u2014were aligned via ORB+RANSAC homography "
        "(95.5% inliers, removing wind drift up to 53.6 px). Four-wheelers were detected via DOTAv1-pretrained "
        "YOLO11m-OBB [[cite:28,29,30,31]] with 18 px centroid NMS deduplication, while motorcycles were "
        "extracted via object-masked temporal median background residuals (120\u20131,150 px\u00b2, aspect "
        "ratio \u2264 3.5), linked by dual ByteTrack [[cite:32]] across calibrated ROI gates (Fig. 1)."
    ), ce)

    add_juti_figure(
        doc, 1, FIG_DIR / "fig2_drone_roi_and_tracking.png",
        "4K UAV extraction and ROI geometry: (a) stabilized 1080p frame showing upstream gates (Line A), "
        "unoccluded stop-line gates (Line B), exits, and crosswalks; (b) YOLO11m-OBB four-wheeler (unseen "
        "F1 = 0.981) and background-residual motorcycle (unseen F1 = 0.886) trajectories.",
        width_in=6.45
    )

    add_body_p(doc, (
        "A single human annotator audited extraction accuracy across three tiers (without multi-rater "
        "inter-annotator agreement; full Dev-12 calibration in Supplementary Table S1). On 12 development "
        "frames (Dev-12, 427 GT vehicles; 240 cars + 7 heavy vehicles = 247 four-wheelers), calibrating the "
        "18 px NMS rule raised four-wheeler precision from 0.954 to 0.991 (F1 = 0.958), while static "
        "motorcycle recall inside densely packed red waiting boxes (RHK) reached 0.750. Evaluated on 12 "
        "disjoint unseen frames (Unseen-12, 424 GT; 239 cars + 8 heavy vehicles = 247 four-wheelers), the "
        "frozen rule removed 7/7 duplicate four-wheeler false positives (F1 = 0.981, MAE = 0.75 veh/frame; "
        "motorcycle F1 = 0.886). Because signal flow depends on moving stop-line crossings rather than static "
        "waiting boxes, we verified 60 live Line-B crossings across all four arms, attaining 95.0% recall "
        "(95% Wilson CI [86.3%, 98.3%]; four-wheelers 96.4%, motorcycles 93.8%) and 100.0% precision "
        "(Table 1). ByteTrack gap interpolation affected 1.08% (Morning) and 1.55% (Midday) of trajectory "
        "steps, shifting average PCU/vehicle (0.6316) by at most \u22122.07% under moving crossing recall."
    ), ce)

    add_juti_table(
        doc, 1,
        "Three-tier single-annotator computer vision validation summary (Dev-12 breakdown in Supplementary Table S1).",
        ["Audit Tier & Class", "GT", "Det / TP", "FP / FN", "Prec.", "Rec.", "F1", "MAE / Bias / 95% CI"],
        [
            ["Dev-12: 4W (240C+7HV) / Moto", "247 / 180", "231/229 | 147/135", "2/18 | 12/45", "0.991 / 0.918", "0.927 / 0.750", "0.958 / 0.826", "NMS 18 px tuned"],
            ["**Unseen-12: 4W (239C+8HV)**", "**247**", "**238 / 238**", "**0 / 9**", "**1.000**", "**0.964**", "**0.981**", "MAE 0.75 (\u22123.6%)"],
            ["Unseen-12: Moto / Pooled", "177 / **424**", "148/144 | 386/382", "4/33 | 4/42", "0.973 / **0.990**", "0.814 / **0.901**", "0.886 / **0.943**", "Pooled \u22129.0%"],
            ["**Moving Crossings (4 Arms)**", "**60**", "**57 / 57**", "**0 / 3**", "**1.000**", "**0.950**", "**0.974**", "**[86.3%, 98.3%]** Wilson"],
            ["Track Gaps & PCU Shift", "700 / 634 trk", "\u2014", "\u2014", "\u2014", "\u2014", "Gap 1.08 / 1.55%", "PCU \u22122.07% mov"],
        ],
        [2420, 920, 1480, 920, 920, 920, 960, 1060],
        ["left", "center", "center", "center", "center", "center", "center", "left"]
    )

    add_h2(doc, "3.2. MKJI 1997 Point-Queue Simulator and Analytical Webster Baseline")
    add_body_p(doc, (
        "Because roadside tree canopies obscure mid-block WEST queues while stop-line Line B is unobstructed "
        "on every arm (Fig. 1a), Dual-Line conservation N__in__(t) \u2212 N__out__(t) tracks vehicle counts "
        "on EAST (43.96 m) and WEST (38.22 m). To compare consistently against point-queue outputs, raw "
        "segment occupancy Q\u0304__IO__ is stripped of free-flow traverse occupancy using empirical "
        "10th-percentile traverse times \u03c4__free__ (5.50/5.61 s EAST; 5.14/4.25 s WEST) via (1), while "
        "paired Line-A to Line-B trajectories yield independent control delay W__paired__ via (2), stratified "
        "into main-lane (W__paired,main__) versus free slip-lane traffic to audit ByteTrack attrition:"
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
        "Dedicated continuous left-turn slip lanes are excluded from signal queues on NORTH (77.0% bypass) "
        "and EAST (pooled 25.4%; 28.5% Morning, 21.7% Midday, aligned with main-lane width W__e__ = 8.41 m), "
        "whereas SOUTH and WEST carry 0% bypass. During queue validation, simulated EAST and WEST queues are "
        "truncated to match camera FOV jam capacities (22 and 19 vehicles across 3 lanes at ~6.0 m spacing). "
        "Stop-line discharge waves establish the phase sequence EAST \u2192 WEST \u2192 NORTH \u2192 SOUTH "
        "across eight cycle intervals spanning 111.29\u2013116.44 s (median C = 115.1 s; Supplementary Fig. S2). "
        "Empirical start-up headway excess averaged 1.18 s (median 0.84 s), grounding start-up lost time "
        "l__s__ = 1.0 s. Combined with 3.0 s yellow, 1.0 s all-red clearance (r__all__ = 1.0 s), and 1.0 s "
        "yellow end-gain, physical lost time equals L = 16.0 s/cycle (4.0 s/phase), reconciling field display "
        "greens to g__real__ = [15.88, 41.32, 11.28, 30.62] s ([NORTH, EAST, SOUTH, WEST]) with non-green "
        "wait span R__d__ defined in (3):"
    ), ce)

    # Eq (3): R_d = C - g_d
    add_equation(doc, [
        om_sub([om_run("R")], [om_run("d")]),
        om_run(" = C("), om_run("x", bold=True), om_run(") \u2212 "),
        om_sub([om_run("g")], [om_run("d")]),
        om_run(",    C("), om_run("x", bold=True), om_run(") = "),
        om_sum([om_run("d \u2208 D")], [], [om_sub([om_run("g")], [om_run("d")])]),
        om_run(" + 4(y + "), om_sub([om_run("r")], [om_run("all", plain=True)]), om_run(")"),
    ], 3)

    add_body_p(doc, (
        "Per-arm MKJI 1997 capacities [[cite:3,5,6]] use measured non-LTOR widths W__e__ = {6.23, 8.41, 6.35, "
        "8.99} m (S__0,d__ = 600W__e,d__) and protected PCU equivalents (emp__MC__ = 0.20, emp__HV__ = 1.30 "
        "\u21d2 0.6316 PCU/veh on 51.1% car, 46.8% motorcycle, 2.1% heavy vehicle). Fitting the single scalar "
        "F__calib__ = 0.5800 strictly to Morning sustained discharge waves (gaps \u2264 1.8 s) produces "
        "capacities S__d__ = {0.9535, 1.2872, 0.9719, 1.3759} veh/s (3,433\u20134,953 veh/h), leaving Midday "
        "held out. Upstream Morning Line-A timestamps normalized into 10 cycle deciles (modulo C__up__ = "
        "115.1 s) drive cyclostationary arrivals A__d__(t), while stationary uniform arrivals are retained "
        "in sensitivity sweeps (Supplementary Table S5). Crucially, every simulation **prepends a discarded "
        "warm-up period of max(120.0 s, C) prior to the T = 275.0 s recording window** (\u0394t = 0.5 s; total "
        "simulated duration \u2265 395.0 s), so the full 275.0 s evaluation window (~2.4 field cycles) is "
        "recorded via (4)\u2013(5). Analytical Webster timing [[cite:4]] computes C__web__ via (6) from "
        "y__d__ = \u03bb__d__(1 \u2212 ltor__d__)/S__d__ and Y = \u2211y__d__; when C__web__ exceeds the cycle "
        "cap, **Clamped Webster** applies iterative proportional shedding across all legs above G__min__, "
        "reported alongside **Webster (No Cycle Cap, G \u2264 60 s)** which lifts the cycle cap while retaining "
        "individual green bounds [G__min__, G__max__]:"
    ), ce)

    # Eq (4): Q_d(t+dt)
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

    # Eq (5): W_avg
    add_equation(doc, [
        om_sub([om_run("W")], [om_run("avg", plain=True)]),
        om_run(" = "),
        om_frac(
            [om_sum([om_run("d")], [], [om_sum([om_run("t")], [], [om_sub([om_run("Q")], [om_run("d")]), om_run("(t)\u0394t")])])],
            [om_sub([om_run("V")], [om_run("tot", plain=True)])]
        ),
    ], 5)

    # Eq (6): C_web
    add_equation(doc, [
        om_sub([om_run("C")], [om_run("web", plain=True)]),
        om_run(" = "),
        om_frac([om_run("1.5L + 5", plain=True)], [om_run("1 \u2212 Y", plain=True)]),
    ], 6)

    add_h2(doc, "3.3. Dual-Objective Formulations and Demand Regimes")
    add_body_p(doc, (
        "Because summing mean delay and queue mixes units and exhibits collinearity under Little's Law "
        "[[cite:36]], our primary objective uses dimensionally uniform Equity-Penalized Delay J__eq__(x) in "
        "seconds with \u03b1__eq__ = 0.50 via (7)\u2013(9), supplemented by a separate Webster-aligned Mean "
        "Delay benchmark (\u03b1__eq__ = 0.0, J = W__avg__ + P). Bounds [G__min__, G__max__] = [10.0, 60.0] s "
        "(0.1 s step) reflect measured crosswalk widths (10.4\u201313.4 m \u21d2 8.7\u201311.1 s pedestrian "
        "clearance at 1.2 m/s). Pre-optimization verification across five canonical schedules confirmed exact "
        "5/5 cost ranking and monotonic constraint penalties (Supplementary Table S2):"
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

    # Eq (9): F(x)
    add_equation(doc, [
        om_run("F("), om_run("x", bold=True), om_run(") = "),
        om_frac([om_run("1", plain=True)], [om_run("1 + max(0, ", plain=True),
                om_sub([om_run("J")], [om_run("eq", plain=True)]), om_run("(", plain=True),
                om_run("x", bold=True), om_run("))", plain=True)]),
    ], 9)

    add_body_p(doc, (
        "Observed Midday (3,220 veh/h, Y = 0.491) and Morning (3,812 veh/h, Y = 0.575) UAV counts define the "
        "Easy and Medium regimes (60 \u2264 C \u2264 180 s). To probe near-saturated operation, Hard "
        "(5,146 veh/h, Y = 0.776) applies a **synthetic parametric 1.35\u00d7 demand multiplier** to Morning "
        "rates via (10) alongside a strict cycle ceiling C \u2264 120.0 s; this stress case preserves daytime "
        "directional asymmetry and is not an empirical evening recording. Under Hard flows, raw analytical "
        "Webster expands to C__web,raw__ = 129.66 s (129.8 s when scaling exact unrounded Morning intervals in "
        "2-D sweeps), triggering the 120 s cycle cap (Table 2):"
    ), ce)

    # Eq (10): lambda_d^PM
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
        doc, 2,
        "Three demand regimes (two observed UAV sessions plus one synthetic 1.35x stress case) and matched optimizer setup.",
        ["Regime / Optimizer Component", "Easy (Midday 12:00 Real)", "Medium (Morning 11:00 Real)", "Hard (Synthetic 1.35x Stress)"],
        [
            ["Approach Flows [N / E / S / W] (veh/h)", "772 / 1,689 / 170 / 589", "913 / 2,091 / 172 / 635", "1,233 / 2,823 / 232 / 858"],
            ["**Total Flow / Flow Ratio Y / C Cap**", "**3,220 / Y = 0.491 / \u2264180 s**", "**3,812 / Y = 0.575 / \u2264180 s**", "**5,146 / Y = 0.776 / \u2264120 s**"],
            ["Population / Eval & Sim Budget", "N = 30 / 600 CRN5 (3,000 sims)", "N = 30 / 600 CRN5 (3,000 sims)", "N = 30 / 600 CRN5 (3,000 sims)"],
            ["PSO & Hybrid Matched Coefficients", "w = 0.7298, c1 = c2 = 1.49618", "Hybrid + Top-50% ABC + Scout=4", "Active NoBee & NoScout ablations"],
            ["Other Solvers & Baselines", "ABC (SN=15), DE (F=0.5, CR=0.9)", "GA (SBX pc=0.9), Nelder\u2013Mead", "Webster (Clamp/1D/No-Cap), Grid"],
        ],
        [2580, 2340, 2340, 2340],
        ["left", "center", "center", "center"]
    )

    add_h2(doc, "3.4. Metaheuristics, Variance Control, and Equivalence Protocol")
    add_body_p(doc, (
        "All continuous metaheuristics use population N = 30, feasibility-first elitism, and a 600-candidate "
        "budget evaluated over R = 5 Common Random Number (CRN) replications (3,000 simulator calls/run) across "
        "50 paired seeds (1\u201350). Standalone PSO [[cite:14,15]] and Hybrid PSO\u2013ABC share identical "
        "Clerc\u2013Kennedy coefficients (w = 0.7298, c__1__ = c__2__ = 1.49618, v__max__ = 10.0 s) via (11), "
        "while ABC [[cite:16,17]] applies coordinate perturbation (12) with SN = 15 employed + 15 onlooker bees "
        "(limit = 60). In Hybrid PSO\u2013ABC (pseudocode in Supplementary Algorithm S1), each generation executes "
        "Phase-1 PSO updates (30 evals), Phase-2 elite ABC coordinate refinements on the top 50% (15 evals), "
        "and Phase-3 scout resets whenever stagnation reaches 4 iterations (verified active alongside NoBee and "
        "NoScout ablations). Continuous comparators include DE/rand/1/bin [[cite:18]] and real-coded SBX GA "
        "[[cite:19]]:"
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
        "All experimental suites are accounted separately by budget and simulated seconds: 1,100 primary 275 s "
        "J__eq__ runs (900 core + 200 ablations), 750 W__avg__ runs, 180 R = 1 runs, 900 equal-compute "
        "re-ranking runs (R = 5 @ 560 + Top-10 validation re-ranking over seeds 4000\u20134019 vs. R = 15 @ 200), "
        "600 4-D Nelder\u2013Mead runs (Cold vs. Webster-warm, 3 multi-starts, N = 50), 300 Hard Pareto runs "
        "(\u03b1__eq__ \u2208 {0, 0.25, 0.5, 1.0, 2.0}, N = 30), 1,600 parametric sensitivity runs, 1,120 dual "
        "2-D regime runs, and 360 steady-state T = 1,800 s (+300 s warm-up, 50 unseen seeds 6000\u20136049, "
        "N = 20) runs spanning two pre-committed budgets. Measured in simulated evaluation seconds (excluding "
        "warm-up), each 275 s run uses 3,000 \u00d7 275 s = **0.825M eval-s** (1.185M total sim-s); a single "
        "deterministic **Webster-1D** sweep (C \u2208 [60, C__max__], 1 s step, ranked on 50 validation seeds "
        "4000\u20134049) uses 61 \u00d7 50 = 3,050 sims (0.839M eval-s) on Hard and 121 \u00d7 50 = 6,050 sims "
        "on Easy/Medium. At T = 1,800 s, our compressed budget uses 240 evals \u00d7 R = 2 = 480 long sims/run "
        "(**0.864M eval-s** / 1.008M total-s, near sim-second parity with 275 s, vs. 61 \u00d7 10 = 610-sim "
        "Webster-1D); because 240 evals compresses Hybrid (45 evals/gen) to ~5.3 generations versus 8 for PSO, "
        "we pre-committed a Hard 1,800 s **budget sensitivity study** at 600 evals \u00d7 R = 2 = 1,200 long "
        "sims/run (**2.16M eval-s** / 2.52M total-s, ~2.6\u00d7 the 275 s budget), matched fairly against "
        "1,220-sim Webster-1D (61 \u00d7 20 val seeds) and 1,200-sim Nelder\u2013Mead, reporting both budgets "
        "unconditionally. Across all tables, deterministic plans report cross-test-seed standard deviation "
        "(SD__seed__), whereas stochastic optimizers report cross-run dispersion (SD__run__), and win counts "
        "against deterministic Webster/Webster-1D denote one-sample tests against a fixed plan. Statistical "
        "inference [[cite:37,38]] applies k = 5 Friedman tests, Holm-adjusted paired Wilcoxon tests, and "
        "Wilcoxon TOST [[cite:39]] under a single **simulator-derived \u00b15% equivalence margin** grounded in "
        "worst-case 4-arm \u00b10.5 s quantization sensitivity |\u2202J/\u2202g| (1.12%\u20135.82%; multi-margin "
        "checks in Supplementary Table S4)."
    ), ce)

    # ==========================================================================
    # 4. RESULTS AND DISCUSSION
    # ==========================================================================
    add_h1(doc, "4. Results and discussion")

    add_h2(doc, "4.1. Cross-Session Calibration, Matched-FOV Validation, and Attrition")
    add_body_p(doc, (
        "Across both recordings, 106,321 detections and 534 stop-line crossings reveal pronounced asymmetry "
        "(Table 3): 3L EAST carries 54.9% of Morning volume (2,091 veh/h) versus 4.5% on 2L SOUTH (172 veh/h), "
        "with 46.8% motorcycles, 51.1% cars, and 2.1% heavy vehicles (0.6316 PCU/veh). Fitting F__calib__ = "
        "0.5800 solely to Morning sustained saturation waves (\u0394t__gap__ \u2264 1.8 s) matches Morning "
        "saturation within 2.07% MAPE and transfers to held-out Midday waves at **8.69% mean saturation error**, "
        "comprising **1.79% error on EAST** (4,634 vs. 4,552 veh/h) and **15.60% error on WEST** (4,953 vs. "
        "4,285 veh/h; reverse Midday\u2192Morning fit yields 7.55% MAPE). Across headway thresholds "
        "\u0394t__gap__ \u2208 {1.5, 1.8, 2.0, 2.5} s, Morning-fitted F__calib__ spans 0.486\u20130.661 while "
        "Midday mean saturation error stays within 5.55%\u20138.69% (Supplementary Table S5). Because Morning "
        "(11:00) and Midday (12:00) were recorded one hour apart on the same day, this cross-session split tests "
        "short-interval transfer rather than multi-day stationarity."
    ), ce)

    add_body_p(doc, (
        "Comparing point-queue predictions under matched 44 m EAST (22 veh) and 38 m WEST (19 veh) FOV "
        "truncation (50 seeds, 95% bootstrap CIs; Table 3 and Fig. 2a), the Morning 10-decile cyclostationary "
        "feeder reduces delayed-queue MAPE from 32.97% to 25.77% in Morning and from 39.94% to **34.43% in "
        "Midday**. Two calibration shortcomings remain clear. First, EAST still over-predicts Midday standing "
        "queues by **+52.8%** (10.53 [10.07, 10.98] vs. 6.89 veh; session-specific EAST LTOR yields 10.34 "
        "Morning and 11.50 Midday). Second, on sparser WEST, the cyclostationary feeder worsens Midday error "
        "(8.66% uniform \u2192 16.02%) because only ~5.8 vehicles fall per decile bin (\u00b141.5% Poisson "
        "sampling noise). For independent delay validation (Fig. 2b), paired main-lane delay W__paired,main__ "
        "measures 17.95 s (Morning) and 18.13 s (Midday) on EAST versus simulated 25.71\u201328.96 s, while "
        "tree-occluded WEST retains only 25.0%\u201328.9% of tracks (12/48 Morning; 13/45 Midday), with "
        "surviving vehicles crossing +8.8 to +11.7 s later into green and biasing WEST W__paired,main__ "
        "downward (12.51 s Midday vs. 39.21 s simulated). All subsequent optimization improvements must "
        "therefore be interpreted strictly as simulator-internal estimates."
    ), ce)

    add_juti_table(
        doc, 3,
        "Per-arm UAV geometry, MKJI 1997 capacity (F_calib = 0.5800), and Morning/Midday matched-FOV validation (50 seeds, 95% CIs).",
        ["Approach (Lanes, We)", "Obs Sat M/Mid vs. Sim", "LTOR / Field G (s)", "Field Q_del M / Mid", "Sim Q FOV Cyclo M / Mid [95% CI]", "W_paired,m M / Mid (s)", "Sim W_main M / Mid & Attrition"],
        [
            ["EAST (3L, 8.41 m)", "4,538 / **4,552** vs. 4,634 (**1.8%**)", "25.4% / 41.32", "8.78 / 6.89", "11.19 [10.7,11.8] / 10.53 [10.1,11.0]", "18.0 / 18.1 (n=48/54)", "25.7 / 29.0 (51\u201357% paired)"],
            ["WEST (3L, 8.99 m)", "5,056 / **4,285** vs. 4,953 (**15.6%**)", "0.0% / 30.62", "9.59 / 5.43", "7.28 [7.0,7.6] / 6.30 [6.0,6.6]", "30.3 / 12.5 (n=12/13)", "41.7 / 39.2 (**25\u201329% paired**)"],
            ["NORTH (2L, 6.23\u00a0m)", "Calib: 3,433 veh/h", "77.0% / 15.88", "1.58* / 1.62*", "Short vertical FOV (no Line A)", "Short FOV", "Non-green span 99.22 s"],
            ["SOUTH (2L, 6.35\u00a0m)", "Calib: 3,499 veh/h", "0.0% / 11.28", "2.19* / 2.87*", "Short vertical FOV (no Line A)", "Short FOV", "Non-green span 103.82 s"],
            ["**Summary (C=115.1\u00a0s)**", "**Mid Sat MAPE: 8.69%**", "**L = 16.0 s/cyc**", "**PCU = 0.6316**", "**FOV Q MAPE: 25.8% M / 34.4% Mid**", "**EAST +53% Q Mid**", "**WEST bin CV = \u00b141.5%**"],
        ],
        [1480, 1620, 1140, 1020, 1660, 1280, 1400],
        ["left", "center", "center", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 2, FIG_DIR / "fig4_calibration_and_holdout.png",
        "Cross-session Morning calibration and Midday hold-out test (F_calib = 0.5800, L = 16.0 s, 50 seeds): "
        "(a) matched 44 m/38 m FOV-truncated standing queues (Morning 25.8%, Midday 34.4% MAPE); "
        "(b) independent paired main-lane delay W_paired,main (95% bootstrap CIs) versus simulated main-lane delay.",
        width_in=6.35
    )

    add_h2(doc, "4.2. Benchmarks on the 275 s Window, and Why They Are Not the Final Word")
    add_body_p(doc, (
        "We first report 100-seed out-of-sample benchmarks on the 275 s window matching the UAV recordings "
        "(Tables 4\u20136, Figs. 3\u20134; complete 12-solver tables with ablations in Supplementary Table S7). "
        "On this short window, raw R = 5 metaheuristics lower simulated mean J__eq__ by **17.6%\u201325.0%** "
        "versus deployed 115.1 s field timing (RealExisting), yet analytical **Webster timing alone** already "
        "achieves **27.1% (Easy, 34.57 s) and 21.1% (Medium, 38.50 s)** in 0.01 s. Crucially, **Webster-1D "
        "(33.84 s Easy, C^^*^^ = 71 s; 37.48 s Medium, C^^*^^ = 77 s) virtually matches the 25,250-eval 4-D "
        "reference grid (33.85 / 37.38 s) within 0.10 s** while outperforming every raw metaheuristic "
        "(42\u201347/50 runs). This provides our central structural insight on observed daytime loads: the "
        "4-D optimum lies essentially on the 1-D proportional-split manifold, so free 4-D metaheuristics lose "
        "purely through sampling-noise overfitting rather than superior search flexibility. Replacing naive "
        "proportional-shedding clamping with **Webster-1D** also closes 89% of the Hard J__eq__ clamping gap "
        "(54.33 s vs. 54.04\u201354.14 s, equivalent within \u00b15%) and **reverses Hard W__avg__** "
        "(24.02 s vs. 24.56\u201324.65 s; 0/50 metaheuristic wins, p < 0.0001; W__max__ 61.15 vs. "
        "63.93\u201365.29 s), while warm-started Nelder\u2013Mead matches swarms on Hard (54.19 / 24.44 s) "
        "with 3\u00d7 lower Easy/Medium SD__run__ (Cold-start stalls on noisy daytime basins; Table S6a)."
    ), ce)

    add_body_p(doc, (
        "Because a 275 s window spans only ~2.4 cycles, short-window rankings can exploit transient initial "
        "conditions rather than steady-state stability. Section 4.4 therefore re-evaluates three critical "
        "comparisons at **T = 1,800 s (+300 s warm-up, 50 unseen seeds)**: deployed field timing "
        "(RealExisting: 48.15 s Easy, 52.48 s Medium, and 220.49 s oversaturated Hard, cut by **26.9%\u201373.0%** "
        "under Webster-1D), Hybrid versus PSO under both compressed 240-eval (where Hybrid lags due to "
        "generation starvation, p__TOST__ = 0.435) and expanded 600-eval budgets (where \u00b15% equivalence "
        "returns, p__TOST__ = 0.0028), and Webster-1D versus swarm solvers. **Unless stated otherwise, "
        "conclusions in Sections 4.2\u20134.3 are restricted to the 275 s window.**"
    ), ce)

    add_juti_table(
        doc, 4,
        "Short-window (275 s) 100-seed out-of-sample Equity-Delay benchmarks (J_eq = W_avg + 0.5*W_max; (s) = deterministic cross-seed SD_seed, (r) = stochastic cross-run SD_run over N = 50 runs; full 12-solver archive in Table S7a).",
        ["Level", "Method", "OOS Mean \u00b1 SD*", "OOS Med (IQR)", "W_avg (s)", "W_max (s)", "Cycle C (s)"],
        [
            ["Easy", "RealExisting (Field)", "47.40 \u00b1 7.11 (s)", "47.40 (0.00)", "22.00", "50.81", "115.1"],
            ["Easy", "Webster (Analytical)", "34.57 \u00b1 4.52 (s)", "34.57 (0.00)", "**17.59**", "33.96", "71.1"],
            ["Easy", "**Webster-1D (Val\u2192Test)**", "**33.84 \u00b1 4.26 (s)**", "**33.72**", "17.90", "**31.89**", "71.0"],
            ["Easy", "Val\u2192Test Grid [10,23,10,12]", "33.85 \u00b1 4.25 (s)", "33.73 (4.51)", "17.86", "31.98", "71.0"],
            ["Easy", "Nelder\u2013Mead (Web-Warm)", "34.98 \u00b1 1.10 (r)", "34.97 (1.58)", "18.18", "33.60", "74.2"],
            ["Easy", "DE (Canonical)", "35.57 \u00b1 2.14 (r)", "35.30 (1.71)", "18.37", "34.41", "75.7"],
            ["Easy", "PSO (Canonical)", "36.08 \u00b1 3.86 (r)", "34.90 (1.68)", "18.56", "35.04", "77.2"],
            ["Easy", "Hybrid PSO\u2013ABC", "36.17 \u00b1 3.77 (r)", "34.77 (1.81)", "18.63", "35.08", "77.5"],
            ["Med", "RealExisting (Field)", "48.78 \u00b1 5.59 (s)", "48.78 (0.00)", "23.79", "49.99", "115.1"],
            ["Med", "Webster (Analytical)", "38.50 \u00b1 6.88 (s)", "38.50 (0.00)", "**18.98**", "39.05", "78.3"],
            ["Med", "**Webster-1D (Val\u2192Test)**", "**37.48 \u00b1 5.43 (s)**", "**36.41**", "19.41", "36.14", "77.0"],
            ["Med", "Val\u2192Test Grid [10,28,10,13]", "37.38 \u00b1 5.18 (s)", "36.40 (5.76)", "19.61", "**35.54**", "77.0"],
            ["Med", "Nelder\u2013Mead (Web-Warm)", "38.48 \u00b1 0.87 (r)", "38.36 (1.10)", "19.61", "37.73", "80.0"],
            ["Med", "DE (Canonical)", "39.96 \u00b1 2.90 (r)", "38.95 (2.74)", "20.12", "39.67", "84.8"],
            ["Med", "PSO (Canonical)", "40.17 \u00b1 3.27 (r)", "38.59 (3.41)", "19.96", "40.42", "85.6"],
            ["Med", "Hybrid PSO\u2013ABC", "40.11 \u00b1 3.24 (r)", "38.84 (3.19)", "19.98", "40.27", "85.0"],
            ["Hard", "RealExisting (Field)", "67.22 \u00b1 10.37 (s)", "67.22 (0.00)", "38.78", "56.89", "115.1"],
            ["Hard", "Clamped Webster (C=120\u00a0s)", "56.72 \u00b1 10.98 (s)", "56.72 (0.00)", "25.99", "61.46", "120.0"],
            ["Hard", "Webster-1D (C*=97\u00a0s)", "54.33 \u00b1 9.21 (s)", "51.92", "26.68", "55.30", "97.0"],
            ["Hard", "Val\u2192Test Grid [10,41,10,19]", "52.49 \u00b1 8.46 (s)", "50.13 (8.93)", "27.50", "**49.98**", "96.0"],
            ["Hard", "Nelder\u2013Mead (Web-Warm)", "54.19 \u00b1 1.03 (r)", "53.91 (1.56)", "**26.27**", "55.82", "106.0"],
            ["Hard", "ABC (Canonical)", "**54.04 \u00b1 1.39 (r)**", "**53.55 (1.22)**", "27.05", "53.97", "100.7"],
            ["Hard", "PSO (Canonical)", "54.07 \u00b1 1.50 (r)", "53.63 (1.16)", "26.79", "54.55", "101.0"],
            ["Hard", "Hybrid PSO\u2013ABC", "54.14 \u00b1 1.31 (r)", "53.81 (1.55)", "26.81", "54.67", "101.4"],
        ],
        [640, 2480, 1740, 1440, 1100, 1100, 1100],
        ["center", "left", "center", "center", "center", "center", "center"]
    )

    add_juti_table(
        doc, 5,
        "Short-window (275 s) single-objective Mean-Delay (W_avg) benchmarks aligned to Webster 1958 (100 test seeds; (s) = SD_seed, (r) = SD_run over N = 50 runs; full 9-solver table in Table S7b).",
        ["Level", "Method", "OOS W_avg Mean \u00b1 SD*", "OOS Med (IQR)", "OOS W_max (s)", "Cycle C (s)"],
        [
            ["Easy", "**Webster (Analytical)**", "**17.59 \u00b1 2.10 (s)**", "**17.59**", "**33.96**", "71.1"],
            ["Easy", "Webster-1D (C*=78\u00a0s)", "17.65 \u00b1 1.61 (s)", "17.31", "35.34", "78.0"],
            ["Easy", "Nelder\u2013Mead (Web-Warm)", "17.78 \u00b1 0.27 (r)", "17.72 (0.44)", "36.41", "76.8"],
            ["Easy", "PSO (Canonical)", "18.42 \u00b1 0.55 (r)", "18.53 (0.83)", "46.83", "95.7"],
            ["Easy", "Hybrid PSO\u2013ABC", "18.37 \u00b1 0.55 (r)", "18.50 (0.74)", "45.75", "93.8"],
            ["Med", "Webster (Analytical)", "18.98 \u00b1 2.60 (s)", "18.98", "**39.05**", "78.3"],
            ["Med", "**Webster-1D (C*=107\u00a0s)**", "**18.48 \u00b1 2.30 (s)**", "**18.26**", "52.80", "107.0"],
            ["Med", "Nelder\u2013Mead (Web-Warm)", "19.17 \u00b1 0.41 (r)", "19.04 (0.37)", "43.13", "86.7"],
            ["Med", "PSO (Canonical)", "18.93 \u00b1 0.82 (r)", "18.70 (0.46)", "52.98", "102.9"],
            ["Med", "Hybrid PSO\u2013ABC", "18.83 \u00b1 0.38 (r)", "18.71 (0.40)", "51.51", "101.7"],
            ["Hard", "Clamped Webster (C=120\u00a0s)", "25.99 \u00b1 3.42 (s)", "25.99", "61.46", "120.0"],
            ["Hard", "**Webster-1D (C*=107\u00a0s)**", "**24.02 \u00b1 3.63 (s)**", "**23.36**", "**61.15**", "107.0"],
            ["Hard", "Nelder\u2013Mead (Web-Warm)", "24.44 \u00b1 0.38 (r)", "24.35 (0.26)", "63.59", "107.1"],
            ["Hard", "ABC (Canonical)", "24.56 \u00b1 0.45 (r)", "24.39 (0.44)", "63.93", "107.1"],
            ["Hard", "PSO (Canonical)", "24.65 \u00b1 1.28 (r)", "24.37 (0.41)", "65.28", "107.3"],
            ["Hard", "Hybrid PSO\u2013ABC", "24.63 \u00b1 1.29 (r)", "24.32 (0.44)", "65.29", "107.3"],
        ],
        [640, 2660, 2000, 1660, 1340, 1300],
        ["center", "left", "center", "center", "center", "center"]
    )

    add_juti_figure(
        doc, 3, FIG_DIR / "fig5_convergence_all_levels.png",
        "R = 5 CRN convergence curves (600 candidates = 3,000 simulator calls/run, mean +/- 1 SD over 50 runs) "
        "across (a) Easy, (b) Medium, and (c) Hard regimes relative to analytical Webster.",
        width_in=6.20
    )

    add_juti_figure(
        doc, 4, FIG_DIR / "fig6_boxplot_complexities.png",
        "100-seed out-of-sample distributions (N = 50 runs) across (a) Equity-Delay J_eq versus Webster and "
        "validation-selected grid, and (b) single-objective W_avg.",
        width_in=6.20
    )

    add_h2(doc, "4.3. Hybrid Equivalence, Equal-Compute Re-Ranking, and Parameter Regimes")
    add_body_p(doc, (
        "Across k = 5 Friedman omnibus tests, canonical PSO and Hybrid PSO\u2013ABC share leading ranks on Easy "
        "(2.16 vs. 2.39, p__Holm__ = 0.467) and Medium (2.33 vs. 2.52, p__Holm__ = 0.548), while on Hard all "
        "five continuous optimizers are indistinguishable (\u03c7\u00b2__F__ = 1.74, p = 0.784). Under our single "
        "simulator-derived **\u00b15% equivalence criterion** (Table 6; multi-margin check in Supplementary Table "
        "S4), **Hybrid PSO\u2013ABC is statistically equivalent to canonical PSO and DE across all 275 s regimes** "
        "(HL shifts \u22120.36% to +0.11%, p__TOST__ \u2264 0.0008), confirming that active Phase-2 bee updates "
        "(112.5\u2013113.4/run) and Phase-3 scout resets (4.8\u20134.9/run) add no measurable benefit on this "
        "smooth 4-D space (NoScout and NoBee remain equivalent within \u00b15%, p__TOST__ < 0.0001). Moreover, "
        "replacing Clamped Webster with **Webster-1D** collapses Hard J__eq__ separation to \u22120.71% "
        "(equivalent within \u00b15%, p__TOST__ < 0.0001) and reverses Hard W__avg__ in favor of Webster-1D "
        "(0/50 Hybrid wins, p < 0.0001), while Nelder\u2013Mead (Web-Warm) matches PSO within \u00b10.1% on "
        "both Hard objectives (p__TOST__ < 0.0001)."
    ), ce)

    add_juti_table(
        doc, 6,
        "Paired Holm-Wilcoxon and simulator-derived (+/-5%) TOST equivalence tests (one pair per row; 275 s uses N = 50 runs, 1,800 s uses N = 20 runs; dagger = one-sample test against fixed deterministic plan; bold p_TOST <= 0.05 = equivalent; full matrix in Table S4b).",
        ["Horizon & Regime: Pair", "W / T / L", "HL Shift (% Ref)", "p_Holm / p", "p_TOST (\u00b15%)", "Inference"],
        [
            ["275 s Easy J_eq: Hybrid vs. PSO", "17 / 5 / 28", "+0.026 (+0.07%)", "0.594", "**<0.0001**", "Equivalent (\u00b15%)"],
            ["275 s Easy J_eq: Hybrid vs. DE", "32 / 0 / 18", "\u22120.127 (\u22120.36%)", "0.594", "**0.0008**", "Equivalent (\u00b15%)"],
            ["275 s Easy J_eq: Hybrid vs. Webster-1D\u2020", "8 / 0 / 42", "+1.119 (+3.31%)", "**<0.0001**", "0.0652", "Web-1D Beats 42/50"],
            ["275 s Med J_eq: Hybrid vs. PSO", "21 / 1 / 28", "+0.045 (+0.11%)", "0.636", "**<0.0001**", "Equivalent (\u00b15%)"],
            ["275 s Med J_eq: Hybrid vs. Webster-1D\u2020", "5 / 0 / 45", "+1.809 (+4.83%)", "**<0.0001**", "0.4505", "Web-1D Beats 45/50"],
            ["275 s Hard J_eq: Hybrid vs. PSO", "22 / 6 / 22", "+0.020 (+0.04%)", "1.000", "**<0.0001**", "Equivalent (\u00b15%)"],
            ["275 s Hard J_eq: Hybrid vs. Clamped Web\u2020", "49 / 0 / 1", "\u22122.777 (\u22124.90%)", "**<0.0001**", "0.3545", "Naive Clamp Artifact"],
            ["**275 s Hard J_eq: Hybrid vs. Webster-1D\u2020**", "36 / 0 / 14", "\u22120.387 (\u22120.71%)", "0.0663", "**<0.0001**", "**Equivalent (\u00b15%)**"],
            ["275 s Hard J_eq: NM-Warm vs. PSO", "22 / 0 / 28", "+0.050 (+0.09%)", "0.4224", "**<0.0001**", "Equivalent (\u00b15%)"],
            ["**275 s Hard W_avg: Hybrid vs. Webster-1D\u2020**", "**0 / 0 / 50**", "**+0.362 (+1.51%)**", "**<0.0001**", "**<0.0001**", "**Web-1D Beats 50/50**"],
            ["1,800 s Hard J_eq (240\u00d72): Hybrid vs. PSO", "\u2014 (N=20)", "+2.774 (+4.10%)", "**0.0484**", "0.4347", "Not Equiv (Gen-Starved)"],
            ["**1,800 s Hard J_eq (600\u00d72): Hybrid vs. PSO**", "9 / 1 / 10", "+0.084 (+0.14%)", "0.7381", "**0.0028**", "**Equiv Restored (\u00b15%)**"],
            ["**1,800 s Hard W_avg (600\u00d72): Hybrid vs. PSO**", "9 / 1 / 10", "+0.015 (+0.05%)", "0.6507", "**0.0004**", "**Equiv Restored (\u00b15%)**"],
        ],
        [3340, 1100, 1520, 980, 1000, 1660],
        ["left", "center", "center", "center", "center", "left"]
    )

    add_body_p(doc, (
        "Equal-compute variance ablations (3,000 simulator calls/run; Fig. 5a and Supplementary Table S3) show "
        "that **sampling control, not hybridization**, governs metaheuristic generalization. Upgrading R = 1 to "
        "R = 5 CRN cuts Medium OOS cost by \u22122.44 to \u22123.23 s with 50%\u201368% lower SD. Re-allocating "
        "200 calls to **Top-10 Elite Validation Re-Ranking** lowers median PSO J__eq__ to **33.98 s** on Easy "
        "and **37.51 s** on Medium (mean reductions **19.1%\u201325.1%** vs. field timing, still trailing "
        "analytical Webster's 27.1% Easy and 21.1% Medium reductions in mean cost while matching Webster-1D "
        "33.84 / 37.48 s in median), whereas raising CRN to R = 15 @ 200 starves generations and degrades DE "
        "(+3.91 to +4.60 s). Across 2-D (Y, L) operating maps (Fig. 5b\u2013d, Supplementary Table S5; "
        "\u0394 = Cost(Webster) \u2212 Cost(PSO), so **\u0394 > 0 favors PSO**), Clamped Webster trails PSO "
        "across all six cycle-clamped cells (C__web,raw__ > 120 s: \u0394J = +2.64 to +4.86 s, \u0394W = +0.50 "
        "to +2.49 s), whereas on unclamped Y = 0.776, L = 12 s (C__raw__ = 102.9 s) Webster leads W__avg__ "
        "(\u0394W = \u22120.26 s, p = 0.019) and uniform Poisson arrivals preserve solver parity."
    ), ce)

    add_juti_figure(
        doc, 5, FIG_DIR / "fig7_ablation_and_sensitivity.png",
        "Variance control, bound sensitivity, and separate 2-D regime maps vs. Clamped Webster (Delta = Webster - PSO; Delta > 0 favors PSO): "
        "(a) 3,000-sim parity comparing R = 5, R = 5 + Top-10 Re-Ranking, and R = 15 (PSO, N = 50); "
        "(b) G_min sweep; (c) 2-D J_eq map and (d) 2-D W_avg map (N = 20 runs/cell; * = C_web > 120 s clamped).",
        width_in=5.75
    )

    add_h2(doc, "4.4. Multi-Weight Pareto Frontier, Steady-State Verification, and Limitations")
    add_body_p(doc, (
        "Sweeping \u03b1__eq__ \u2208 {0.0, 0.25, 0.50, 1.0, 2.0} on Hard (C \u2264 120 s, N = 30 runs with 95% "
        "bootstrap CIs and paired policy tests; Table 7, Fig. 6a, Supplementary Table S6b) shows that **the 4-D "
        "advantage in worst-arm wait grows progressively with \u03b1__eq__**. At \u03b1__eq__ = 0.0, **Webster-1D "
        "(W__avg__ = 24.02 [23.35, 24.73] s, W__max__ = 61.15 [58.51, 64.38] s) strictly dominates** both PSO "
        "Re-Rank (65.46 s, p = 0.0022) and Nelder\u2013Mead (63.23 s, p = 0.0262). At \u03b1__eq__ = 0.25, "
        "4-D free splits already achieve significantly lower W__max__ (PSO-RR 58.09 [57.00, 59.18] s, HL "
        "\u22121.93 s, p = 0.0003; NM 57.88 [56.89, 58.88] s, p = 0.0001 vs. Webster-1D 60.14 s), trading higher "
        "W__avg__ (+0.70 to +0.84 s, p \u2264 0.0002) as genuine non-dominated points with tied J__0.25__ "
        "(p \u2265 0.27). At \u03b1__eq__ = 0.50, W__max__ is indistinguishable (p = 0.45). Because Webster-1D "
        "locks splits strictly to y__d__/Y, its worst-arm wait hits a structural floor at **54.7\u201355.3 s**; "
        "for **\u03b1__eq__ \u2265 1.0**, PSO Re-Rank breaks this floor to **50.68 [49.69, 51.83] s (\u03b1 = 1.0, "
        "HL \u22125.16 s, p < 0.0001)** and **49.80 [48.88, 50.82] s (\u03b1 = 2.0, HL \u22125.43 s, p < 0.0001)**, "
        "also significantly outperforming Nelder\u2013Mead (53.38 / 51.77 s, p \u2264 0.0015)."
    ), ce)

    add_body_p(doc, (
        "Steady-state verification at **T = 1,800 s (+300 s warm-up, 50 unseen seeds 6000\u20136049)** resolves "
        "both horizon distortion and budget sensitivity (Table 7, Fig. 6b, Supplementary Table S6c). First, "
        "comparing against deployed **RealExisting (115.1 s)** confirms that simulated gains are **not** a "
        "short-window empty-start artifact: RealExisting yields **48.15 \u00b1 2.66 s (Easy)**, **52.48 \u00b1 "
        "4.27 s (Medium)**, and **220.49 \u00b1 28.68 s (Hard)**—where the 41.32 s eastbound green saturates "
        "under 1.35\u00d7 demand—which Webster-1D reduces by **\u221230.9%, \u221226.9%, and \u221273.0%** "
        "(paired p < 0.0001). Second, transferring aggressively compressed 275 s Hard plans into 1,800 s "
        "triggers severe multi-cycle queue compounding: 275 s Grid (C = 96 s) degrades to **92.14 s** and "
        "PSO/Hybrid (101 s) degrade to **72.97 / 71.58 s**, worse than Clamped Webster (**65.23 s**). Third, "
        "re-optimizing directly inside 1,800 s (N = 20) exposes a clear budget effect: under compressed **240 "
        "evals \u00d7 R = 2 (480 long sims, 0.864M eval-s \u2248 sim-second parity with 275 s)**, Hybrid trails "
        "PSO on Medium J__eq__ (42.23 vs. 40.44 s, p = 0.0328, p__TOST__ = 0.095), Hard J__eq__ (74.29 vs. "
        "67.57 s, p = 0.0484, p__TOST__ = 0.435), and Hard W__avg__ (37.12 vs. 32.65 s, p = 0.0005, p__TOST__ = "
        "0.899) because 240 evals starves Hybrid to ~5.3 generations. Expanding Hard 1,800 s to **600 evals "
        "\u00d7 R = 2 (1,200 long sims, 2.16M eval-s, ~2.6\u00d7 budget sensitivity)** **restores strict "
        "\u00b15% Hybrid\u2013PSO equivalence** on J__eq__ (61.84 \u00b1 4.82 vs. 61.76 \u00b1 6.64 s, HL "
        "+0.14%, p__TOST__ = 0.0028) and W__avg__ (29.53 \u00b1 3.07 vs. 32.30 \u00b1 13.71 s, HL +0.05%, "
        "p__TOST__ = 0.0004), yet matched-budget **Webster-1D (1,220 sims, C^^*^^ = 114 s) still achieves the "
        "lowest steady-state cost** (**59.63 \u00b1 7.11 s J__eq__, 28.12 \u00b1 3.74 s W__avg__**, beating "
        "both PSO and Hybrid 20/20 runs on W__avg__, p \u2264 0.0001; full splits in Table S6b and Fig. S3)."
    ), ce)

    add_juti_table(
        doc, 7,
        "Hard multi-weight alpha_eq Pareto sweep (275 s, N = 30, 95% CIs) and steady-state T = 1,800 s (+300 s warm-up, 50 unseen seeds) including RealExisting and 240x2 vs. 600x2 budget sensitivity (full data in Table S6).",
        ["Experiment / Policy Weight", "Field / Clamped Web", "Webster-1D", "Nelder\u2013Mead (Warm)", "PSO / Hybrid", "Paired Finding"],
        [
            ["Pareto \u03b1=0.00 W_max [95% CI]", "61.46 [58.7,64.6]", "**61.15 [58.5,64.4]**", "63.23 [61.8,65.1]", "PSO-RR 65.46 [62.1,71.5]", "Web-1D dominates (p\u22640.002)"],
            ["Pareto \u03b1=0.25 W_max [95% CI]", "61.46 [58.7,64.6]", "60.14 [57.6,63.2]", "**57.88 [56.9,58.9]**", "PSO-RR **58.09 [57.0,59.2]**", "Non-dom W_max (p\u22640.0003)"],
            ["Pareto \u03b1=0.50 W_max [95% CI]", "61.46 [58.7,64.6]", "55.30 [53.0,58.0]", "55.74 [54.4,57.0]", "PSO-RR 54.79 [53.5,56.1]", "W_max tied (p=0.45)"],
            ["Pareto \u03b1=1.00 W_max [95% CI]", "61.46 [58.7,64.6]", "55.30 [53.0,58.0]", "53.38 [52.1,54.7]", "PSO-RR **50.68 [49.7,51.8]**", "PSO \u22125.16 s (p<0.0001)"],
            ["Pareto \u03b1=2.00 W_max [95% CI]", "61.46 [58.7,64.6]", "54.70 [52.3,57.4]", "51.77 [50.5,53.0]", "PSO-RR **49.80 [48.9,50.8]**", "PSO \u22125.43 s (p<0.0001)"],
            ["1,800 s Easy & Med RealExisting", "48.15 / 52.48 (s)", "**33.28 / 38.38**", "34.04 / 38.53", "PSO 33.81 / 40.44", "\u221230.9% / \u221226.9% (p<0.0001)"],
            ["**1,800 s Hard RealExisting**", "**220.49 \u00b1 28.7 (s)**", "**59.63 \u00b1 7.11 (s)**", "61.95 \u00b1 6.83 (r)", "ClampWeb 65.23 \u00b1 7.0 (s)", "**\u221273.0% vs field (p<0.0001)**"],
            ["1,800 s Hard Transfer (275 s plans)", "ClampWeb 65.23", "73.84 (97s) / 61.40", "62.35 / **59.66**", "PSO 72.97 / Grid **92.14**", "Short cycles compound"],
            ["1,800 s Hard 240\u00d72 (0.86M\u00a0s)", "ClampWeb 65.23", "**59.63** (610 sims)", "61.95 \u00b1 6.83 (r)", "PSO 67.57 / Hyb 74.29", "Hyb gen-starved (p_T=0.43)"],
            ["**1,800 s Hard 600\u00d72 (2.16M\u00a0s)**", "ClampWeb 65.23", "**59.63** (1,220 sims)", "61.95 \u00b1 6.83 (r)", "PSO 61.76 / Hyb **61.84**", "**Equiv restored (p_T=0.003)**"],
            ["1,800 s Hard 600\u00d72 W_avg (2.16M\u00a0s)", "ClampWeb 31.19", "**28.12 \u00b1 3.74 (s)**", "29.38 \u00b1 3.11 (r)", "PSO 32.30 / Hyb **29.53**", "Web-1D 20/20; p_T=0.0004"],
        ],
        [2480, 1340, 1460, 1380, 1540, 1400],
        ["left", "center", "center", "center", "center", "left"]
    )

    add_juti_figure(
        doc, 6, FIG_DIR / "fig9_pareto_and_steady_state.png",
        "Hard-regime verification (C <= 120 s): (a) delay\u2013equity frontier with 95% CIs across alpha_eq in {0, 0.25, 0.5, 1, 2} "
        "(N = 30) showing growing 4-D W_max relief from alpha = 0.25 (p = 0.0003) to alpha = 2.0 (p < 0.0001); "
        "(b) steady-state T = 1,800 s verification (50 unseen seeds; hatched = SD_seed, solid = SD_run) contrasting 275 s "
        "transfer, compressed 240x2 (0.86M eval-s), and expanded 600x2 (2.16M eval-s) budgets.",
        width_in=6.20
    )

    add_body_p(doc, (
        "Four methodological limitations remain after these verifications. First, UAV capture spans 11 min 33 s "
        "at one intersection with Morning and Midday separated by one hour on the same day, while Hard is a "
        "synthetic 1.35\u00d7 multiplier without evening footage or municipal controller logs (111.3\u2013116.4 s "
        "intervals leave minor semi-actuated jitter open). Second, simulator calibration retains +52.8% Midday "
        "EAST queue over-prediction, 15.6% Midday WEST saturation error, sparse WEST decile noise (\u00b141.5%), "
        "and ByteTrack canopy attrition; all timing gains are therefore strictly simulator-internal. Third, CV "
        "auditing reflects a single annotator without inter-rater scoring, and vertical frame edges truncate "
        "NORTH/SOUTH upstream queues. Fourth, the discrete-time point-queue surrogate has not yet been "
        "cross-validated in a microscopic car-following simulator such as SUMO [[cite:13]]."
    ), ce)

    # ==========================================================================
    # 5. CONCLUSION
    # ==========================================================================
    add_h1(doc, "5. Conclusion")
    add_body_p(doc, (
        "This study benchmarked analytical Webster timing, 1-D cycle-searched Webster (Webster-1D), 4-D "
        "Nelder\u2013Mead simplex search, canonical PSO, ABC, DE, GA, and matched-coefficient Hybrid PSO\u2013ABC "
        "on a motorcycle-dense Indonesian intersection parameterized from 4K nadir UAV recordings. Three-tier "
        "visual auditing confirmed 0.981 unseen four-wheeler F1 and 95.0% [86.3%, 98.3%] moving crossing recall, "
        "while cross-session Morning-to-Midday MKJI calibration yielded saturation errors of 1.8% on EAST and "
        "15.6% on WEST (mean 8.69%) alongside 34.4% matched-FOV delayed-queue error (EAST +52.8%) and explicit "
        "ByteTrack attrition."
    ), ce)
    add_body_p(doc, (
        "Evaluated over 100 unseen test seeds under a simulator-derived \u00b15% equivalence criterion and "
        "verified at 30-minute steady-state horizons (T = 1,800 s), our results support four concrete findings: "
        "(1) **Hybrid PSO\u2013ABC provides no net gain over standalone PSO or DE**—it is equivalent within "
        "\u00b15% across all regimes on 275 s windows (p__TOST__ \u2264 0.0008), trails PSO under "
        "generation-starved 240-eval 1,800 s budgets (p = 0.0484, p__TOST__ = 0.435), and recovers \u00b15% "
        "equivalence when expanded to 600 evals (p__TOST__ \u2264 0.0028); (2) on observed daytime loads, "
        "Webster-1D matches the 25,250-eval 4-D grid within 0.10 s (33.84 vs. 33.85 s Easy; 37.48 vs. 37.38 s "
        "Medium), showing the daytime optimum lies on the proportional-split manifold while analytical Webster "
        "already cuts simulated 275 s field equity-delay by 27.1% (Easy) and 21.1% (Medium); (3) under synthetic "
        "1.35\u00d7 cycle-capped stress, Webster-1D (24.02 s W__avg__, beating metaheuristics 50/50 runs; 54.33 s "
        "J__eq__) and warm-started Nelder\u2013Mead eliminate the apparent swarm lead over naive clamped Webster, "
        "while 4-D free splits offer growing worst-arm wait relief as \u03b1__eq__ increases (visible from "
        "\u03b1__eq__ = 0.25 at higher W__avg__, and largest at \u03b1__eq__ \u2265 1.0: 49.8\u201350.7 s vs. "
        "Webster-1D's 54.7 s floor); and (4) at steady state (1,800 s), aggressively shortened 275 s cycles "
        "compound queues, whereas direct 1,800 s Webster-1D (C^^*^^ = 114 s) still outperforms swarms even under "
        "expanded 600-eval budgets and lowers field equity-delay by 26.9%\u201373.0%. Future work will collect "
        "multi-day evening UAV video and cross-check optimal plans inside SUMO."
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
    ), ce, indent=False, after="25")

    add_h1(doc, "Declaration of competing interest")
    add_body_p(doc, (
        "The authors declare that they have no known competing financial interests or personal "
        "relationships that could have appeared to influence the work reported in this paper."
    ), ce, indent=False, after="25")

    add_h1(doc, "Acknowledgement")
    add_body_p(doc, (
        "The authors thank the Department of Informatics Program, Universitas Pradita, for academic "
        "guidance and computational support throughout the aerial extraction, calibration, and comparative "
        "optimization experiments."
    ), ce, indent=False, after="25")

    add_h1(doc, "Data availability and ethics statement")
    add_body_p(doc, (
        "Complete Python code, anonymized trajectory CSVs, 30-second demand bins, three-tier CV audits, "
        "calibration sensitivity reports, all experimental logs, validation-to-test grid outputs, statistical "
        "summaries, and the companion Supplementary Material (Tables S1\u2013S7, Algorithm S1, Figs. S1\u2013S3) "
        "are publicly available at https://github.com/FarellAlva/final-traffic-light-problem-comparative. "
        "Aerial video was recorded over a public intersection under daytime visual-line-of-sight compliance; "
        "to protect privacy and respect storage limits (~2 GB), the raw 4K MP4 is archived locally by the "
        "corresponding author rather than redistributed."
    ), ce, indent=False, after="25")

    add_h1(doc, "Declaration of generative AI and AI-assisted technologies in the writing process")
    add_body_p(doc, (
        "During manuscript preparation, the authors used generative AI-assisted tools solely to refine English "
        "academic phrasing, structure tables, and assist with figure formatting. All aerial recordings, visual "
        "annotations, MKJI calibrations, optimizer implementations, statistical tests, and scientific conclusions "
        "were independently executed and verified by the authors, who take full responsibility for the content."
    ), ce, indent=False, after="25")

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
                s = s.replace("February 2025: 1 \u2013 13", "2026: 1 \u2013 13")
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
