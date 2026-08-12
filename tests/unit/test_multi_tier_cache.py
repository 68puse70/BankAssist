"""
Unit Tests for MultiTierCache Engine
=====================================
Tests Tier 0 (Exact Match), Tier 1 (Semantic Match), Tier 2 (Translation & TTS),
and database persistence operations.
"""

import tempfile
from pathlib import Path

import numpy as np
import pytest

from app.cache.multi_tier_cache import CachedResponse, MultiTierCache


@pytest.fixture
def temp_cache_db(tmp_path: Path) -> MultiTierCache:
    """Fixture providing a clean MultiTierCache instance with a temporary database."""
    db_file = tmp_path / "test_pipeline_cache.db"
    # Reset singleton if previously instantiated
    MultiTierCache._instance = None
    cache = MultiTierCache(db_path=db_file)
    cache.clear_all()
    return cache


def test_tier0_exact_match_cache(temp_cache_db: MultiTierCache):
    """Test Tier 0 exact string match and normalization."""
    query = "What is the home loan interest rate?"
    response = CachedResponse(
        answer="The interest rate starts at 8.5% p.a.",
        original_query=query,
        language="en",
    )

    # Initial miss
    assert temp_cache_db.get_exact(query) is None

    # Insert & lookup hit
    temp_cache_db.put_exact(query, response)
    hit = temp_cache_db.get_exact("  what is the home loan INTEREST rate?  ")
    assert hit is not None
    assert hit.answer == "The interest rate starts at 8.5% p.a."
    assert hit.tier == "tier0_exact"


def test_tier1_semantic_vector_cache(temp_cache_db: MultiTierCache):
    """Test Tier 1 cosine similarity vector cache lookup."""
    query_text = "How to apply for a personal loan?"
    query_vector = np.array([0.5, 0.5, 0.5, 0.5], dtype=np.float32)

    response = CachedResponse(
        answer="You can apply online or visit any branch.",
        original_query=query_text,
    )

    temp_cache_db.put_semantic(query_text, query_vector, response)

    # Similar query vector (cosine similarity ~ 0.99)
    similar_vector = np.array([0.51, 0.49, 0.50, 0.50], dtype=np.float32)
    hit = temp_cache_db.get_semantic(similar_vector, "Tell me personal loan application process")

    assert hit is not None
    assert hit.answer == "You can apply online or visit any branch."
    assert hit.similarity_score >= 0.95
    assert hit.tier == "tier1_semantic"

    # Orthogonal query vector (cosine similarity ~ 0)
    dissimilar_vector = np.array([-0.5, 0.5, -0.5, 0.5], dtype=np.float32)
    miss = temp_cache_db.get_semantic(dissimilar_vector, "Random unrelated question")
    assert miss is None


def test_tier2_translation_cache(temp_cache_db: MultiTierCache):
    """Test Tier 2 translation key-value lookup."""
    text = "Welcome to BankAssist"
    translated = "बैंकअसिस्ट में आपका स्वागत है"

    assert temp_cache_db.get_translation(text, "en", "hi") is None

    temp_cache_db.put_translation(text, "en", "hi", translated)
    assert temp_cache_db.get_translation(text, "en", "hi") == translated


def test_tier2_tts_audio_cache(temp_cache_db: MultiTierCache):
    """Test Tier 2 TTS audio waveform byte caching."""
    text = "Your account balance is 5000 rupees."
    fake_audio_bytes = b"\x00\x01\x02\x03FAKE_WAV_HEADER"

    assert temp_cache_db.get_tts_audio(text, "en") is None

    temp_cache_db.put_tts_audio(text, "en", fake_audio_bytes)
    retrieved_bytes = temp_cache_db.get_tts_audio(text, "en")

    assert retrieved_bytes == fake_audio_bytes


