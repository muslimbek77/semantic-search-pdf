import hashlib
from io import BytesIO
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from documents.models import Document, PageChunk

PDF = b"%PDF-1.4\n%test\n"

@override_settings(MEDIA_ROOT="/tmp/ma_no_qidiruv_test_media")
class DocumentAPITests(TestCase):
    @patch("documents.views.semantic_search", return_value=[])
    def test_search_api_returns_semantic_terms_for_highlighting(self, _search):
        response = self.client.get(reverse("search-api"), {"q": "Ish haqi qanday hisoblanadi?"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("maoshni", response.json()["highlight_terms"])
        self.assertIn("hisoblash", response.json()["highlight_terms"])

    @patch("documents.views.process_document.delay")
    def test_upload_creates_pending_document(self, enqueue):
        upload = SimpleUploadedFile("mehnat.pdf", PDF, content_type="application/pdf")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("document-upload"), {"file": upload}, HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 202)
        doc = Document.objects.get()
        self.assertEqual(doc.file_hash, hashlib.sha256(PDF).hexdigest())
        self.assertEqual(doc.status, Document.Status.PENDING)
        enqueue.assert_called_once()

    def test_rejects_fake_pdf(self):
        upload = SimpleUploadedFile("fake.pdf", b"not-pdf", content_type="application/pdf")
        response = self.client.post(reverse("document-upload"), {"file": upload}, HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    @patch("documents.views.process_document.delay")
    def test_duplicate_upload_is_rejected(self, _enqueue):
        for _ in range(2):
            upload = SimpleUploadedFile("mehnat.pdf", PDF, content_type="application/pdf")
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(reverse("document-upload"), {"file": upload}, HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Document.objects.count(), 1)

    def test_deletion_removes_document_and_chunks(self):
        doc = Document.objects.create(title="sample.pdf", file_hash="a" * 64)
        PageChunk.objects.create(document=doc, page_number=1, chunk_index=0, content="ish haqi")
        response = self.client.delete(reverse("document-detail", args=[doc.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Document.objects.exists())
        self.assertFalse(PageChunk.objects.exists())
