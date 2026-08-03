"""
BankAssist RAG — Session Summary Endpoint
=========================================
FastAPI route allowing clients to close a conversation session, generate
a structured summary, and persist it to long-term memory.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.conversation.session_manager import SessionManager
from app.memory.long_term import LongTermMemory
from app.utils.exceptions import BankAssistError
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


class SessionSummaryResponse(BaseModel):
    session_id: str
    user_id: str
    summary: str | None = None
    long_term_memory_id: str | None = None
    quality_score: float | None = None
    quality_label: str | None = None
    message: str


class SessionHistoryItem(BaseModel):
    summary: str
    timestamp: str
    session_id: str


class SessionHistoryResponse(BaseModel):
    user_id: str
    sessions: list[SessionHistoryItem]
    total: int


@router.get(
    "/sessions/{user_id}",
    response_model=SessionHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve all past session summaries for a user.",
)
async def get_session_history(
    user_id: str,
    limit: int = 50,
    long_term_memory: LongTermMemory = Depends(LongTermMemory),
) -> Any:
    """
    Returns all summarized past sessions for a given user_id,
    ordered by most recent first.
    """
    logger.info("api_session_history_requested", user_id=user_id, limit=limit)

    try:
        summaries = long_term_memory.list_summaries(user_id=user_id, limit=limit)
        items = [
            SessionHistoryItem(
                summary=s["summary"],
                timestamp=s["timestamp"],
                session_id=s["session_id"],
            )
            for s in summaries
        ]
        return SessionHistoryResponse(
            user_id=user_id,
            sessions=items,
            total=len(items),
        )
    except BankAssistError:
        raise
    except Exception as exc:
        logger.error("api_session_history_failed", user_id=user_id, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve session history: {exc}",
        ) from exc


@router.post(
    "/session/{session_id}/close",
    response_model=SessionSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Close an active chat session and summarize the discussion.",
)
async def close_session_endpoint(
    session_id: str,
    session_manager: SessionManager = Depends(SessionManager),
) -> Any:
    """
    Terminates the session, triggers session summarization via Qwen3,
    indexes the summary in ChromaDB long-term memory, and frees active memory.
    """
    logger.info("api_close_session_requested", session_id=session_id)

    try:
        results = session_manager.close_session(session_id)
        
        return SessionSummaryResponse(
            session_id=session_id,
            user_id=results["user_id"],
            summary=results.get("summary"),
            long_term_memory_id=results.get("long_term_memory_id"),
            quality_score=results.get("quality_score"),
            quality_label=results.get("quality_label"),
            message="Session terminated and conversation summarized successfully.",
        )

    except HTTPException:
        raise
    except BankAssistError:
        raise
    except Exception as exc:
        logger.error("api_close_session_failed", session_id=session_id, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to terminate session: {exc}",
        ) from exc
