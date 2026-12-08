from unittest.mock import patch
from django.test import TestCase
from documents.models import Document
from documents.tasks import process_document

class ProcessingFailureTests(TestCase):
    @patch("documents.tasks.rebuild_index")
    def test_failed_processing_sets_readable_status(self, _rebuild):
        document = Document.objects.create(title="broken.pdf", file_hash="c" * 64)
        with self.assertRaises(Exception):
            process_document.run(document.pk)
        document.refresh_from_db()
        self.assertEqual(document.status, Document.Status.FAILED)
        self.assertTrue(document.error_message)
