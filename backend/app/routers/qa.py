"""
FastAPI router for Conversational Q&A endpoints with strict user tenancy isolation.

Exposes HTTP endpoints for farmers to ask follow-up questions about a specific
DecisionRecord. Backed by the Conversational Q&A Agent in app/agents/qa_agent.py.
Enforces that a farmer can only ask questions or view sessions regarding their own decisions.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.agents.qa_agent import answer_question
from app.core.auth import get_current_user
from app.db.repository import get_decision_from_db, get_farm_by_field_id
from app.models.qa import Message, QASession
from app.models.user import UserORM
from app.routers.decisions import _DECISION_STORE

router = APIRouter(prefix="/qa", tags=["Conversational Q&A"])

# In-memory store for active QASessions + ownership tracking
_QA_STORE: Dict[str, QASession] = {}
_QA_OWNER_MAP: Dict[str, str] = {}  # session_id -> user_id


class AskQuestionRequest(BaseModel):
    decision_id: str = Field(..., description="Target DecisionRecord ID to question")
    question: str = Field(..., description="Follow-up question (e.g. 'Why did you prioritize fertilizer?')")
    session_id: Optional[str] = Field(default=None, description="Optional existing session ID for chat history")


class AskQuestionResponse(BaseModel):
    session_id: str
    decision_id: str
    answer: str
    messages: List[Message]


@router.post(
    "/ask",
    response_model=AskQuestionResponse,
    summary="Ask a follow-up question on a DecisionRecord",
)
async def ask_decision_question(
    request: AskQuestionRequest,
    current_user: UserORM = Depends(get_current_user),
) -> AskQuestionResponse:
    """
    Submits a farmer query scoped strictly to the specified DecisionRecord.
    Rejects requests regarding another user's decision with HTTP 403 Forbidden.
    """
    decision = await get_decision_from_db(request.decision_id) or _DECISION_STORE.get(request.decision_id)
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DecisionRecord '{request.decision_id}' not found. Run a decision first.",
        )

    # Check ownership
    dec_user_id = decision.get("user_id")
    if dec_user_id and dec_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You cannot ask questions about another user's decision.",
        )
    if not dec_user_id:
        farm = await get_farm_by_field_id(decision.get("field_id", ""))
        if farm and farm.user_id and farm.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You cannot ask questions about another user's decision.",
            )

    # Get or create session
    session = None
    if request.session_id and request.session_id in _QA_STORE:
        # Verify existing session ownership
        if _QA_OWNER_MAP.get(request.session_id) and _QA_OWNER_MAP[request.session_id] != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You cannot access another user's Q&A session.",
            )
        session = _QA_STORE[request.session_id]

    try:
        answer, updated_session = answer_question(
            decision_record=decision,
            question=request.question,
            session=session,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error in Q&A Agent: {exc}",
        )

    _QA_STORE[updated_session.session_id] = updated_session
    _QA_OWNER_MAP[updated_session.session_id] = current_user.id

    return AskQuestionResponse(
        session_id=updated_session.session_id,
        decision_id=updated_session.decision_id,
        answer=answer,
        messages=updated_session.messages,
    )


@router.get(
    "/sessions/{session_id}",
    response_model=QASession,
    summary="Get Q&A conversation session history",
)
async def get_qa_session(
    session_id: str,
    current_user: UserORM = Depends(get_current_user),
) -> QASession:
    """Fetch the turn-by-turn chat history for an ongoing Q&A session, enforcing ownership."""
    if session_id not in _QA_STORE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Q&A session '{session_id}' not found.",
        )

    owner_id = _QA_OWNER_MAP.get(session_id)
    if owner_id and owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to view this Q&A session.",
        )

    return _QA_STORE[session_id]
