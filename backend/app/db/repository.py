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
from uuid import uuid4

from sqlalchemy import (
    ForeignKey,
    JSON,
    String,
    Text,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base, engine, get_db_session
from app.models.farm import FarmProfile
from app.models.field import FieldProfile


# ─────────────────────────────────────────────────────────────────────────────
# ORM table definitions
# ─────────────────────────────────────────────────────────────────────────────

class _FarmRow(Base):
    """SQLAlchemy ORM class for the `farms` table."""

    __tablename__ = "farms"

    farm_id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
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


class _DecisionRow(Base):
    """SQLAlchemy ORM class for the `decisions` table in Neon PostgreSQL."""

    __tablename__ = "decisions"

    decision_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    field_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    timestamp: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    synthesized_advisory: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    record_payload: Mapped[Dict[str, Any]] = mapped_column(
        JSONB().with_variant(JSON, "sqlite"), nullable=False
    )


class _FeedbackRow(Base):
    """SQLAlchemy ORM class for the `feedback` table in Neon PostgreSQL."""

    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    decision_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    field_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    rating: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)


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
        user_id=row.user_id,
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
                user_id=farm.user_id,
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


async def get_farm_by_field_id(field_id: str) -> Optional[FarmProfile]:
    """Retrieve the parent FarmProfile for a given field_id."""
    def _op():
        with get_db_session() as session:
            result = session.execute(
                select(_FarmRow)
                .join(_FieldRow, _FieldRow.farm_id == _FarmRow.farm_id)
                .where(_FieldRow.field_id == field_id)
            )
            row = result.unique().scalars().first()
            return _farm_row_to_pydantic(row) if row else None

    return await asyncio.to_thread(_op)


async def list_farms(user_id: Optional[str] = None) -> List[FarmProfile]:
    """Retrieve farm profiles, strictly filtered by user_id if provided."""
    def _op():
        with get_db_session() as session:
            stmt = select(_FarmRow)
            if user_id is not None:
                stmt = stmt.where(_FarmRow.user_id == user_id)
            result = session.execute(stmt)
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


# ─────────────────────────────────────────────────────────────────────────────
# DecisionRecord CRUD & Neon Cloud Persistence
# ─────────────────────────────────────────────────────────────────────────────

async def save_decision_to_db(record: Dict[str, Any], user_id: Optional[str] = None) -> None:
    """Persist a DecisionRecord into the Neon PostgreSQL `decisions` table."""
    decision_id = record.get("decision_id")
    if not decision_id:
        return

    effective_user_id = user_id or record.get("user_id")
    if effective_user_id:
        record["user_id"] = effective_user_id

    def _op():
        with get_db_session() as session:
            existing = session.execute(
                select(_DecisionRow).where(_DecisionRow.decision_id == decision_id)
            ).scalars().first()

            field_id = record.get("field_id") or "unknown_field"
            timestamp = record.get("timestamp") or ""
            advisory = record.get("synthesized_advisory")

            if existing:
                existing.field_id = field_id
                existing.timestamp = timestamp
                existing.synthesized_advisory = advisory
                existing.record_payload = record
                if effective_user_id:
                    existing.user_id = effective_user_id
            else:
                row = _DecisionRow(
                    decision_id=decision_id,
                    user_id=effective_user_id,
                    field_id=field_id,
                    timestamp=timestamp,
                    synthesized_advisory=advisory,
                    record_payload=record,
                )
                session.add(row)
            session.commit()

    await asyncio.to_thread(_op)


async def get_decision_from_db(decision_id: str) -> Optional[Dict[str, Any]]:
    """Fetch a DecisionRecord by ID from the Neon PostgreSQL `decisions` table."""
    def _op() -> Optional[Dict[str, Any]]:
        with get_db_session() as session:
            row = session.execute(
                select(_DecisionRow).where(_DecisionRow.decision_id == decision_id)
            ).scalars().first()
            if row:
                payload = dict(row.record_payload)
                payload["decision_id"] = row.decision_id
                payload["user_id"] = row.user_id or payload.get("user_id")
                payload["field_id"] = row.field_id
                payload["timestamp"] = row.timestamp
                if row.synthesized_advisory:
                    payload["synthesized_advisory"] = row.synthesized_advisory
                return payload
            return None

    return await asyncio.to_thread(_op)


