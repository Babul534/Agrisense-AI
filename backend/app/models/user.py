"""
app/models/user.py

SQLAlchemy ORM table for registered users + Pydantic request/response schemas.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, String
from sqlalchemy.dialects.sqlite import TEXT as SQLITE_TEXT

from app.db.database import Base

# ── ORM Model ─────────────────────────────────────────────────────────────────


class UserORM(Base):
    """Persisted user record — stored in the `users` table."""

    __tablename__ = "users"

    id: str = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        index=True,
    )
    email: str = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password: str = Column(SQLITE_TEXT, nullable=False)
    full_name: str = Column(String(255), nullable=True, default="")
    created_at: datetime = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


# ── Pydantic Schemas ──────────────────────────────────────────────────────────

from pydantic import BaseModel, EmailStr, Field  # noqa: E402


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, description="Minimum 6 characters")
    full_name: str = Field(default="", description="Farmer's display name")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    full_name: str
