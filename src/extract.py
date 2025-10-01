"""Text extraction from PDFs using PyMuPDF (fitz)."""
from pathlib import Path
from typing import Optional

def extract_text_from_pdf(pdf_path: Path, out_txt: Path) -> Optional[Path]:
    try:
        import fitz  # PyMuPDF
    except Exception:
        raise RuntimeError("PyMuPDF (fitz) is required. Install via 'pip install pymupdf'")
    doc = fitz.open(str(pdf_path))
    texts = []
    for page in doc:
        try:
            t = page.get_text("text")
        except Exception:
            t = ""
        texts.append(t)
    out_txt.parent.mkdir(parents=True, exist_ok=True)
    out_txt.write_text("\n\n".join(texts), encoding="utf-8")
    return out_txt
