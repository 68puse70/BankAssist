"""
BankAssist RAG — Unit tests for Embeddings Model
=================================================
Validates loading and cache lookup operations for BGE-M3.
"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from app.embeddings.bge_embedder import BGEEmbedder


class TestEmbeddings(unittest.TestCase):
    """Unit tests for lazy loading, cache lookup, and cosine similarity calculations."""

    def setUp(self) -> None:
        BGEEmbedder._instance = None

    def tearDown(self) -> None:
        BGEEmbedder._instance = None

    @patch("app.embeddings.bge_embedder.SQLiteEmbeddingCache")
    @patch("app.embeddings.bge_embedder.BGEM3FlagModel")
    def test_bge_m3_singleton_loading_and_embedding_queries(
        self, mock_model_class, mock_cache_class
    ) -> None:
        """Verify that BGEEmbedder behaves as a singleton and delegates calls properly."""
        # Setup mocks
        mock_model = MagicMock()
        mock_model.encode.return_value = {"dense_vecs": np.random.randn(1, 1024)}
        mock_model_class.return_value = mock_model

        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {}  # Cache miss
        mock_cache_class.return_value = mock_cache

        # Create instances
        embedder1 = BGEEmbedder()
        embedder2 = BGEEmbedder()

        # Check singleton property
        self.assertIs(embedder1, embedder2)

        # Force load models
        embedder1.load_model()

        # Generate query embedding
        query = "bank interest rate"
        vec = embedder1.embed_query(query)

        # Check vector characteristics
        self.assertEqual(len(vec), 1024)
        self.assertTrue(mock_model.encode.called)

    def test_cache_hits_bypass_model_inference(self) -> None:
        """Verify that cached queries return the vector directly from cache database."""
        mock_vector = np.random.randn(1024)
        mock_cache = MagicMock()
        mock_cache.get_many.return_value = {"cached query": mock_vector}

        embedder = BGEEmbedder()
        with patch.object(embedder, "cache", mock_cache):
            embedder.model = MagicMock()  # Mock model should never be called

            vecs = embedder.embed_documents(["cached query"])

        self.assertEqual(vecs[0].tolist(), mock_vector.tolist())
        embedder.model.encode.assert_not_called()


if __name__ == "__main__":
    unittest.main()
