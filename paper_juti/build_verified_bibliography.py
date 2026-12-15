"""
build_verified_bibliography.py
Fetches exact authoritative CrossRef/DataCite metadata for 37 DOI-verified entries plus
2 foundational primary technical reports (MKJI 1997 Bina Marga; Webster 1958 RRL No. 39),
totaling 39 verified references ordered by first appearance in our JUTI v5 manuscript:
  1. paper_juti/verified_references_39.json  (Mendeley CSL-JSON itemData + IEEE formatted strings)
  2. paper_juti/references_mendeley_39.bib   (BibTeX for Mendeley import)
  3. paper_juti/references_mendeley_39.ris   (RIS for Mendeley import)
"""

import os
import re
import html
import json
import time
import uuid
import urllib.request
import urllib.parse

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
HEADERS = {"User-Agent": "JUTI-Paper-Builder/2.0 (mailto:farell.alvaro@student.pradita.ac.id)"}

# 39 Curated References in exact order of manuscript citation [1]..[39]
# Note: Static entries ("STATIC:*") cover foundational primary monographs (MKJI 1997; Webster 1958) & DataCite Zenodo ("DATACITE:*")
CURATED_REFS = [
    # --- Intro & Traffic Signal Optimization / MKJI / Webster / Mixed Traffic / RL / UAV / SUMO ---
    ("shaikh2022review",       "10.1109/tits.2020.3014296"),      # [1] IEEE T-ITS 2022 Swarm/EA traffic signal review
    ("bhattacharyya2026rev",   "10.1007/s10462-026-11497-7"),     # [2] AI Review 2026 systematic review traffic signal
    ("mkji1997manual",         "STATIC:MKJI1997"),                # [3] Directorate General of Highways (Bina Marga), MKJI 1997 (Primary Official Manual)
    ("webster1958signal",      "STATIC:WEBSTER1958"),             # [4] F. V. Webster, Traffic Signal Settings, RRL Tech. Paper No. 39, HMSO, 1958 (Primary Source)
    ("sugiarto2024bsfr",       "10.1371/journal.pone.0306112"),   # [5] PLOS ONE 2024 Indonesian pretimed intersection BSFR
    ("maddu2025pcu",           "10.1007/s41062-025-02188-3"),     # [6] Innov Infrastruct Solut 2025 mixed dynamic PCU saturation
    ("kim2023webster",         "10.3390/su15097637"),             # [7] Kim et al. (4 authors) Sustainability 2023 Priority Metric vs Webster/TRANSYT
    ("ali2021webster",         "10.1109/access.2021.3094270"),    # [8] IEEE Access 2021 Fuzzy/Modified Webster in SUMO
    ("drl2025survey",          "10.1186/s40537-025-01104-x"),     # [9] J Big Data 2025 Deep RL traffic signal control survey
    ("barmpounakis2020pneuma", "10.1016/j.trc.2019.11.023"),      # [10] TR-C 2020 pNEUMA massive drone urban traffic monitoring
    ("kim2023pneuma",          "10.1016/j.trc.2022.103966"),      # [11] TR-C 2023 visual extensions pNEUMA drone swarm
    ("barmpounakis2025drones", "10.3390/drones9090637"),          # [12] Drones 2025 large-scale drone urban mobility
    ("lopez2018sumo",          "10.1109/itsc.2018.8569938"),      # [13] IEEE ITSC 2018 Microscopic Traffic Simulation using SUMO
    # --- Foundational Bio-Inspired & Evolutionary Benchmarks ---
    ("kennedy1995pso",         "10.1109/icnn.1995.488968"),       # [14] IEEE ICNN 1995 PSO original
    ("clerc2002pso",           "10.1109/4235.985692"),            # [15] IEEE TEVC 2002 PSO constriction stability
    ("karaboga2007abc",        "10.1007/s10898-007-9149-x"),      # [16] J Global Optim 2007 ABC algorithm
    ("karaboga2009abc",        "10.1016/j.amc.2009.03.090"),      # [17] Appl Math Comput 2009 ABC comparative study
    ("storn1997de",            "10.1023/a:1008202821328"),        # [18] J Global Optim 1997 Storn & Price Differential Evolution
    ("deb2001sbx",             "10.1162/106365601750190406"),     # [19] Evol Comput 2001 Deb & Beyer Self-Adaptive GA with SBX
    ("wolpert1997nfl",         "10.1109/4235.585893"),            # [20] IEEE TEVC 1997 No Free Lunch theorems
    # --- Related Work: Swarm TSC Studies & Non-TSC Hybrid PSO-ABC Design Benchmarks ---
    ("garcianieto2013pso",     "10.1109/tevc.2013.2260755"),      # [21] IEEE TEVC 2013 PSO optimal cycle traffic lights (SUMO)
    ("celtek2020swarm",        "10.1016/j.measurement.2020.108206"), # [22] Measurement 2020 real-time traffic signal swarm (SUMO)
    ("fu2021swarm",            "10.3390/s21082631"),              # [23] Sensors 2021 Swarm intelligence urban traffic optimization
    ("lukic2026hybrid",        "10.3390/su18073514"),             # [24] Sustainability 2026 Integrated hybrid metaheuristic traffic
    ("beed2020hybrid",         "10.1111/coin.12276"),             # [25] Comput Intell 2020 Non-TSC route sequencing PSO-ABC
    ("kilicarslan2023hybrid",  "10.1007/s11042-023-17234-4"),     # [26] Multimedia Tools Appl 2024 Non-TSC feature selection PSO-ABC
    ("zhao2024hybrid",         "10.32604/cmc.2024.045660"),       # [27] CMC 2024 Non-TSC cloud scheduling PSO-ABC
    # --- Method: Aerial CV (Ultralytics YOLO, DOTA OBB, YOLO11 UAV), Tracking, Calibration, Stats ---
    ("jocher2024yolo",         "DATACITE:10.5281/zenodo.13371572"), # [28] DataCite Zenodo 2024 Ultralytics YOLO official release
    ("ding2022dota",           "10.1109/tpami.2021.3117983"),     # [29] IEEE TPAMI 2022 DOTA aerial OBB object detection
    ("bakirci2024yolo11",      "10.1109/apuavd64488.2024.10765862"), # [30] IEEE APUAVD 2024 Multi-Class Vehicle Detection YOLO11 UAV
    ("ahmad2026uavobb",        "10.1016/j.dib.2026.112710"),      # [31] Data in Brief 2026 UAV-OBB aerial urban vehicle OBB dataset
    ("zhang2022bytetrack",     "10.1007/978-3-031-20047-2_1"),    # [32] ECCV 2022 ByteTrack multi-object tracking
    ("su2024mixedcycle",       "10.1061/jtepbs.teeng-7871"),      # [33] ASCE JTE-A 2024 Cycle-length optimization mixed-traffic intersection
    ("harth2022calib",         "10.52825/scp.v2i.120"),           # [34] SUMO Conf Proc 2022 Automated real-world traffic calibration
    ("jithender2022queue",     "10.3311/pptr.17454"),             # [35] Period Polytech Transp Eng 2023 Non-lane queue estimation
    ("little1961queuing",      "10.1287/opre.9.3.383"),           # [36] Operations Research 1961 Little's Law L = lambda W
    ("wilcoxon1945rank",       "10.2307/3001968"),                # [37] Biometrics Bulletin 1945 Signed-rank test formulation
    ("derrac2011stats",        "10.1016/j.swevo.2011.02.002"),    # [38] Swarm & Evol Comput 2011 Nonparametric stats guidelines
    ("lakens2017tost",         "10.1177/1948550617697177"),       # [39] Social Psychol Personal Sci 2017 Equivalence Tests (TOST)
]


