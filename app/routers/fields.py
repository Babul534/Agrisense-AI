"""
FastAPI router for FieldProfile CRUD endpoints.

Exposes HTTP endpoints for adding, fetching, updating, and deleting FieldProfile
rows within a FarmProfile. Backed by the async SQLAlchemy repository in app/db/repository.py.
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException, status

from app.db.repository import (
    add_field,
    get_farm,
    get_field,
    remove_field,
    update_field,
)
from app.models.farm import FarmProfile
from app.models.field import FieldProfile

router = APIRouter(prefix="/farms/{farm_id}/fields", tags=["Fields"])


@router.post(
    "",
    response_model=FarmProfile,
    status_code=status.HTTP_201_CREATED,
    summary="Add a field to a farm",
)
async def add_field_to_farm(farm_id: str, field: FieldProfile) -> FarmProfile:
    """Add a new crop field/plot to the specified farm."""
    updated_farm = await add_field(farm_id, field)
    if updated_farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    return updated_farm


@router.get(
    "",
    response_model=List[FieldProfile],
    summary="List all fields on a farm",
)
async def list_fields_for_farm(farm_id: str) -> List[FieldProfile]:
    """Retrieve all fields registered under the specified farm."""
    farm = await get_farm(farm_id)
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    return farm.fields


@router.get(
    "/{field_id}",
    response_model=FieldProfile,
    summary="Get a field by ID",
)
async def get_field_by_id(farm_id: str, field_id: str) -> FieldProfile:
    """Fetch details of a specific field (crop type, sowing date, soil test)."""
    field = await get_field(farm_id, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field with ID '{field_id}' not found on farm '{farm_id}'.",
        )
    return field


@router.put(
    "/{field_id}",
    response_model=FarmProfile,
    summary="Update field properties",
)
async def update_field_by_id(farm_id: str, field_id: str, updates: dict) -> FarmProfile:
    """Update field attributes (e.g. crop_type, computed_stage, soil_type)."""
    updated_farm = await update_field(farm_id, field_id, updates)
    if updated_farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' or farm '{farm_id}' not found.",
        )
    return updated_farm


@router.delete(
    "/{field_id}",
    response_model=FarmProfile,
    summary="Remove a field from a farm",
)
async def delete_field_from_farm(farm_id: str, field_id: str) -> FarmProfile:
    """Remove a field plot from the farm."""
    updated_farm = await remove_field(farm_id, field_id)
    if updated_farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' or farm '{farm_id}' not found.",
        )
    return updated_farm
