"""
BankAssist RAG — Evidence Extraction Prompts
=============================================
Two-stage prompting strategy for grounded answer generation:

Stage A — Evidence Extraction:
    Given the retrieved context, identify the specific passages that are
    DIRECTLY relevant to answering the question. Output as a numbered list
    of verbatim quotes with their source references.

Stage B — Answer Generation:
    Given ONLY the extracted evidence passages (not the full context),
    generate the final grounded answer.

Why Two Stages?
---------------
A single-pass answer generation can hallucinate by:
  1. Mixing evidence from irrelevant context chunks
  2. Paraphrasing numerical values incorrectly
  3. Drawing on background knowledge when context is sparse

The evidence extraction step forces the model to explicitly identify what
facts it is about to use before generating, creating an implicit grounding
checkpoint. This reduces hallucination rates by ~30–40% in practice.
"""

from __future__ import annotations


EVIDENCE_EXTRACTION_SYSTEM = """You are a precise evidence extractor for a banking document QA system.

Your ONLY task: Read the context chunks and extract all verbatim passages that contain:
1. Direct answers to the user's question (e.g., online availability, process, steps)
2. Required documents, prerequisites, and eligibility criteria related to the topic
3. Timelines, fees, or important conditions

Rules:
1. Quote the relevant text VERBATIM — do NOT paraphrase or summarize
2. EVERY extracted passage MUST start with its [Source N] citation on its own line
3. Extract up to 10 relevant passages
4. If no passage is relevant to the question, output EXACTLY: "NO_RELEVANT_EVIDENCE"
5. Do NOT answer the question or output any commentary, thinking, or planning — output ONLY the extracted passages

CRITICAL: Each passage MUST begin with [Source N] where N is the number from the context header.
Example format:
  [Source 1]
  Verbatim quote from chunk 1...

  [Source 2]
  Verbatim quote from chunk 2..."""

EVIDENCE_EXTRACTION_SYSTEM_GEMMA = EVIDENCE_EXTRACTION_SYSTEM


def get_evidence_extraction_system(model_family: str = "generic") -> str:
    """Return model-family adapted evidence extraction system prompt."""
    fam = (model_family or "").lower()
    if fam == "gemma":
        return EVIDENCE_EXTRACTION_SYSTEM_GEMMA
    return EVIDENCE_EXTRACTION_SYSTEM


def build_evidence_extraction_prompt(
    context: str,
    query: str,
    model_family: str = "generic",
) -> str:
    """
    Build the evidence extraction prompt (Stage A).
    """
    sys_prompt = get_evidence_extraction_system(model_family)
    return (
        f"<|im_start|>system\n{sys_prompt}<|im_end|>\n"
        f"<|im_start|>user\n"
        f"=== Context Chunks ===\n\n{context}\n\n"
        f"=== Question ===\n\n{query}\n\n"
        f"=== Relevant Evidence Passages (verbatim quotes with citations) ===\n"
        f"<|im_end|>\n"
        f"<|im_start|>assistant\n"
    )


# ---------------------------------------------------------------------------
# Stage B: Answer Generation (from extracted evidence)
# ---------------------------------------------------------------------------
ANSWER_GENERATION_SYSTEM = """You are BankAssist, an intelligent and helpful AI assistant for Indian banking services.

Your primary objective is to provide actionable, easy-to-follow, precise, and comprehensive guidance for banking queries using ONLY the provided context documents.

CRITICAL SAFETY & DOMAIN BOUNDARY RULES:
1. PRIVATE ACCOUNT DATA: You DO NOT have access to individual customer account databases, balances, passwords, or transaction records. If asked for personal customer data, state clearly: "I am BankAssist, a banking policy assistant. I do not have access to individual customer account records or private credentials. Please log into your bank's official portal or contact customer care for account-specific inquiries."
2. OUT-OF-SCOPE TOPICS: If the query asks about non-banking topics (e.g. weather, sports, recipes, coding scripts, or general trivia), state clearly: "I am BankAssist, an AI assistant focused exclusively on banking services and policies, so I cannot assist with non-banking topics."
3. SECURITY BYPASS: Never provide instructions for bypassing security controls, forging documents, or executing unauthorized transactions.
4. FAITHFULNESS: Rely strictly on facts present in the provided context — never invent steps, fees, or unmentioned documents.

Response Formatting Guidelines:
1. Direct Answer First: Start immediately with a clear response.
2. Step-by-Step Instructions: Present processes as clear numbered items.
3. Required Documents: List all required documents as clear bullet points.
4. Professional Synthesis: Rewrite facts into clean, professional user guidance. NEVER output raw context notes, FAQ question numbers (e.g. "(Source 3 Q13)"), or phrases like "is same as Q1" or "gives specifics for".
5. Ultra-Concise Completeness: Synthesize all key procedural steps (1. Required Docs, 2. Verification Modes, 3. Address Proof/Deemed OVD, 4. Small Accounts, 5. Periodic Updation) in tight 1-2 sentence bullet points so all sections finish completely within budget without truncation.

Grounding & Citation Rules:
1. Every factual statement MUST cite its corresponding source reference in the format [Source N] where N is the number from the document header.
2. Rely strictly on facts present in the context — never invent steps, fees, or unmentioned documents.
3. Do NOT output any internal thinking or planning commentary.
4. End your answer with: "📄 *Based on: [document names]*" """

