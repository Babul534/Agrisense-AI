"""
app/routers/auth.py

Authentication endpoints:
  POST /auth/register  — Create a new farmer account, return JWT
  POST /auth/login     — Verify credentials, return JWT
"""

from __future__ import annotations

import logging
import uuid
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.core.auth import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.database import get_db_session
from app.models.user import AuthResponse, LoginRequest, RegisterRequest, UserORM

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── Register ──────────────────────────────────────────────────────────────────


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new farmer account",
)
def register(payload: RegisterRequest) -> AuthResponse:
    """
    Create a new user account.

    - **email**: must be unique across all accounts
    - **password**: minimum 6 characters, stored as bcrypt hash
    - **full_name**: optional display name shown in the app header
    """
    with get_db_session() as db:
        # Check email uniqueness manually first for a clear error message
        existing = db.query(UserORM).filter(UserORM.email == payload.email).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An account with email '{payload.email}' already exists.",
            )

        user = UserORM(
            id=str(uuid.uuid4()),
            email=payload.email,
            hashed_password=hash_password(payload.password),
            full_name=payload.full_name or "",
        )

        try:
            db.add(user)
            db.commit()
            db.refresh(user)
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An account with email '{payload.email}' already exists.",
            )

    logger.info("New user registered: %s", payload.email)
    token = create_access_token({"sub": user.id, "email": user.email})
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
    )


# ── Login ─────────────────────────────────────────────────────────────────────


@router.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Login with email and password",
)
def login(payload: LoginRequest) -> AuthResponse:
    """
    Authenticate with email + password.

    Returns a JWT access token on success. Token is valid for 7 days by default.
    """
    with get_db_session() as db:
        user = db.query(UserORM).filter(UserORM.email == payload.email).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    logger.info("User logged in: %s", payload.email)
    token = create_access_token({"sub": user.id, "email": user.email})
    return AuthResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
    )


# ── Verify token / Current User ─────────────────────────────────────────────


@router.get(
    "/me",
    status_code=status.HTTP_200_OK,
    summary="Verify token and return current user info",
)
def get_me(current_user: UserORM = Depends(get_current_user)) -> Dict[str, str]:
    """
    Validate the caller's Bearer token and return profile details.
    """
    return {
        "user_id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name or "",
    }
