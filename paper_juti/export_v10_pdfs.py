"""
export_v10_pdfs.py
Converts JUTI v10 Main Manuscript and Supplementary Material DOCX files to PDF via
Microsoft Word COM, automatically synchronizes exact --end-page in main paper headers,
and renders key pages to PNGs in the scratch directory for visual layout verification.
"""

import subprocess
import sys
import time
from pathlib import Path
import fitz
import win32com.client

PAPER_DIR = Path(r"d:\biocomputing-7\final-traffic-light-problem-comparative\paper_juti")
SCRATCH = Path(r"C:\Users\FARELL\.gemini\antigravity\brain\fc883d0e-1711-47bd-8d10-1c32bca9ebb4\scratch")
SCRATCH.mkdir(parents=True, exist_ok=True)

MAIN_DOCX = PAPER_DIR / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v10.docx"
MAIN_PDF = PAPER_DIR / "JUTI_Theriono_Hybrid_PSO_ABC_Drone_Traffic_Light_v10.pdf"
SUPP_DOCX = PAPER_DIR / "Supplementary_Material_JUTI_v10.docx"
SUPP_PDF = PAPER_DIR / "Supplementary_Material_JUTI_v10.pdf"


def docx_to_pdf_word(docx_path: Path, pdf_path: Path):
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(str(docx_path.resolve()), ReadOnly=True)
        # Update fields lightly or export directly without breaking Mendeley field caches
        doc.SaveAs(str(pdf_path.resolve()), FileFormat=17)
        doc.Close(False)
    finally:
        word.Quit()
        time.sleep(0.5)


def render_pages(pdf_path: Path, prefix: str, page_indices: list, dpi: int = 135):
    pdf = fitz.open(str(pdf_path))
    n = len(pdf)
    saved = []
    for p1 in page_indices:
        idx = p1 - 1
        if 0 <= idx < n:
            page = pdf[idx]
            pix = page.get_pixmap(dpi=dpi)
            out = SCRATCH / f"{prefix}_p{p1:02d}.png"
            pix.save(str(out))
            saved.append(out.name)
    pdf.close()
    return n, saved


def get_header_end_page(docx_path: Path):
    import re, zipfile
    with zipfile.ZipFile(docx_path, "r") as z:
        txt = z.read("word/header2.xml").decode("utf-8")
    m = re.search(r"2026:\s*1\s*[\u2013-]\s*(\d+)", txt)
    return int(m.group(1)) if m else None


def main():
    print("[1] Exporting Main v10 DOCX -> PDF (Pass 1)...")
    docx_to_pdf_word(MAIN_DOCX, MAIN_PDF)
    pdf = fitz.open(str(MAIN_PDF))
    actual_pages = len(pdf)
    pdf.close()
    hdr_pages = get_header_end_page(MAIN_DOCX)
    print(f"    Main v10 rendered page count: {actual_pages} pages (header says: {hdr_pages})")

    if hdr_pages != actual_pages:
        print(f"[2] Re-stamping Main v10 DOCX headers with exact --end-page {actual_pages}...")
        subprocess.run(
            [sys.executable, "-u", str(PAPER_DIR / "generate_juti_paper_v10.py"), "--end-page", str(actual_pages)],
            check=True,
        )
        print("[3] Re-exporting Main v10 DOCX -> PDF (Pass 2, synced headers)...")
        docx_to_pdf_word(MAIN_DOCX, MAIN_PDF)
        pdf = fitz.open(str(MAIN_PDF))
        final_pages = len(pdf)
        pdf.close()
        print(f"    Main v10 final verified page count: {final_pages} pages")
    else:
        final_pages = actual_pages
        print(f"[2] Header page count already matches rendered PDF ({actual_pages} pages)!")

    print("[4] Exporting Supplementary v10 DOCX -> PDF...")
    docx_to_pdf_word(SUPP_DOCX, SUPP_PDF)
    pdf_s = fitz.open(str(SUPP_PDF))
    supp_pages = len(pdf_s)
    pdf_s.close()
    print(f"    Supplementary v10 rendered page count: {supp_pages} pages")

    # Render ALL pages of Main v10 (or key pages) and key v10 pages of Supplementary
    main_pages_to_render = list(range(1, final_pages + 1))
    _, main_pngs = render_pages(MAIN_PDF, "main_v10", main_pages_to_render, dpi=130)
    print(f"[5] Rendered {len(main_pngs)} Main v10 pages to scratch/: {main_pngs[0]} .. {main_pngs[-1]}")

    # Render page 1 and the last 10 pages of Supplementary (Tables S8-S14, Alg S1, Fig S4)
    supp_pages_to_render = sorted(set([1] + list(range(max(1, supp_pages - 11), supp_pages + 1))))
    _, supp_pngs = render_pages(SUPP_PDF, "supp_v10", supp_pages_to_render, dpi=125)
    print(f"[6] Rendered {len(supp_pngs)} Supplementary v10 pages to scratch/: {supp_pngs}")


if __name__ == "__main__":
    main()
