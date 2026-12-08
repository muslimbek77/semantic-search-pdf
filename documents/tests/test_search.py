from django.test import SimpleTestCase, TestCase, override_settings
from unittest.mock import patch
from importlib.util import find_spec
from math import sqrt
import shutil
from pathlib import Path
from documents.services.vector_search import semantic_search


def prefer_page(page_number):
    def rank(chunks, _query, _limit):
        return [chunk.id for chunk in sorted(chunks, key=lambda chunk: chunk.page_number != page_number)]
    return rank

class QueryValidationTests(SimpleTestCase):
    def test_empty_and_too_long_queries_are_rejected(self):
        with self.assertRaises(ValueError): semantic_search("  ")
        with self.assertRaises(ValueError): semantic_search("x" * 501)

class SearchTests(TestCase):
    def setUp(self):
        super().setUp()
        # Prevent persisted FAISS files from an earlier test run being reused with new chunk IDs.
        for index_path in Path("/tmp").glob("ma_no_qidiruv_*_index"):
            shutil.rmtree(index_path, ignore_errors=True)

    @override_settings(VECTOR_STORE_DIR="/tmp/ma_no_qidiruv_test_index")
    @patch("documents.services.index_manager.embed_query", return_value=[[1.0, 0.0]])
    @patch("documents.services.index_manager.embedding_dimension", return_value=2)
    def test_empty_ready_index_returns_no_results(self, _dimension, _query):
        from documents.services.index_manager import search
        self.assertEqual(search("ish haqi"), [])

    @override_settings(VECTOR_STORE_DIR="/tmp/ma_no_qidiruv_top10_index")
    @patch("documents.services.index_manager.embed_query", return_value=[[1.0, 0.0]])
    @patch("documents.services.index_manager.embedding_dimension", return_value=2)
    @patch("documents.services.index_manager.embed_passages")
    def test_returns_ten_results_in_descending_similarity(self, passages, _dimension, _query):
        if find_spec("faiss") is None:
            self.skipTest("faiss-cpu o'rnatilmagan")
        from documents.models import Document, PageChunk
        from documents.services.index_manager import search
        document = Document.objects.create(title="namuna.pdf", file_hash="b" * 64, status=Document.Status.READY)
        for i in range(12):
            PageChunk.objects.create(document=document, page_number=i + 1, chunk_index=0, content=f"chunk {i}")
        vectors = []
        for i in range(12):
            x = 1.0 - i * 0.05
            vectors.append([x, sqrt(1 - x * x)])
        passages.return_value = vectors
        results = search("maosh", limit=10)
        self.assertEqual(len(results), 10)
        self.assertEqual([r["chunk"].page_number for r in results], list(range(1, 11)))
        self.assertEqual([r["score"] for r in results], sorted([r["score"] for r in results], reverse=True))

    @override_settings(VECTOR_STORE_DIR="/tmp/ma_no_qidiruv_processing_index")
    @patch("documents.services.index_manager.embedding_dimension", return_value=2)
    @patch("documents.services.index_manager.embed_passages", return_value=[[1.0, 0.0]])
    def test_index_is_saved_before_processing_document_becomes_ready(self, _passages, _dimension):
        if find_spec("faiss") is None:
            self.skipTest("faiss-cpu o'rnatilmagan")
        import json
        from pathlib import Path
        from documents.models import Document, PageChunk
        from documents.services.index_manager import rebuild_index
        document = Document.objects.create(title="pending.pdf", file_hash="d" * 64, status=Document.Status.PROCESSING)
        PageChunk.objects.create(document=document, page_number=2, chunk_index=0, content="Ish vaqti")
        self.assertEqual(rebuild_index(include_processing_document_id=document.pk), 1)
        document.refresh_from_db()
        self.assertEqual(document.status, Document.Status.READY)
        metadata = json.loads((Path("/tmp/ma_no_qidiruv_processing_index") / "metadata.json").read_text())
        self.assertEqual(metadata["count"], 1)

    @override_settings(VECTOR_STORE_DIR="/tmp/ma_no_qidiruv_hybrid_index")
    @patch("documents.services.index_manager._bm25_rank", side_effect=prefer_page(2))
    @patch("documents.services.index_manager.embed_query", return_value=[[1.0, 0.0]])
    @patch("documents.services.index_manager.embedding_dimension", return_value=2)
    @patch("documents.services.index_manager.embed_passages", return_value=[
        [1.0, 0.0], [0.9, sqrt(1 - 0.9 * 0.9)], [0.8, sqrt(1 - 0.8 * 0.8)],
    ])
    def test_results_stay_sorted_by_semantic_score_when_bm25_prefers_another_page(self, _passages, _dimension, _query, _bm25):
        if find_spec("faiss") is None:
            self.skipTest("faiss-cpu o'rnatilmagan")
        from documents.models import Document, PageChunk
        from documents.services.index_manager import search
        document = Document.objects.create(title="mehnat.pdf", file_hash="e" * 64, status=Document.Status.READY)
        PageChunk.objects.create(document=document, page_number=1, chunk_index=0, content="Ish haqi oylik maosh ishlangan vaqt va bajarilgan ish hajmiga qarab hisoblanadi.")
        PageChunk.objects.create(document=document, page_number=2, chunk_index=0, content="Xodim har yili haq to'lanadigan mehnat ta'tiliga chiqish huquqiga ega. Ta'til kunlari mehnat qonunchiligiga muvofiq belgilanadi.")
        PageChunk.objects.create(document=document, page_number=3, chunk_index=0, content="Ish vaqti jadvalda belgilanadi. Smena davomiyligi ish boshlanishi va tugashiga qarab ko'rsatiladi.")
        results = search("Xodim yiliga necha kun dam oladi?", limit=3)
        self.assertEqual([result["chunk"].page_number for result in results], [1, 2, 3])
        self.assertEqual([result["score"] for result in results], sorted([result["score"] for result in results], reverse=True))

    @override_settings(VECTOR_STORE_DIR="/tmp/ma_no_qidiruv_salary_tie_index")
    @patch("documents.services.index_manager._bm25_rank", side_effect=prefer_page(1))
    @patch("documents.services.index_manager.embed_query", return_value=[[1.0, 0.0]])
    @patch("documents.services.index_manager.embedding_dimension", return_value=2)
    @patch("documents.services.index_manager.embed_passages", return_value=[
        [1.0, 0.0], [1.0, 0.0], [0.8, 0.6],
    ])
    def test_bm25_breaks_exact_semantic_score_ties_only(self, _passages, _dimension, _query, _bm25):
        if find_spec("faiss") is None:
            self.skipTest("faiss-cpu o'rnatilmagan")
        from documents.models import Document, PageChunk
        from documents.services.index_manager import search
        document = Document.objects.create(title="ish.pdf", file_hash="f" * 64, status=Document.Status.READY)
        PageChunk.objects.create(document=document, page_number=1, chunk_index=0, content="Xodimning ish haqi va oylik maoshi ishlangan vaqtga qarab hisoblanadi.")
        PageChunk.objects.create(document=document, page_number=2, chunk_index=0, content="Xodim har yili haq to'lanadigan ta'tilga chiqish huquqiga ega.")
        PageChunk.objects.create(document=document, page_number=3, chunk_index=0, content="Ish jadvalida smena davomiyligi va tanaffuslar belgilanadi.")
        results = search("Har oy xodim qancha pul oladi?", limit=3)
        self.assertEqual(results[0]["chunk"].page_number, 1)
        self.assertEqual(results[0]["score"], 1.0)
        self.assertEqual([result["score"] for result in results], sorted([result["score"] for result in results], reverse=True))

    @override_settings(VECTOR_STORE_DIR="/tmp/ma_no_qidiruv_dual_query_index")
    @patch("documents.services.index_manager._bm25_rank", return_value=[])
    @patch("documents.services.index_manager.embed_query", side_effect=[[[1.0, 0.0]], [[0.0, 1.0]]])
    @patch("documents.services.index_manager.embedding_dimension", return_value=2)
    @patch("documents.services.index_manager.embed_passages", return_value=[
        [0.7, sqrt(1 - 0.7 * 0.7)], [1.0, 0.0],
    ])
    def test_work_and_salary_paraphrase_can_rank_without_shared_keywords(self, _passages, _dimension, _query, _bm25):
        if find_spec("faiss") is None:
            self.skipTest("faiss-cpu o'rnatilmagan")
        from documents.models import Document, PageChunk
        from documents.services.index_manager import search
        document = Document.objects.create(title="mehnat.pdf", file_hash="a" * 64, status=Document.Status.READY)
        PageChunk.objects.create(document=document, page_number=1, chunk_index=0, content="Maoshni hisoblash tartibi lavozim maoshi, ishlangan vaqt va ustamalar asosida belgilanadi.")
        PageChunk.objects.create(document=document, page_number=2, chunk_index=0, content="Mehnat shartnomasida xodimning lavozimi, vazifalari, ish joyi va ish boshlash sanasi ko'rsatiladi.")
        results = search("Ish haqi qanday hisoblanadi?", limit=2)
        self.assertEqual(results[0]["chunk"].page_number, 1)
        self.assertAlmostEqual(results[0]["score"], (0.7 + sqrt(1 - 0.7 * 0.7)) / 2, places=5)
        self.assertEqual(_query.call_count, 2)

