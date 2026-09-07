"""
FastAPI router for Farmer Feedback endpoints.

Captures farmer thumbs-up/thumbs-down ratings and notes against specific DecisionRecords.
Feedback is preserved per Section 4.8 to surface recommendations that farmers found useful.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.routers.decisions import _DECISION_STORE

router = APIRouter(prefix="/feedback", tags=["Feedback"])

# In-memory store for feedback records
_FEEDBACK_STORE: List[Dict[str, Any]] = []


class FeedbackSubmitRequest(BaseModel):
    decision_id: str = Field(..., description="The ID of the decision being rated")
    rating: Literal["up", "down"] = Field(..., description="'up' for helpful, 'down' for unhelpful")
    note: Optional[str] = Field(default=None, description="Optional qualitative farmer comment or field observation")


class FeedbackSummaryResponse(BaseModel):
    total_feedback: int
    thumbs_up_count: int
    thumbs_down_count: int
    satisfaction_rate_pct: float
    recent_feedback: List[Dict[str, Any]]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Submit feedback on a decision",
)
async def submit_feedback(request: FeedbackSubmitRequest) -> Dict[str, Any]:
    """
    Records farmer feedback against the DecisionRecord:
    Surfaced as an explainability and validation signal per Section 4.8.
    """
    decision = _DECISION_STORE.get(request.decision_id)
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DecisionRecord '{request.decision_id}' not found.",
        )

    now = datetime.now(timezone.utc).isoformat()
    feedback_entry = {
        "feedback_id": str(uuid4()),
        "decision_id": request.decision_id,
        "rating": request.rating,
        "note": request.note,
        "timestamp": now,
    }

    # Attach feedback to DecisionRecord
    decision["farmer_feedback"] = {
        "rating": 1 if request.rating == "up" else -1,
        "note": request.note,
        "timestamp": now,
    }

    _FEEDBACK_STORE.append(feedback_entry)

    return {
        "status": "success",
        "message": "Feedback recorded successfully.",
        "feedback": feedback_entry,
    }


@router.get(
    "/summary",
    response_model=FeedbackSummaryResponse,
    summary="Get feedback satisfaction metrics",
)
async def get_feedback_summary() -> FeedbackSummaryResponse:
    """Calculates overall satisfaction percentage across recorded farmer ratings."""
    total = len(_FEEDBACK_STORE)
    if total == 0:
        return FeedbackSummaryResponse(
            total_feedback=0,
            thumbs_up_count=0,
            thumbs_down_count=0,
            satisfaction_rate_pct=100.0,
            recent_feedback=[],
        )

    up_count = sum(1 for f in _FEEDBACK_STORE if f["rating"] == "up")
    down_count = total - up_count
    rate = (up_count / total) * 100.0

    return FeedbackSummaryResponse(
        total_feedback=total,
        thumbs_up_count=up_count,
        thumbs_down_count=down_count,
        satisfaction_rate_pct=round(rate, 1),
        recent_feedback=_FEEDBACK_STORE[-10:],
    )
