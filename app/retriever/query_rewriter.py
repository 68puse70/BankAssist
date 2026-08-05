"""
BankAssist RAG — Query Rewriter (Stage 1)
==========================================
Conversation-aware query rewriting.
Resolves coreferences ("it", "that", "this") using the recent conversation
history and produces a fully self-contained, standalone query that the
retrieval pipeline can process without any conversation context.

Design Notes
------------
- Uses deterministic rule-based coreference resolution (no LLM call).
- If the current query contains a pronoun and the previous user message
  contains a topic noun phrase, the pronoun is replaced inline.
- If no pronoun is detected, the query is returned unchanged (zero overhead).
- Falls back gracefully: if topic extraction fails, the original query is
  returned unchanged so the pipeline never stalls.
- Stateless — all context is passed in, not stored here.
"""

from __future__ import annotations

import re

from app.config.settings import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Words stripped from the previous query during topic extraction
_STOPWORDS: set[str] = {
    "a", "about", "after", "all", "also", "am", "an", "and", "any", "are", "as", "ask",
    "at", "be", "been", "before", "being", "both", "but", "by", "can", "could", "describe",
    "did", "do", "does", "doing", "down", "each", "every", "explain", "find", "for",
    "from", "further", "get", "give", "had", "has", "have", "having", "he", "her", "here",
    "hers", "herself", "him", "himself", "his", "how", "i", "if", "in", "into", "is",
    "it", "its", "itself", "just", "know", "list", "make", "many", "may", "me", "might",
    "more", "much", "must", "my", "myself", "need", "no", "nor", "not", "of", "off", "on",
    "once", "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own",
    "per", "please", "provide", "quite", "really", "see", "shall", "she", "should",
    "show", "so", "some", "still", "take", "tell", "than", "that", "the", "their",
    "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "up", "very", "want", "was", "we", "were", "what", "when",
    "where", "which", "while", "who", "whom", "whose", "why", "will", "with", "would",
    "yet", "you", "your", "yours", "yourself", "yourselves",
    "yes", "no", "ok", "okay", "sure", "got", "thanks", "thank",
}

# Pronouns that indicate coreference to a previous topic
_PRONOUNS: set[str] = {"it", "this", "that", "they", "them", "these", "those"}


def _contains_pronoun(query: str) -> bool:
    """Check whether *query* contains any resolvable pronoun."""
    words = re.findall(r"\b\w+\b", query.lower())
    return any(w in _PRONOUNS for w in words)


def _extract_topic(previous_query: str) -> str | None:
    """Extract the main topic noun phrase from *previous_query*.

    Returns the last 1–3 substantive (non-stopword) words in their original
    casing, or ``None`` when no topic can be identified.
    """
    if not previous_query or not previous_query.strip():
        return None

    clean = re.sub(r"[^\w\s]", " ", previous_query)
    words = clean.split()

    meaningful = [
        w
        for w in words
        if w.lower() not in _STOPWORDS and len(w) > 1
    ]

    if not meaningful:
        return None

    return " ".join(meaningful[-2:])


def _resolve_pronouns(query: str, topic: str) -> str:
    """Replace every pronoun in *query* with *topic*."""
    if not topic:
        return query

    words = query.split()
    resolved: list[str] = []
    for word in words:
        stripped = word.strip(".,;:!?")
        if stripped.lower() in _PRONOUNS:
            resolved.append(topic)
        else:
            resolved.append(word)

    return " ".join(resolved)


