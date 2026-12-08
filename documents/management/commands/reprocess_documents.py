"""Re-extract and re-index documents using the current token-safe chunker."""
from django.core.management.base import BaseCommand, CommandError

from documents.models import Document
from documents.tasks import process_document


class Command(BaseCommand):
    help = "Tayyor PDF hujjatlarni joriy chunker bilan qayta indekslash."

    def add_arguments(self, parser):
        parser.add_argument("--document-id", type=int, help="Faqat berilgan hujjatni qayta ishlash")

    def handle(self, *args, **options):
        documents = Document.objects.filter(status=Document.Status.READY).order_by("id")
        if options["document_id"]:
            documents = documents.filter(pk=options["document_id"])
            if not documents.exists():
                raise CommandError("Bunday Tayyor hujjat topilmadi.")

        document_ids = list(documents.values_list("id", flat=True))
        for document_id in document_ids:
            process_document.delay(document_id)
        self.stdout.write(self.style.SUCCESS(f"Qayta indekslashga yuborildi: {len(document_ids)} ta hujjat."))
