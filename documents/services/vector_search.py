"""Search facade and query validation."""
from .index_manager import search

MAX_QUERY_LENGTH = 500

def semantic_search(query: str, limit: int = 10):
    query = " ".join(query.split())
    if not query:
        raise ValueError("Qidiruv so'rovini kiriting.")
    if len(query) > MAX_QUERY_LENGTH:
        raise ValueError(f"So'rov {MAX_QUERY_LENGTH} belgidan oshmasligi kerak.")
    return search(query, limit=limit)