class QueryRewriter:
    """
    Stage 1 of the retrieval pipeline.

    Rewrites the user's latest query into a self-contained, coreference-resolved
    query using deterministic rules (no LLM call). Falls back to the original
    query if no rewriting is needed or possible.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self._llm = None  # Only used by decompose()

    def _get_llm(self) -> object:
        """Lazily import and return the LLM loader for decompose()."""
        if self._llm is None:
            from app.llm.qwen3_loader import get_qwen3_model  # noqa: PLC0415

            self._llm = get_qwen3_model()
        return self._llm

    # ------------------------------------------------------------------
    # Rule-based coreference resolution
    # ------------------------------------------------------------------

    def rewrite(
        self,
        query: str,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """
        Rewrite *query* by resolving pronouns against conversation history.

        Args:
            query: The user's latest message (may contain pronouns).
            history: List of recent conversation turns:
                     ``[{"role": "user"|"assistant", "content": "..."}]``
                     Most recent turn LAST.

        Returns:
            A self-contained, standalone query string.
        """
        if not self.settings.retrieval_query_rewrite:
            logger.debug("query_rewrite_disabled")
            return query

        history = history or []

        # Truncate history to configured depth
        max_turns = self.settings.retrieval_max_history_turns
        history = history[-max_turns * 2:]

        if not history:
            logger.debug("query_rewrite_skipped_no_history")
            return query

        # Quick scan — skip LLM-free path if no pronoun present
        if not _contains_pronoun(query):
            logger.debug("query_rewrite_no_pronoun")
            return query

        # Find the last user message in history (the one before this query)
        previous_user_query: str | None = None
        for turn in reversed(history):
            if turn.get("role") == "user":
                previous_user_query = turn.get("content", "")
                break

        topic = _extract_topic(previous_user_query) if previous_user_query else None

        if not topic:
            logger.debug("query_rewrite_no_topic")
            return query

        rewritten = _resolve_pronouns(query, topic)

        logger.info(
            "query_rewritten",
            original=query[:100],
            rewritten=rewritten[:100],
            topic=topic,
        )
        return rewritten

    # ------------------------------------------------------------------
    # LLM-based query decomposition  (kept for compound queries)
    # ------------------------------------------------------------------

    def decompose(self, query: str) -> list[str]:
        """
        Decompose a compound query containing multiple distinct intents
        into separate, independent search queries. Returns ``[query]`` for
        simple single-intent queries.
        """
        if not self.settings.retrieval_query_rewrite:
            return [query]

        # Fast CPU rule-based splitting for compound questions
        query_lower = query.lower()
        if "?" in query and query.count("?") > 1:
            sub = [q.strip() + "?" for q in query.split("?") if len(q.strip()) > 5]
            if len(sub) > 1:
                logger.info("cpu_query_decomposed_by_question_mark", count=len(sub))
                return sub

        if any(w in query_lower for w in [" and also ", " as well as ", " and what is ", " and how to ", " as well as "]):
            parts = re.split(r'\s+(?:and also|as well as|and what is|and how to)\s+', query, flags=re.IGNORECASE)
            sub = [p.strip() for p in parts if len(p.strip()) > 5]
            if len(sub) > 1:
                logger.info("cpu_query_decomposed_by_connector", count=len(sub))
                return sub

        return [query]

        try:
            llm = self._get_llm()
            output = llm.generate_text(
                prompt=f"Query: {query}\n\nDecomposed Queries:",
                system_prompt=_DECOMPOSE_SYSTEM_PROMPT,
                max_new_tokens=256,
                temperature=0.05,
                do_sample=False,
            )

            sub_queries: list[str] = []
            for line in output.strip().splitlines():
                line = line.strip()
                if not line:
                    continue
                if re.match(r"^</?[\w]+>$", line):
                    continue
                match = re.match(r"^\d+[.)]\s*(.*)", line)
                if match:
                    q = match.group(1).strip()
                else:
                    q = line
                if len(q) > 5:
                    sub_queries.append(q)

            if not sub_queries:
                return [query]

            logger.info(
                "query_decomposed",
                original=query,
                sub_queries=sub_queries,
            )
            return sub_queries

        except Exception as exc:
            logger.warning(
                "query_decomposition_failed_fallback_to_single",
                error=str(exc),
                query=query[:100],
            )
            return [query]


# ---------------------------------------------------------------------------
# System prompt for query decomposition
# ---------------------------------------------------------------------------
_DECOMPOSE_SYSTEM_PROMPT = """You are a query decomposition assistant for a banking QA system.

Given a user's search query, determine if it contains multiple separate, unrelated, or distinct questions/requests that should be searched independently.

Rules:
1. If the query contains multiple distinct topics (e.g. "Tell me about NRI interest rates and also home loan requirements"), split it into separate, complete search queries (one for each topic).
2. If the query contains a single topic or a single question (even if complex, e.g. "What are the eligibility criteria and documents required for a home loan?"), do NOT split it. Just return the query as a single line.
3. Every output query must be a complete, standalone question/phrase with all context intact.
4. Output each query on a new line, numbered (e.g. 1. query1 \n 2. query2).
5. If no decomposition is needed, output only the original query on a single line with no numbering."""
