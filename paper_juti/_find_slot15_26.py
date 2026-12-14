import json, ssl, urllib.parse, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AcademicOAFinder/1.0 (mailto:farell.alvaro@student.pradita.ac.id)"
CTX = ssl.create_default_context()

def probe(queries):
    for label, q in queries:
        print(f"\n=== {label}: {q} ===", flush=True)
        url = "https://api.crossref.org/works?" + urllib.parse.urlencode({
            "query": q,
            "filter": "type:journal-article,from-pub-date:2015-01-01",
            "rows": "20",
            "mailto": "farell.alvaro@student.pradita.ac.id",
        })
        items = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=15, context=CTX).read().decode("utf-8"))["message"]["items"]
        shown = 0
        for it in items:
            doi = it.get("DOI", "")
            title = (it.get("title") or [""])[0]
            journal = (it.get("container-title") or [""])[0]
            tl = title.lower()
            if label == "SLOT15" and not (("bee" in tl or "abc" in tl or "swarm" in tl) and ("traffic" in tl and ("signal" in tl or "light" in tl or "intersection" in tl))):
                continue
            if label == "SLOT26" and not (("calibrat" in tl or "heterogeneous" in tl or "mixed traffic" in tl) and ("traffic" in tl or "intersection" in tl or "microscopic" in tl)):
                continue
            try:
                u = f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email=farell.alvaro@student.pradita.ac.id"
                upw = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=8, context=CTX).read().decode("utf-8"))
                if not upw.get("is_oa"):
                    continue
                locs = ([upw["best_oa_location"]] if upw.get("best_oa_location") else []) + (upw.get("oa_locations") or [])
                for loc in locs:
                    pdf_u = (loc or {}).get("url_for_pdf")
                    if not pdf_u or "sciencedirect.com" in pdf_u.lower():
                        continue
                    try:
                        req = urllib.request.Request(pdf_u, headers={"User-Agent": UA, "Range": "bytes=0-1024"})
                        with urllib.request.urlopen(req, timeout=8, context=CTX) as r:
                            if r.read(1024)[:5] == b"%PDF-":
                                yr = (it.get("published", {}).get("date-parts", [[0]])[0] or [0])[0]
                                auth0 = (it.get("author") or [{}])[0].get("family", "")
                                print(f"  [OK:{upw.get('oa_status')}] {yr} | {auth0} | {journal} | {doi}", flush=True)
                                print(f"     Title: {title}", flush=True)
                                print(f"     PDF:   {pdf_u}", flush=True)
                                shown += 1
                                break
                    except Exception:
                        pass
            except Exception:
                pass
            if shown >= 4:
                break

probe([
    ("SLOT15", "artificial bee colony traffic signal timing optimization"),
    ("SLOT15", "bee colony optimization urban traffic light control"),
    ("SLOT26", "calibration microscopic simulation heterogeneous mixed traffic intersection"),
])
