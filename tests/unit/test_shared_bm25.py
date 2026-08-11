import unittest
from unittest.mock import MagicMock, patch

from app.retriever.hybrid_retriever import HybridRetriever


class TestSharedBM25(unittest.TestCase):

    def test_shared_bm25_index_retention(self):
        # Reset class variable
        HybridRetriever.invalidate_bm25_index()
        self.assertIsNone(HybridRetriever._shared_bm25_index)

        # Mock ChromaStore so we don't hit disk DB
        mock_store = MagicMock()
        mock_store.main_collection.get.return_value = {
            "ids": ["c1", "c2"],
            "documents": ["Savings account interest rate is 4 percent p.a.", "KYC document required is Aadhaar card"],
            "metadatas": [{"doc_title": "Policy"}, {"doc_title": "Policy"}],
        }
        mock_chunk1 = MagicMock(text="Savings account interest rate is 4 percent p.a.")
        mock_chunk2 = MagicMock(text="KYC document required is Aadhaar card")
        mock_store._reconstruct_chunk.side_effect = [mock_chunk1, mock_chunk2]

        r1 = HybridRetriever()
        r1.store = mock_store

        # First call builds index
        idx1, corpus1 = r1._get_bm25_index()
        self.assertIsNotNone(idx1)
        self.assertEqual(len(corpus1), 2)
        self.assertIsNotNone(HybridRetriever._shared_bm25_index)

        # Second instance should reuse class-level shared index without building again
        r2 = HybridRetriever()
        idx2, corpus2 = r2._get_bm25_index()
        self.assertIs(idx1, idx2)
        self.assertIs(corpus1, corpus2)


if __name__ == "__main__":
    unittest.main()
