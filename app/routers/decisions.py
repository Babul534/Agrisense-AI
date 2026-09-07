"""
FastAPI router for DecisionRecord endpoints.

Triggers full-pipeline decision runs (invoking the LangGraph StateGraph from app/graph.py)
and manages decision history. Responses conform to the Section 9 DecisionRecord schema.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.agents.orchestrator import run_pipeline
from app.models.field import FieldProfile, SoilTest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/decisions", tags=["Decisions"])

# Thread-safe in-memory store for DecisionRecords
_DECISION_STORE: Dict[str, Dict[str, Any]] = {}


class DecisionRunRequest(BaseModel):
    """Payload to trigger a new decision pipeline run."""
    field_id: str = Field(..., description="Target field ID")
    crop_type: str = Field(default="tomato", description="Crop name (e.g. tomato, wheat, cotton)")
    sowing_date: Optional[str] = Field(default=None, description="ISO-8601 sowing date (YYYY-MM-DD)")
    computed_stage: Optional[str] = Field(default=None, description="Optional growth stage override")
    soil_type: Optional[str] = Field(default="loamy", description="Soil texture")
    soil_moisture_mm: Optional[float] = Field(default=40.0, description="Available root-zone soil moisture (mm)")
    soil_N_kg_ha: Optional[float] = Field(default=185.0, description="Soil Nitrogen test (kg/ha)")
    soil_P_kg_ha: Optional[float] = Field(default=24.0, description="Soil Phosphorus test (kg/ha)")
    soil_K_kg_ha: Optional[float] = Field(default=195.0, description="Soil Potassium test (kg/ha)")
    soil_test_days_old: Optional[int] = Field(default=12, description="Age of soil test in days")
    location: Optional[str] = Field(default="Guntur, Andhra Pradesh", description="Farm location string")
    lat: Optional[float] = Field(default=16.3067, description="Latitude")
    lng: Optional[float] = Field(default=80.4365, description="Longitude")
    disease_type: Optional[str] = Field(default=None, description="Optional known disease hint")
    risk_context: Optional[List[str]] = Field(default=["pest_risk", "market_risk"], description="Seasonal risk tags")
    yield_kg_per_ha: Optional[float] = Field(default=18000.0, description="Expected crop yield")
    price_rs_per_kg: Optional[float] = Field(default=25.0, description="Expected market price")


@router.post(
    "/run",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Trigger full multi-agent decision pipeline",
)
async def trigger_decision_run(request: DecisionRunRequest) -> Dict[str, Any]:
    """
    Executes the full LangGraph StateGraph pipeline across all reasoning agents:
    - Soil & Crop Health Agent (FAO water, ICAR nutrient, Phenology GDD)
    - Risk & Yield Impact Agent (Smith Period / BLITECAST risk model)
    - Market & Economic Advisory Agent (Agmarknet prices & Government schemes)
    - Recommendation Synthesizer & Conflict Arbitrator (Priority tiers & DecisionRecord synthesis)
    """
    sowing_dt = request.sowing_date or str(date.today())

    soil_test = SoilTest(
        ph=6.5,
        N=request.soil_N_kg_ha or 185.0,
        P=request.soil_P_kg_ha or 24.0,
        K=request.soil_K_kg_ha or 195.0,
        tested_on=date.today(),
    )

    field_profile = FieldProfile(
        field_id=request.field_id,
        crop_type=request.crop_type,
        sowing_date=sowing_dt,
        computed_stage=request.computed_stage,
        soil_type=request.soil_type,
        last_soil_test=soil_test,
    )

    farm_profile = {
        "farm_id": f"farm_for_{request.field_id}",
        "owner_name": "Farmer",
        "location": request.location,
    }

    state = run_pipeline(
        field_profile=field_profile,
        farm_profile=farm_profile,
        image=None,  # No photo in JSON endpoint
        disease_type=request.disease_type,
        risk_context=request.risk_context,
        yield_kg_per_ha=request.yield_kg_per_ha,
        price_rs_per_kg=request.price_rs_per_kg,
        soil_moisture_mm=request.soil_moisture_mm,
        lat=request.lat,
        lng=request.lng,
    )

    record = state.get("decision_record") or {}
    decision_id = record.get("decision_id") or str(uuid4())
    record["decision_id"] = decision_id
    _DECISION_STORE[decision_id] = record

    return record


@router.post(
    "/run-with-photo",
    response_model=Dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    summary="Trigger full pipeline with uploaded leaf photo",
)
async def trigger_decision_run_with_photo(
    photo: UploadFile = File(..., description="Leaf or plant symptom photo"),
    field_id: str = Form("field_with_photo"),
    crop_type: str = Form("tomato"),
    soil_moisture_mm: float = Form(42.0),
    soil_N_kg_ha: float = Form(185.0),
    location: str = Form("Guntur, Andhra Pradesh"),
) -> Dict[str, Any]:
    """
    Executes the multimodal pipeline including Gemini Crop Vision diagnosis:
    Crop Vision runs in parallel with the weather-dependent agents.
    """
    image_bytes = await photo.read()

    soil_test = SoilTest(
        ph=6.5,
        N=soil_N_kg_ha,
        P=24.0,
        K=195.0,
        tested_on=date.today(),
    )

    field_profile = FieldProfile(
        field_id=field_id,
        crop_type=crop_type,
        sowing_date=date.today(),
        soil_type="loamy",
        last_soil_test=soil_test,
    )

    farm_profile = {
        "farm_id": f"farm_for_{field_id}",
        "owner_name": "Farmer",
        "location": location,
    }

    state = run_pipeline(
        field_profile=field_profile,
        farm_profile=farm_profile,
        image=image_bytes,
        disease_type="late_blight",
        soil_moisture_mm=soil_moisture_mm,
    )

    record = state.get("decision_record") or {}
    decision_id = record.get("decision_id") or str(uuid4())
    record["decision_id"] = decision_id
    _DECISION_STORE[decision_id] = record

    return record


@router.get(
    "",
    response_model=List[Dict[str, Any]],
    summary="List all historical decisions",
)
async def list_decisions() -> List[Dict[str, Any]]:
    """Return all decision records saved in memory/db."""
    return list(_DECISION_STORE.values())


@router.get(
    "/{decision_id}",
    response_model=Dict[str, Any],
    summary="Get a DecisionRecord by ID",
)
async def get_decision_by_id(decision_id: str) -> Dict[str, Any]:
    """Retrieve full decision details, arbitration log, and recommendations."""
    if decision_id not in _DECISION_STORE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DecisionRecord '{decision_id}' not found.",
        )
    return _DECISION_STORE[decision_id]