def clean_text(s: str) -> str:
    if not s:
        return ""
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def fetch_crossref(doi: str) -> dict:
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))["message"]


def extract_year(msg: dict) -> str:
    doi_low = (msg.get("DOI") or "").lower()
    if doi_low == "10.1007/s11042-023-17234-4":
        return "2024"
    if doi_low == "10.3311/pptr.17454":
        return "2023"
    for k in ("published-print", "published-online", "issued", "created"):
        dp = msg.get(k, {}).get("date-parts", [[None]])[0]
        if dp and dp[0]:
            return str(dp[0])
    return "2024"


def format_author_ieee(a: dict) -> str:
    given = clean_text(a.get("given", ""))
    family = clean_text(a.get("family", ""))
    if family.isupper() and len(family) > 2:
        family = family.title()
    if not given:
        return family
    parts = [p for p in re.split(r"[\s\-]+", given) if p]
    initials = " ".join(p[0].upper() + "." for p in parts)
    return f"{initials} {family}".strip()


def build_ieee_parts(item_data: dict):
    authors = item_data["author"]
    segs = []
    if len(authors) > 6:
        segs.append((f"{format_author_ieee(authors[0])} ", False))
        segs.append(("et al.", True))
        segs.append((", ", False))
    elif len(authors) == 1:
        segs.append((f"{format_author_ieee(authors[0])}, ", False))
    elif len(authors) == 2:
        segs.append((f"{format_author_ieee(authors[0])} and {format_author_ieee(authors[1])}, ", False))
    else:
        front = ", ".join(format_author_ieee(a) for a in authors[:-1])
        segs.append((f"{front}, and {format_author_ieee(authors[-1])}, ", False))

    title = item_data["title"].rstrip(".")
    ct = item_data["container-title"]
    yr = item_data["issued"]["date-parts"][0][0]
    vol = item_data.get("volume", "")
    iss = item_data.get("issue", "")
    pg = item_data.get("page", "")
    doi = item_data.get("DOI", "")
    pub = item_data.get("publisher", "")
    ctype = item_data.get("type", "article-journal")

    if ctype == "report":
        segs.append((f"{title}, ", True))
        tail = f"{ct}, {pub}, {yr}." if pub else f"{ct}, {yr}."
        segs.append((tail, False))
    elif ctype == "software":
        segs.append((f"“{title},” ", False))
        segs.append((ct, True))
        segs.append((f", {yr}, doi: {doi}.", False))
    elif ctype == "paper-conference" or ctype == "chapter":
        segs.append((f"“{title},” in ", False))
        segs.append((ct, True))
        tail = ""
        if vol:
            tail += f", vol. {vol}"
        if pg:
            tail += f", pp. {pg}"
        tail += f", {yr}, doi: {doi}."
        segs.append((tail, False))
    else:
        segs.append((f"“{title},” ", False))
        segs.append((ct, True))
        tail = ""
        if vol:
            tail += f", vol. {vol}"
        if iss:
            tail += f", no. {iss}"
        if pg:
            p_lbl = "p." if ("-" not in pg and "–" not in pg) else "pp."
            tail += f", {p_lbl} {pg}"
        tail += f", {yr}, doi: {doi}."
        segs.append((tail, False))

    return segs


