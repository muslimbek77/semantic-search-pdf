"""Persistent FAISS index with rebuild-on-corruption and serialized updates."""
import json
import os
import tempfile
import threading
from collections import Counter, defaultdict
from contextlib import contextmanager
from math import log
from pathlib import Path
import numpy as np
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from documents.models import Document, PageChunk
from .embedding_service import embed_passages, embed_query, embedding_dimension
from .query_expander import expand_uzbek_query, tokenize

_LOCK = threading.RLock()
_LOCK_STATE = threading.local()

@contextmanager
def _index_lock():
    """Serialize index reads and replacements across threads and processes."""
    with _LOCK:
        if getattr(_LOCK_STATE, "depth", 0):
            _LOCK_STATE.depth += 1
            try:
                yield
            finally:
                _LOCK_STATE.depth -= 1
            return
        root, _, _, _ = _paths()
        lock_path = root / ".index.lock"
        with lock_path.open("a+") as lock_file:
            try:
                import fcntl
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            except ImportError:
                pass
            _LOCK_STATE.depth = 1
            try:
                yield
            finally:
                _LOCK_STATE.depth = 0
                try:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                except (ImportError, UnboundLocalError):
                    pass

def _faiss():
    try:
        import faiss
        return faiss
    except ImportError as exc:
        raise RuntimeError("FAISS topilmadi. requirements.txt dagi faiss-cpu paketini o'rnating.") from exc

def _paths():
    root = Path(settings.VECTOR_STORE_DIR)
    root.mkdir(parents=True, exist_ok=True)
    return root, root / "chunks.faiss", root / "mapping.json", root / "metadata.json"

