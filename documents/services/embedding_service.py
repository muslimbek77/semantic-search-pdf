"""Cached local E5 embedding model; no API keys or remote inference."""
from functools import lru_cache
from django.conf import settings

class EmbeddingServiceError(RuntimeError):
    """Embedding dependencies or model weights could not be loaded."""

@lru_cache(maxsize=1)
def _load_model(model_name: str, device: str):
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(model_name, device=device)
    except Exception as exc:
        raise EmbeddingServiceError(
            f"Mahalliy embedding modelini yuklab bo'lmadi ({model_name}). Internet va model keshini tekshiring: {exc}"
        ) from exc

def _model():
    return _load_model(settings.EMBEDDING_MODEL, settings.EMBEDDING_DEVICE)

def get_tokenizer():
    """Return the active model tokenizer for token-safe document chunking."""
    return _model().tokenizer

def embed_passages(texts: list[str], batch_size: int = 16):
    """Embed document text using the E5 passage prefix; vectors are normalized."""
    if not texts:
        return []
    try:
        vectors = _model().encode([f"passage: {text}" for text in texts], batch_size=batch_size,
                                  normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        return vectors
    except EmbeddingServiceError:
        raise
    except Exception as exc:
        raise EmbeddingServiceError(f"Matn embeddinglarini yaratib bo'lmadi: {exc}") from exc

def embed_query(query: str):
    """Embed a natural-language query using the E5 query prefix."""
    return _model().encode([f"query: {query}"], normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)

def embedding_dimension() -> int:
    model = _model()
    get_dimension = getattr(model, "get_embedding_dimension", None)
    if get_dimension is None:
        get_dimension = model.get_sentence_embedding_dimension
    return int(get_dimension())
