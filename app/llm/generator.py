"""
BankAssist RAG — Answer Generator
====================================
Orchestrates the two-stage (evidence extraction → answer generation) LLM pipeline
and provides both synchronous and streaming interfaces.

Pipeline
--------
  Input: query + RetrievalResult (chunks + scores)
         ↓
  Stage A: Evidence Extraction
    - Extracts verbatim evidence passages from context chunks
    - Returns: evidence_text (quoted passages with citations)
         ↓
  Stage B: Answer Generation
    - Generates final answer grounded on extracted evidence
    - Includes [Source N] citations
    - Returns: GenerationResult (answer, citations, confidence metadata)

Streaming
---------
For the FastAPI /chat endpoint, `stream_answer()` yields SSE-formatted
JSON strings as tokens arrive. The frontend can render tokens in real-time
while citations are attached at the end.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

import torch

from app.config.settings import get_settings
from app.llm.qwen3_loader import get_qwen3_model
from app.llm.remote_llm import RemoteLLM
from app.prompts.evidence_extraction_prompt import (
    ANSWER_GENERATION_SYSTEM,
    EVIDENCE_EXTRACTION_SYSTEM,
    build_answer_generation_prompt,
    build_evidence_extraction_prompt,
    get_insufficient_evidence_response,
)
from app.retriever.pipeline import RetrievalResult
from app.utils.exceptions import LLMInferenceError
from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class Citation:
    """A single citation extracted from the generated answer."""
    source_number: int
    doc_title: str
    section_path: str
    page_number: int
    doc_category: str
    source_url: str
    chunk_id: str
    snippet: str = ""


@dataclass
class GenerationResult:
    """Complete output of the answer generator."""
    answer: str = ""
    evidence: str = ""
    citations: list[Citation] = field(default_factory=list)
    latency_ms: float = 0.0
    evidence_latency_ms: float = 0.0
    answer_latency_ms: float = 0.0
    input_chunks: int = 0
    was_refused: bool = False
    refusal_reason: str = ""


class AnswerGenerator:
    """
    Two-stage answer generator grounded on retrieved context chunks.

    Usage (synchronous)::

        generator = AnswerGenerator()
        result = generator.generate(query, retrieval_result, history)

    Usage (streaming)::

        for sse_chunk in generator.stream_answer(query, retrieval_result, history):
            yield sse_chunk
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self._llm = get_qwen3_model()
        self._is_remote = isinstance(self._llm, RemoteLLM)

    # -----------------------------------------------------------------------
    # Synchronous generation
    # -----------------------------------------------------------------------
    def generate(
        self,
        query: str,
        retrieval_result: RetrievalResult,
        history: list[dict[str, str]] | None = None,
    ) -> GenerationResult:
        """
        Generate a grounded answer using two-stage prompting.

        Returns:
            GenerationResult with answer, evidence, citations, and timing.
        """
        start = time.perf_counter()
        history = history or []

        if retrieval_result.is_empty:
            return GenerationResult(
                answer=get_insufficient_evidence_response(),
                was_refused=True,
                refusal_reason="no_chunks_retrieved",
            )

        context = retrieval_result.to_context_string(max_chunks=self.settings.llm_max_context_chunks)

        # Stage A: Evidence extraction (optional based on settings)
        if self.settings.generation_evidence_extraction_enabled:
            t0 = time.perf_counter()
            evidence = self._extract_evidence(context, query)
            evidence_ms = round((time.perf_counter() - t0) * 1000, 1)

            if not evidence or evidence.strip().upper() == "NO_RELEVANT_EVIDENCE":
                logger.warning("evidence_extraction_found_none", query=query[:80])
                return GenerationResult(
                    answer=get_insufficient_evidence_response(),
                    was_refused=True,
                    refusal_reason="no_relevant_evidence",
                    evidence_latency_ms=evidence_ms,
                    latency_ms=round((time.perf_counter() - start) * 1000, 1),
                )
        else:
            evidence = context
            evidence_ms = 0.0

        # Stage B: Answer generation
        t0 = time.perf_counter()
        # Free VRAM between LLM calls (critical for 6GB GPUs)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        answer = self._generate_answer(evidence, query, history)
        answer = self._clean_and_normalize_answer(answer)
        answer_ms = round((time.perf_counter() - t0) * 1000, 1)

        # Extract citations from answer
        citations = self._extract_citations(answer, retrieval_result)

        # Fallback: inject citations if the LLM forgot them
        if not citations and len(answer) > 100:
            answer, citations = self._inject_citations(answer, retrieval_result)
            answer = self._clean_and_normalize_answer(answer)

        total_ms = round((time.perf_counter() - start) * 1000, 1)

        logger.info(
            "answer_generated",
            query=query[:80],
            answer_len=len(answer),
            citations_found=len(citations),
            evidence_ms=evidence_ms,
            answer_ms=answer_ms,
            total_ms=total_ms,
        )

        return GenerationResult(
            answer=answer,
            evidence=evidence,
            citations=citations,
            latency_ms=total_ms,
            evidence_latency_ms=evidence_ms,
            answer_latency_ms=answer_ms,
            input_chunks=len(retrieval_result.chunks),
        )

    # -----------------------------------------------------------------------
    # Streaming answer (for SSE)
    # -----------------------------------------------------------------------
    def stream_answer(
        self,
        query: str,
        retrieval_result: RetrievalResult,
        history: list[dict[str, str]] | None = None,
    ):
        """
        Stream the answer token-by-token as JSON-formatted SSE strings.

        Yields:
            JSON strings: {"type": "token", "content": "..."} during streaming.
            Final:        {"type": "done", "citations": [...], "confidence": float}
        """
        import json  # noqa: PLC0415
        history = history or []

        if retrieval_result.is_empty:
            yield json.dumps({
                "type": "error",
                "content": get_insufficient_evidence_response(),
                "refused": True,
            })
            return

        context = retrieval_result.to_context_string(max_chunks=self.settings.llm_max_context_chunks)

        # Stage A: Evidence extraction (optional based on settings)
        if self.settings.generation_evidence_extraction_enabled:
            evidence = self._extract_evidence(context, query)

            if not evidence or evidence.strip().upper() == "NO_RELEVANT_EVIDENCE":
                yield json.dumps({
                    "type": "error",
                    "content": get_insufficient_evidence_response(),
                    "refused": True,
                })
                return
        else:
            evidence = context

        # Stage B: Streaming answer generation
        if self._is_remote:
            user_content = (
                f"=== Extracted Evidence ===\n\n{evidence}\n\n"
                f"=== Question ===\n\n{query}"
            )
            stream_prompt = user_content
            stream_system = ANSWER_GENERATION_SYSTEM
        else:
            stream_prompt = build_answer_generation_prompt(evidence, query, history)
            stream_system = None

        full_answer = []

        try:
            stream_kwargs = {"system_prompt": stream_system} if stream_system else {}
            for token in self._llm.stream_generate(stream_prompt, **stream_kwargs):
                full_answer.append(token)
                yield json.dumps({"type": "token", "content": token})

            complete_answer = self._clean_and_normalize_answer("".join(full_answer))
            citations = self._extract_citations(complete_answer, retrieval_result)

            yield json.dumps({
                "type": "done",
                "citations": [
                    {
                        "source_number": c.source_number,
                        "doc_title": c.doc_title,
                        "section": c.section_path,
                        "page": c.page_number,
                        "url": c.source_url,
                    }
                    for c in citations
                ],
                "context_score": round(retrieval_result.mean_score, 4),
            })

        except Exception as exc:
            logger.error("stream_answer_failed", error=str(exc))
            yield json.dumps({"type": "error", "content": "Generation failed. Please try again."})

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------
    def _extract_evidence(self, context: str, query: str) -> str:
        """Run Stage A: evidence extraction."""
        try:
            if self._is_remote:
                user_content = (
                    f"=== Context Chunks ===\n\n{context}\n\n"
                    f"=== Question ===\n\n{query}\n\n"
                    f"=== Relevant Evidence Passages (verbatim quotes with citations) ==="
                )
                evidence = self._llm.generate_text(
                    prompt=user_content,
                    system_prompt=EVIDENCE_EXTRACTION_SYSTEM,
                    max_new_tokens=self.settings.llm_max_new_tokens,
                    temperature=0.05,
                    do_sample=False,
                )
            else:
                prompt = build_evidence_extraction_prompt(context, query)
                evidence = self._llm.generate_text(
                    prompt=prompt,
                    max_new_tokens=self.settings.llm_max_new_tokens,
                    temperature=0.05,
                    do_sample=False,
                )
            logger.debug("evidence_extracted", evidence_len=len(evidence))

            # Strip <think> tags and planning leaks
            evidence = re.sub(r"<think>.*?</think>", "", evidence, flags=re.DOTALL).strip()
            clean_lines = []
            _REASONING_PATTERNS = [
                r"^===",
                r"(?i)^we need to",
                r"(?i)^we must",
                r"(?i)^we'll select",
                r"(?i)^let's ",
                r"(?i)^let me ",
                r"(?i)^the question is",
                r"(?i)^the user wants",
                r"(?i)^the context includes",
                r"(?i)^likely they want",
                r"(?i)^so we can extract",
                r"(?i)^exact text from evidence",
                r"(?i)^up to \d+ passages",
            ]
            for line in evidence.splitlines():
                stripped = line.strip()
                if not stripped:
                    clean_lines.append(line)
                    continue
                if any(re.search(pat, stripped) for pat in _REASONING_PATTERNS):
                    continue
                clean_lines.append(line)

            cleaned = "\n".join(clean_lines).strip()
            return cleaned if cleaned else evidence.strip()
        except Exception as exc:
            logger.warning("evidence_extraction_failed", error=str(exc))
            return ""  # Fallback to direct answer generation

    def _generate_answer(
        self,
        evidence: str,
        query: str,
        history: list[dict[str, str]],
    ) -> str:
        """Run Stage B: answer generation from extracted evidence."""
        try:
            if self._is_remote:
                user_content = (
                    f"=== Extracted Evidence ===\n\n{evidence}\n\n"
                    f"=== Question ===\n\n{query}"
                )
                answer = self._llm.generate_text(
                    prompt=user_content,
                    system_prompt=ANSWER_GENERATION_SYSTEM,
                    max_new_tokens=self.settings.llm_max_new_tokens,
                    temperature=self.settings.llm_temperature,
                    do_sample=self.settings.llm_do_sample,
                )
            else:
                prompt = build_answer_generation_prompt(evidence, query, history)
                answer = self._llm.generate_text(
                    prompt=prompt,
                    max_new_tokens=self.settings.llm_max_new_tokens,
                    temperature=self.settings.llm_temperature,
                    do_sample=self.settings.llm_do_sample,
                )
            return answer.strip()
        except Exception as exc:
            logger.error("answer_generation_failed", error=str(exc))
            raise LLMInferenceError(f"Answer generation failed: {exc}") from exc

    def _clean_and_normalize_answer(self, answer: str) -> str:
        """Normalize answer text, strip <think> tags, and fix citations."""
        if not answer:
            return ""

        # 0. Strip reasoning <think>...</think> blocks from models
        answer = re.sub(r"<think>.*?</think>", "", answer, flags=re.DOTALL).strip()
        answer = re.sub(r"(?i)^okay,\s+the user is asking.*?(?=\n\n|\n[A-Z0-9])", "", answer, flags=re.DOTALL).strip()

        # 1. Strip leading planning/reasoning commentary lines
        lines = answer.splitlines()
        filtered_lines = []
        skip_reasoning = True
        for line in lines:
            stripped = line.strip()
            if skip_reasoning:
                if (
                    stripped.startswith("We need")
                    or stripped.startswith("We'll select")
                    or stripped.startswith("Let's locate")
                    or stripped.startswith("From Source")
                    or stripped.startswith("Okay,")
                    or stripped.startswith("Looking through")
                    or stripped.startswith("Let me check")
                    or stripped.startswith("The user is asking")
                    or "up to 10 passages" in stripped.lower()
                    or "verbatim as in the source" in stripped.lower()
                    or "critical safety rules" in stripped.lower()
                ):
                    continue
                else:
                    skip_reasoning = False
            filtered_lines.append(line)

        answer = "\n".join(filtered_lines).strip()

        # 2. Normalize Asian full-width brackets 【Source X】 to standard [Source X]
        answer = re.sub(r'【\s*Source\s*(\d+)\s*】', r'[Source \1]', answer, flags=re.IGNORECASE)
        
        # 3. Merge orphan citation lines onto the preceding text line
        answer = re.sub(r'(?<=\S)\n+(\s*\[Source\s+[\d,\s]+\])', r' \1', answer, flags=re.IGNORECASE)
        
        # 4. Group consecutive citations: [Source 1][Source 2] -> [Source 1, Source 2]
        def _group_citations(match):
            sources = re.findall(r'\d+', match.group(0))
            unique_sorted = sorted(list(dict.fromkeys(map(int, sources))))
            return f"[Source {', '.join(map(str, unique_sorted))}]"

        answer = re.sub(r'(?:\[Source\s+[\d,\s]+\]\s*){2,}', _group_citations, answer, flags=re.IGNORECASE)
        return answer.strip()

    def _extract_citations(
        self,
        answer: str,
        retrieval_result: RetrievalResult,
    ) -> list[Citation]:
        """
        Extract [Source N] citations from the answer and resolve them to chunks.
        """
        # Find all [Source N] or [Source N, M] patterns
        pattern = re.compile(r'\[Source\s+([\d,\s]+)\]', re.IGNORECASE)
        cited_numbers: set[int] = set()

        for match in pattern.finditer(answer):
            for num_str in match.group(1).split(","):
                try:
                    cited_numbers.add(int(num_str.strip()))
                except ValueError:
                    pass

        # Map source numbers (1-indexed) to chunks
        citations = []
        for num in sorted(cited_numbers):
            idx = num - 1  # Convert to 0-indexed
            if 0 <= idx < len(retrieval_result.chunks):
                chunk = retrieval_result.chunks[idx]
                citations.append(Citation(
                    source_number=num,
                    doc_title=chunk.doc_title,
                    section_path=chunk.section_path,
                    page_number=chunk.page_number,
                    doc_category=chunk.doc_category,
                    source_url=chunk.source_url,
                    chunk_id=chunk.chunk_id,
                    snippet=chunk.text[:300],
                ))

        return citations

    def _inject_citations(
        self,
        answer: str,
        retrieval_result: RetrievalResult,
    ) -> tuple[str, list[Citation]]:
        """
        Fallback: inject [Source N] citations into the answer by matching
        sentences to chunks via word overlap. Runs when the LLM forgot to cite.
        Returns (modified_answer, list_of_citations).
        """
        if not retrieval_result.chunks:
            return answer, []

        chunk_texts_lower = [chunk.text.lower() for chunk in retrieval_result.chunks]

        # Split answer into sentences
        sentences = re.split(r'(?<=[.!?])\s+', answer)
        chunk_sentences: dict[int, list[str]] = {}

        for sentence in sentences:
            if not sentence.strip():
                continue
            sentence_lower = sentence.lower()
            sentence_words = set(re.findall(r'\b[a-z0-9₹%.,/]+\b', sentence_lower))
            if len(sentence_words) < 4:
                continue

            best_chunk_idx = -1
            best_overlap = 0.0
            for idx, chunk_text in enumerate(chunk_texts_lower):
                chunk_words = set(re.findall(r'\b[a-z0-9₹%.,/]+\b', chunk_text))
                overlap = len(sentence_words & chunk_words) / max(len(sentence_words), 1)
                if overlap > best_overlap:
                    best_overlap = overlap
                    best_chunk_idx = idx

            if best_overlap >= 0.35 and best_chunk_idx >= 0:
                chunk_sentences.setdefault(best_chunk_idx, []).append(sentence)

        if not chunk_sentences:
            logger.debug("citation_injection_no_matches")
            return answer, []

        # Inject [Source N] after the first sentence that matched each chunk
        cited_indices: set[int] = set()
        pending_sents = {idx: list(sents) for idx, sents in chunk_sentences.items()}
        injected_parts = []
        for sent in sentences:
            injected_parts.append(sent)
            sent_stripped = sent.strip().lower()
            for chunk_idx, sents in pending_sents.items():
                if sents and sent_stripped == sents[0].strip().lower():
                    injected_parts.append(f" [Source {chunk_idx + 1}]")
                    cited_indices.add(chunk_idx)
                    sents.pop(0)
                    break

        modified_answer = " ".join(injected_parts)

        citations = []
        for idx in sorted(cited_indices):
            chunk = retrieval_result.chunks[idx]
            citations.append(Citation(
                source_number=idx + 1,
                doc_title=chunk.doc_title,
                section_path=chunk.section_path,
                page_number=chunk.page_number,
                doc_category=chunk.doc_category,
                source_url=chunk.source_url,
                chunk_id=chunk.chunk_id,
            ))

        logger.info(
            "citation_injection_fallback",
            citations_injected=len(citations),
            chunks_matched=len(chunk_sentences),
        )
        return modified_answer, citations
