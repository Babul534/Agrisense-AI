"""
SQLAlchemy ORM models and async CRUD repository for AgriSense AI (psycopg sync backed).

Defines:
- _FarmRow, _FieldRow ORM mapping.
- Async CRUD interface (create_farm, get_farm, list_farms, update_farm, delete_farm,
  add_field, get_field, update_field, remove_field) delegating to synchronous
  psycopg sessions in worker threads via asyncio.to_thread.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    ForeignKey,
    JSON,
    String,
    Text,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base, get_db_session
from app.models.farm import FarmProfile
from app.models.field import FieldProfile


# ─────────────────────────────────────────────────────────────────────────────
# ORM table definitions
# ─────────────────────────────────────────────────────────────────────────────

class _FarmRow(Base):
    """SQLAlchemy ORM class for the `farms` table."""

    __tablename__ = "farms"

    farm_id: Mapped[str] = mapped_column(String, primary_key=True)
    owner_name: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(Text, nullable=False)

    field_rows: Mapped[List["_FieldRow"]] = relationship(
        "_FieldRow",
        back_populates="farm_row",
        cascade="all, delete-orphan",
        lazy="joined",
    )


class _FieldRow(Base):
    """SQLAlchemy ORM class for the `fields` table."""

    __tablename__ = "fields"

    field_id: Mapped[str] = mapped_column(String, primary_key=True)
    farm_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("farms.farm_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    crop_type: Mapped[str] = mapped_column(Text, nullable=False)
    sowing_date: Mapped[str] = mapped_column(Text, nullable=False)
    computed_stage: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    soil_type: Mapped[str] = mapped_column(Text, nullable=False)
    last_soil_test: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB().with_variant(JSON, "sqlite"), nullable=True
    )

    farm_row: Mapped["_FarmRow"] = relationship("_FarmRow", back_populates="field_rows")


# ─────────────────────────────────────────────────────────────────────────────
# Internal conversion helpers
# ─────────────────────────────────────────────────────────────────────────────

def _field_row_to_pydantic(row: _FieldRow) -> FieldProfile:
    return FieldProfile.model_validate(
        {
            "field_id": row.field_id,
            "crop_type": row.crop_type,
            "sowing_date": row.sowing_date,
            "computed_stage": row.computed_stage,
            "soil_type": row.soil_type,
            "last_soil_test": row.last_soil_test,
        }
    )


def _farm_row_to_pydantic(row: _FarmRow) -> FarmProfile:
    fields = [_field_row_to_pydantic(fr) for fr in row.field_rows]
    return FarmProfile(
        farm_id=row.farm_id,
        owner_name=row.owner_name,
        location=row.location,
        fields=fields,
    )


def _field_pydantic_to_row(farm_id: str, field: FieldProfile) -> _FieldRow:
    soil_test_dict: Optional[Dict[str, Any]] = None
    if field.last_soil_test is not None:
        soil_test_dict = field.last_soil_test.model_dump(mode="json")

    return _FieldRow(
        field_id=field.field_id,
        farm_id=farm_id,
        crop_type=field.crop_type,
        sowing_date=str(field.sowing_date),
        computed_stage=field.computed_stage,
        soil_type=field.soil_type,
        last_soil_test=soil_test_dict,
    )


# ─────────────────────────────────────────────────────────────────────────────
# FarmProfile CRUD
# ─────────────────────────────────────────────────────────────────────────────

async def create_farm(farm: FarmProfile) -> FarmProfile:
    def _op():
        with get_db_session() as session:
            row = _FarmRow(
                farm_id=farm.farm_id,
                owner_name=farm.owner_name,
                location=farm.location,
            )
            session.add(row)
            session.commit()
            return farm

    return await asyncio.to_thread(_op)


async def get_farm(farm_id: str) -> Optional[FarmProfile]:
    def _op():
        with get_db_session() as session:
            result = session.execute(
                select(_FarmRow).where(_FarmRow.farm_id == farm_id)
            )
            row = result.unique().scalars().first()
            return _farm_row_to_pydantic(row) if row else None

    return await asyncio.to_thread(_op)


async def list_farms() -> List[FarmProfile]:
    def _op():
        with get_db_session() as session:
            result = session.execute(select(_FarmRow))
            rows = result.unique().scalars().all()
            return [_farm_row_to_pydantic(r) for r in rows]

    return await asyncio.to_thread(_op)


async def update_farm(farm_id: str, updates: dict) -> Optional[FarmProfile]:
    def _op():
        with get_db_session() as session:
            result = session.execute(
                select(_FarmRow).where(_FarmRow.farm_id == farm_id)
            )
            row = result.unique().scalars().first()
            if row is None:
                return None
            for key, value in updates.items():
                if hasattr(row, key) and key != "farm_id":
                    setattr(row, key, value)
            session.commit()
            return _farm_row_to_pydantic(row)

    return await asyncio.to_thread(_op)


async def delete_farm(farm_id: str) -> bool:
    def _op():
        with get_db_session() as session:
            result = session.execute(
                select(_FarmRow).where(_FarmRow.farm_id == farm_id)
            )
            row = result.scalars().first()
            if row is None:
                return False
            session.delete(row)
            session.commit()
            return True

    return await asyncio.to_thread(_op)


# ─────────────────────────────────────────────────────────────────────────────
# FieldProfile CRUD
# ─────────────────────────────────────────────────────────────────────────────

async def add_field(farm_id: str, field: FieldProfile) -> Optional[FarmProfile]:
    def _op():
        with get_db_session() as session:
            farm_row = session.get(_FarmRow, farm_id)
            if farm_row is None:
                return None

            field_row = _field_pydantic_to_row(farm_id, field)
            session.add(field_row)
            session.commit()
        return None

    await asyncio.to_thread(_op)
    return await get_farm(farm_id)


async def get_field(farm_id: str, field_id: str) -> Optional[FieldProfile]:
    def _op():
        with get_db_session() as session:
            result = session.execute(
                select(_FieldRow).where(
                    _FieldRow.field_id == field_id,
                    _FieldRow.farm_id == farm_id,
                )
            )
            row = result.scalars().first()
            return _field_row_to_pydantic(row) if row else None

    return await asyncio.to_thread(_op)


async def update_field(
    farm_id: str, field_id: str, updates: dict
) -> Optional[FarmProfile]:
    def _op():
        with get_db_session() as session:
            result = session.execute(
                select(_FieldRow).where(
                    _FieldRow.field_id == field_id,
                    _FieldRow.farm_id == farm_id,
                )
            )
            field_row = result.scalars().first()
            if field_row is None:
                return None
            for key, value in updates.items():
                if key == "last_soil_test" and value is not None:
                    field_row.last_soil_test = (
                        value.model_dump(mode="json")
                        if hasattr(value, "model_dump")
                        else value
                    )
                elif key == "sowing_date" and value is not None:
                    field_row.sowing_date = str(value)
                elif hasattr(field_row, key) and key not in ("field_id", "farm_id"):
                    setattr(field_row, key, value)
            session.commit()
        return None

    await asyncio.to_thread(_op)
    return await get_farm(farm_id)


async def remove_field(farm_id: str, field_id: str) -> Optional[FarmProfile]:
    def _op():
        with get_db_session() as session:
            result = session.execute(
                select(_FieldRow).where(
                    _FieldRow.field_id == field_id,
                    _FieldRow.farm_id == farm_id,
                )
            )
            field_row = result.scalars().first()
            if field_row is None:
                return None
            session.delete(field_row)
            session.commit()
        return None

    await asyncio.to_thread(_op)
    return await get_farm(farm_id)
