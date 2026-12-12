"""
FastAPI router for FieldProfile CRUD endpoints with strict user tenancy isolation.

Exposes HTTP endpoints for adding, fetching, updating, and deleting FieldProfile
rows within a FarmProfile. Backed by the async SQLAlchemy repository in app/db/repository.py.
All operations require authentication and verify that the parent farm belongs to the
authenticated user, rejecting unauthorized access with HTTP 403 Forbidden.
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.db.repository import (
    add_field,
    get_farm,
    get_field,
    remove_field,
    update_field,
)
from app.models.farm import FarmProfile
from app.models.field import FieldProfile
from app.models.user import UserORM

router = APIRouter(prefix="/farms/{farm_id}/fields", tags=["Fields"])


async def _verify_farm_ownership(farm_id: str, current_user: UserORM) -> FarmProfile:
    """Helper to verify that the farm exists and belongs to the authenticated user."""
    farm = await get_farm(farm_id)
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    if farm.user_id and farm.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to access fields on this farm.",
        )
    return farm


@router.post(
    "",
    response_model=FarmProfile,
    status_code=status.HTTP_201_CREATED,
    summary="Add a field to a farm",
)
async def add_field_to_farm(
    farm_id: str,
    field: FieldProfile,
    current_user: UserORM = Depends(get_current_user),
) -> FarmProfile:
    """Add a new crop field/plot to the specified farm, enforcing ownership."""
    await _verify_farm_ownership(farm_id, current_user)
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
async def list_fields_for_farm(
    farm_id: str,
    current_user: UserORM = Depends(get_current_user),
) -> List[FieldProfile]:
    """Retrieve all fields registered under the specified farm, enforcing ownership."""
    farm = await _verify_farm_ownership(farm_id, current_user)
    return farm.fields


@router.get(
    "/{field_id}",
    response_model=FieldProfile,
    summary="Get a field by ID",
)
async def get_field_by_id(
    farm_id: str,
    field_id: str,
    current_user: UserORM = Depends(get_current_user),
) -> FieldProfile:
    """Fetch details of a specific field, enforcing ownership."""
    await _verify_farm_ownership(farm_id, current_user)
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
async def update_field_by_id(
    farm_id: str,
    field_id: str,
    updates: dict,
    current_user: UserORM = Depends(get_current_user),
) -> FarmProfile:
    """Update field attributes, enforcing ownership."""
    await _verify_farm_ownership(farm_id, current_user)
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
async def delete_field_from_farm(
    farm_id: str,
    field_id: str,
    current_user: UserORM = Depends(get_current_user),
) -> FarmProfile:
    """Remove a field plot from the farm, enforcing ownership."""
    await _verify_farm_ownership(farm_id, current_user)
    updated_farm = await remove_field(farm_id, field_id)
    if updated_farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' or farm '{farm_id}' not found.",
        )
    return updated_farm
