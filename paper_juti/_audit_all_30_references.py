"""
_audit_all_30_references.py
Comprehensive deep verification of all 30 references across:
1. Actual PDF text content (pages 1-2) vs verified CrossRef metadata (title, author, year, DOI/journal).
2. Consistency across verified_references_30.json, references_mendeley_30.bib, references_mendeley_30.ris,
   referensi/ copy, and README_REFERENSI.md.
3. Inspection of both DOCX files (main vs _v2), all 41 CSL_CITATION payloads + surrounding context sentences,
   and all 30 bibliography paragraphs inside the DOCX.
"""

import json
import re
import zipfile
from pathlib import Path
from lxml import etree
import fitz

PAPER_DIR = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti")
REF_DIR = PAPER_DIR / "referensi"

refs = json.loads((PAPER_DIR / "verified_references_30.json").read_text(encoding="utf-8"))
ref_by_idx = {r["index"]: r for r in refs}

print("=" * 90)
print("1. DEEP PDF CONTENT CHECK (1..30)")
print("=" * 90)

pdf_by_idx = {}
extra_files = []
for p in sorted(REF_DIR.iterdir()):
    if p.suffix.lower() == ".pdf":
        m = re.match(r"^(\d+)_", p.name)
        if m:
            idx = int(m.group(1))
            pdf_by_idx.setdefault(idx, []).append(p)
        else:
            extra_files.append(p.name)

if extra_files:
    print(f"[WARN] Unindexed PDFs: {extra_files}")

def norm_words(s):
    return set(re.findall(r"[a-z0-9]+", (s or "").lower()))

pdf_issues = []
for idx in range(1, 31):
    r = ref_by_idx[idx]
    d = r["itemData"]
    doi = d["DOI"]
    title = d["title"]
    yr = d["issued"]["date-parts"][0][0]
    auth0 = d["author"][0]["family"] if d.get("author") else ""

    plist = pdf_by_idx.get(idx, [])
    if len(plist) != 1:
        pdf_issues.append((idx, f"Expected 1 PDF, found {len(plist)}: {[x.name for x in plist]}"))
        print(f"[{idx:02d}] FAIL: count={len(plist)}")
        continue

    p = plist[0]
    try:
        doc = fitz.open(str(p))
        pages = len(doc)
        text_p12 = ""
        for pi in range(min(3, pages)):
            text_p12 += "\n" + doc[pi].get_text("text")
        full_last = doc[-1].get_text("text") if pages > 0 else ""
        doc.close()
    except Exception as e:
        pdf_issues.append((idx, f"Corrupt PDF {p.name}: {e}"))
        print(f"[{idx:02d}] CORRUPT: {p.name} ({e})")
        continue

    clean_txt = re.sub(r"\s+", " ", text_p12).strip()
    t_words = {w for w in re.findall(r"[a-z0-9]+", title.lower()) if len(w) > 3}
    pdf_words = set(re.findall(r"[a-z0-9]+", (clean_txt + " " + full_last).lower()))
    matched = t_words & pdf_words
    cov = len(matched) / max(1, len(t_words))

    auth_toks = [w for w in re.findall(r"[a-z]+", auth0.lower()) if len(w) > 2]
    has_auth = any(at in clean_txt.lower() for at in auth_toks) if auth_toks else True
    has_doi = doi.lower() in (clean_txt + " " + full_last).lower()
    has_yr = str(yr) in clean_txt

    # Look for year printed inside PDF if different
    yrs_found = sorted(set(re.findall(r"\b(19\d\d|20[0-2]\d)\b", clean_txt[:2000])))

    status = "OK"
    notes = []
    if cov < 0.65:
        status = "WARN_LOW_TITLE_MATCH"
        notes.append(f"title_cov={cov:.0%}")
    if not has_auth:
        status = "WARN_NO_AUTHOR"
        notes.append(f"missing auth '{auth0}'")
    if pages <= 2:
        notes.append(f"SHORT({pages}pp)")
    if not clean_txt:
        status = "SCANNED_NO_OCR"
        notes.append("0 extractable chars (image PDF)")

    flag = " | ".join(notes) if notes else f"title_cov={cov:.0%}, auth={has_auth}, doi_in_pdf={has_doi}, yr_in_pdf={has_yr}"
    print(f"[{idx:02d}] {status:20s} | {pages:2d}pp | {p.name[:40]:40s} | {flag}")
    if not status.startswith("OK"):
        pdf_issues.append((idx, f"{p.name}: {flag} | snippet={clean_txt[:180]!r}"))

    # Check specific potential discrepancies (published-online vs volume year, etc.)
    if idx in (15, 16, 20, 26, 27):
        print(f"      -> Meta: {auth0} ({yr}), '{title[:75]}', {d.get('container-title')} DOI={doi}")
        print(f"      -> PDF snippet: {clean_txt[:260]!r}")

