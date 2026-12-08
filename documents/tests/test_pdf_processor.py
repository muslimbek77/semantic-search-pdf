from tempfile import TemporaryDirectory
from pathlib import Path
from django.test import SimpleTestCase
from reportlab.pdfgen import canvas
from documents.services.pdf_processor import extract_pdf_pages, PDFProcessingError

class PDFProcessorTests(SimpleTestCase):
    def test_extracts_page_text_and_count(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.pdf"
            pdf = canvas.Canvas(str(path)); pdf.drawString(60, 740, "Mehnat shartnomasi va ish haqi"); pdf.showPage(); pdf.drawString(60, 740, "Dam olish vaqti"); pdf.save()
            count, pages = extract_pdf_pages(path)
        self.assertEqual(count, 2)
        self.assertEqual([number for number, _ in pages], [1, 2])
        self.assertIn("ish haqi", pages[0][1])

    def test_rejects_non_pdf(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "bad.pdf"; path.write_text("not a pdf")
            with self.assertRaises(PDFProcessingError): extract_pdf_pages(path)
