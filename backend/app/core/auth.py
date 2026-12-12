"""
app/core/auth.py

FastAPI dependency for authenticating callers via Bearer JWT.
Enforces multi-tenancy and data isolation across all AgriSense endpoints.
"""

from __future__ import annotations

from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_access_token
from app.db.database import get_db_session
from app.models.user import UserORM

# Use auto_error=False so we can provide friendly, custom error messages
security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> UserORM:
    """
    Validate the incoming Bearer JWT and return the authenticated UserORM record.
    Raises HTTP 401 if missing, invalid, or expired.
    """
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token: missing user ID subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    with get_db_session() as session:
        user = session.query(UserORM).filter(UserORM.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account not found or has been revoked.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        # Detached instance for thread-safe read access
        return UserORM(
            id=user.id,
            email=user.email,
            hashed_password=user.hashed_password,
            full_name=user.full_name,
            created_at=user.created_at,
        )
