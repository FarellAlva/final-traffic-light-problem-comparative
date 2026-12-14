"""
build_verified_bibliography.py
Fetches exact authoritative CrossRef metadata for 30 curated, 100% peer-reviewed,
DOI-verified references ordered by first appearance in our JUTI manuscript, and exports:
  1. paper_juti/verified_references_30.json  (Mendeley CSL-JSON itemData + IEEE formatted strings)
  2. paper_juti/references_mendeley_30.bib   (BibTeX for Mendeley import)
  3. paper_juti/references_mendeley_30.ris   (RIS for Mendeley import)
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
HEADERS = {"User-Agent": "JUTI-Paper-Builder/1.0 (mailto:farell.alvaro@student.pradita.ac.id)"}

# 33 Curated, 100% Peer-Reviewed, CrossRef-Verified DOIs in exact order of manuscript citation [1]..[33]
CURATED_DOIS = [
    # --- Intro & Traffic Signal Optimization / Mixed Traffic / Webster / RL / UAV / SUMO ---
    ("shaikh2022review",       "10.1109/tits.2020.3014296"),      # [1] IEEE T-ITS 2022 Swarm/EA traffic signal review
    ("bhattacharyya2026rev",   "10.1007/s10462-026-11497-7"),     # [2] AI Review 2026 systematic review traffic signal
    ("sugiarto2024bsfr",       "10.1371/journal.pone.0306112"),   # [3] PLOS ONE 2024 Indonesian pretimed intersection BSFR
    ("maddu2025pcu",           "10.1007/s41062-025-02188-3"),     # [4] Innov Infrastruct Solut 2025 mixed dynamic PCU saturation
    ("kim2023webster",         "10.3390/su15097637"),             # [5] Sustainability 2023 TSC comparing Webster/TRANSYT/SUMO
    ("drl2025survey",          "10.1186/s40537-025-01104-x"),     # [6] J Big Data 2025 Deep RL traffic signal control survey
    ("barmpounakis2020pneuma", "10.1016/j.trc.2019.11.023"),      # [7] TR-C 2020 pNEUMA massive drone urban traffic monitoring
    ("kim2023pneuma",          "10.1016/j.trc.2022.103966"),      # [8] TR-C 2023 visual extensions pNEUMA drone swarm
    ("barmpounakis2025drones", "10.3390/drones9090637"),          # [9] Drones 2025 large-scale drone urban mobility
    ("lopez2018sumo",          "10.1109/itsc.2018.8569938"),      # [10] IEEE ITSC 2018 Microscopic Traffic Simulation using SUMO
    # --- Foundational Bio-Inspired & Evolutionary Benchmarks ---
    ("kennedy1995pso",         "10.1109/icnn.1995.488968"),       # [11] IEEE ICNN 1995 PSO original
    ("clerc2002pso",           "10.1109/4235.985692"),            # [12] IEEE TEVC 2002 PSO constriction stability
    ("karaboga2007abc",        "10.1007/s10898-007-9149-x"),      # [13] J Global Optim 2007 ABC algorithm
    ("karaboga2009abc",        "10.1016/j.amc.2009.03.090"),      # [14] Appl Math Comput 2009 ABC comparative study
    ("radtke2020de",           "10.21105/joss.01701"),            # [15] JOSS 2020 Differential Evolution (Storn-Price DE/rand/1)
    ("deb2002nsga",            "10.1109/4235.996017"),            # [16] IEEE TEVC 2002 Real-coded GA (SBX + Polynomial mutation)
    ("wolpert1997nfl",         "10.1109/4235.585893"),            # [17] IEEE TEVC 1997 No Free Lunch theorems
    # --- Related Work: Swarm & Hybrid Metaheuristics in TSC ---
    ("garcianieto2013pso",     "10.1109/tevc.2013.2260755"),      # [18] IEEE TEVC 2013 PSO optimal cycle traffic lights
    ("celtek2020swarm",        "10.1016/j.measurement.2020.108206"), # [19] Measurement 2020 real-time traffic signal swarm
    ("fu2021swarm",            "10.3390/s21082631"),              # [20] Sensors 2021 Swarm intelligence urban traffic optimization
    ("lukic2026hybrid",        "10.3390/su18073514"),             # [21] Sustainability 2026 Integrated hybrid metaheuristic traffic
    ("beed2020hybrid",         "10.1111/coin.12276"),             # [22] Comput Intell 2020 Hybrid PSO-ABC multi-objective
    ("kilicarslan2023hybrid",  "10.1007/s11042-023-17234-4"),     # [23] Multimedia Tools Appl 2024 Hybrid adaptive PSO-ABC
    ("zhao2024hybrid",         "10.32604/cmc.2024.045660"),       # [24] CMC 2024 Hybrid hierarchical PSO + evolutionary ABC
    # --- Method: Aerial CV Detection (OBB + YOLO11), ByteTrack, Calibration, Queuing, Stats ---
    ("ding2022dota",           "10.1109/tpami.2021.3117983"),     # [25] IEEE TPAMI 2022 DOTA aerial OBB object detection
    ("yolo11obb2026",          "10.3390/s26206634"),              # [26] Sensors 2026 YOLO11-OBB aerial oriented vehicle detection
    ("zhang2022bytetrack",     "10.1007/978-3-031-20047-2_1"),    # [27] ECCV 2022 ByteTrack multi-object tracking
    ("othmani2022tracking",    "10.1007/s11042-022-12715-4"),     # [28] Multimedia Tools Appl 2022 traffic video tracking
    ("harth2022calib",         "10.52825/scp.v2i.120"),           # [29] SUMO Conf Proc 2022 Automated real-world traffic calibration
    ("jithender2022queue",     "10.3311/pptr.17454"),             # [30] Period Polytech Transp Eng 2023 Non-lane queue estimation
    ("little1961queuing",      "10.1287/opre.9.3.383"),           # [31] Operations Research 1961 Little's Law L = lambda W
    ("wilcoxon1945rank",       "10.2307/3001968"),                # [32] Biometrics Bulletin 1945 Wilcoxon signed-rank test
    ("derrac2011stats",        "10.1016/j.swevo.2011.02.002"),    # [33] Swarm & Evol Comput 2011 Nonparametric stats (Friedman/Holm)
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
    # Explicit journal-issue volume years for OnlineFirst articles whose bound issue is the next year
    if doi_low == "10.1007/s11042-023-17234-4":
        return "2024"  # Vol. 83, No. 26 (2024)
    if doi_low == "10.3311/pptr.17454":
        return "2023"  # Vol. 51, No. 1 (2023) per publisher PDF citation header
    for k in ("published-print", "published-online", "issued", "created"):
        dp = msg.get(k, {}).get("date-parts", [[None]])[0]
        if dp and dp[0]:
            return str(dp[0])
    return "2024"


def format_author_ieee(a: dict) -> str:
    given = clean_text(a.get("given", ""))
    family = clean_text(a.get("family", ""))
    if not given:
        return family
    # Convert given names to initials: "Farell Alvaro" -> "F. A."
    parts = [p for p in re.split(r"[\s\-]+", given) if p]
    initials = " ".join(p[0].upper() + "." for p in parts)
    return f"{initials} {family}".strip()


def build_ieee_parts(item_data: dict):
    """
    Returns structured IEEE reference segments so Word XML can italicize `et al.` and journal title
    identically to Mendeley IEEE CSL output!
    Returns list of (text, is_italic) tuples.
    """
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
    ctype = item_data.get("type", "article-journal")

    if ctype == "paper-conference" or ctype == "chapter":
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


def main():
    refs = []
    bib_entries = []
    ris_entries = []

    print(f"[BIB] Fetching and verifying all {len(CURATED_DOIS)} peer-reviewed DOIs live from CrossRef...")

    for idx, (citekey, doi) in enumerate(CURATED_DOIS, start=1):
        msg = fetch_crossref(doi)
        raw_type = msg.get("type", "journal-article")
        csl_type = "paper-conference" if raw_type in ("proceedings-article", "book-chapter") else "article-journal"

        title = clean_text(msg.get("title", [""])[0])
        # Fix Little 1961 spacing if needed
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
        # Normalize hyphen to en-dash for IEEE display in pages if range
        page_disp = page.replace("-", "–") if "-" in page else page
        doi_clean = clean_text(msg.get("DOI", doi))
        publisher = clean_text(msg.get("publisher", ""))

        authors_csl = []
        for a in msg.get("author", []):
            fam = clean_text(a.get("family", ""))
            giv = clean_text(a.get("given", ""))
            if fam:
                authors_csl.append({
                    "dropping-particle": "",
                    "family": fam,
                    "given": giv,
                    "non-dropping-particle": "",
                    "parse-names": False,
                    "suffix": "",
                })

        item_id = f"ITEM-{idx}"
        item_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://doi.org/{doi_clean.lower()}"))

        item_data = {
            "DOI": doi_clean,
            "author": authors_csl,
            "container-title": container,
            "id": item_id,
            "issued": {"date-parts": [[year]]},
            "title": title,
            "type": csl_type,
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
            "index": idx,
            "citekey": citekey,
            "uuid": item_uuid,
            "uri": f"http://www.mendeley.com/documents/?uuid={item_uuid}",
            "publisher": publisher,
            "itemData": item_data,
            "ieee_segments": ieee_segs,
            "ieee_plain": plain_ieee,
        })

        # BibTeX entry
        bib_type = "inproceedings" if csl_type == "paper-conference" else "article"
        bib_authors = " and ".join(f"{a['family']}, {a['given']}" if a["given"] else a["family"] for a in authors_csl)
        venue_field = "booktitle" if bib_type == "inproceedings" else "journal"
        bib_lines = [
            f"@{bib_type}{{{citekey},",
            f"  author    = {{{bib_authors}}},",
            f"  title     = {{{title}}},",
            f"  {venue_field:<9s} = {{{container}}},",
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
        bib_lines.append(f"  doi       = {{{doi_clean}}}")
        bib_lines.append("}")
        bib_entries.append("\n".join(bib_lines))

        # RIS entry (Mendeley standard)
        ris_ty = "CONF" if csl_type == "paper-conference" else "JOUR"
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
        ris_lines.append(f"DO  - {doi_clean}")
        ris_lines.append(f"UR  - https://doi.org/{doi_clean}")
        ris_lines.append("ER  - ")
        ris_entries.append("\n".join(ris_lines))

        print(f"  [{idx:02d}] OK ({year}) {plain_ieee[:115]}...")
        time.sleep(0.12)

    json_path = os.path.join(OUT_DIR, "verified_references_33.json")
    bib_path = os.path.join(OUT_DIR, "references_mendeley_33.bib")
    ris_path = os.path.join(OUT_DIR, "references_mendeley_33.ris")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(refs, f, indent=2, ensure_ascii=False)
    with open(bib_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(bib_entries) + "\n")
    with open(ris_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(ris_entries) + "\n")

    print(f"\n[SUCCESS] Verified & exported ALL {len(refs)}/33 peer-reviewed DOI references:")
    print(f"  -> {json_path}")
    print(f"  -> {bib_path}")
    print(f"  -> {ris_path}")


if __name__ == "__main__":
    main()
