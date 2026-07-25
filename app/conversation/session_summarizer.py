"""
BankAssist RAG — Session Summarizer
====================================
Uses the configured LLM (local Qwen3-4B or remote API) to generate structured
summaries of finished conversation sessions.

A session summary covers:
  1. Main topics discussed
  2. Products or schemes mentioned (loans, account types)
  3. Customer questions / requests
  4. Banking answers / resolutions given
  5. Action items or unresolved issues remaining

Compatibility
-------------
- **Local mode** (Qwen3Model): Uses raw ``<|im_start|>`` chat-template prompt
  format, which the local tokenizer expects.
- **Remote mode** (RemoteLLM): Uses the ``system_prompt`` + ``prompt`` keyword
  arguments so that the OpenAI-compatible ``/chat/completions`` endpoint
  receives properly structured ``messages`` — avoiding double-wrapping of
  chat-template tokens that previously caused the remote call to fail and
  trigger the fallback.
"""

from __future__ import annotations

from app.config.settings import get_settings
from app.llm.qwen3_loader import get_qwen3_model
from app.utils.logger import get_logger

logger = get_logger(__name__)


_SUMMARIZE_SYSTEM_PROMPT = """You are a professional banking assistant.
Summarize the following chat history between a customer and the AI bank assistant.

Generate a structured summary following this exact format:
- **Summary Paragraph**: [A concise narrative paragraph under 150 words summarizing the customer's questions and the resolutions provided by the assistant.]
- **Topics Discussed**: [Concise list of topics e.g. KYC Process, Online e-KYC. DO NOT include boilerplate like 'Based on evidence' or 'I am sorry']
- **Products Mentioned**: [Specific products e.g. Savings Account, e-KYC, Aadhaar, Credit Card, or 'General Banking Services']
- **Key Inquiries**: [List EVERY question/request the user asked]
- **Resolutions Provided**: [Brief summary of answers, facts, or instructions given]
- **Pending/Action Items**: [Any follow-ups needed, or state "None" if resolved]

Rules:
1. The Summary Paragraph MUST be a narrative text paragraph summarizing what was asked and answered. It MUST be under 150 words.
2. You MUST capture ALL user questions — do not skip or merge them.
3. DO NOT include RAG system preambles (e.g. "Based on the provided documents", "I am sorry I could not find").
4. Output ONLY the structured markdown summary — no introductions, no side talk."""


def _format_history_text(history: list[dict[str, str]]) -> str:
    """Format conversation turns into a readable text block."""
    lines = []
    for turn in history:
        role = turn.get("role", "user").upper()
        content = turn.get("content", "").strip()
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines)


# Preambles to strip when parsing assistant responses
_BOILERPLATE_PATTERNS = [
    r"based on the provided (evidence|documents|bank|policy)[^:.]*[:.]?",
    r"here'?s what you need to know about[^:.]*[:.]?",
    r"i'?m sorry,? i (could not|cannot) find sufficient information[^:.]*[:.]?",
    r"according to the (available|provided) documents[^:.]*[:.]?",
    r"based on the available information[^:.]*[:.]?",
]


