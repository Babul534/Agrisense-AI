"""
Pydantic schema models package for AgriSense AI.

Re-exports all domain models for convenient imports throughout the application.
Each module implements the corresponding schema from Section 9 (Core Data Schema)
of the architecture document:

  - FarmProfile, FieldProfile, SoilTest  →  farm.py, field.py
  - DecisionRecord and all sub-models    →  decision.py
  - QASession, Message                   →  qa.py
"""

from app.models.decision import (
    AgentOutput,
    AgentOutputs,
    ArbitrationEntry,
    DecisionRecord,
    FarmerFeedback,
    Recommendation,
)
from app.models.farm import FarmProfile
from app.models.field import FieldProfile, SoilTest
from app.models.qa import Message, QASession

__all__ = [
    "FarmProfile",
    "FieldProfile",
    "SoilTest",
    "DecisionRecord",
    "AgentOutput",
    "AgentOutputs",
    "ArbitrationEntry",
    "Recommendation",
    "FarmerFeedback",
    "QASession",
    "Message",
]
