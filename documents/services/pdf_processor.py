"""PDF text extraction with explicit scanned and malformed file handling."""
from pathlib import Path
from .text_chunker import normalize_text

class PDFProcessingError(Exception):
    """A readable failure raised when a PDF cannot be indexed."""

def extract_pdf_pages(path: str | Path) -> tuple[int, list[tuple[int, str]]]:
    """Return page count and non-empty (1-based page number, text) pairs."""
    try:
        import pymupdf as fitz
        with fitz.open(path) as pdf:
            if pdf.needs_pass:
                raise PDFProcessingError("PDF parol bilan himoyalangan; himoyani olib tashlab qayta yuklang.")
            pages = [(i + 1, normalize_text(page.get_text("text"))) for i, page in enumerate(pdf)]
            pages = [(number, text) for number, text in pages if text]
            if not pages:
                raise PDFProcessingError("PDF sahifalarida tanlanadigan matn topilmadi. Skan hujjat uchun OCR kerak.")
            return len(pdf), pages
    except PDFProcessingError:
        raise
    except ImportError as exc:
        raise PDFProcessingError("PyMuPDF o'rnatilmagan. requirements.txt dagi paketlarni o'rnating.") from exc
    except Exception as exc:
        raise PDFProcessingError(f"PDF faylini o'qib bo'lmadi: {exc}") from exc