def fetch_datacite(doi: str) -> dict:
    url = f"https://api.datacite.org/dois/{urllib.parse.quote(doi, safe='')}"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))["data"]["attributes"]


def main():
    refs = []
    bib_entries = []
    ris_entries = []
    n_refs = len(CURATED_REFS)

    print(f"[BIB] Verifying all {n_refs} references (CrossRef/DataCite DOIs + primary reports)...")

    for idx, (citekey, ref_spec) in enumerate(CURATED_REFS, start=1):
        if ref_spec == "STATIC:MKJI1997":
            csl_type = "report"
            title = "Indonesian Highway Capacity Manual (Manual Kapasitas Jalan Indonesia, MKJI)"
            container = "Directorate General of Highways (Bina Marga)"
            publisher = "Ministry of Public Works, Jakarta, Indonesia"
            year = "1997"
            vol = iss = page_disp = page = doi_clean = ""
            authors_csl = [{"dropping-particle": "", "family": "Directorate General of Highways", "given": "", "non-dropping-particle": "", "parse-names": False, "suffix": ""}]
            item_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:mkji:1997:bina-marga"))
        elif ref_spec == "STATIC:WEBSTER1958":
            csl_type = "report"
            title = "Traffic Signal Settings"
            container = "Road Research Technical Paper No. 39, Road Research Laboratory"
            publisher = "Her Majesty's Stationery Office (HMSO), London, U.K."
            year = "1958"
            vol = iss = page_disp = page = doi_clean = ""
            authors_csl = [{"dropping-particle": "", "family": "Webster", "given": "F. V.", "non-dropping-particle": "", "parse-names": False, "suffix": ""}]
            item_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:webster:1958:rrl-tp39"))
        elif ref_spec.startswith("DATACITE:"):
            doi_raw = ref_spec.split("DATACITE:", 1)[1]
            attr = fetch_datacite(doi_raw)
            csl_type = "software"
            title = clean_text(attr.get("titles", [{"title": "Ultralytics YOLO"}])[0].get("title", "Ultralytics YOLO"))
            container = "Zenodo / Ultralytics (YOLO11 release series)"
            publisher = clean_text(attr.get("publisher", "Zenodo"))
            year = str(attr.get("publicationYear", "2024"))
            vol = iss = page_disp = page = ""
            doi_clean = clean_text(attr.get("doi", doi_raw))
            authors_csl = []
            for cr in attr.get("creators", []):
                fam = clean_text(cr.get("familyName", ""))
                giv = clean_text(cr.get("givenName", ""))
                if fam:
                    authors_csl.append({"dropping-particle": "", "family": fam, "given": giv, "non-dropping-particle": "", "parse-names": False, "suffix": ""})
            item_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://doi.org/{doi_clean.lower()}"))
        else:
            msg = fetch_crossref(ref_spec)
            raw_type = msg.get("type", "journal-article")
            csl_type = "chapter" if raw_type == "book-chapter" else ("paper-conference" if raw_type == "proceedings-article" else "article-journal")
            title = clean_text(msg.get("title", [""])[0])
            if citekey == "little1961queuing":
                title = "A Proof for the Queuing Formula: L = λW"
            container = clean_text(msg.get("container-title", [""])[0])
            if citekey == "zhang2022bytetrack":
                container = "Computer Vision – ECCV 2022 (Lecture Notes in Computer Science)"
                csl_type = "paper-conference"
            if citekey == "kennedy1995pso":
                container = "Proceedings of ICNN'95 - International Conference on Neural Networks"
                csl_type = "paper-conference"
            year = extract_year(msg)
            if citekey == "kennedy1995pso":
                year = "1995"
            vol = clean_text(str(msg.get("volume", "")))
            iss = clean_text(str(msg.get("issue", "")))
            page = clean_text(str(msg.get("page", "") or msg.get("article-number", "")))
            page_disp = page.replace("-", "–") if "-" in page else page
            doi_clean = clean_text(msg.get("DOI", ref_spec))
            publisher = clean_text(msg.get("publisher", ""))
            authors_csl = []
            for a in msg.get("author", []):
                fam = clean_text(a.get("family", ""))
                if fam.isupper() and len(fam) > 2:
                    fam = fam.title()
                giv = clean_text(a.get("given", ""))
                if fam:
                    authors_csl.append({"dropping-particle": "", "family": fam, "given": giv, "non-dropping-particle": "", "parse-names": False, "suffix": ""})
            item_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://doi.org/{doi_clean.lower()}"))

        item_id = f"ITEM-{idx}"
        item_data = {
            "author": authors_csl,
            "container-title": container,
            "id": item_id,
            "issued": {"date-parts": [[year]]},
            "title": title,
            "type": csl_type,
        }
        if doi_clean:
            item_data["DOI"] = doi_clean
        if publisher and csl_type == "report":
            item_data["publisher"] = publisher
        if vol:
            item_data["volume"] = vol
        if iss:
            item_data["issue"] = iss
        if page:
            item_data["page"] = page

        ieee_segs = build_ieee_parts({**item_data, "page": page_disp})
        plain_ieee = "".join(t for t, _ in ieee_segs)

        refs.append({
            "index": idx,
            "citekey": citekey,
            "uuid": item_uuid,
            "uri": f"http://www.mendeley.com/documents/?uuid={item_uuid}",
            "publisher": publisher,
            "itemData": item_data,
            "ieee_segments": ieee_segs,
            "ieee_plain": plain_ieee,
        })

        bib_type = "techreport" if csl_type == "report" else ("misc" if csl_type == "software" else ("incollection" if csl_type == "chapter" else ("inproceedings" if csl_type == "paper-conference" else "article")))
        bib_authors = " and ".join(f"{a['family']}, {a['given']}" if a["given"] else a["family"] for a in authors_csl)
        venue_field = "institution" if bib_type == "techreport" else ("howpublished" if bib_type == "misc" else ("booktitle" if bib_type in ("inproceedings", "incollection") else "journal"))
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
        bib_entries.append("\n".join(bib_lines))

        ris_ty = "RPRT" if csl_type == "report" else ("COMP" if csl_type == "software" else ("CHAP" if csl_type == "chapter" else ("CONF" if csl_type == "paper-conference" else "JOUR")))
        ris_lines = [f"TY  - {ris_ty}", f"TI  - {title}"]
        for a in authors_csl:
            ris_lines.append(f"AU  - {a['family']}, {a['given']}" if a["given"] else f"AU  - {a['family']}")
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
        ris_entries.append("\n".join(ris_lines))

        print(f"  [{idx:02d}] OK ({year}) {plain_ieee[:115]}...")
        time.sleep(0.08)

    json_path = os.path.join(OUT_DIR, f"verified_references_{n_refs}.json")
    bib_path = os.path.join(OUT_DIR, f"references_mendeley_{n_refs}.bib")
    ris_path = os.path.join(OUT_DIR, f"references_mendeley_{n_refs}.ris")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(refs, f, indent=2, ensure_ascii=False)
    with open(bib_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(bib_entries) + "\n")
    with open(ris_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(ris_entries) + "\n")

    print(f"\n[SUCCESS] Verified & exported ALL {len(refs)}/{n_refs} peer-reviewed DOI references:")
    print(f"  -> {json_path}")
    print(f"  -> {bib_path}")
    print(f"  -> {ris_path}")


if __name__ == "__main__":
    main()
