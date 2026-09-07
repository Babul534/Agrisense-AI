"""
Pydantic schema for FieldProfile and its nested SoilTest sub-model.

Defines the FieldProfile data model as specified in Section 9 (Core Data Schema):
  FieldProfile {
    field_id, crop_type, sowing_date, computed_stage,
    soil_type, last_soil_test: { ph, N, P, K, tested_on }
  }

The `tested_on` field is used by the data-freshness logic (Section 7) to flag soil
test values as stale when older than 60 days.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class SoilTest(BaseModel):
    """Nested sub-model for the most recent soil test result on a field."""

    ph: float = Field(..., description="Soil pH value.")
    N: float = Field(..., description="Nitrogen content (kg/ha or %).")
    P: float = Field(..., description="Phosphorus content (kg/ha or %).")
    K: float = Field(..., description="Potassium content (kg/ha or %).")
    tested_on: date = Field(
        ...,
        description=(
            "Date the soil test was conducted. Used by freshness.py (Section 7) "
            "to flag the test as stale when older than 60 days."
        ),
    )


class FieldProfile(BaseModel):
    """
    Profile for a single agricultural field belonging to a FarmProfile.

    Matches the FieldProfile schema in Section 9 of the architecture document.
    `computed_stage` is populated at runtime by the Phenology/GDD Calculator tool
    (Section 5) and may be None before the first decision run.
    """

    field_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique identifier for the field.",
    )
    crop_type: str = Field(..., description="The crop currently grown (e.g. 'wheat', 'rice').")
    sowing_date: date = Field(..., description="Date on which the crop was sown.")
    computed_stage: Optional[str] = Field(
        default=None,
        description="Current phenological growth stage, computed by the GDD Calculator tool.",
    )
    soil_type: str = Field(
        ..., description="Soil texture classification (e.g. 'loamy', 'clayey', 'sandy')."
    )
    last_soil_test: Optional[SoilTest] = Field(
        default=None,
        description="Most recent soil test results. Flagged stale after 60 days per Section 7.",
    )
