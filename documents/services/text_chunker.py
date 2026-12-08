"""Page-local text cleanup and overlapping word-window chunking."""
import re
from typing import Iterable

def normalize_text(text: str) -> str:
    """Collapse layout whitespace while preserving Uzbek Latin/Cyrillic text."""
    return re.sub(r"\s+", " ", text, flags=re.UNICODE).strip()

def _token_windows(text: str, chunk_size: int, overlap: int, tokenizer) -> list[str]:
    """Chunk using tokenizer offsets while keeping complete words at edges."""
    try:
        offsets = tokenizer(
            text, add_special_tokens=False, return_offsets_mapping=True, verbose=False
        )["offset_mapping"]
    except (NotImplementedError, TypeError, ValueError) as exc:
        raise ValueError("Embedding tokenizer token chegaralarini qaytara olmadi.") from exc
    if offsets and isinstance(offsets[0][0], (list, tuple)):
        offsets = offsets[0]
    offsets = [(int(start), int(end)) for start, end in offsets if end > start]
    if not offsets:
        return []

    chunks = []
    stride = chunk_size - overlap
    for token_start in range(0, len(offsets), stride):
        token_end = min(token_start + chunk_size, len(offsets))
        char_start = offsets[token_start][0]
        char_end = offsets[token_end - 1][1]
        word_start = text.rfind(" ", 0, char_start) + 1
        next_space = text.find(" ", char_end)
        word_end = len(text) if next_space < 0 else next_space
        chunk = text[word_start:word_end].strip()
        if chunk:
            chunks.append(chunk)
        if token_end == len(offsets):
            break
    return chunks

def chunk_text(text: str, chunk_size: int = 450, overlap: int = 70, tokenizer=None) -> list[str]:
    """Split one page into overlapping windows, optionally by model tokens."""
    if chunk_size < 1 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size musbat, overlap esa undan kichik bo'lishi kerak")
    normalized = normalize_text(text)
    if tokenizer is not None:
        return _token_windows(normalized, chunk_size, overlap, tokenizer)
    words = normalized.split()
    if not words:
        return []
    stride = chunk_size - overlap
    return [" ".join(words[start:start + chunk_size]) for start in range(0, len(words), stride)]

def chunk_pages(pages: Iterable[tuple[int, str]], chunk_size: int = 450, overlap: int = 70, tokenizer=None) -> list[dict]:
    """Create page-local chunks and preserve source page numbers."""
    chunks = []
    for page_number, text in pages:
        for chunk_index, content in enumerate(chunk_text(text, chunk_size, overlap, tokenizer)):
            chunks.append({"page_number": page_number, "chunk_index": chunk_index, "content": content})
    return chunks
