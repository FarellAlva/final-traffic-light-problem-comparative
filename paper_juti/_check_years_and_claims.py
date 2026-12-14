import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
import fitz

PAPER_DIR = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti")
REF_DIR = PAPER_DIR / "referensi"
refs = json.loads((PAPER_DIR / "verified_references_30.json").read_text(encoding="utf-8"))

print("=== 1. CROSSREF METADATA (PRINT vs ONLINE vs ISSUED vs PDF PAGE 1) ===")
pdf_by_idx = {}
for p in REF_DIR.glob("*.pdf"):
    m = re.match(r"^(\d+)_", p.name)
    if m:
        pdf_by_idx[int(m.group(1))] = p

for r in refs:
    idx = r["index"]
    d = r["itemData"]
    doi = d["DOI"]
    our_y = d["issued"]["date-parts"][0][0]
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
    msg = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Checker/1.0"}), timeout=15).read())["message"]
    pp = (msg.get("published-print", {}).get("date-parts", [[None]])[0] or [None])[0]
    po = (msg.get("published-online", {}).get("date-parts", [[None]])[0] or [None])[0]
    iss = (msg.get("issued", {}).get("date-parts", [[None]])[0] or [None])[0]

    doc = fitz.open(str(pdf_by_idx[idx]))
    p1 = doc[0].get_text("text")[:800].replace("\n", " ")
    doc.close()

    diff = ""
    if str(iss) != str(our_y) or (pp is not None and str(pp) != str(our_y)):
        diff = f"  <-- YEAR MISMATCH! our={our_y}, print={pp}, online={po}, issued={iss}"
    print(f"[{idx:02d}] our={our_y} | print={pp} online={po} issued={iss} | vol={d.get('volume')} iss={d.get('issue')} pg={d.get('page')}{diff}")
    if diff:
        print(f"     PDF hdr: {p1[:180]!r}")

print("\n=== 2. CHECKING ABSTRACT / RESULTS / ERROR METRICS OF [15], [16], [26], [27], [13], [14] ===")
for idx in [13, 14, 15, 16, 26, 27]:
    doc = fitz.open(str(pdf_by_idx[idx]))
    full = "\n".join(pg.get_text("text") for pg in doc)
    doc.close()
    print(f"\n--- [{idx}] {pdf_by_idx[idx].name} ---")
    # Print abstract + conclusion/results lines mentioning algorithm, MAPE, RMSE, error, %
    for kw in ["abstract", "MAPE", "RMSE", "conclu", "PSO", "swarm", "ABC", "bee", "Grey", "non-lane"]:
        matches = [m.group(0).replace("\n", " ") for m in re.finditer(rf".{{0,80}}{kw}.{{0,120}}", full, re.I | re.S)]
        if matches:
            print(f"  [{kw}]: {matches[0][:210]!r}")
