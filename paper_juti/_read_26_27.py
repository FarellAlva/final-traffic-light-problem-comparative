import fitz, pathlib, json, urllib.request, urllib.parse

REF = pathlib.Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti\referensi")

for fn, pages in [
    ("26_Harth_2022_Automated_Calibration_of_Traffic_Demand_and_Traffic.pdf", [10, 11, 12, 13]),
    ("27_Jithender_2022_Estimation_of_Queue_Length_at_Signalized_Intersection.pdf", [5, 6, 7]),
    ("15_Fu_2021_How_to_Improve_Urban_Intelligent_Traffic_Swarm.pdf", [0, 1, 9, 10]),
]:
    d = fitz.open(str(REF / fn))
    print("=" * 85)
    print(fn)
    for pi in pages:
        if pi < len(d):
            print(f"--- Page {pi+1} ---")
            print(d[pi].get_text("text")[:1700])
    d.close()

# Also check CrossRef journal-issue for [20] and [27]
for idx, doi in [(20, "10.1007/s11042-023-17234-4"), (27, "10.3311/pptr.17454"), (2, "10.1007/s10462-026-11497-7"), (17, "10.3390/su18073514"), (26, "10.52825/scp.v2i.120")]:
    msg = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}", headers={"User-Agent": "C/1.0"})).read())["message"]
    print(f"[{idx}] ji={msg.get('journal-issue')} issued={msg.get('issued')} p-print={msg.get('published-print')} p-online={msg.get('published-online')}")