async def list_decisions_from_db(field_id: Optional[str] = None, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """List all DecisionRecords from the Neon PostgreSQL `decisions` table, optionally filtered by user_id."""
    def _op() -> List[Dict[str, Any]]:
        with get_db_session() as session:
            stmt = select(_DecisionRow)
            if user_id:
                stmt = stmt.where(_DecisionRow.user_id == user_id)
            if field_id:
                stmt = stmt.where(_DecisionRow.field_id == field_id)
            rows = session.execute(stmt).scalars().all()
            results = []
            for row in rows:
                payload = dict(row.record_payload)
                payload["decision_id"] = row.decision_id
                payload["user_id"] = row.user_id or payload.get("user_id")
                payload["field_id"] = row.field_id
                payload["timestamp"] = row.timestamp
                if row.synthesized_advisory:
                    payload["synthesized_advisory"] = row.synthesized_advisory
                results.append(payload)
            return results

    return await asyncio.to_thread(_op)


# ─────────────────────────────────────────────────────────────────────────────
# Farmer Feedback CRUD & Neon Cloud Persistence
# ─────────────────────────────────────────────────────────────────────────────

async def save_feedback_to_db(feedback: Dict[str, Any], user_id: Optional[str] = None) -> None:
    """Save farmer feedback into the Neon PostgreSQL `feedback` table."""
    feedback_id = feedback.get("id") or str(uuid4())
    effective_user_id = user_id or feedback.get("user_id")

    def _op():
        with get_db_session() as session:
            row = _FeedbackRow(
                id=feedback_id,
                user_id=effective_user_id,
                decision_id=feedback.get("decision_id", ""),
                field_id=feedback.get("field_id"),
                rating=feedback.get("rating", "helpful"),
                note=feedback.get("note"),
                created_at=feedback.get("created_at") or "",
            )
            session.add(row)
            session.commit()

    await asyncio.to_thread(_op)


async def list_feedback_from_db(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """List all farmer feedback rows from the Neon PostgreSQL `feedback` table, optionally filtered by user_id."""
    def _op() -> List[Dict[str, Any]]:
        with get_db_session() as session:
            stmt = select(_FeedbackRow)
            if user_id:
                stmt = stmt.where(_FeedbackRow.user_id == user_id)
            rows = session.execute(stmt).scalars().all()
            return [
                {
                    "id": r.id,
                    "user_id": r.user_id,
                    "decision_id": r.decision_id,
                    "field_id": r.field_id,
                    "rating": r.rating,
                    "note": r.note,
                    "created_at": r.created_at,
                }
                for r in rows
            ]

    return await asyncio.to_thread(_op)


def ensure_neon_tables_and_migrate():
    """
    Creates `decisions` and `feedback` tables in Neon PostgreSQL and
    migrates any existing JSON cached records seamlessly.
    """
    import json
    from pathlib import Path

    try:
        Base.metadata.create_all(engine)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("Table creation check: %s", e)

    # Migrate decisions_cache.json
    cache_file = Path(__file__).resolve().parent.parent / "decisions_cache.json"
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached_data = json.load(f)
            with get_db_session() as session:
                existing_dec_ids = set(
                    session.execute(select(_DecisionRow.decision_id)).scalars().all()
                )
                added = 0
                for dec_id, rec in cached_data.items():
                    if dec_id not in existing_dec_ids and isinstance(rec, dict):
                        row = _DecisionRow(
                            decision_id=dec_id,
                            user_id=rec.get("user_id"),
                            field_id=rec.get("field_id", "default_field"),
                            timestamp=rec.get("timestamp", ""),
                            synthesized_advisory=rec.get("synthesized_advisory"),
                            record_payload=rec,
                        )
                        session.add(row)
                        added += 1
                if added:
                    session.commit()
        except Exception as err:
            import logging
            logging.getLogger(__name__).warning("Decisions migration: %s", err)

    # Migrate feedback_cache.json
    fb_file = Path(__file__).resolve().parent.parent / "feedback_cache.json"
    if fb_file.exists():
        try:
            with open(fb_file, "r", encoding="utf-8") as f:
                fb_data = json.load(f)
            with get_db_session() as session:
                existing_fb_ids = set(
                    session.execute(select(_FeedbackRow.id)).scalars().all()
                )
                added = 0
                for item in fb_data:
                    if isinstance(item, dict):
                        fb_id = item.get("id") or str(uuid4())
                        if fb_id not in existing_fb_ids:
                            row = _FeedbackRow(
                                id=fb_id,
                                user_id=item.get("user_id"),
                                decision_id=item.get("decision_id", ""),
                                field_id=item.get("field_id"),
                                rating=item.get("rating", "helpful"),
                                note=item.get("note"),
                                created_at=item.get("created_at", ""),
                            )
                            session.add(row)
                            added += 1
                if added:
                    session.commit()
        except Exception as err:
            import logging
            logging.getLogger(__name__).warning("Feedback migration: %s", err)

