"""
_find_4_oa_replacements.py
1. Audits all PDFs currently in paper_juti/referensi/ with PyMuPDF.
2. Searches CrossRef for genuine, peer-reviewed, directly downloadable Gold Open Access
   journal articles (PLOS ONE, Scientific Reports, MDPI, IEEE Access, Hindawi/Wiley OA,
   SpringerOpen, Tech Science Press) for slots [15], [16], [26], and [27], verifying
   BOTH live CrossRef DOI metadata AND live direct %PDF- downloadability!
"""

import json
import re
import ssl
import urllib.parse
import urllib.request
from pathlib import Path
import fitz

REF_DIR = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti\referensi")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AcademicOAFinder/1.0 (mailto:farell.alvaro@student.pradita.ac.id)"
CTX = ssl.create_default_context()

print("=== 1. AUDITING EXISTING PDFs IN paper_juti/referensi/ ===")
for p in sorted(REF_DIR.glob("*.pdf"), key=lambda x: int(re.match(r"^(\d+)_", x.name).group(1)) if re.match(r"^(\d+)_", x.name) else 999):
    try:
        doc = fitz.open(str(p))
        pages = len(doc)
        snip = doc[0].get_text("text")[:110].replace("\n", " ").strip()
        doc.close()
        print(f"  {p.name[:42]:42s} | {pages:2d}pp | {p.stat().st_size//1024:5d}KB | {snip[:68]!r}")
    except Exception as e:
        print(f"  {p.name[:42]:42s} | ERR: {e}")


def search_crossref_oa(query: str, rows: int = 12):
    url = (
        "https://api.crossref.org/works?"
        + urllib.parse.urlencode({
            "query": query,
            "filter": "type:journal-article,from-pub-date:2019-01-01",
            "rows": str(rows),
            "mailto": "farell.alvaro@student.pradita.ac.id",
        })
    )
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    data = json.loads(urllib.request.urlopen(req, timeout=15, context=CTX).read().decode("utf-8"))
    return data["message"]["items"]


def check_unpaywall_pdf(doi: str):
    try:
        u = f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email=farell.alvaro@student.pradita.ac.id"
        upw = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=10, context=CTX).read().decode("utf-8"))
        if not upw.get("is_oa"):
            return None, None
        locs = ([upw["best_oa_location"]] if upw.get("best_oa_location") else []) + (upw.get("oa_locations") or [])
        for loc in locs:
            if not loc:
                continue
            pdf_u = loc.get("url_for_pdf")
            if pdf_u and "sciencedirect.com" not in pdf_u.lower():
                # Quick HEAD/Range check to prove direct %PDF- download works without Cloudflare block!
                try:
                    req = urllib.request.Request(pdf_u, headers={"User-Agent": UA, "Accept": "application/pdf", "Range": "bytes=0-1024"})
                    with urllib.request.urlopen(req, timeout=10, context=CTX) as r:
                        chunk = r.read(1024)
                        if chunk[:5] == b"%PDF-":
                            return pdf_u, upw.get("oa_status", "oa")
                except Exception:
                    pass
        # Also test direct PMC/PLOS/Nature/MDPI patterns
        dlow = doi.lower()
        for cand in [
            (f"https://www.nature.com/articles/{doi.split('/',1)[1]}.pdf" if dlow.startswith("10.1038/s41598-") else None),
            (f"https://journals.plos.org/plosone/article/file?id={doi}&type=printable" if dlow.startswith("10.1371/journal.pone.") else None),
        ]:
            if cand:
                try:
                    req = urllib.request.Request(cand, headers={"User-Agent": UA, "Range": "bytes=0-1024"})
                    with urllib.request.urlopen(req, timeout=10, context=CTX) as r:
                        if r.read(1024)[:5] == b"%PDF-":
                            return cand, "gold"
                except Exception:
                    pass
    except Exception:
        pass
    return None, None


SLOTS = [
    (15, "artificial bee colony traffic signal control optimization urban intersection"),
    (16, "queue length delay balancing traffic signal control optimization urban intersection"),
    (26, "calibration microscopic traffic simulation heterogeneous mixed traffic motorcycles SUMO"),
    (27, "calibration microscopic traffic simulation lane signalized intersection validation"),
]

print("\n=== 2. SEARCHING VERIFIED DIRECTLY-DOWNLOADABLE GOLD OA REPLACEMENTS ===")
found = {}
for slot, q in SLOTS:
    print(f"\n--- Slot [{slot}] Query: {q} ---")
    items = search_crossref_oa(q, rows=15)
    hits = []
    for it in items:
        doi = it.get("DOI", "")
        title = (it.get("title") or [""])[0]
        journal = (it.get("container-title") or [""])[0]
        yr = (it.get("published", {}).get("date-parts", [[0]])[0] or [0])[0]
        if not doi or not journal or not it.get("author"):
            continue
        # Prefer strong recognized OA/peer-reviewed journals
        pdf_u, oa_st = check_unpaywall_pdf(doi)
        if pdf_u:
            auth0 = it["author"][0].get("family", "")
            print(f"  [OA-OK:{oa_st}] {yr} | {auth0} | {journal} | {doi}")
            print(f"     Title: {title[:95]}")
            print(f"     PDF:   {pdf_u[:95]}")
            hits.append({"doi": doi, "title": title, "journal": journal, "year": yr, "author0": auth0, "pdf_url": pdf_u, "oa_status": oa_st})
            if len(hits) >= 4:
                break
    found[slot] = hits

Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti\_oa_candidates_4.json").write_text(
    json.dumps(found, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("\n[DONE] Saved verified OA replacement candidates to _oa_candidates_4.json")