def test_clean_and_normalize_answer_leak_stripping():
    """Test that AnswerGenerator._clean_and_normalize_answer strips prompt and scratchpad leakage."""
    from app.llm.generator import AnswerGenerator

    leaked_output = (
        "Safety Grounding Confidence\n\n0.32\n\nVERY_LOW\n\nResponse in Hindi (हिन्दी)\n"
        "We have multiple sources: FAQs on Master Direction on KYC (source 1,2,3,5). Also source 4 about digital KYC process details.\n\n"
        "We need to answer generically: How to do KYC for opening a bank account?\n"
        "We must cite sources for each factual statement.\n"
        "Let's extract relevant info:\n"
        "From source 1 (FAQs on Master Direction on KYC) Q5: documents required...\n"
        "Source 1 Q4: If existing KYC compliant customer...\n"
        "Thus answer: Steps to do KYC: 1) Gather documents...\n"
        "Let's craft answer:\n\n"
        "Direct answer: To complete KYC, you need to provide identity and address proof, PAN/Form 60 [Source 1]."
    )

    generator = AnswerGenerator()
    cleaned = generator._clean_and_normalize_answer(leaked_output)

    assert "Safety Grounding Confidence" not in cleaned
    assert "We have multiple sources" not in cleaned
    assert "Let's extract" not in cleaned
    assert "Let's craft answer" not in cleaned
    assert cleaned.startswith("To complete KYC, you need to provide identity and address proof, PAN/Form 60 [Source 1].")


def test_clean_and_normalize_answer_preserves_valid_text():
    """Test that AnswerGenerator._clean_and_normalize_answer does not drop lines in valid answers."""
    from app.llm.generator import AnswerGenerator

    valid_output = (
        "Direct answer: To complete KYC you need to provide proof of identity and address (and PAN/Form 60) to the bank, "
        "either by visiting a branch or using a digital channel such as the bank's e-KYC app [Source 1].\n\n"
        "Step-by-step guidance:\n"
        "1. Check your KYC status - If you are an existing KYC-compliant customer [Source 1].\n"
        "2. If the OVD lacks current address, also provide a deemed OVD [Source 2]."
    )

    generator = AnswerGenerator()
    cleaned = generator._clean_and_normalize_answer(valid_output)

    assert "To complete KYC you need to provide proof" in cleaned
    assert "existing KYC-compliant customer" in cleaned
    assert "provide a deemed OVD" in cleaned


def test_clean_and_normalize_answer_truncation_repair():
    """Test that AnswerGenerator._clean_and_normalize_answer repairs mid-sentence API truncation."""
    from app.llm.generator import AnswerGenerator

    truncated_output = (
        "To perform NEFT, collect beneficiary details and initiate the transfer [Source 1].\n\n"
        "1. Collect beneficiary details: name, bank name, account number, IFSC [Source 1].\n"
        "2. Log into internet banking [Source 1].\n"
        "3. Select NEFT and authorize the transfer [Source 1].\n"
        "4. If the OVD lacks current address, also provide a deemed OVD for"
    )

    generator = AnswerGenerator()
    cleaned = generator._clean_and_normalize_answer(truncated_output)

    assert cleaned.endswith("4. If the OVD lacks current address, also provide a deemed OVD for") is False
    assert cleaned.endswith("3. Select NEFT and authorize the transfer [Source 1].")


def test_clean_and_normalize_answer_filters_nemotron_prompt_leaks():
    """Test that AnswerGenerator._clean_and_normalize_answer strips internal Nemotron prompt planning leaks."""
    from app.llm.generator import AnswerGenerator

    leaked_output = (
        'User asks generic "How to do KYC". [Source 3] Provide general steps: gather documents (OVD, PAN, etc.) [Source 3]\n'
        'We must not invent steps. [Source 3] Use only facts present.\n\n'
        'To complete KYC, you need to provide identity and address proof [Source 1].\n'
        '1. Gather required documents: Passport, Voter ID, or Aadhaar [Source 1].\n'
        '2. Visit your bank branch or use e-KYC/V-CIP [Source 1].'
    )

    generator = AnswerGenerator()
    cleaned = generator._clean_and_normalize_answer(leaked_output)

    assert 'User asks generic' not in cleaned
    assert 'We must not invent steps' not in cleaned
    assert 'Use only facts present' not in cleaned
    assert cleaned.startswith('To complete KYC')


def test_clean_and_normalize_answer_converts_openai_dagger_citations():
    """Test that AnswerGenerator._clean_and_normalize_answer converts 【1†L1-L7】 to [Source 1]."""
    from app.llm.generator import AnswerGenerator

    output = "To perform NEFT, log in to internet banking【1†L1-L7】 and select NEFT【4†L1-L7】【5†L1-L7】."

    generator = AnswerGenerator()
    cleaned = generator._clean_and_normalize_answer(output)

    assert "【1†L1-L7】" not in cleaned
    assert "[Source 1]" in cleaned
    assert "[Source 4, 5]" in cleaned





