"""
paper_juti/build_verified_bibliography_v10.py
Extends frozen v9 verified_references_39.json ([1]..[39] untouched) with 5 foundational
CrossRef-verified peer-reviewed references ([40]..[44]) required for v10:
  [40] Nelder & Mead (1965), The Computer Journal, 10.1093/comjnl/7.4.308
  [41] Hansen & Ostermeier (2001), Evolutionary Computation (CMA-ES), 10.1162/106365601750190398
  [42] Deb et al. (2002), IEEE Trans. Evol. Comput. (NSGA-II), 10.1109/4235.996017
  [43] Coello Coello et al. (2004), IEEE Trans. Evol. Comput. (MOPSO), 10.1109/TEVC.2004.826067
  [44] Rockafellar & Uryasev (2000), Journal of Risk (CVaR), 10.21314/JOR.2000.038

Outputs:
  - paper_juti/verified_references_44.json
  - paper_juti/references_mendeley_44.bib
  - paper_juti/references_mendeley_44.ris
Also checks OpenAlex OA links for [40]..[44] into paper_juti/referensi/.
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT_DIR))
from build_verified_bibliography import (
    HEADERS,
    build_ieee_parts,
    clean_text,
    extract_year,
    fetch_crossref,
)

NEW_REFS = [
    ("nelder1965simplex", "10.1093/comjnl/7.4.308"),
    ("hansen2001cmaes", "10.1162/106365601750190398"),
    ("deb2002nsga2", "10.1109/4235.996017"),
    ("coello2004mopso", "10.1109/TEVC.2004.826067"),
    ("rockafellar2000cvar", "10.21314/JOR.2000.038"),
]


def serialize_bib_ris(ref: dict):
    idata = ref["itemData"]
    citekey = ref["citekey"]
    csl_type = idata.get("type", "article-journal")
    authors_csl = idata["author"]
    title = idata["title"]
    container = idata["container-title"]
    year = idata["issued"]["date-parts"][0][0]
    vol = idata.get("volume", "")
    iss = idata.get("issue", "")
    page = idata.get("page", "")
    publisher = ref.get("publisher", "") or idata.get("publisher", "")
    doi_clean = idata.get("DOI", "")

    bib_type = (
        "techreport" if csl_type == "report"
        else ("misc" if csl_type == "software"
              else ("incollection" if csl_type == "chapter"
                    else ("inproceedings" if csl_type == "paper-conference" else "article")))
    )
    bib_authors = " and ".join(
        f"{a['family']}, {a['given']}" if a.get("given") else a["family"] for a in authors_csl
    )
    venue_field = (
        "institution" if bib_type == "techreport"
        else ("howpublished" if bib_type == "misc"
              else ("booktitle" if bib_type in ("inproceedings", "incollection") else "journal"))
    )
    bib_lines = [
        f"@{bib_type}{{{citekey},",
        f"  author    = {{{bib_authors}}},",
        f"  title     = {{{title}}},",
        f"  {venue_field:<12s} = {{{container}}},",
        f"  year      = {{{year}}},",
    ]
    if vol:
        bib_lines.append(f"  volume    = {{{vol}}},")
    if iss:
        bib_lines.append(f"  number    = {{{iss}}},")
    if page:
        bib_lines.append(f"  pages     = {{{page}}},")
    if publisher:
        bib_lines.append(f"  publisher = {{{publisher}}},")
    if doi_clean:
        bib_lines.append(f"  doi       = {{{doi_clean}}}")
    bib_lines.append("}")

    ris_ty = (
        "RPRT" if csl_type == "report"
        else ("COMP" if csl_type == "software"
              else ("CHAP" if csl_type == "chapter"
                    else ("CONF" if csl_type == "paper-conference" else "JOUR")))
    )
    ris_lines = [f"TY  - {ris_ty}", f"TI  - {title}"]
    for a in authors_csl:
        ris_lines.append(f"AU  - {a['family']}, {a['given']}" if a.get("given") else f"AU  - {a['family']}")
    ris_lines.append(f"T2  - {container}")
    ris_lines.append(f"PY  - {year}")
    if vol:
        ris_lines.append(f"VL  - {vol}")
    if iss:
        ris_lines.append(f"IS  - {iss}")
    if page:
        if "-" in page:
            sp, ep = page.split("-", 1)
            ris_lines.append(f"SP  - {sp}")
            ris_lines.append(f"EP  - {ep}")
        else:
            ris_lines.append(f"SP  - {page}")
    if publisher:
        ris_lines.append(f"PB  - {publisher}")
    if doi_clean:
        ris_lines.append(f"DO  - {doi_clean}")
        ris_lines.append(f"UR  - https://doi.org/{doi_clean}")
    ris_lines.append("ER  - ")
    return "\n".join(bib_lines), "\n".join(ris_lines)


def try_fetch_oa_pdf(idx: int, citekey: str, doi: str, ref_dir: Path):
    """Attempts to download a legal Open-Access PDF via OpenAlex metadata."""
    out_pdf = ref_dir / f"{idx:02d}_{citekey}.pdf"
    if out_pdf.exists() and out_pdf.stat().st_size > 10000:
        print(f"    [OA PDF] Already exists: {out_pdf.name}")
        return True
    try:
        oa_url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi, safe='')}"
        req = urllib.request.Request(oa_url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        pdf_urls = []
        best = data.get("best_oa_location") or {}
        if best.get("pdf_url"):
            pdf_urls.append(best["pdf_url"])
        for loc in data.get("locations", []):
            if loc.get("pdf_url") and loc["pdf_url"] not in pdf_urls:
                pdf_urls.append(loc["pdf_url"])
        for u in pdf_urls:
            try:
                r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; AcademicRefBot/1.0)"})
                with urllib.request.urlopen(r, timeout=20) as resp:
                    blob = resp.read()
                if blob[:4] == b"%PDF" and len(blob) > 15000:
                    out_pdf.write_bytes(blob)
                    print(f"    [OA PDF] Downloaded {out_pdf.name} ({len(blob)//1024} KB) from {u[:65]}")
                    return True
            except Exception:
                continue
        print(f"    [OA PDF] No direct OA PDF available for [{idx}] {doi}")
    except Exception as e:
        print(f"    [OA PDF] Lookup skipped/failed for [{idx}] {doi}: {e}")
    return False


def main():
    refs_39 = json.loads((OUT_DIR / "verified_references_39.json").read_text(encoding="utf-8"))
    refs = list(refs_39)
    ref_dir = OUT_DIR / "referensi"
    ref_dir.mkdir(exist_ok=True)

    print(f"[BIB-v10] Preserving [1]..[39] verbatim and verifying [40]..[44] via CrossRef...")
    for offset, (citekey, doi) in enumerate(NEW_REFS, start=40):
        msg = fetch_crossref(doi)
        raw_type = msg.get("type", "journal-article")
        csl_type = (
            "chapter" if raw_type == "book-chapter"
            else ("paper-conference" if raw_type == "proceedings-article" else "article-journal")
        )
        title = clean_text(msg.get("title", [""])[0])
        container = clean_text(msg.get("container-title", [""])[0])
        year = extract_year(msg)
        vol = clean_text(str(msg.get("volume", "")))
        iss = clean_text(str(msg.get("issue", "")))
        page = clean_text(str(msg.get("page", "") or msg.get("article-number", "")))
        page_disp = page.replace("-", "–") if "-" in page else page
        doi_clean = clean_text(msg.get("DOI", doi))
        publisher = clean_text(msg.get("publisher", ""))
        authors_csl = []
        for a in msg.get("author", []):
            fam = clean_text(a.get("family", ""))
            if fam.isupper() and len(fam) > 2:
                fam = fam.title()
            giv = clean_text(a.get("given", ""))
            if fam:
                authors_csl.append({
                    "dropping-particle": "", "family": fam, "given": giv,
                    "non-dropping-particle": "", "parse-names": False, "suffix": "",
                })
        item_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://doi.org/{doi_clean.lower()}"))
        item_data = {
            "author": authors_csl,
            "container-title": container,
            "id": f"ITEM-{offset}",
            "issued": {"date-parts": [[year]]},
            "title": title,
            "type": csl_type,
            "DOI": doi_clean,
        }
        if vol:
            item_data["volume"] = vol
        if iss:
            item_data["issue"] = iss
        if page:
            item_data["page"] = page

        ieee_segs = build_ieee_parts({**item_data, "page": page_disp})
        plain_ieee = "".join(t for t, _ in ieee_segs)
        refs.append({
            "index": offset,
            "citekey": citekey,
            "uuid": item_uuid,
            "uri": f"http://www.mendeley.com/documents/?uuid={item_uuid}",
            "publisher": publisher,
            "itemData": item_data,
            "ieee_segments": ieee_segs,
            "ieee_plain": plain_ieee,
        })
        print(f"  [{offset:02d}] OK ({year}) {plain_ieee}")
        try_fetch_oa_pdf(offset, citekey, doi_clean, ref_dir)
        time.sleep(0.1)

    bib_entries, ris_entries = [], []
    for r in refs:
        b, ri = serialize_bib_ris(r)
        bib_entries.append(b)
        ris_entries.append(ri)

    (OUT_DIR / "verified_references_44.json").write_text(
        json.dumps(refs, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "references_mendeley_44.bib").write_text("\n\n".join(bib_entries) + "\n", encoding="utf-8")
    (OUT_DIR / "references_mendeley_44.ris").write_text("\n\n".join(ris_entries) + "\n", encoding="utf-8")
    # Sync references_mendeley_44.bib/.ris into referensi/ too
    (ref_dir / "references_mendeley_44.bib").write_text("\n\n".join(bib_entries) + "\n", encoding="utf-8")
    (ref_dir / "references_mendeley_44.ris").write_text("\n\n".join(ris_entries) + "\n", encoding="utf-8")
    print(f"\n[SUCCESS] Verified & exported ALL 44/44 references -> verified_references_44.json / .bib / .ris")


if __name__ == "__main__":
    main()
