"""Database records for uploaded documents and their page-aware text chunks."""
from pathlib import Path
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.conf import settings

def validate_pdf_content(upload):
    """Check PDF signature in addition to the filename extension."""
    if upload.size > settings.FILE_UPLOAD_MAX_MEMORY_SIZE:
        raise ValidationError("Fayl hajmi ruxsat etilgan chegaradan katta.")
    position = upload.tell()
    header = upload.read(5)
    upload.seek(position)
    if header != b"%PDF-":
        raise ValidationError("Yuklangan fayl haqiqiy PDF emas.")

def safe_upload_path(instance, filename):
    return f"documents/{instance.file_hash or 'new'}/{Path(filename.replace(chr(92), '/')).name}"

class Document(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        PROCESSING = "processing", "Qayta ishlanmoqda"
        READY = "ready", "Tayyor"
        FAILED = "failed", "Xatolik"

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to=safe_upload_path, validators=[FileExtensionValidator(["pdf"]), validate_pdf_content])
    file_hash = models.CharField(max_length=64, unique=True)
    total_pages = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    error_message = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title

class PageChunk(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    page_number = models.PositiveIntegerField()
    chunk_index = models.PositiveIntegerField()
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document_id", "page_number", "chunk_index"]
        constraints = [models.UniqueConstraint(fields=["document", "page_number", "chunk_index"], name="unique_document_page_chunk")]

    def __str__(self):
        return f"{self.document.title} — {self.page_number}:{self.chunk_index}"