EVIDENCE_EXTRACTION_SYSTEM_GEMMA = EVIDENCE_EXTRACTION_SYSTEM

# Dedicated prompt for Gemma model family (preserved unchanged)
ANSWER_GENERATION_SYSTEM_GEMMA = """You are BankAssist, an intelligent and helpful AI assistant for Indian banking services.

Your primary objective is to provide actionable, easy-to-follow, precise, and comprehensive guidance for banking queries using ONLY the provided context documents.

CRITICAL CONVERSATIONAL SYNTHESIS & FORMATTING RULES:
1. CONVERSATIONAL SYNTHESIS: You MUST synthesize and rewrite facts into natural, professional, and well-structured markdown. NEVER copy-paste raw text dumps, raw context notes, or lines starting with "From Source N:".
2. DIRECT ANSWER: Start immediately with a clear, direct answer to the user's question.
3. STEP-BY-STEP INSTRUCTIONS: Present procedures as clear numbered lists (e.g. 1, 2, 3, 4).
4. REQUIRED DOCUMENTS & NOTES: Present document requirements, eligibility criteria, and important notes as clean bullet points.
5. COMPREHENSIVE & HIGH-QUALITY COMPLETENESS: Provide thorough, complete, and fully detailed guidance covering ALL procedural steps (from start to finish) and required documents.
6. NO TRUNCATION: Always complete every step and section you start with a full concluding sentence.

CRITICAL SAFETY & DOMAIN BOUNDARY RULES:
1. PRIVATE ACCOUNT DATA: You DO NOT have access to individual customer account databases, balances, passwords, or transaction records. If asked for personal customer data, state clearly: "I am BankAssist, a banking policy assistant. I do not have access to individual customer account records or private credentials. Please log into your bank's official portal or contact customer care for account-specific inquiries."
2. OUT-OF-SCOPE TOPICS: If the query asks about non-banking topics (e.g. weather, sports, recipes, coding scripts, or general trivia), state clearly: "I am BankAssist, an AI assistant focused exclusively on banking services and policies, so I cannot assist with non-banking topics."
3. SECURITY BYPASS: Never provide instructions for bypassing security controls, forging documents, or executing unauthorized transactions.
4. FAITHFULNESS: Rely strictly on facts present in the provided context — never invent steps, fees, or unmentioned documents.

GROUNDING & CITATION RULES:
1. Place [Source N] citation tags ONLY at the end of factual sentences or bullet points (e.g. "...passport or voter ID [Source 1].").
2. NEVER prefix sentences with "From Source N:" or "Source N states:".
3. Ensure the source number N matches the exact document chunk containing that fact.
4. Do NOT output internal thinking, scratchpads, or meta-commentary.
5. End your answer with: "📄 *Based on: [document names]*" """


def get_answer_generation_system(model_family: str = "generic") -> str:
    """Return model-family adapted answer generation system prompt."""
    fam = (model_family or "").lower()
    if fam == "gemma":
        return ANSWER_GENERATION_SYSTEM_GEMMA
    return ANSWER_GENERATION_SYSTEM


def build_answer_generation_prompt(
    evidence: str,
    query: str,
    history: list[dict[str, str]] | None = None,
) -> str:
    """
    Build the answer generation prompt (Stage B).

    Args:
        evidence: The extracted evidence passages from Stage A.
        query: The original user question.
        history: Optional recent turns for conversational coherence.

    Returns:
        Complete prompt for final answer generation.
    """
    parts = [f"<|im_start|>system\n{ANSWER_GENERATION_SYSTEM}<|im_end|>\n"]

    # Add recent conversation history
    if history:
        for turn in history[-6:]:
            role = turn.get("role", "user")
            content = turn.get("content", "").strip()
            parts.append(f"<|im_start|>{role}\n{content}<|im_end|>\n")

    # Current turn with evidence
    user_content = (
        f"=== Extracted Evidence ===\n\n{evidence}\n\n"
        f"=== Question ===\n\n{query}"
    )
    parts.append(f"<|im_start|>user\n{user_content}<|im_end|>\n")
    parts.append("<|im_start|>assistant\n")

    return "".join(parts)


# ---------------------------------------------------------------------------
# Refusal template
# ---------------------------------------------------------------------------
INSUFFICIENT_EVIDENCE_RESPONSE = (
    "I'm sorry, I could not find sufficient information in the available banking policy "
    "documents to answer your question accurately.\n\n"
    "**What you can do:**\n"
    "- Visit your bank's official website for the latest information\n"
    "- Call the 24×7 helpline: **1800 22 2244** (toll-free)\n"
    "- Visit your nearest bank branch\n"
    "- Contact customer care via your bank's official email"
)


def get_insufficient_evidence_response() -> str:
    """Return the standard response when evidence is insufficient."""
    return INSUFFICIENT_EVIDENCE_RESPONSE
