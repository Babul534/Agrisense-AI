"""
FastAPI router for FarmProfile CRUD endpoints with strict user tenancy isolation.

Exposes HTTP endpoints for creating, reading, updating, and deleting FarmProfile
records. Backed by the async SQLAlchemy repository in app/db/repository.py.
All operations require a valid JWT Bearer token and strictly enforce ownership:
- Users can only list farms they own.
- Accessing or modifying a farm owned by another user returns HTTP 403 Forbidden.
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.db.repository import (
    create_farm,
    delete_farm,
    get_farm,
    list_farms,
    update_farm,
)
from app.models.farm import FarmProfile
from app.models.user import UserORM

router = APIRouter(prefix="/farms", tags=["Farms"])


@router.post(
    "",
    response_model=FarmProfile,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new farm profile",
)
async def create_new_farm(
    farm: FarmProfile,
    current_user: UserORM = Depends(get_current_user),
) -> FarmProfile:
    """Register a new farm profile tied explicitly to the authenticated user."""
    farm.user_id = current_user.id
    if not farm.owner_name or not farm.owner_name.strip():
        farm.owner_name = current_user.full_name or current_user.email
    return await create_farm(farm)


@router.get(
    "",
    response_model=List[FarmProfile],
    summary="List all registered farms for current user",
)
async def get_all_farms(
    current_user: UserORM = Depends(get_current_user),
) -> List[FarmProfile]:
    """Retrieve all farm profiles belonging strictly to the authenticated user."""
    return await list_farms(user_id=current_user.id)


@router.get(
    "/{farm_id}",
    response_model=FarmProfile,
    summary="Get a farm profile by ID",
)
async def get_farm_by_id(
    farm_id: str,
    current_user: UserORM = Depends(get_current_user),
) -> FarmProfile:
    """Fetch a single farm profile by its unique farm_id, enforcing ownership."""
    farm = await get_farm(farm_id)
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    if farm.user_id and farm.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to access this farm.",
        )
    return farm


@router.put(
    "/{farm_id}",
    response_model=FarmProfile,
    summary="Update a farm profile",
)
async def update_farm_by_id(
    farm_id: str,
    updates: dict,
    current_user: UserORM = Depends(get_current_user),
) -> FarmProfile:
    """Update top-level fields on a farm, enforcing ownership."""
    farm = await get_farm(farm_id)
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    if farm.user_id and farm.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to modify this farm.",
        )
    # Disallow transferring farm to another user
    updates.pop("user_id", None)
    updates.pop("farm_id", None)
    updated = await update_farm(farm_id, updates)
    return updated


@router.delete(
    "/{farm_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a farm profile",
)
async def delete_farm_by_id(
    farm_id: str,
    current_user: UserORM = Depends(get_current_user),
) -> None:
    """Delete a farm and all of its associated fields, enforcing ownership."""
    farm = await get_farm(farm_id)
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
    if farm.user_id and farm.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to delete this farm.",
        )
    deleted = await delete_farm(farm_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farm with ID '{farm_id}' not found.",
        )
