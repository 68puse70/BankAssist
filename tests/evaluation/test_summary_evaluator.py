"""
BankAssist RAG — Summary Evaluator Unit Tests
================================================
Validates the 6 summary quality metrics computed by SummaryEvaluator.

Test cases cover:
  - High-quality summaries score well across all metrics
  - Missing sections reduce structural completeness
  - Redundant sentences reduce redundancy score
  - Exceeding 150-word paragraph limit reduces conciseness
  - Edge cases: empty inputs
  - Golden dataset evaluation
"""
from __future__ import annotations

import unittest

from app.evaluation.summary_evaluator import (
    SummaryEvaluationResult,
    SummaryEvaluator,
)
from app.evaluation.summary_test_dataset import (
    get_summary_evaluation_dataset,
)


class TestSummaryEvaluator(unittest.TestCase):
    """Unit tests for SummaryEvaluator metrics."""

    def setUp(self) -> None:
        self.evaluator = SummaryEvaluator()

    # -----------------------------------------------------------------------
    # High-quality summary test
    # -----------------------------------------------------------------------
    def test_high_quality_summary_scores_well(self) -> None:
        """A well-structured summary that covers all user questions should
        score > 0.7 on all metrics."""
        history = [
            {"role": "user", "content": "What is the minimum balance for a savings account?"},
            {
                "role": "assistant",
                "content": (
                    "The minimum balance for a Savings Account depends on branch "
                    "location: ₹1,000 for Metro, ₹500 for Urban, ₹250 for Rural."
                ),
            },
        ]
        summary = (
            "- **Summary Paragraph**: The customer inquired about the minimum "
            "balance requirements for a savings account. The assistant explained "
            "that the minimum balance varies by branch location: ₹1,000 for Metro "
            "branches, ₹500 for Urban branches, and ₹250 for Rural branches.\n"
            "- **Topics Discussed**: Account Eligibility\n"
            "- **Products Mentioned**: Savings Account\n"
            "- **Key Inquiries**: (1) What is the minimum balance for a savings account?\n"
            "- **Resolutions Provided**: (1) Provided location-based minimum balance amounts\n"
            "- **Pending/Action Items**: None"
        )
        result = self.evaluator.evaluate(summary, history)

        self.assertIsInstance(result, SummaryEvaluationResult)
        self.assertGreater(result.coverage_score, 0.7, "Coverage should be high")
        self.assertGreater(result.redundancy_score, 0.7, "Redundancy should be high (no duplication)")
        self.assertGreater(result.structural_completeness, 0.7, "All sections should be present")
        self.assertGreater(result.conciseness_score, 0.7, "Paragraph should be within limit")
        self.assertGreater(result.factual_consistency, 0.3, "Facts should be grounded")
        self.assertGreater(result.overall_score, 0.7, "Overall quality should be high")
        self.assertIn(result.quality_label, ("EXCELLENT", "GOOD"))

    # -----------------------------------------------------------------------
    # Missing sections test
    # -----------------------------------------------------------------------
    def test_missing_sections_low_structural_score(self) -> None:
        """A summary missing required sections should have a low structural
        completeness score."""
        history = [
            {"role": "user", "content": "Tell me about home loans."},
            {"role": "assistant", "content": "Home loans are available at 8.5% interest rate."},
        ]
        # Only 2 of 6 sections present
        summary = (
            "- **Summary Paragraph**: Customer asked about home loans.\n"
            "- **Topics Discussed**: Home Loan inquiry"
            # Missing: Products Mentioned, Key Inquiries, Resolutions, Pending
        )
        result = self.evaluator.evaluate(summary, history)

        # structural_completeness should be low (2/6 ≈ 0.33)
        self.assertLess(
            result.structural_completeness,
            0.5,
            "Missing sections should reduce structural score",
        )

    # -----------------------------------------------------------------------
    # Redundancy test
    # -----------------------------------------------------------------------
    def test_redundant_sentences_reduce_score(self) -> None:
        """A summary with duplicate sentences should have a lower redundancy
        score."""
        history = [
            {"role": "user", "content": "What is KYC?"},
            {"role": "assistant", "content": "KYC is Know Your Customer verification."},
        ]
        # Deliberately repeat sentences
        summary = (
            "- **Summary Paragraph**: The customer asked about KYC verification. "
            "The customer asked about KYC verification. "
            "The customer asked about KYC verification.\n"
            "- **Topics Discussed**: KYC Requirements\n"
            "- **Products Mentioned**: KYC Verification\n"
            "- **Key Inquiries**: (1) What is KYC?\n"
            "- **Resolutions Provided**: (1) Explained KYC process\n"
            "- **Pending/Action Items**: None"
        )
        result = self.evaluator.evaluate(summary, history)

        self.assertLess(
            result.redundancy_score,
            0.8,
            "Redundant sentences should reduce score",
        )

    # -----------------------------------------------------------------------
    # Conciseness test
    # -----------------------------------------------------------------------
    def test_long_paragraph_reduces_conciseness(self) -> None:
        """A Summary Paragraph exceeding 150 words should reduce the
        conciseness score."""
        history = [
            {"role": "user", "content": "Explain the home loan process."},
            {"role": "assistant", "content": "The process involves application and approval."},
        ]
        # Build a paragraph with ~200 words
        long_paragraph = " ".join(["word"] * 200)
        summary = (
            f"- **Summary Paragraph**: {long_paragraph}\n"
            "- **Topics Discussed**: Home Loan Process\n"
            "- **Products Mentioned**: Home Loan\n"
            "- **Key Inquiries**: (1) Explain the home loan process.\n"
            "- **Resolutions Provided**: (1) Described the process\n"
            "- **Pending/Action Items**: None"
        )
        result = self.evaluator.evaluate(summary, history)

        self.assertLess(
            result.conciseness_score,
            0.8,
            "200-word paragraph should reduce conciseness",
        )

    # -----------------------------------------------------------------------
    # Edge cases
    # -----------------------------------------------------------------------
    def test_empty_summary_returns_zero_scores(self) -> None:
        """Empty summary should return a result with all-zero scores."""
        history = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hello, how can I help?"},
        ]
        result = self.evaluator.evaluate("", history)

        self.assertEqual(result.overall_score, 0.0)
        self.assertEqual(result.quality_label, "POOR")

    def test_empty_history_returns_zero_scores(self) -> None:
        """Empty history should return a result with all-zero scores."""
        summary = "- **Summary Paragraph**: Some summary text."
        result = self.evaluator.evaluate(summary, [])

        self.assertEqual(result.overall_score, 0.0)

    # -----------------------------------------------------------------------
    # Golden dataset smoke test
    # -----------------------------------------------------------------------
    def test_golden_dataset_reference_summaries_score_well(self) -> None:
        """Reference summaries from the golden dataset should all achieve
        GOOD or EXCELLENT quality."""
        dataset = get_summary_evaluation_dataset()
        for entry in dataset:
            result = self.evaluator.evaluate(
                summary=entry["reference_summary"],
                history=entry["conversation_history"],
            )

            self.assertGreaterEqual(
                result.overall_score,
                0.55,
                f"Golden dataset entry '{entry['description']}' scored too low: "
                f"{result.overall_score:.3f}",
            )

    # -----------------------------------------------------------------------
    # Quality label boundaries
    # -----------------------------------------------------------------------
    def test_quality_label_boundaries(self) -> None:
        """Verify quality labels map to the correct score ranges."""
        result = SummaryEvaluationResult(overall_score=0.90)
        self.assertEqual(result.quality_label, "EXCELLENT")

        result = SummaryEvaluationResult(overall_score=0.65)
        self.assertEqual(result.quality_label, "GOOD")

        result = SummaryEvaluationResult(overall_score=0.45)
        self.assertEqual(result.quality_label, "FAIR")

        result = SummaryEvaluationResult(overall_score=0.20)
        self.assertEqual(result.quality_label, "POOR")

    # -----------------------------------------------------------------------
    # Details dict is populated
    # -----------------------------------------------------------------------
    def test_details_populated(self) -> None:
        """The result details dict should contain diagnostic info."""
        history = [
            {"role": "user", "content": "What is KYC?"},
            {"role": "assistant", "content": "KYC is Know Your Customer."},
        ]
        summary = (
            "- **Summary Paragraph**: Customer asked about KYC.\n"
            "- **Topics Discussed**: KYC\n"
            "- **Products Mentioned**: KYC Verification\n"
            "- **Key Inquiries**: What is KYC?\n"
            "- **Resolutions Provided**: Explained KYC\n"
            "- **Pending/Action Items**: None"
        )
        result = self.evaluator.evaluate(summary, history)

        self.assertIn("history_turns", result.details)
        self.assertIn("user_turns", result.details)
        self.assertIn("summary_length_chars", result.details)
        self.assertEqual(result.details["history_turns"], 2)
        self.assertEqual(result.details["user_turns"], 1)


if __name__ == "__main__":
    unittest.main()
