"""
Pydantic schemas for DecisionRecord and all its nested sub-models.

Implements the full DecisionRecord schema from Section 9 (Core Data Schema):

  DecisionRecord {
    decision_id, field_id, timestamp,
    agent_outputs: {
      vision:            { ...data_freshness },
      soil_crop_health:  { ...data_freshness },
      risk_yield_impact: { ...data_freshness },
      market_economic:   { ...data_freshness }
    },
    arbitration_log: [
      { conflict_detected, conflicting_agents, conflict_type,
        resolution_tier, confidence_basis, resolution_explanation }
    ],
    recommendations: [
      { text, confidence, contributing_agents[], reasoning_trace, triggered_by }
    ],
    farmer_feedback: { rating, note, timestamp }
  }

The data_freshness envelope `{ value, fetched_at, ttl_seconds, is_stale }` is
defined in Section 7 and wraps every agent output.  The arbitration_log entry
schema mirrors the logged structure in Section 8.3.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# Data-freshness envelope (Section 7)
# ─────────────────────────────────────────────────────────────────────────────

class AgentOutput(BaseModel):
    """
    Generic data-freshness envelope wrapping each agent's output payload.

    Every tool/agent output carries { value, fetched_at, ttl_seconds, is_stale }
    as specified in Section 7 (Data Freshness & Staleness Handling).
    `value` holds the agent-specific structured output as a free-form dict.
    """

    value: Dict[str, Any] = Field(
        ..., description="The agent's structured output payload."
    )
    fetched_at: datetime = Field(
        ..., description="UTC timestamp when this output was produced."
    )
    ttl_seconds: int = Field(
        ..., description="How long (in seconds) this output remains fresh."
    )
    is_stale: bool = Field(
        ...,
        description=(
            "True when (now - fetched_at) > ttl_seconds. "
            "Surfaced in the reasoning trace rather than silently trusted."
        ),
    )


class AgentOutputs(BaseModel):
    """
    Container for all four upstream reasoning-agent outputs within a DecisionRecord.

    All fields are Optional because the Orchestrator Agent may skip Vision when
    no photo is uploaded (Section 4.1).
    """

    vision: Optional[AgentOutput] = Field(
        default=None,
        description="Output of the Crop Vision Agent (Section 4.2). None if no photo supplied.",
    )
    soil_crop_health: Optional[AgentOutput] = Field(
        default=None,
        description="Output of the Soil & Crop Health Agent (Section 4.3).",
    )
    risk_yield_impact: Optional[AgentOutput] = Field(
        default=None,
        description="Output of the Risk & Yield Impact Agent (Section 4.4).",
    )
    market_economic: Optional[AgentOutput] = Field(
        default=None,
        description="Output of the Market & Economic Advisory Agent (Section 4.5).",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Arbitration log entry (Section 8.3)
# ─────────────────────────────────────────────────────────────────────────────

class ArbitrationEntry(BaseModel):
    """
    Single conflict-arbitration record logged by the Recommendation Synthesizer.

    Matches the arbitration_log entry schema from Section 8.3:
      {
        conflict_detected, conflicting_agents, conflict_type,
        resolution_tier, confidence_basis, resolution_explanation
      }
    """

    conflict_detected: bool = Field(
        ..., description="Whether a conflict between agent outputs was detected."
    )
    conflicting_agents: List[str] = Field(
        ...,
        description=(
            "Names of the agents whose outputs conflicted "
            "(e.g. ['soil_crop_health', 'weather_context'])."
        ),
    )
    conflict_type: Literal["direct_contradiction", "resource_competition"] = Field(
        ...,
        description=(
            "'direct_contradiction' — mutually exclusive actions (Section 8.1). "
            "'resource_competition' — competing for limited farmer resources (Section 8.2)."
        ),
    )
    resolution_tier: Literal[1, 2, 3] = Field(
        ...,
        description=(
            "Priority tier used for resolution (Section 8): "
            "1 = crop-loss prevention, 2 = resource-efficiency, 3 = convenience/cost."
        ),
    )
    confidence_basis: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description=(
            "Confidence score of the winning signal (0–1). "
            "Tier-2 overrides require > 0.70 per Section 8.1."
        ),
    )
    resolution_explanation: str = Field(
        ...,
        description="Human-readable explanation of how and why the conflict was resolved.",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Recommendation entry (Section 9)
# ─────────────────────────────────────────────────────────────────────────────

class Recommendation(BaseModel):
    """
    A single ranked recommendation produced by the Synthesizer (Section 4.6).

    Matches the recommendations list item in Section 9:
      { text, confidence, contributing_agents[], reasoning_trace, triggered_by }
    """

    text: str = Field(..., description="The recommendation text shown to the farmer.")
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Synthesizer confidence in this recommendation (0–1)."
    )
    contributing_agents: List[str] = Field(
        ..., description="Agents whose outputs contributed to this recommendation."
    )
    reasoning_trace: str = Field(
        ...,
        description=(
            "Full reasoning trace explaining how the recommendation was reached, "
            "including any arbitration steps."
        ),
    )
    triggered_by: str = Field(
        ..., description="The primary signal or condition that triggered this recommendation."
    )


# ─────────────────────────────────────────────────────────────────────────────
# Farmer feedback (Section 4.8 & Section 9)
# ─────────────────────────────────────────────────────────────────────────────

class FarmerFeedback(BaseModel):
    """
    Thumbs-up / thumbs-down feedback submitted by the farmer (Section 4.8).

    Stored against the DecisionRecord as a soft usefulness proxy.
    Not used for live model retraining in the MVP scope.
    """

    rating: Literal[1, -1] = Field(
        ..., description="1 for thumbs-up (useful), -1 for thumbs-down (not useful)."
    )
    note: Optional[str] = Field(
        default=None, description="Optional free-text note from the farmer."
    )
    timestamp: datetime = Field(
        ..., description="UTC timestamp when feedback was submitted."
    )


# ─────────────────────────────────────────────────────────────────────────────
# DecisionRecord (Section 9)
# ─────────────────────────────────────────────────────────────────────────────

class DecisionRecord(BaseModel):
    """
    Full decision record produced by one end-to-end pipeline run for a field.

    Stored in the MongoDB `decisions` collection. The Conversational Q&A Agent
    (Section 4.7) uses this document as its RAG retrieval source.

    Matches the DecisionRecord schema in Section 9 of the architecture document.
    """

    decision_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique identifier for this decision run.",
    )
    field_id: str = Field(
        ..., description="field_id of the FieldProfile this decision was generated for."
    )
    timestamp: datetime = Field(
        ..., description="UTC timestamp when the decision pipeline was invoked."
    )
    agent_outputs: AgentOutputs = Field(
        default_factory=AgentOutputs,
        description="Outputs of all four upstream reasoning agents, each with data_freshness.",
    )
    arbitration_log: List[ArbitrationEntry] = Field(
        default_factory=list,
        description="Log of every conflict arbitration performed by the Synthesizer (Section 8).",
    )
    recommendations: List[Recommendation] = Field(
        default_factory=list,
        description="Ranked list of recommendations produced by the Synthesizer (Section 4.6).",
    )
    farmer_feedback: Optional[FarmerFeedback] = Field(
        default=None,
        description="Farmer feedback submitted after reviewing the recommendations (Section 4.8).",
    )
