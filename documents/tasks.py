"""Background PDF indexing task, also usable synchronously in local mode."""
from celery import shared_task
from django.db import transaction
from documents.models import Document, PageChunk
from documents.services.pdf_processor import extract_pdf_pages
from documents.services.text_chunker import chunk_pages
from documents.services.index_manager import rebuild_index
from documents.services.embedding_service import get_tokenizer

@shared_task(bind=True, name="documents.process_document", max_retries=0)
def process_document(self, document_id: int):
    try:
        document = Document.objects.get(pk=document_id)
        document.status = Document.Status.PROCESSING
        document.error_message = ""
        document.save(update_fields=["status", "error_message"])
        page_count, pages = extract_pdf_pages(document.file.path)
        chunks = chunk_pages(pages, chunk_size=420, overlap=60, tokenizer=get_tokenizer())
        if not chunks:
            raise ValueError("PDF ichidan indekslash uchun matn ajratilmadi.")
        with transaction.atomic():
            document = Document.objects.select_for_update().get(pk=document_id)
            document.chunks.all().delete()
            PageChunk.objects.bulk_create([PageChunk(document=document, **item) for item in chunks])
            document.total_pages = page_count
            document.status = Document.Status.PROCESSING
            document.error_message = ""
            document.processed_at = None
            document.save(update_fields=["total_pages", "status", "error_message", "processed_at"])
        rebuild_index(include_processing_document_id=document_id)
        return {"document_id": document_id, "chunks": len(chunks), "status": "ready"}
    except Exception as exc:
        Document.objects.filter(pk=document_id).update(status=Document.Status.FAILED, error_message=str(exc)[:2000])
        PageChunk.objects.filter(document_id=document_id).delete()
        try:
            rebuild_index()
        except Exception:
            pass
        raise
