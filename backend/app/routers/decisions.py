"""
FastAPI router for DecisionRecord endpoints with strict user tenancy isolation.

Triggers full-pipeline decision runs (invoking the LangGraph StateGraph from app/graph.py)
and manages decision history. Responses conform to the Section 9 DecisionRecord schema.
Enforces that farmers only see, run, and query decisions for fields and farms they own.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.agents.orchestrator import run_pipeline
from app.core.auth import get_current_user
from app.db.repository import (
    get_decision_from_db,
    get_farm_by_field_id,
    list_decisions_from_db,
    save_decision_to_db,
)
from app.models.field import FieldProfile, SoilTest
from app.models.user import UserORM

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/decisions", tags=["Decisions"])

# Persistent store for DecisionRecords
_CACHE_FILE = Path(__file__).resolve().parent.parent / "decisions_cache.json"


def _load_store() -> Dict[str, Dict[str, Any]]:
    if _CACHE_FILE.exists():
        try:
            with open(_CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_store(store: Dict[str, Dict[str, Any]]) -> None:
    try:
        with open(_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(store, f, indent=2)
    except Exception:
        pass


_DECISION_STORE: Dict[str, Dict[str, Any]] = _load_store()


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
async def trigger_decision_run(
    request: DecisionRunRequest,
    current_user: UserORM = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Executes the full LangGraph StateGraph pipeline across all reasoning agents.
    Enforces that the target field belongs to a farm owned by the authenticated caller.
    """
    # Verify field ownership if linked to an existing registered farm
    farm = await get_farm_by_field_id(request.field_id)
    if farm and farm.user_id and farm.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to run decisions on this field.",
        )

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
        "farm_id": farm.farm_id if farm else f"farm_for_{request.field_id}",
        "owner_name": farm.owner_name if farm else (current_user.full_name or current_user.email),
        "location": farm.location if farm else request.location,
    }

    state = await asyncio.to_thread(
        run_pipeline,
        field_profile=field_profile,
        farm_profile=farm_profile,
        image=None,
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
    record["user_id"] = current_user.id
    record["field_id"] = request.field_id

    await save_decision_to_db(record, user_id=current_user.id)
    _DECISION_STORE[decision_id] = record
    _save_store(_DECISION_STORE)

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
    current_user: UserORM = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Executes the multimodal pipeline including Gemini Crop Vision diagnosis.
    Enforces ownership of the target field.
    """
    farm = await get_farm_by_field_id(field_id)
    if farm and farm.user_id and farm.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to run decisions on this field.",
        )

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
        "farm_id": farm.farm_id if farm else f"farm_for_{field_id}",
        "owner_name": farm.owner_name if farm else (current_user.full_name or current_user.email),
        "location": farm.location if farm else location,
    }

    state = await asyncio.to_thread(
        run_pipeline,
        field_profile=field_profile,
        farm_profile=farm_profile,
        image=image_bytes,
        soil_moisture_mm=soil_moisture_mm,
    )

    record = state.get("decision_record") or {}
    decision_id = record.get("decision_id") or str(uuid4())
    record["decision_id"] = decision_id
    record["user_id"] = current_user.id
    record["field_id"] = field_id

    await save_decision_to_db(record, user_id=current_user.id)
    _DECISION_STORE[decision_id] = record
    _save_store(_DECISION_STORE)

    return record


@router.get(
    "",
    response_model=List[Dict[str, Any]],
    summary="List historical decisions for current user",
)
async def list_decisions(
    field_id: Optional[str] = None,
    current_user: UserORM = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Return only decision records belonging to the authenticated user."""
    # First query DB with user filter
    db_records = await list_decisions_from_db(field_id=field_id, user_id=current_user.id)
    if db_records:
        return db_records

    # Fallback to in-memory/cache store strictly filtered by current_user.id
    results: List[Dict[str, Any]] = []
    for d in _DECISION_STORE.values():
        if d.get("user_id") == current_user.id:
            if field_id is None or d.get("field_id") == field_id:
                results.append(d)

    return results


@router.get(
    "/{decision_id}",
    response_model=Dict[str, Any],
    summary="Get a DecisionRecord by ID",
)
async def get_decision_by_id(
    decision_id: str,
    current_user: UserORM = Depends(get_current_user),
) -> Dict[str, Any]:
    """Retrieve full decision details, rejecting requests for another user's decision with 403."""
    record = await get_decision_from_db(decision_id)
    if not record:
        disk = _load_store()
        if decision_id in disk:
            record = disk[decision_id]
            _DECISION_STORE[decision_id] = record
        elif decision_id in _DECISION_STORE:
            record = _DECISION_STORE[decision_id]

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"DecisionRecord '{decision_id}' not found.",
        )

    # Validate ownership
    rec_user_id = record.get("user_id")
    if rec_user_id and rec_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to access this decision record.",
        )

    # For legacy records without user_id, check parent farm ownership
    if not rec_user_id:
        farm = await get_farm_by_field_id(record.get("field_id", ""))
        if farm and farm.user_id and farm.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You do not have permission to access this decision record.",
            )

    return record


@router.put(
    "/{decision_id}",
    response_model=Dict[str, Any],
    status_code=status.HTTP_200_OK,
    summary="[Dev] Seed or update a DecisionRecord",
    include_in_schema=True,
)
async def upsert_decision(
    decision_id: str,
    body: Dict[str, Any],
    current_user: UserORM = Depends(get_current_user),
) -> Dict[str, Any]:
    """Dev-only endpoint to seed or update a decision record, tied to current user."""
    # If existing record belongs to someone else, reject
    existing = await get_decision_from_db(decision_id) or _DECISION_STORE.get(decision_id)
    if existing and existing.get("user_id") and existing.get("user_id") != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You cannot overwrite another user's decision record.",
        )

    body["decision_id"] = decision_id
    body["user_id"] = current_user.id
    await save_decision_to_db(body, user_id=current_user.id)
    _DECISION_STORE[decision_id] = body
    _save_store(_DECISION_STORE)
    return body
