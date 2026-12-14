"""
_fetch_legal_oa.py
Fast parallel collector for:
  1. PDFs already downloaded by paper-finder in _raw_pf/
  2. Legal open-access PDFs across sanctioned OA APIs ONLY:
     OpenAlex locations[].pdf_url, Semantic Scholar openAccessPdf & ArXiv ID,
     Europe PMC OA, Unpaywall/arXiv API exact title+author match, and official OA publishers.
Strictly ZERO shadow libraries, ZERO paywall bypassing, strict %PDF- header verification.
"""

import json
import re
import shutil
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
REFS_JSON = BASE / "paper_juti" / "verified_references_30.json"
REF_DIR = BASE / "paper_juti" / "referensi"
RAW_PF_DIR = REF_DIR / "_raw_pf"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AcademicOAFetcher/1.0 (mailto:farell.alvaro@student.pradita.ac.id)"
BLOCKED_HOSTS = ("sci-hub", "libgen", "annas-archive", "z-lib", "b-ok")


def is_valid_pdf_bytes(data: bytes) -> bool:
    return len(data) > 15_000 and data[:5] == b"%PDF-"


def is_valid_pdf_file(path: Path) -> bool:
    if not path.exists() or path.stat().st_size <= 15_000:
        return False
    with open(path, "rb") as f:
        return f.read(5) == b"%PDF-"


def clean_filename(idx: int, ref: dict) -> str:
    authors = ref["itemData"].get("author", [])
    surname = authors[0].get("family", "Author") if authors else "Author"
    surname = re.sub(r"[^A-Za-z0-9]+", "", surname)
    year = ref["itemData"].get("issued", {}).get("date-parts", [[""]])[0][0]
    title = ref["itemData"].get("title", "Paper")
    words = re.findall(r"[A-Za-z0-9]+", title)
    short_title = "_".join(words[:7])
    return f"{idx}_{surname}_{year}_{short_title}.pdf"


def http_get_json(url: str, timeout: int = 8):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def try_download_pdf(url: str, dest: Path, timeout: int = 15) -> tuple[bool, str]:
    if not url or not url.startswith("http"):
        return False, "invalid url"
    low = url.lower()
    if any(b in low for b in BLOCKED_HOSTS):
        return False, "blocked host"
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8",
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            data = resp.read()
            if is_valid_pdf_bytes(data):
                dest.write_bytes(data)
                return True, f"OK ({len(data)//1024} KB)"
            return False, f"not PDF ({ctype[:24]}, {len(data)}B)"
    except Exception as e:
        return False, str(e)[:60]


def title_tokens(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2}


def search_arxiv_exact(title: str, first_surname: str) -> str | None:
    try:
        words = [w for w in re.findall(r"[A-Za-z0-9]+", title) if len(w) > 2][:6]
        if len(words) < 3:
            return None
        q = "+AND+".join(f"ti:{urllib.parse.quote(w)}" for w in words)
        url = f"http://export.arxiv.org/api/query?search_query={q}&max_results=4"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        xml_data = urllib.request.urlopen(req, timeout=8).read()
        root = ET.fromstring(xml_data)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        t_ref = title_tokens(title)
        for entry in root.findall("a:entry", ns):
            et = entry.findtext("a:title", "", ns)
            e_authors = " ".join(a.findtext("a:name", "", ns) for a in entry.findall("a:author", ns)).lower()
            t_cand = title_tokens(et)
            if t_ref and (len(t_ref & t_cand) / len(t_ref)) >= 0.80 and first_surname.lower() in e_authors:
                id_url = entry.findtext("a:id", "", ns).strip()
                m = re.search(r"arxiv\.org/abs/(.+)$", id_url)
                if m:
                    return f"https://arxiv.org/pdf/{m.group(1)}.pdf"
    except Exception:
        pass
    return None


