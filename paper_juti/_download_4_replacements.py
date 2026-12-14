"""
_download_4_replacements.py
Fetches live CrossRef metadata AND downloads + PyMuPDF-verifies the 4 Open-Access
peer-reviewed replacement papers for slots [15], [16], [26], and [27].
"""

import json
import re
import ssl
import urllib.parse
import urllib.request
from pathlib import Path
import fitz

REF_DIR = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti\referensi")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
CTX = ssl.create_default_context()

CANDIDATES = [
    (15, "10.3390/s21082631", [
        "https://www.mdpi.com/1424-8220/21/8/2631/pdf",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC8069348/pdf/",
    ]),
    (15_2, "10.3390/electronics12244968", [
        "https://www.mdpi.com/2079-9292/12/24/4968/pdf",
    ]),
    (16, "10.1016/j.eswa.2021.115618", [
        "https://arxiv.org/pdf/1912.12676.pdf",
    ]),
    (26, "10.52825/scp.v2i.120", [
        "https://www.tib-op.org/ojs/index.php/scp/article/download/120/279",
    ]),
    (27, "10.3311/pptr.17454", [
        "https://pp.bme.hu/tr/article/download/17454/9521",
    ]),
]

out_meta = {}
for slot, doi, urls in CANDIDATES:
    print(f"\n=== Slot [{slot}] DOI: {doi} ===", flush=True)
    cr_u = f"https://api.crossref.org/works/{urllib.parse.quote(doi)}"
    cr = json.loads(urllib.request.urlopen(urllib.request.Request(cr_u, headers={"User-Agent": UA}), timeout=15, context=CTX).read().decode("utf-8"))["message"]
    title = (cr.get("title") or [""])[0]
    journal = (cr.get("container-title") or [""])[0]
    yr = (cr.get("published", {}).get("date-parts", [[0]])[0] or [0])[0]
    authors = [f"{a.get('given','')} {a.get('family','')}".strip() for a in (cr.get("author") or [])]
    print(f"  Title:   {title}")
    print(f"  Authors: {', '.join(authors[:5])}")
    print(f"  Journal: {journal} ({yr}) | vol={cr.get('volume')} issue={cr.get('issue')} page={cr.get('page')}")

    # Try Unpaywall PDF URL first as backup
    try:
        upw = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email=farell.alvaro@student.pradita.ac.id",
            headers={"User-Agent": UA}
        ), timeout=10, context=CTX).read().decode("utf-8"))
        for loc in ([upw.get("best_oa_location")] + (upw.get("oa_locations") or [])):
            if loc and loc.get("url_for_pdf") and loc["url_for_pdf"] not in urls:
                urls.append(loc["url_for_pdf"])
    except Exception:
        pass

    tmp_pdf = REF_DIR / f"_test_slot_{slot}.pdf"
    ok = False
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/pdf,*/*;q=0.8"})
            with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
                data = r.read()
                if len(data) > 20_000 and data[:5] == b"%PDF-":
                    tmp_pdf.write_bytes(data)
                    doc = fitz.open(str(tmp_pdf))
                    pages = len(doc)
                    txt = (doc[0].get_text("text") + " " + (doc[1].get_text("text") if pages > 1 else "")).replace("\n", " ")
                    doc.close()
                    has_abc = ("bee colony" in txt.lower() or "swarm" in txt.lower())
                    print(f"  PDF OK:  {pages} pp, {len(data)//1024} KB | url={u[:75]}")
                    print(f"  Snippet: {txt[:130]!r} | swarm/bee={has_abc}")
                    out_meta[str(slot)] = {
                        "doi": doi, "title": title, "journal": journal, "year": yr,
                        "authors": authors, "pdf_url": u, "pages": pages, "size_kb": len(data)//1024,
                        "tmp_file": tmp_pdf.name, "has_swarm_bee": has_abc,
                    }
                    ok = True
                    break
        except Exception as e:
            print(f"  Skip {u[:60]} -> {str(e)[:60]}")
    if not ok:
        print("  [FAIL] Could not download valid PDF")

Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti\_verified_4_slots.json").write_text(
    json.dumps(out_meta, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("\n[DONE]")