def _clean_assistant_text(text: str) -> str:
    """Strip RAG system boilerplate from assistant text."""
    import re
    cleaned = text
    for pat in _BOILERPLATE_PATTERNS:
        cleaned = re.sub(pat, "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned.lstrip(" :.-")


def _extract_banking_keywords(full_text: str) -> tuple[list[str], list[str]]:
    """Extract clean topics and products from conversation text."""
    text_lower = full_text.lower()

    # Product matching
    products = []
    product_map = [
        ("savings account", "Savings Account"),
        ("current account", "Current Account"),
        ("fixed deposit", "Fixed Deposit (FD)"),
        ("recurring deposit", "Recurring Deposit (RD)"),
        ("e-kyc", "Digital e-KYC"),
        ("kyc", "KYC Verification"),
        ("credit card", "Credit Card"),
        ("debit card", "Debit Card"),
        ("home loan", "Home Loan"),
        ("personal loan", "Personal Loan"),
        ("net banking", "Net Banking"),
        ("mobile banking", "Mobile Banking / App"),
        ("aadhaar", "Aadhaar Card"),
        ("pan card", "PAN Card"),
    ]
    for key, val in product_map:
        if key in text_lower and val not in products:
            products.append(val)

    # Topic matching
    topics = []
    topic_map = [
        ("kyc", "KYC Requirements & Online Process"),
        ("how long", "Processing Time & Timelines"),
        ("time", "Service Timelines"),
        ("document", "Document Submission & Verification"),
        ("eligibility", "Account Eligibility"),
        ("interest", "Interest Rates"),
        ("fee", "Fees & Charges"),
        ("branch", "Branch Visit Guidelines"),
    ]
    for key, val in topic_map:
        if key in text_lower and val not in topics:
            topics.append(val)

    if not topics:
        topics = ["General Banking Inquiry"]
    if not products:
        products = ["General Banking Services"]

    return topics[:3], products[:4]


def _build_fallback_summary(history: list[dict[str, str]]) -> str:
    """
    Build a structured summary by extracting ALL user questions,
    stripping RAG boilerplate, and summarizing assistant resolutions.
    """
    user_inquiries: list[str] = []
    resolutions: list[str] = []
    all_text: list[str] = []

    for turn in history:
        role = turn.get("role", "user")
        content = turn.get("content", "").strip()
        if not content:
            continue

        all_text.append(content)

        if role == "user":
            snippet = content[:120].rstrip()
            if len(content) > 120:
                snippet += "…"
            user_inquiries.append(snippet)

        elif role == "assistant":
            cleaned = _clean_assistant_text(content)
            if cleaned:
                # Capture the core first sentence of resolution
                first_sent = cleaned.split(".")[0].strip()
                if first_sent and len(first_sent) > 5 and first_sent not in resolutions:
                    resolutions.append(first_sent[:120])

    full_text = " ".join(all_text)
    topics, products = _extract_banking_keywords(full_text)

    # Build narrative summary paragraph (under 150 words)
    narrative_parts = []
    if user_inquiries:
        inq_str = " and ".join(f"'{q}'" for q in user_inquiries[:3])
        narrative_parts.append(f"The customer inquired about {inq_str}.")
    if resolutions:
        res_str = " ".join(f"{r}." for r in resolutions[:3])
        narrative_parts.append(f"The assistant provided information regarding: {res_str}")

    paragraph = " ".join(narrative_parts) if narrative_parts else "The customer conducted a general banking inquiry."
    words = paragraph.split()
    if len(words) > 150:
        paragraph = " ".join(words[:150]) + "..."

    # Format inquiries as numbered list
    if user_inquiries:
        inquiry_lines = "; ".join(
            f"({i}) {q}" for i, q in enumerate(user_inquiries, 1)
        )
    else:
        inquiry_lines = "Unknown inquiry"

    # Format resolutions
    if resolutions:
        resolution_str = "; ".join(
            f"({i}) {r}" for i, r in enumerate(resolutions[:3], 1)
        )
    else:
        resolution_str = "Answered by assistant based on banking policy"

    return (
        f"- **Summary Paragraph**: {paragraph}\n"
        f"- **Topics Discussed**: {', '.join(topics)}\n"
        f"- **Products Mentioned**: {', '.join(products)}\n"
        f"- **Key Inquiries**: {inquiry_lines}\n"
        f"- **Resolutions Provided**: {resolution_str}\n"
        f"- **Pending/Action Items**: None"
    )


class SessionSummarizer:
    """
    Summarizes conversation logs at session close to update long-term memory.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self._llm = get_qwen3_model()

    def summarize(self, history: list[dict[str, str]]) -> str:
        """
        Generate a structured summary of conversation history.

        Detects whether the LLM is local (Qwen3Model) or remote (RemoteLLM)
        and formats the generation call accordingly to avoid prompt-format
        mismatches.
        """
        if not history:
            return ""

        try:
            logger.info("session_summarization_start", history_length=len(history))

            history_text = _format_history_text(history)
            user_prompt = (
                f"=== Conversation History ===\n{history_text}\n"
                f"=== End of History ===\n\n"
                f"Now generate the structured summary."
            )

            # --- Choose the right call style based on LLM mode ---
            if self.settings.llm_mode == "remote":
                # RemoteLLM supports system_prompt as a kwarg — this sends
                # properly structured messages to the OpenAI-compatible API
                summary = self._llm.generate_text(
                    prompt=user_prompt,
                    system_prompt=_SUMMARIZE_SYSTEM_PROMPT,
                    max_new_tokens=384,
                    temperature=0.1,
                    do_sample=False,
                )
            else:
                # Local Qwen3Model expects raw chat-template format
                prompt = (
                    f"<|im_start|>system\n{_SUMMARIZE_SYSTEM_PROMPT}<|im_end|>\n"
                    f"<|im_start|>user\n{user_prompt}<|im_end|>\n"
                    f"<|im_start|>assistant\n"
                )
                summary = self._llm.generate_text(
                    prompt=prompt,
                    max_new_tokens=384,
                    temperature=0.1,
                    do_sample=False,
                )

            summary_clean = summary.strip()

            # Strip reasoning/thinking tags or introductory text from thinking models
            if "<think>" in summary_clean and "</think>" in summary_clean:
                summary_clean = summary_clean.split("</think>")[-1].strip()

            # Trim any preamble prior to the first markdown list item (e.g. - **Summary Paragraph**)
            first_bullet_idx = summary_clean.find("- **")
            if first_bullet_idx != -1:
                summary_clean = summary_clean[first_bullet_idx:].strip()

            # Sanity check: if the LLM returned an empty or suspiciously short
            # response, fall back to the deterministic extractor.
            if len(summary_clean) < 20 or "- **Key Inquiries**" not in summary_clean:
                logger.warning(
                    "session_summary_invalid_falling_back",
                    summary_length=len(summary_clean),
                )
                return _build_fallback_summary(history)

            logger.info(
                "session_summarized_successfully",
                summary_length=len(summary_clean),
            )
            return summary_clean

        except Exception as exc:
            logger.error(
                "failed_to_generate_session_summary",
                error=str(exc),
                error_type=type(exc).__name__,
                history_length=len(history),
            )
            return _build_fallback_summary(history)