def _atomic_write(path: Path, writer):
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        writer(temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

def _save(index, mapping: list[int], dimension: int):
    _, index_path, mapping_path, meta_path = _paths()
    faiss = _faiss()
    _atomic_write(index_path, lambda temp: faiss.write_index(index, str(temp)))
    _atomic_write(mapping_path, lambda temp: temp.write_text(json.dumps(mapping), encoding="utf-8"))
    metadata = {"model_name": settings.EMBEDDING_MODEL, "dimension": dimension, "count": len(mapping)}
    _atomic_write(meta_path, lambda temp: temp.write_text(json.dumps(metadata, ensure_ascii=False), encoding="utf-8"))

def rebuild_index(include_processing_document_id: int | None = None):
    """Re-embed chunks and refresh the index under an exclusive lock.

    A processing document can be marked ready before releasing the same lock,
    so users never see READY before its vectors are searchable.
    """
    with _index_lock():
        eligible = Q(document__status=Document.Status.READY)
        if include_processing_document_id is not None:
            eligible |= Q(document_id=include_processing_document_id, document__status=Document.Status.PROCESSING)
        chunks = list(PageChunk.objects.filter(eligible).select_related("document").order_by("id"))
        faiss = _faiss()
        if chunks:
            dimension = embedding_dimension()
        else:
            try:
                _, _, _, meta_path = _paths()
                dimension = int(json.loads(meta_path.read_text(encoding="utf-8")).get("dimension", 768))
            except (OSError, ValueError, TypeError):
                dimension = 768  # multilingual-e5-base output dimension
        index = faiss.IndexFlatIP(dimension)
        mapping = [chunk.id for chunk in chunks]
        if chunks:
            vectors = np.asarray(embed_passages([c.content for c in chunks]), dtype="float32")
            faiss.normalize_L2(vectors)
            index.add(vectors)
        _save(index, mapping, dimension)
        if include_processing_document_id is not None:
            Document.objects.filter(pk=include_processing_document_id, status=Document.Status.PROCESSING).update(
                status=Document.Status.READY, processed_at=timezone.now(), error_message=""
            )
        return len(mapping)

def _read_index():
    _, index_path, mapping_path, meta_path = _paths()
    if not (index_path.exists() and mapping_path.exists() and meta_path.exists()):
        return None
    index = _faiss().read_index(str(index_path))
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    if len(mapping) != index.ntotal or metadata.get("count") != index.ntotal:
        return None
    if metadata.get("model_name") != settings.EMBEDDING_MODEL:
        return None
    current_ids = list(PageChunk.objects.filter(document__status=Document.Status.READY).order_by("id").values_list("id", flat=True))
    if current_ids != mapping:
        return None
    return index, mapping, metadata

def _bm25_rank(chunks: list[PageChunk], query: str, limit: int) -> list[int]:
    """Rank chunks lexically using BM25 over an Uzbek synonym-expanded query."""
    original_terms = set(tokenize(query))
    query_terms = {}
    for term in tokenize(expand_uzbek_query(query)):
        if len(term) > 1:
            query_terms[term] = max(query_terms.get(term, 0), 1 if term in original_terms else 2)
    if not chunks or not query_terms:
        return []

    tokenized = [tokenize(chunk.content) for chunk in chunks]
    lengths = [len(tokens) for tokens in tokenized]
    average_length = sum(lengths) / max(len(lengths), 1)
    document_frequency = Counter(token for tokens in tokenized for token in set(tokens))
    scores = []
    k1, b = 1.2, 0.75
    for chunk, tokens, length in zip(chunks, tokenized, lengths):
        frequencies = Counter(tokens)
        score = 0.0
        for term, term_weight in query_terms.items():
            frequency = frequencies.get(term, 0)
            if not frequency:
                continue
            df = document_frequency[term]
            inverse_frequency = log(1 + (len(chunks) - df + 0.5) / (df + 0.5))
            denominator = frequency + k1 * (1 - b + b * length / max(average_length, 1))
            score += term_weight * inverse_frequency * frequency * (k1 + 1) / denominator
        if score > 0:
            scores.append((chunk.id, score))
    scores.sort(key=lambda item: (-item[1], item[0]))
    return [chunk_id for chunk_id, _ in scores[:max(limit * 5, 50)]]

def search(query: str, limit: int = 10) -> list[dict]:
    """Return top matching ready chunks with raw cosine scores."""
    if not PageChunk.objects.filter(document__status=Document.Status.READY).exists():
        return []
    with _index_lock():
        try:
            loaded = _read_index()
            if loaded is None:
                rebuild_index()
                loaded = _read_index()
            index, mapping, metadata = loaded
        except Exception:
            rebuild_index()
            index, mapping, metadata = _read_index()
        if index.ntotal == 0:
            return []
        vector = np.asarray(embed_query(query), dtype="float32")
        faiss = _faiss()
        faiss.normalize_L2(vector)
        ready_chunks = list(PageChunk.objects.filter(document__status=Document.Status.READY).select_related("document").order_by("id"))
        search_count = min(max(limit * 5, 50), index.ntotal)
        expanded_query = expand_uzbek_query(query)
        expanded_vector = None
        if expanded_query != query:
            expanded_vector = np.asarray(embed_query(expanded_query), dtype="float32")
            faiss.normalize_L2(expanded_vector)

        _, exact_ids = index.search(vector, search_count)
        candidate_vector_ids = {int(vector_id) for vector_id in exact_ids[0] if vector_id >= 0}
        if expanded_vector is not None:
            _, expanded_ids = index.search(expanded_vector, search_count)
            candidate_vector_ids.update(int(vector_id) for vector_id in expanded_ids[0] if vector_id >= 0)
        bm25_ids = _bm25_rank(ready_chunks, query, limit)
        vector_id_by_chunk = {chunk_id: vector_id for vector_id, chunk_id in enumerate(mapping)}
        candidate_vector_ids.update(vector_id_by_chunk[chunk_id] for chunk_id in bm25_ids if chunk_id in vector_id_by_chunk)

        semantic_scores = {}
        raw_scores = {}
        for vector_id in candidate_vector_ids:
            chunk_id = mapping[vector_id]
            stored_vector = index.reconstruct(vector_id)
            raw_score = float(np.dot(vector[0], stored_vector))
            raw_scores[chunk_id] = raw_score
            if expanded_vector is None:
                semantic_scores[chunk_id] = raw_score
            else:
                expanded_score = float(np.dot(expanded_vector[0], stored_vector))
                semantic_scores[chunk_id] = (raw_score + expanded_score) / 2

        dense_ids = sorted(semantic_scores.items(), key=lambda item: (-item[1], item[0]))
        dense_rank = {chunk_id: rank for rank, (chunk_id, _) in enumerate(dense_ids, start=1)}
        bm25_rank = {chunk_id: rank for rank, chunk_id in enumerate(bm25_ids, start=1)}

        # Give expanded domain terms a little more influence to break near ties,
        # while keeping E5's semantic ordering as the primary rank signal.
        fused = defaultdict(float)
        for chunk_id, rank in dense_rank.items():
            fused[chunk_id] += 1 / (60 + rank)
        bm25_weight = 1.5 if expand_uzbek_query(query) != query else 1.0
        for chunk_id, rank in bm25_rank.items():
            fused[chunk_id] += bm25_weight / (60 + rank)

        rows = {chunk.id: chunk for chunk in ready_chunks if chunk.id in fused}
        ordered_ids = sorted(fused, key=lambda chunk_id: (-fused[chunk_id], -raw_scores.get(chunk_id, -1.0), chunk_id))[:limit]
        return [{"chunk": rows[chunk_id], "score": raw_scores[chunk_id]} for chunk_id in ordered_ids if chunk_id in rows]

def remove_document_vectors(document_id: int):
    """Rebuild from remaining ready chunks after the document is deleted."""
    rebuild_index()
