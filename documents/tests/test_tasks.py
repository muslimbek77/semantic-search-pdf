from io import StringIO
from unittest.mock import patch
from django.core.management import call_command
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


class ReprocessCommandTests(TestCase):
    @patch("documents.management.commands.reprocess_documents.process_document.delay")
    def test_command_queues_only_ready_documents(self, delay):
        ready = Document.objects.create(title="ready.pdf", file_hash="1" * 64, status=Document.Status.READY)
        Document.objects.create(title="pending.pdf", file_hash="2" * 64, status=Document.Status.PENDING)
        call_command("reprocess_documents", stdout=StringIO())
        delay.assert_called_once_with(ready.pk)
