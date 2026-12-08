"""Page-local text cleanup and overlapping word-window chunking."""
import re
from typing import Iterable

def normalize_text(text: str) -> str:
    """Collapse layout whitespace while preserving Uzbek Latin/Cyrillic text."""
    return re.sub(r"\s+", " ", text, flags=re.UNICODE).strip()

def chunk_text(text: str, chunk_size: int = 450, overlap: int = 70) -> list[str]:
    """Split one page into overlapping word windows (never mixes pages)."""
    if chunk_size < 1 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size musbat, overlap esa undan kichik bo'lishi kerak")
    words = normalize_text(text).split()
    if not words:
        return []
    stride = chunk_size - overlap
    return [" ".join(words[start:start + chunk_size]) for start in range(0, len(words), stride)]

def chunk_pages(pages: Iterable[tuple[int, str]], chunk_size: int = 450, overlap: int = 70) -> list[dict]:
    """Create chunk records while preserving the source's 1-based page number."""
    chunks = []
    for page_number, text in pages:
        for chunk_index, content in enumerate(chunk_text(text, chunk_size, overlap)):
            chunks.append({"page_number": page_number, "chunk_index": chunk_index, "content": content})
    return chunks
