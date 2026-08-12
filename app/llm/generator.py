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
    get_answer_generation_system,
    get_evidence_extraction_system,
    get_insufficient_evidence_response,
)
from app.cache.multi_tier_cache import CachedResponse, get_multi_tier_cache
from app.embeddings.bge_embedder import BGEEmbedder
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

        # ------------------------------------------------------------------
        # Multi-Tier Cache Check (Tier 0 Exact & Tier 1 Semantic)
        # ------------------------------------------------------------------
        cache = get_multi_tier_cache()
        exact_hit = cache.get_exact(query)
        if exact_hit:
            logger.info("generator_cache_hit_exact", query=query[:60])
            citations = [Citation(**c) if isinstance(c, dict) else c for c in exact_hit.sources]
            return GenerationResult(
                answer=exact_hit.answer,
                evidence=exact_hit.answer,
                citations=citations,
                latency_ms=round((time.perf_counter() - start) * 1000, 1),
            )

        query_emb = None
        try:
            embedder = BGEEmbedder()
            query_emb = embedder.embed_query(query)
            semantic_hit = cache.get_semantic(query_emb, query)
            if semantic_hit:
                logger.info("generator_cache_hit_semantic", query=query[:60], score=semantic_hit.similarity_score)
                citations = [Citation(**c) if isinstance(c, dict) else c for c in semantic_hit.sources]
                return GenerationResult(
                    answer=semantic_hit.answer,
                    evidence=semantic_hit.answer,
                    citations=citations,
                    latency_ms=round((time.perf_counter() - start) * 1000, 1),
                )
        except Exception as exc:
            logger.warning("cache_embedding_lookup_failed", error=str(exc))

        if retrieval_result.is_empty:
            return GenerationResult(
                answer=get_insufficient_evidence_response(),
                was_refused=True,
                refusal_reason="no_chunks_retrieved",
            )

        context = retrieval_result.to_context_string(max_chunks=self.settings.llm_max_context_chunks)

        # Stage A: Evidence extraction (enabled for local fine-tuned model, bypassed for remote LLM)
        if not self._is_remote and self.settings.generation_evidence_extraction_enabled:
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

        # Cache generated response for future Tier 0 and Tier 1 lookups (only if clean and complete)
        try:
            is_complete = answer and len(answer) > 30 and re.search(r'[.!?\*\]]\s*$', answer)
            if is_complete:
                citation_dicts = []
                for c in citations:
                    if hasattr(c, "__dict__"):
                        citation_dicts.append(c.__dict__)
                    elif isinstance(c, dict):
                        citation_dicts.append(c)

                cached_item = CachedResponse(
                    answer=answer,
                    original_query=query,
                    language="en",
                    sources=citation_dicts,
                    confidence=1.0,
                )
                cache.put_exact(query, cached_item)
                if query_emb is not None:
                    cache.put_semantic(query, query_emb, cached_item)
        except Exception as exc:
            logger.warning("failed_to_cache_generation_result", error=str(exc))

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

        # Stage A: Evidence extraction (enabled for local fine-tuned model, bypassed for remote LLM)
        if not self._is_remote and self.settings.generation_evidence_extraction_enabled:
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
            family = getattr(self._llm, "active_model_family", "generic")
            user_content = (
                f"=== Official Policy Reference Documents ===\n\n{evidence}\n\n"
                f"=== User Question ===\n\n{query}"
            )
            stream_prompt = user_content
            stream_system = get_answer_generation_system(family)
        else:
            stream_prompt = build_answer_generation_prompt(evidence, query, history)
            stream_system = None

        full_answer = []

        try:
            stream_kwargs = {"system_prompt": stream_system, "max_new_tokens": 3500} if stream_system else {"max_new_tokens": self.settings.llm_max_new_tokens}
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
                family = getattr(self._llm, "active_model_family", "generic")
                sys_prompt = get_evidence_extraction_system(family)
                user_content = (
                    f"=== Context Chunks ===\n\n{context}\n\n"
                    f"=== Question ===\n\n{query}\n\n"
                    f"=== Relevant Evidence Passages (verbatim quotes with citations) ==="
                )
                evidence = self._llm.generate_text(
                    prompt=user_content,
                    system_prompt=sys_prompt,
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
                family = getattr(self._llm, "active_model_family", "generic")
                sys_prompt = get_answer_generation_system(family)
                user_content = (
                    f"=== Official Policy Reference Documents ===\n\n{evidence}\n\n"
                    f"=== User Question ===\n\n{query}"
                )
                answer = self._llm.generate_text(
                    prompt=user_content,
                    system_prompt=sys_prompt,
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
        """Normalize answer text, strip <think> tags, scratchpad planning, and fix citations."""
        if not answer:
            return ""

        # 0. Strip reasoning <think>...</think> blocks and leading meta-planning scratchpads
        answer = re.sub(r"<think>.*?</think>", "", answer, flags=re.DOTALL).strip()
        answer = re.sub(r"(?i)^okay,\s+the user is asking.*?(?=\n\n|\n[A-Z0-9])", "", answer, flags=re.DOTALL).strip()
        answer = re.sub(r"(?i)^User asks (?:generic|specific|about).*?(?:So I can include that|Here is the response|Step-by-step|To complete|To perform|KYC is):\s*", "", answer, flags=re.DOTALL).strip()

        # 1. Check for explicit final answer transition markers
        # e.g., "Let's craft answer:", "Direct answer:", "Final Answer:", "Here is the response:", "=== Answer ==="
        answer_marker_pattern = re.compile(
            r"(?i)(?:let's craft (?:the )?answer|direct answer|final answer|here is the (?:final )?answer|=== answer ===):\s*",
            re.DOTALL
        )
        marker_match = list(answer_marker_pattern.finditer(answer))
        marker_found = False
        if marker_match:
            # Extract everything after the last answer marker
            last_match = marker_match[-1]
            extracted = answer[last_match.end():].strip()
            if len(extracted) > 10:
                answer = extracted
                marker_found = True

        # 2. Filter out reasoning lines across the answer text
        # If an explicit transition marker was found, the remaining text is the clean final answer,
        # so we skip line-by-line reasoning deletion to prevent corrupting legitimate answer text.
        if not marker_found:
            _REASONING_PATTERNS = [
                r"(?i)^safety grounding confidence",
                r"(?i)^(?:english|hindi|tamil|telugu|kannada|malayalam|marathi|gujarati|bengali|punjabi)\s+response:?",
                r"(?i)^response in (?:hindi|tamil|telugu|kannada|malayalam|marathi|gujarati|bengali|punjabi|english)",
                r"(?i)^we have multiple sources",
                r"(?i)^we need to",
                r"(?i)^we must cite",
                r"(?i)^we'll select",
                r"(?i)^let's extract",
                r"(?i)^let's locate",
                r"(?i)^let's craft",
                r"(?i)^from source \d+\s*(?:\([^)]*\))?:?\s*(?:q\d+|repeats|defines|details|includes)",
                r"(?i)^source \d+\s*(?:\([^)]*\))?:?\s*(?:q\d+|repeats|defines|details|includes)",
                r"(?i)^q\d+ modes",
                r"(?i)^thus answer:",
                r"(?i)^direct answer:",
                r"(?i)^okay,",
                r"(?i)^looking through",
                r"(?i)^let me check",
                r"(?i)^the user is asking",
                r"(?i)^user asks (?:generic|specific|about)",
                r"(?i)^provide (?:general|details|steps)",
                r"(?i)^we must (?:not|only|always)",
                r"(?i)^use only facts present",
                r"(?i)^also mention",
                r"(?i)^/\d+\s*(?:\([^)]*\))?\s*adds",
                r"(?i)^\d+/\s*(?:\([^)]*\))?\s*adds",
                r"(?i)^is same as q\d+",
                r"(?i)gives specifics for",
                r"(?i)^and \d+\s*\([^)]*\)",
                r"(?i)^up to \d+ passages",
                r"(?i)^verbatim as in the source",
                r"(?i)^critical safety rules",
            ]

            filtered_lines = []
            for line in answer.splitlines():
                stripped = line.strip()
                if not stripped:
                    filtered_lines.append(line)
                    continue
                if any(re.search(pat, stripped) for pat in _REASONING_PATTERNS):
                    continue
                filtered_lines.append(line)

            answer = "\n".join(filtered_lines).strip()

        # 2b. Strip duplicated text blocks if the model outputs repeated identical paragraphs
        paragraphs = [p.strip() for p in answer.split("\n\n") if p.strip()]
        unique_paragraphs = []
        for p in paragraphs:
            # Strip residual "From Source N (...):" raw context prefixes from paragraph start
            p_clean = re.sub(r'^(?:From\s+)?Source\s+\d+\s*(?:\([^)]*\))?:?\s*', '', p, flags=re.IGNORECASE).strip()
            if p_clean and p_clean not in unique_paragraphs:
                unique_paragraphs.append(p_clean)
        answer = "\n\n".join(unique_paragraphs).strip()

        # 3. Normalize Asian & OpenAI full-width bracket citations: 【1†L1-L7】 or 【Source 1】 -> [Source 1]
        answer = re.sub(r'【\s*(\d+)\s*†[^】]*】', r'[Source \1]', answer)
        answer = re.sub(r'【\s*Source\s*(\d+)\s*】', r'[Source \1]', answer, flags=re.IGNORECASE)
        answer = re.sub(r'\(\s*Source\s*\d+\s+Q\d+[^)]*\)', '', answer, flags=re.IGNORECASE)

        # 3b. Fix year typos in text (e.g. 12020 -> 2020)
        answer = re.sub(r'\b12020\b', '2020', answer)

        # 3c. Fix missing spaces before citations: "IFSC[स्रोत1]" -> "IFSC [स्रोत 1]"
        answer = re.sub(r'(\S)(\[(?:Source|स्रोत)\s*[\d,\s]+\])', r'\1 \2', answer, flags=re.IGNORECASE)
        answer = re.sub(r'\[स्रोत\s*(\d+)\]', r'[स्रोत \1]', answer)

        # 3d. Ensure numbered list items (1., 2., 3.) start on a new line for clean layout
        answer = re.sub(r'(\S)\s+([1-9]\.\s+[A-Z\u0900-\u097F])', r'\1\n\n\2', answer)
        
        # 4. Merge orphan citation lines onto the preceding text line
        answer = re.sub(r'(?<=\S)\n+(\s*\[Source\s+[\d,\s]+\])', r' \1', answer, flags=re.IGNORECASE)
        
        # 5. Group consecutive citations: [Source 1][Source 2] -> [Source 1, Source 2]
        def _group_citations(match):
            sources = re.findall(r'\d+', match.group(0))
            unique_sorted = sorted(list(dict.fromkeys(map(int, sources))))
            return f"[Source {', '.join(map(str, unique_sorted))}]"

        answer = re.sub(r'(?:\[Source\s+[\d,\s]+\]\s*){2,}', _group_citations, answer, flags=re.IGNORECASE)
        
        # 6. Truncation Repair: If output was truncated mid-sentence by API token caps, trim back to the last complete sentence
        if answer and not re.search(r'[.!?\n\*\]]\s*$', answer):
            last_punct = max(answer.rfind('.'), answer.rfind('!'), answer.rfind('?'), answer.rfind('\n'))
            if last_punct > 60:
                answer = answer[:last_punct + 1].strip()

        # 7. Clean trailing orphan list numbers or incomplete trailing bullet markers at the end
        answer = re.sub(r'(?:\n|\s)+(?:\d+[\.\)]?|-|\*)\s*$', '', answer).strip()
        return answer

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
