"""
FastAPI router for Conversational Q&A endpoints.

Exposes HTTP endpoints for farmers to ask follow-up questions about a specific
DecisionRecord. Backed by the Conversational Q&A Agent in app/agents/qa_agent.py.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.agents.qa_agent import answer_question
from app.models.qa import Message, QASession
from app.routers.decisions import _DECISION_STORE

router = APIRouter(prefix="/qa", tags=["Conversational Q&A"])

# In-memory store for active QASessions
_QA_STORE: Dict[str, QASession] = {}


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
async def ask_decision_question(request: AskQuestionRequest) -> AskQuestionResponse:
    """
    Submits a farmer query scoped strictly to the specified DecisionRecord.
    The Q&A Agent retrieves the record's telemetry via RAG and explains the decision.
    """
    decision = _DECISION_STORE.get(request.decision_id)
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DecisionRecord '{request.decision_id}' not found. Run a decision first.",
        )

    # Get or create session
    session = None
    if request.session_id and request.session_id in _QA_STORE:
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
async def get_qa_session(session_id: str) -> QASession:
    """Fetch the turn-by-turn chat history for an ongoing Q&A session."""
    if session_id not in _QA_STORE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Q&A session '{session_id}' not found.",
        )
    return _QA_STORE[session_id]
