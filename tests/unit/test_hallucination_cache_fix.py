import unittest
from unittest.mock import MagicMock

from app.cache.multi_tier_cache import CachedResponse, MultiTierCache
from app.evaluation.confidence_scorer import ConfidenceScorer
from app.llm.hallucination_guard import HallucinationGuard, GuardResult
from app.retriever.pipeline import RetrievalResult
from app.chunking.base import EnrichedChunk


class TestHallucinationCacheFix(unittest.TestCase):

    def test_cache_eviction(self):
        cache = MultiTierCache()
        query = "How to do KYC test query"
        cache.put_exact(query, CachedResponse(answer="Old answer", original_query=query))
        self.assertIsNotNone(cache.get_exact(query))

        cache.evict_exact(query)
        self.assertIsNone(cache.get_exact(query))

    def test_faithfulness_with_bullet_format_and_out_of_range_sources(self):
        scorer = ConfidenceScorer()
        guard = HallucinationGuard()

        chunk1 = EnrichedChunk(
            text="Video KYC process: Upload scanned PAN; download XML version of Aadhaar.",
            chunk_id="c1",
            doc_title="KYC Policy",
            section_path="Video KYC",
            page_number=1,
        )
        chunk2 = EnrichedChunk(
            text="Mandatory at account opening for walk-in transactions over 50000.",
            chunk_id="c2",
            doc_title="KYC Policy",
            section_path="Mandatory KYC",
            page_number=2,
        )

        retrieval_result = RetrievalResult(
            original_query="How to do KYC",
            chunks=[chunk1, chunk2],
            scores=[0.95, 0.90],
        )

        # Answer with citations
        answer = (
            "[Source 1]\n"
            "- Video KYC process: Upload scanned PAN; download XML version of Aadhaar [Source 1].\n"
            "- Mandatory at account opening for walk-in transactions over 50000 [Source 2]."
        )

        citations = [
            MagicMock(source_number=1, doc_title="KYC Policy", section_path="Video KYC", page_number=1, source_url=""),
            MagicMock(source_number=2, doc_title="KYC Policy", section_path="Mandatory KYC", page_number=2, source_url=""),
        ]

        conf = scorer.score(answer, citations, retrieval_result)
        self.assertTrue(conf.passed, f"Expected passed confidence, got {conf.overall_confidence}")

        guard_status, _ = guard.verify(answer, citations, retrieval_result, conf.overall_confidence)
        self.assertNotEqual(guard_status, GuardResult.FAIL)


if __name__ == "__main__":
    unittest.main()
