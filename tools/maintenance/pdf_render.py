"""Render each PDF page to PNG (needs PyMuPDF) or report per-page text length (pypdf). Usage: pdf_render.py file.pdf outdir"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".cache" / "pylib"))
pdf, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
try:
    import fitz  # PyMuPDF
    doc = fitz.open(pdf)
    for i, page in enumerate(doc, 1):
        page.get_pixmap(dpi=110).save(out / f"page{i}.png")
        print(i, len(page.get_text()), "chars")
    print("rendered", len(doc))
except ImportError:
    try:
        from pypdf import PdfReader
        r = PdfReader(str(pdf))
        for i, p in enumerate(r.pages, 1):
            print(i, len(p.extract_text() or ""), "chars")
    except ImportError:
        print("neither PyMuPDF nor pypdf installed")