print("\n" + "=" * 90)
print("2. CONSISTENCY: JSON vs BIB vs RIS (root paper_juti & referensi/)")
print("=" * 90)
for fn in ["references_mendeley_30.bib", "references_mendeley_30.ris"]:
    b1 = (PAPER_DIR / fn).read_bytes()
    b2 = (REF_DIR / fn).read_bytes()
    print(f"  {fn}: root_vs_referensi_identical = {b1 == b2}")
    txt = b1.decode("utf-8")
    dois_in_file = re.findall(r"(?:doi\s*=\s*\{|DO\s*-\s*)([^\}\r\n]+)", txt, re.I)
    json_dois = [r["itemData"]["DOI"] for r in refs]
    norm_f = [x.strip().lower() for x in dois_in_file]
    norm_j = [x.strip().lower() for x in json_dois]
    print(f"    DOIs count={len(norm_f)}/30, exact_match_with_json={norm_f == norm_j}")
    if norm_f != norm_j:
        for k, (a, b) in enumerate(zip(norm_f, norm_j), 1):
            if a != b:
                print(f"      DIFF at [{k}]: file={a} vs json={b}")

print("\n" + "=" * 90)
print("3. DOCX STATUS (MAIN vs V2) + CITATION CONTEXT AUDIT")
print("=" * 90)
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
for dname in ["JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light.docx", "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v2.docx"]:
    dp = PAPER_DIR / dname
    if not dp.exists():
        print(f"  {dname}: MISSING")
        continue
    with zipfile.ZipFile(dp, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        p1 = "".join(t.text or "" for t in list(root.find(f"{{{W}}}body"))[1].findall(f".//{{{W}}}t"))
        instrs = [el.text or "" for el in root.findall(f".//{{{W}}}instrText")]
        csls = [s for s in instrs if "ADDIN CSL_CITATION " in s]
        bibs = [s for s in instrs if "ADDIN Mendeley Bibliography" in s]
        # Extract references paragraphs text
        bib_dois = []
        full_t = " ".join(t.text or "" for t in root.findall(f".//{{{W}}}t"))
        has_jovanovic = "Jovanovi" in full_t
        has_fu = "Fu et al." in full_t
        has_harth = "Harth" in full_t
        print(f"  {dname}: size={dp.stat().st_size//1024}KB | P[1]={p1!r} | csl={len(csls)} | bib={len(bibs)} | has_Jovanovic={has_jovanovic} | has_Fu={has_fu} | has_Harth={has_harth}")

print("\n--- Inspecting ALL 41 CSL_CITATION occurrences & surrounding sentence in _v2.docx ---")
dp_v2 = PAPER_DIR / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v2.docx"
with zipfile.ZipFile(dp_v2, "r") as z:
    root = etree.fromstring(z.read("word/document.xml"))
    body = root.find(f"{{{W}}}body")
    cite_num = 0
    for ch in body:
        if ch.tag.split("}")[-1] != "p":
            continue
        # Walk runs in paragraph to pair text context with CSL_CITATION
        p_text = ""
        p_csls = []
        for el in ch.iter():
            tag = el.tag.split("}")[-1]
            if tag == "t" and el.text:
                p_text += el.text
            elif tag == "instrText" and el.text and "ADDIN CSL_CITATION " in el.text:
                obj = json.loads(el.text.split("ADDIN CSL_CITATION ", 1)[1].strip())
                dois = [ci["itemData"]["DOI"] for ci in obj["citationItems"]]
                lbl = obj["mendeley"]["formattedCitation"]
                p_csls.append((lbl, dois))
        for lbl, dois in p_csls:
            cite_num += 1
            print(f"  Cite #{cite_num:02d} {lbl:12s} | DOIs={dois}")
            print(f"     Context: {p_text[:220]!r}")

    # Also check References paragraphs in _v2.docx vs verified_references_30.json
    print("\n--- Checking all 30 References paragraphs inside _v2.docx ---")
    ref_paras = []
    in_refs = False
    for ch in body:
        if ch.tag.split("}")[-1] == "p":
            txt = "".join(t.text or "" for t in ch.findall(f".//{{{W}}}t"))
            if txt.strip() == "References":
                in_refs = True
                continue
            if in_refs and txt.strip():
                ref_paras.append(txt.strip())
    print(f"  Found {len(ref_paras)} reference paragraphs in _v2.docx.")
    mismatches = 0
    for i, rp in enumerate(ref_paras, 1):
        exp = ref_by_idx[i]["ieee_plain"]
        # Normalize tab after [i]
        rp_norm = re.sub(r"^\[(\d+)\]\s*", r"[\1] ", rp)
        exp_norm = f"[{i}] {exp}"
        if rp_norm != exp_norm:
            mismatches += 1
            print(f"  [DIFF #{i}] DOCX: {rp_norm}\n           JSON: {exp_norm}")
    print(f"  Reference text exact match vs JSON: {len(ref_paras)-mismatches}/30")

print("\n" + "=" * 90)
print(f"SUMMARY: pdf_issues={len(pdf_issues)}")
for it in pdf_issues:
    print(" ", it)
