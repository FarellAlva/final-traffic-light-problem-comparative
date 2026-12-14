"""
_fetch_unpaywall_oa.py
Checks Unpaywall API (free, legal OA index) and CrossRef OA links for the remaining references
that were not yet downloaded. Strictly legal OA sources only, %PDF- validated.
"""

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative")
REFS_JSON = BASE / "paper_juti" / "verified_references_30.json"
REF_DIR = BASE / "paper_juti" / "referensi"
STATUS_JSON = REF_DIR / "_download_status.json"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
BLOCKED = ("sci-hub", "libgen", "annas-archive", "z-lib")


def clean_filename(idx: int, ref: dict) -> str:
    authors = ref["itemData"].get("author", [])
    surname = authors[0].get("family", "Author") if authors else "Author"
    surname = re.sub(r"[^A-Za-z0-9]+", "", surname)
    year = ref["itemData"].get("issued", {}).get("date-parts", [[""]])[0][0]
    title = ref["itemData"].get("title", "Paper")
    words = re.findall(r"[A-Za-z0-9]+", title)
    return f"{idx}_{surname}_{year}_{'_'.join(words[:7])}.pdf"


def try_pdf(url: str, dest: Path) -> tuple[bool, str]:
    if not url or not url.startswith("http") or any(b in url.lower() for b in BLOCKED):
        return False, "skip"
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "application/pdf,application/octet-stream,*/*;q=0.8",
        })
        with urllib.request.urlopen(req, timeout=18) as r:
            data = r.read()
            if len(data) > 15_000 and data[:5] == b"%PDF-":
                dest.write_bytes(data)
                return True, f"OK ({len(data)//1024} KB)"
            return False, f"non-pdf ({len(data)}B)"
    except Exception as e:
        return False, str(e)[:60]


def main():
    refs = json.loads(REFS_JSON.read_text(encoding="utf-8"))
    ref_map = {r["index"]: r for r in refs}
    status_list = json.loads(STATUS_JSON.read_text(encoding="utf-8"))

    newly_ok = 0
    for item in status_list:
        if item["status"] == "DOWNLOADED":
            continue
        idx = item["index"]
        doi = item["doi"]
        ref = ref_map[idx]
        fname = clean_filename(idx, ref)
        dest = REF_DIR / fname

        # 1. Unpaywall API (legal open-access locator)
        oa_candidates = []
        try:
            u_url = f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email=farell.alvaro@student.pradita.ac.id"
            req = urllib.request.Request(u_url, headers={"User-Agent": UA})
            upw = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8"))
            is_oa = upw.get("is_oa", False)
            oa_status = upw.get("oa_status", "closed")
            locs = []
            if upw.get("best_oa_location"):
                locs.append(upw["best_oa_location"])
            locs.extend(upw.get("oa_locations") or [])
            seen = set()
            for loc in locs:
                if not loc:
                    continue
                for key in ("url_for_pdf", "url"):
                    u = loc.get(key)
                    if u and u not in seen:
                        seen.add(u)
                        oa_candidates.append((f"Unpaywall ({oa_status}/{loc.get('host_type','oa')})", u))
            print(f"[{idx:02d}] Unpaywall is_oa={is_oa} status={oa_status} urls={len(oa_candidates)} | {doi}", flush=True)
        except Exception as e:
            print(f"[{idx:02d}] Unpaywall err: {str(e)[:60]}", flush=True)

        # 2. Try downloading from each legal Unpaywall URL
        for src_lbl, u in oa_candidates:
            ok, msg = try_pdf(u, dest)
            if ok:
                item["status"] = "DOWNLOADED"
                item["file"] = fname
                item["source"] = src_lbl
                item["note"] = msg
                newly_ok += 1
                print(f"    -> DOWNLOADED via {src_lbl}: {fname} ({msg})", flush=True)
                break
            else:
                print(f"    -> skip ({msg}): {u[:85]}", flush=True)

        time.sleep(0.25)

    STATUS_JSON.write_text(json.dumps(status_list, indent=2, ensure_ascii=False), encoding="utf-8")
    total_ok = sum(1 for x in status_list if x["status"] == "DOWNLOADED")
    print(f"\n[DONE] Newly downloaded: +{newly_ok} | Total legally downloaded: {total_ok}/30", flush=True)


if __name__ == "__main__":
    main()
