"""HTML views and lightweight JSON API for document management and search."""
import hashlib
from pathlib import Path
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.http import JsonResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .forms import DocumentUploadForm
from .models import Document
from .services.query_expander import highlight_terms_for_query
from .services.vector_search import semantic_search
from .tasks import process_document

def _serialize_document(document):
    return {"id": document.id, "title": document.title, "filename": Path(document.file.name).name,
            "pages": document.total_pages, "status": document.status,
            "status_label": document.get_status_display(), "error": document.error_message,
            "uploaded_at": document.uploaded_at.isoformat(), "status_url": reverse("document-status", args=[document.id])}

def home(request):
    return render(request, "documents/index.html", {"documents": Document.objects.order_by("-uploaded_at")})

@require_GET
def document_list(request):
    return JsonResponse({"documents": [_serialize_document(d) for d in Document.objects.order_by("-uploaded_at")]})

@require_http_methods(["GET", "POST"])
def upload_document(request):
    if request.method == "GET":
        return redirect("home")
    form = DocumentUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        error = " ".join(form.errors.get("file", ["PDF faylini tanlang."]))
        if request.headers.get("Accept", "").startswith("application/json"):
            return JsonResponse({"error": error}, status=400)
        messages.error(request, error)
        return redirect("home")
    upload = form.cleaned_data["file"]
    digest = hashlib.sha256()
    for piece in upload.chunks():
        digest.update(piece)
    file_hash = digest.hexdigest()
    existing = Document.objects.filter(file_hash=file_hash).first()
    if existing:
        msg = "Bu PDF avval yuklangan."
        if request.headers.get("Accept", "").startswith("application/json"):
            return JsonResponse({"error": msg, "document": _serialize_document(existing)}, status=409)
        messages.warning(request, msg)
        return redirect("home")
    try:
        with transaction.atomic():
            document = form.save(commit=False)
            document.file_hash = file_hash
            document.title = Path(upload.name).name[:255]
            document.status = Document.Status.PENDING
            document.save()
            transaction.on_commit(lambda: process_document.delay(document.pk))
    except IntegrityError:
        return JsonResponse({"error": "Bu PDF avval yuklangan."}, status=409)
    if request.headers.get("Accept", "").startswith("application/json"):
        return JsonResponse({"document": _serialize_document(document)}, status=202)
    messages.success(request, "PDF qabul qilindi va qayta ishlash boshlandi.")
    return redirect("home")

@require_GET
def document_status(request, document_id):
    return JsonResponse(_serialize_document(get_object_or_404(Document, pk=document_id)))

@require_http_methods(["GET", "DELETE", "POST"])
def document_detail(request, document_id):
    document = get_object_or_404(Document, pk=document_id)
    if request.method == "GET":
        return JsonResponse(_serialize_document(document))
    if request.method == "POST" and request.POST.get("action") == "retry":
        if document.status != Document.Status.FAILED:
            return JsonResponse({"error": "Faqat xatolikdagi hujjatni qayta urinish mumkin."}, status=409)
        process_document.delay(document.pk)
        return JsonResponse({"status": "pending"}, status=202)
    if request.method == "POST":
        return JsonResponse({"error": "Noma'lum amal."}, status=400)
    document.delete()
    return JsonResponse({"deleted": True})

@require_GET
def search_api(request):
    query = request.GET.get("q", "")
    try:
        results = semantic_search(query, limit=10)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except Exception as exc:
        return JsonResponse({"error": f"Qidiruvni bajarib bo'lmadi: {exc}"}, status=503)
    serialized = []
    for result in results:
        chunk = result["chunk"]
        score = result["score"]
        serialized.append({"document_id": chunk.document_id, "document": chunk.document.title,
                           "page": chunk.page_number, "content": chunk.content, "score": score,
                           "percentage": max(0.0, min(100.0, score * 100)),
                           "url": f"{chunk.document.file.url}#page={chunk.page_number}"})
    return JsonResponse({"query": query, "highlight_terms": highlight_terms_for_query(query), "results": serialized})

def document_list_page(request):
    return render(request, "documents/document_list.html", {"documents": Document.objects.order_by("-uploaded_at")})

def about(request):
    return render(request, "documents/about.html")
