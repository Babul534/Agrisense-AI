"""
Pydantic schema for FarmProfile.

Defines the FarmProfile data model as specified in Section 9 (Core Data Schema):
  FarmProfile { farm_id, owner_name, location, fields: [FieldProfile] }

FarmProfile is the top-level document stored in the MongoDB `farms` collection.
FieldProfile documents are embedded as a sub-array within the farm document,
matching the nested ownership structure implied by the schema and the
farms/fields router separation in Section 1 of the build guide.
"""

from __future__ import annotations

from typing import List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.models.field import FieldProfile


class FarmProfile(BaseModel):
    """
    Top-level farm document stored in the MongoDB `farms` collection.

    Matches the FarmProfile schema in Section 9 of the architecture document.
    Fields (crop plots) are embedded as a list of FieldProfile sub-documents,
    which allows the Orchestrator Agent to load the full farm context in a
    single MongoDB read.
    """

    farm_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique identifier for the farm.",
    )
    user_id: Optional[str] = Field(
        default=None,
        description="Unique identifier of the user who owns this farm.",
    )
    owner_name: str = Field(..., description="Full name of the farm owner.")
    location: str = Field(
        ...,
        description=(
            "Human-readable location string (e.g. 'Guntur, Andhra Pradesh'). "
            "Used as context for weather fetching and scheme lookup."
        ),
    )
    fields: List[FieldProfile] = Field(
        default_factory=list,
        description="List of agricultural fields (plots) belonging to this farm.",
    )
