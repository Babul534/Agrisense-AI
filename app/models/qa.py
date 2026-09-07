"""
Pydantic schema for QASession and its nested Message sub-model.

Implements the QASession schema from Section 9 (Core Data Schema):
  QASession { session_id, decision_id, messages: [{ role, content, timestamp }] }

Stored in the MongoDB `qa_sessions` collection.  The Conversational Q&A Agent
(Section 4.7) reads and appends to this document during a farmer follow-up session
scoped to a specific DecisionRecord.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Message(BaseModel):
    """
    A single turn in the Q&A conversation.

    Matches the messages list item in Section 9:
      { role, content, timestamp }
    """

    role: Literal["user", "assistant"] = Field(
        ..., description="'user' for the farmer's question, 'assistant' for the agent's reply."
    )
    content: str = Field(..., description="The text content of the message.")
    timestamp: datetime = Field(
        ..., description="UTC timestamp when this message was produced."
    )


class QASession(BaseModel):
    """
    Conversational Q&A session tied to a specific DecisionRecord.

    The Q&A Agent (Section 4.7) uses RAG over the linked DecisionRecord's
    agent_outputs, arbitration_log, and recommendations to answer the farmer's
    follow-up questions.  The session is scoped strictly to explaining that
    decision — not open-domain farming chat.

    Matches the QASession schema in Section 9 of the architecture document.
    """

    session_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique identifier for this Q&A session.",
    )
    decision_id: str = Field(
        ...,
        description="decision_id of the DecisionRecord this session is scoped to.",
    )
    messages: List[Message] = Field(
        default_factory=list,
        description="Ordered list of conversation turns between the farmer and the Q&A Agent.",
    )
