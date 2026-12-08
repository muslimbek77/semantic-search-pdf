from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from documents.services import embedding_service

class EmbeddingTests(SimpleTestCase):
    @patch("documents.services.embedding_service._model")
    def test_passages_use_e5_prefix_and_normalized_batch_encoding(self, get_model):
        model = Mock()
        model.encode.return_value = [[1.0, 0.0]]
        get_model.return_value = model
        vectors = embedding_service.embed_passages(["ish haqi"], batch_size=4)
        model.encode.assert_called_once_with(["passage: ish haqi"], batch_size=4,
                                              normalize_embeddings=True, convert_to_numpy=True,
                                              show_progress_bar=False)
        self.assertEqual(vectors, [[1.0, 0.0]])

    @patch("documents.services.embedding_service._model")
    def test_queries_use_query_prefix(self, get_model):
        model = Mock()
        model.encode.return_value = [[0.0, 1.0]]
        get_model.return_value = model
        embedding_service.embed_query("maosh tartibi")
        model.encode.assert_called_once_with(["query: maosh tartibi"], normalize_embeddings=True,
                                              convert_to_numpy=True, show_progress_bar=False)

    @patch("documents.services.embedding_service._model")
    def test_reports_model_dimension(self, get_model):
        model = Mock()
        model.get_sentence_embedding_dimension.return_value = 768
        get_model.return_value = model
        self.assertEqual(embedding_service.embedding_dimension(), 768)
