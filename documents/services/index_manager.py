"""Persistent FAISS index with rebuild-on-corruption and serialized updates."""
import json
import os
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
import numpy as np
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from documents.models import Document, PageChunk
from .embedding_service import embed_passages, embed_query, embedding_dimension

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
        scores, ids = index.search(vector, min(limit, index.ntotal))
        valid_ids = [(float(score), mapping[int(i)]) for score, i in zip(scores[0], ids[0]) if i >= 0]
        rows = {c.id: c for c in PageChunk.objects.filter(id__in=[cid for _, cid in valid_ids], document__status=Document.Status.READY).select_related("document")}
        return [{"chunk": rows[cid], "score": score} for score, cid in valid_ids if cid in rows]

def remove_document_vectors(document_id: int):
    """Rebuild from remaining ready chunks after the document is deleted."""
    rebuild_index()
