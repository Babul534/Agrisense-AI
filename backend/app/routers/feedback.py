"""
FastAPI router for Farmer Feedback endpoints with strict user tenancy isolation.

Captures farmer thumbs-up/thumbs-down ratings and notes against specific DecisionRecords.
Feedback is preserved per Section 4.8 to surface recommendations that farmers found useful.
Enforces that a farmer can only submit feedback on their own decisions and only see
their own feedback metrics.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.db.repository import (
    get_decision_from_db,
    get_farm_by_field_id,
    list_feedback_from_db,
    save_decision_to_db,
    save_feedback_to_db,
)
from app.models.user import UserORM
from app.routers.decisions import _DECISION_STORE, _save_store

router = APIRouter(prefix="/feedback", tags=["Feedback"])

# Persistent store for feedback records
_FEEDBACK_CACHE_FILE = Path(__file__).resolve().parent.parent / "feedback_cache.json"


def _load_feedback_store() -> List[Dict[str, Any]]:
    if _FEEDBACK_CACHE_FILE.exists():
        try:
            with open(_FEEDBACK_CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _save_feedback_store(store: List[Dict[str, Any]]) -> None:
    try:
        with open(_FEEDBACK_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(store, f, indent=2)
    except Exception:
        pass


_FEEDBACK_STORE: List[Dict[str, Any]] = _load_feedback_store()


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
async def submit_feedback(
    request: FeedbackSubmitRequest,
    current_user: UserORM = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Records farmer feedback against the DecisionRecord, rejecting requests for
    another user's decision with HTTP 403 Forbidden.
    """
    decision = await get_decision_from_db(request.decision_id) or _DECISION_STORE.get(request.decision_id)
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DecisionRecord '{request.decision_id}' not found.",
        )

    # Check ownership
    dec_user_id = decision.get("user_id")
    if dec_user_id and dec_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You cannot submit feedback on another user's decision.",
        )
    if not dec_user_id:
        farm = await get_farm_by_field_id(decision.get("field_id", ""))
        if farm and farm.user_id and farm.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You cannot submit feedback on another user's decision.",
            )

    now = datetime.now(timezone.utc).isoformat()
    fb_id = str(uuid4())
    feedback_entry = {
        "id": fb_id,
        "feedback_id": fb_id,
        "user_id": current_user.id,
        "decision_id": request.decision_id,
        "field_id": decision.get("field_id"),
        "rating": request.rating,
        "note": request.note,
        "timestamp": now,
        "created_at": now,
    }

    # Attach feedback to DecisionRecord
    decision["farmer_feedback"] = {
        "rating": 1 if request.rating == "up" else -1,
        "note": request.note,
        "timestamp": now,
    }

    # Persist to Neon cloud DB
    await save_feedback_to_db(feedback_entry, user_id=current_user.id)
    await save_decision_to_db(decision, user_id=current_user.id)

    _FEEDBACK_STORE.append(feedback_entry)
    _DECISION_STORE[request.decision_id] = decision
    _save_feedback_store(_FEEDBACK_STORE)
    _save_store(_DECISION_STORE)

    return {
        "status": "success",
        "message": "Feedback recorded successfully.",
        "feedback": feedback_entry,
    }


@router.get(
    "/summary",
    response_model=FeedbackSummaryResponse,
    summary="Get feedback satisfaction metrics for current user",
)
async def get_feedback_summary(
    current_user: UserORM = Depends(get_current_user),
) -> FeedbackSummaryResponse:
    """Calculates overall satisfaction percentage across recorded farmer ratings for current user."""
    db_feedback = await list_feedback_from_db(user_id=current_user.id)
    if db_feedback:
        user_fb = db_feedback
    else:
        user_fb = [f for f in _FEEDBACK_STORE if f.get("user_id") == current_user.id]

    total = len(user_fb)
    if total == 0:
        return FeedbackSummaryResponse(
            total_feedback=0,
            thumbs_up_count=0,
            thumbs_down_count=0,
            satisfaction_rate_pct=100.0,
            recent_feedback=[],
        )

    up_count = sum(
        1 for f in user_fb
        if f.get("rating") in ("up", 1, "helpful")
    )
    down_count = total - up_count
    rate = (up_count / total) * 100.0

    return FeedbackSummaryResponse(
        total_feedback=total,
        thumbs_up_count=up_count,
        thumbs_down_count=down_count,
        satisfaction_rate_pct=round(rate, 1),
        recent_feedback=user_fb[-10:],
    )
