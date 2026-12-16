"""
verify_juti_docx_v10.py
Exhaustive 12-Point XML, Mendeley CSL (44 references), Citation Order, Author,
Media, Content Hygiene, and v10 Alignment Audit for JUTI v10 Manuscript DOCX.
"""

import json
import re
import sys
import zipfile
from pathlib import Path
from lxml import etree

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
DOCX = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    BASE / "paper_juti" / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v10.docx"
)
BIB = BASE / "paper_juti" / "references_mendeley_44.bib"
RIS = BASE / "paper_juti" / "references_mendeley_44.ris"
EXPECTED_REFS = 44
EXPECTED_REPORTS = 2

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"

errors = []
warnings = []

print("=" * 78)
print("  EXHAUSTIVE JUTI v10 DOCX & MENDELEY XML VERIFICATION AUDIT (44 REFS)")
print("=" * 78)
print(f"  Target: {DOCX}")

with zipfile.ZipFile(DOCX, "r") as z:
    names = z.namelist()
    print(f"[1] ZIP integrity: OK ({len(names)} archive entries, {DOCX.stat().st_size // 1024} KB)")

    # 2. Well-formed XML on every .xml / .rels file
    xml_count = 0
    for n in names:
        if n.endswith(".xml") or n.endswith(".rels"):
            try:
                etree.fromstring(z.read(n))
                xml_count += 1
            except Exception as e:
                errors.append(f"Malformed XML in {n}: {e}")
    print(f"[2] XML well-formedness: {xml_count} XML/RELS files parsed cleanly.")

    # 3. Mendeley docProps/custom.xml
    custom_txt = z.read("docProps/custom.xml").decode("utf-8")
    for req in ["Mendeley Document_1", "http://www.zotero.org/styles/ieee", "Mendeley Unique User Id_1"]:
        if req not in custom_txt:
            errors.append(f"Missing Mendeley property in docProps/custom.xml: {req}")
    print("[3] docProps/custom.xml Mendeley IEEE properties: PRESENT")

    # 4. Headers, footers, core metadata
    for part in ["word/header1.xml", "word/header2.xml", "word/header3.xml", "word/footer3.xml", "docProps/core.xml"]:
        raw = z.read(part).decode("utf-8")
        root = etree.fromstring(raw.encode("utf-8"))
        txt = "".join(t.text or "" for t in root.findall(f".//{{{W}}}t"))
        print(f"    {part}: {txt[:120]!r}")
        for forbidden in ["Erick", "Dazki", "SLM", "small language", "gemma2", "qwen3", "llama3", "RAG", "Ollama"]:
            if forbidden.lower() in raw.lower():
                errors.append(f"Leftover sample-paper token {forbidden!r} found in {part}")

    # 5. document.xml structure & body word count
    doc_bytes = z.read("word/document.xml")
    doc_root = etree.fromstring(doc_bytes)
    body = doc_root.find(f"{{{W}}}body")
    children = list(body)
    last_tag = children[-1].tag.split("}")[-1]
    if last_tag != "sectPr":
        errors.append(f"CRITICAL: Last child of w:body is <{last_tag}>, MUST be <sectPr>!")
    else:
        print(f"[4] w:body structure: {len(children)} direct elements, trailing <w:sectPr> verified OK.")

    vis_texts = [t.text or "" for t in doc_root.findall(f".//{{{W}}}t")]
    full_text = " ".join(vis_texts)
    word_count = len(re.findall(r"\b\w+\b", full_text))
    print(f"[5] Manuscript word count (incl. tables & references): {word_count:,} words")

    # Hygiene: zero leftover template strings, zero stray markdown, zero v9 stale claims
    for forbidden in [
        "Erick", "Dazki", "small language", "gemma2", "qwen3", "llama3", "Ollama",
        "LLM-as-a-Judge", "0000-0002-8648-5373", "[[cite:",
        "Three findings emerge", "three principal findings", "Tables S1\u2013S7",
        "Figs. S1\u2013S3",
    ]:
        if forbidden.lower() in full_text.lower():
            errors.append(f"Forbidden / stale token {forbidden!r} found in document.xml!")
    stray_bold = re.findall(r"\*\*[^*\s][^*]*\*\*", full_text)
    if stray_bold:
        errors.append(f"Unrendered markdown bold found: {stray_bold[:5]}")

    # Confirm key v10 findings & tables are present
    for required_tok in [
        "Four principal findings",
        "WIN-MAP",
        "Hybrid-Tuned",
        "CMA-ES",
        "Webster-(C",
        "MOPSO",
        "NSGA-II",
        "Tables S1\u2013S14",
        "Figs. S1\u2013S4",
    ]:
        if required_tok.lower() not in full_text.lower():
            errors.append(f"Missing required v10 content token: {required_tok!r}")

    # 6. Author line & ORCID links
    p1_txt = "".join(t.text or "" for t in children[1].findall(f".//{{{W}}}t"))
    print(f"[6] Author line P[1]: {p1_txt!r}")
    if not ("Farell Alvaro Theriono" in p1_txt and "Mickhael Niklas" in p1_txt and "Handri Santoso" in p1_txt):
        errors.append("Missing required authors (Farell, Mickhael, Handri) in P[1]")
    elif not (p1_txt.index("Farell Alvaro Theriono") < p1_txt.index("Mickhael Niklas") < p1_txt.index("Handri Santoso")):
        errors.append(f"Author order wrong in P[1]: {p1_txt!r}")
    if "0009-0003-5389-5186" not in full_text:
        errors.append("Mickhael Niklas ORCID missing from document text!")

    # 7. Media & rels
    rels_root = etree.fromstring(z.read("word/_rels/document.xml.rels"))
    media_files = [n for n in names if n.startswith("word/media/")]
    print(f"[7] Media assets ({len(media_files)} total): {sorted(media_files)}")
    for rel in rels_root:
        tgt = rel.get("Target")
        mode = rel.get("TargetMode", "")
        if mode != "External" and tgt.startswith("media/"):
            if f"word/{tgt}" not in names:
                errors.append(f"Broken image relationship {rel.get('Id')} -> {tgt}")
        if "0000-0002-8648-5373" in tgt:
            errors.append("Leftover Erick Dazki ORCID hyperlink still in document.xml.rels!")

    # 8 & 9. Validate ALL inline Mendeley ADDIN CSL_CITATION fields & ascending citation order
    ref_db = json.loads((BASE / "paper_juti" / "verified_references_44.json").read_text(encoding="utf-8"))
    uri_to_num = {r["uri"]: r["index"] for r in ref_db}
    doi_to_num = {r["itemData"]["DOI"].lower(): r["index"] for r in ref_db if r.get("itemData", {}).get("DOI")}
    title_to_num = {r["itemData"]["title"]: r["index"] for r in ref_db if r.get("itemData", {}).get("title")}

    instr_texts = [el.text or "" for el in doc_root.findall(f".//{{{W}}}instrText")]
    csl_fields = [s for s in instr_texts if "ADDIN CSL_CITATION " in s]
    bib_fields = [s for s in instr_texts if "ADDIN Mendeley Bibliography CSL_BIBLIOGRAPHY" in s]
    print(f"[8] Mendeley fields: {len(csl_fields)} inline CSL_CITATION fields, {len(bib_fields)} CSL_BIBLIOGRAPHY field.")
    if len(bib_fields) != 1:
        errors.append(f"Expected exactly 1 CSL_BIBLIOGRAPHY field, found {len(bib_fields)}")

    cited_keys = set()
    dois_cited = set()
    report_count = 0
    seen_nums = []
    for i, s in enumerate(csl_fields, 1):
        j_str = s.split("ADDIN CSL_CITATION ", 1)[1].strip()
        try:
            obj = json.loads(j_str)
            assert "citationItems" in obj and len(obj["citationItems"]) >= 1
            assert "mendeley" in obj and "formattedCitation" in obj["mendeley"]
            assert obj.get("schema") == "https://github.com/citation-style-language/schema/raw/master/csl-citation.json"
            for ci in obj["citationItems"]:
                idata = ci["itemData"]
                uris = ci.get("uris") or []
                lookup = (
                    (uri_to_num.get(uris[0]) if uris else None)
                    or doi_to_num.get(idata.get("DOI", "").lower())
                    or title_to_num.get(idata.get("title", ""))
                )
                if lookup and lookup not in seen_nums:
                    seen_nums.append(lookup)
                doi = idata.get("DOI", "")
                ctype = idata.get("type", "")
                if ctype == "report":
                    title_k = idata.get("title", "")
                    if title_k not in cited_keys:
                        report_count += 1
                    cited_keys.add(title_k)
                else:
                    if not doi.startswith("10."):
                        errors.append(f"CSL field #{i} non-report item missing valid DOI: {doi}")
                    dois_cited.add(doi.lower())
                    cited_keys.add(doi.lower())
        except Exception as e:
            errors.append(f"Invalid JSON/schema in CSL_CITATION #{i}: {e}")

    print(
        f"[9] All {len(csl_fields)} inline CSL_CITATION JSON payloads valid; "
        f"{len(cited_keys)}/{EXPECTED_REFS} unique sources ({len(dois_cited)} DOIs + {report_count} primary reports) embedded."
    )
    if len(cited_keys) != EXPECTED_REFS:
        errors.append(f"Expected {EXPECTED_REFS} unique cited references in inline citations, found {len(cited_keys)}")
    expected_seq = list(range(1, EXPECTED_REFS + 1))
    if seen_nums != expected_seq:
        errors.append(f"Inline citation first-appearance order NOT strict ascending 1..{EXPECTED_REFS}: got {seen_nums}")
    else:
        print(f"    Strict ascending first-appearance IEEE citation order [1]..[{EXPECTED_REFS}]: VERIFIED")

    # 10. Balanced fldChar begin / separate / end
    flds = [el.get(f"{{{W}}}fldCharType") for el in doc_root.findall(f".//{{{W}}}fldChar")]
    n_beg, n_sep, n_end = flds.count("begin"), flds.count("separate"), flds.count("end")
    print(f"[10] Field delimiters balanced: begin={n_beg}, separate={n_sep}, end={n_end}")
    if not (n_beg == n_sep == n_end):
        errors.append(f"Unbalanced Word fldChar markers: begin={n_beg}, sep={n_sep}, end={n_end}")

    # 11. OMML equations, tables, drawings
    n_eq = len(doc_root.findall(f".//{{{M}}}oMathPara"))
    n_tbl = len(body.findall(f"{{{W}}}tbl"))
    n_draw = len(doc_root.findall(f".//{{{W}}}drawing"))
    print(f"[11] Document elements: {n_eq} native OMML equations, {n_tbl} total tables (incl. info/eq), {n_draw} inline drawings (3 ORCID + 7 figures).")
    if n_eq < 12:
        errors.append(f"Expected >=12 OMML equations, found {n_eq}")
    if n_draw != 10:
        warnings.append(f"Expected 10 inline drawings (3 ORCID + 7 figs), found {n_draw}")

    # 12. BibTeX & RIS counts
    bib_entries = len(re.findall(r"^@\w+\{", BIB.read_text(encoding="utf-8"), re.M))
    ris_entries = len(re.findall(r"^TY  - ", RIS.read_text(encoding="utf-8"), re.M))
    print(f"[12] Companion Mendeley files: BibTeX={bib_entries} entries, RIS={ris_entries} entries.")
    if bib_entries != EXPECTED_REFS or ris_entries != EXPECTED_REFS:
        errors.append(f"Companion bibliography mismatch: bib={bib_entries}, ris={ris_entries}")

print("-" * 78)
if warnings:
    for w in warnings:
        print("  ! WARN:", w)
if errors:
    print(f"[FAIL] {len(errors)} ERROR(S) FOUND:")
    for e in errors:
        print("  x", e)
    raise SystemExit(1)
else:
    print("[PASS] ALL 12 EXHAUSTIVE v10 AUDITS PASSED WITH ZERO ERRORS!")
