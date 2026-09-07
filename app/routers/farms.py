"""
FastAPI router for FarmProfile CRUD endpoints.

Exposes HTTP endpoints for creating, reading, updating, and deleting FarmProfile
records. Backed by the async SQLAlchemy repository in app/db/repository.py.
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException, status

from app.db.repository import (
    create_farm,
    delete_farm,
    get_farm,
    list_farms,
    update_farm,
)
from app.models.farm import FarmProfile

router = APIRouter(prefix="/farms", tags=["Farms"])


@router.post(
    "",
    response_model=FarmProfile,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new farm profile",
)
async def create_new_farm(farm: FarmProfile) -> FarmProfile:
    """Register a new farm profile with owner details and geographic location."""
    return await create_farm(farm)


@router.get(
    "",
    response_model=List[FarmProfile],
    summary="List all registered farms",
)
async def get_all_farms() -> List[FarmProfile]:
    """Retrieve all farm profiles with their embedded field lists."""
    return await list_farms()


@router.get(
    "/{farm_id}",
    response_model=FarmProfile,
    summary="Get a farm profile by ID",
)
async def get_farm_by_id(farm_id: str) -> FarmProfile:
    """Fetch a single farm profile by its unique farm_id."""
    farm = await get_farm(farm_id)
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    return farm


@router.put(
    "/{farm_id}",
    response_model=FarmProfile,
    summary="Update a farm profile",
)
async def update_farm_by_id(farm_id: str, updates: dict) -> FarmProfile:
    """Update top-level fields (e.g. owner_name, location) on a farm."""
    updated = await update_farm(farm_id, updates)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    return updated


@router.delete(
    "/{farm_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a farm profile",
)
async def delete_farm_by_id(farm_id: str) -> None:
    """Delete a farm and all of its associated fields."""
    deleted = await delete_farm(farm_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