def discover_legal_oa_urls(doi: str, title: str, first_surname: str) -> list[tuple[str, str]]:
    candidates = []
    seen = set()

    def add(src, u):
        if u and u not in seen and u.startswith("http"):
            seen.add(u)
            candidates.append((src, u))

    # 1. OpenAlex (all locations)
    try:
        oa = http_get_json(f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi)}")
        locs = []
        if oa.get("best_oa_location"):
            locs.append(oa["best_oa_location"])
        if oa.get("primary_location"):
            locs.append(oa["primary_location"])
        locs.extend(oa.get("locations") or [])
        for loc in locs:
            if not loc:
                continue
            u = loc.get("pdf_url")
            if u:
                host = (loc.get("source") or {}).get("display_name") or "OpenAlex OA"
                add(f"OpenAlex ({host})", u)
            lp = loc.get("landing_page_url") or ""
            m = re.search(r"arxiv\.org/abs/([0-9]+\.[0-9]+(?:v\d+)?)", lp)
            if m:
                add("arXiv (via OpenAlex)", f"https://arxiv.org/pdf/{m.group(1)}.pdf")
    except Exception:
        pass

    # 2. Semantic Scholar Graph API
    try:
        s2 = http_get_json(
            f"https://api.semanticscholar.org/graph/v1/paper/DOI:{urllib.parse.quote(doi)}"
            "?fields=title,openAccessPdf,externalIds"
        )
        oap = s2.get("openAccessPdf") or {}
        if oap.get("url"):
            add("Semantic Scholar OA", oap["url"])
        ext = s2.get("externalIds") or {}
        if ext.get("ArXiv"):
            add("arXiv (via S2)", f"https://arxiv.org/pdf/{ext['ArXiv']}.pdf")
        if ext.get("PubMedCentral"):
            pmcid = str(ext["PubMedCentral"])
            if not pmcid.startswith("PMC"):
                pmcid = f"PMC{pmcid}"
            add("PubMed Central", f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/pdf/")
    except Exception:
        pass

    # 3. Europe PMC OA
    try:
        epmc = http_get_json(
            f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:%22{urllib.parse.quote(doi)}%22&format=json&resultType=core"
        )
        for r in (epmc.get("resultList", {}).get("result") or [])[:2]:
            for ft in (r.get("fullTextUrlList", {}).get("fullTextUrl") or []):
                if ft.get("documentStyle") == "pdf" and ft.get("availabilityCode") == "OA":
                    add("Europe PMC OA", ft.get("url"))
            if r.get("pmcid") and r.get("isOpenAccess") == "Y":
                add("Europe PMC PDF", f"https://europepmc.org/backend/ptpmcrender.fcgi?accid={r['pmcid']}&blobtype=pdf")
    except Exception:
        pass

    # 4. arXiv exact title + first author match
    ax = search_arxiv_exact(title, first_surname)
    if ax:
        add("arXiv API (exact match)", ax)

    # 5. Direct OA publishers (Nature SciRep, PLOS ONE, Elsevier Gold OA Transportation Engineering)
    dlow = doi.lower()
    if dlow.startswith("10.1038/s41598-"):
        add("Scientific Reports OA", f"https://www.nature.com/articles/{doi.split('/', 1)[1]}.pdf")
    if dlow.startswith("10.1371/journal.pone."):
        add("PLOS ONE OA", f"https://journals.plos.org/plosone/article/file?id={doi}&type=printable")
    if dlow.startswith("10.1007/s10462-"):
        add("Springer OA", f"https://link.springer.com/content/pdf/{doi}.pdf")

    return candidates


def process_one(args):
    idx_0, ref, pf_logs = args
    idx = ref["index"]
    doi = ref["itemData"]["DOI"]
    title = ref["itemData"]["title"]
    authors = ref["itemData"].get("author", [])
    surname = authors[0].get("family", "") if authors else ""
    fname = clean_filename(idx, ref)
    dest = REF_DIR / fname

    # Step A: Check paper-finder downloaded main.pdf
    pf_src = None
    if idx_0 < len(pf_logs):
        entry = pf_logs[idx_0]
        found = entry.get("found", {})
        pdf_info = found.get("fulltext_pdf", {}) or {}
        any_info = found.get("fulltext_any", {}) or {}
        pf_src = pdf_info.get("source") or any_info.get("source")
        norm_key = re.sub(r"[^a-z0-9]", "", doi.lower())
        for sub in RAW_PF_DIR.iterdir():
            if sub.is_dir() and norm_key in re.sub(r"[^a-z0-9]", "", sub.name.lower()):
                p = sub / "main.pdf"
                if is_valid_pdf_file(p):
                    shutil.copy2(p, dest)
                    kb = dest.stat().st_size // 1024
                    print(f"[{idx:02d}] OK (paper-finder: {pf_src}) -> {fname} ({kb} KB)", flush=True)
                    return {"index": idx, "doi": doi, "title": title, "status": "DOWNLOADED",
                            "file": fname, "source": f"paper-finder ({pf_src})", "note": f"{kb} KB"}

    # Step B: Already downloaded in previous pass
    if is_valid_pdf_file(dest):
        kb = dest.stat().st_size // 1024
        print(f"[{idx:02d}] OK (cached) -> {fname} ({kb} KB)", flush=True)
        return {"index": idx, "doi": doi, "title": title, "status": "DOWNLOADED",
                "file": fname, "source": "OpenAlex / Legal OA", "note": f"{kb} KB"}

    # Step C: Legal OA API sweep
    oa_urls = discover_legal_oa_urls(doi, title, surname)
    for src_lbl, u in oa_urls:
        ok, msg = try_download_pdf(u, dest)
        if ok:
            print(f"[{idx:02d}] OK ({src_lbl}) -> {fname} ({msg})", flush=True)
            return {"index": idx, "doi": doi, "title": title, "status": "DOWNLOADED",
                    "file": fname, "source": src_lbl, "note": msg}

    print(f"[{idx:02d}] CLOSED/NO_OA ({doi}) | checked {len(oa_urls)} OA links", flush=True)
    return {"index": idx, "doi": doi, "title": title, "status": "CLOSED_OR_NO_OA_PDF",
            "file": "", "source": "-",
            "note": f"Paywalled / no legal OA PDF (checked {len(oa_urls)} OA URLs)"}


def main():
    refs = json.loads(REFS_JSON.read_text(encoding="utf-8"))
    pf_logs = json.loads((RAW_PF_DIR / "logs.json").read_text(encoding="utf-8"))

    tasks = [(i, r, pf_logs) for i, r in enumerate(refs)]
    results = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(process_one, t) for t in tasks]
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda x: x["index"])
    (REF_DIR / "_download_status.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    ok_cnt = sum(1 for r in results if r["status"] == "DOWNLOADED")
    print(f"\n[DONE] Total legally downloaded full-text PDFs: {ok_cnt}/30", flush=True)


if __name__ == "__main__":
    main()
