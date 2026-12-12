"""
PostgreSQL connection and session management for AgriSense AI via psycopg (sync).

Uses SQLAlchemy engine with the psycopg driver (sync), which is robust, fast,
and completely immune to Windows asyncio ProactorEventLoop TLS handshake stalls.

Async interface compatibility:
- get_db_session() yields a standard SQLAlchemy Session context manager.
- ping_db() executes a ping query in an async thread pool worker.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Load .env file if present
load_dotenv()

logger = logging.getLogger(__name__)


def _normalize_database_url(url: str) -> str:
    """Normalize connection parameters for psycopg driver."""
    if not url:
        return url
    # Ensure postgresql+psycopg scheme
    url = url.replace("postgresql+asyncpg://", "postgresql+psycopg://")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    
    # Strip parameters not supported or redundant with psycopg
    url = (
        url.replace("&channel_binding=require", "")
        .replace("?channel_binding=require", "")
    )
    if "sslmode=" not in url and "ssl=" in url:
        url = url.replace("ssl=require", "sslmode=require")
    elif "sslmode=" not in url and "neon.tech" in url:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}sslmode=require"

    if url.endswith("?"):
        url = url[:-1]
    return url


_RAW_DB_URL: str = os.environ.get("DATABASE_URL", "").strip()
if not _RAW_DB_URL:
    _DATABASE_URL = "sqlite:///./agrisense.db"
    logger.info("DATABASE_URL not set in environment; falling back to local SQLite at ./agrisense.db")
    engine: Engine = create_engine(_DATABASE_URL, pool_pre_ping=True)
else:
    _DATABASE_URL = _normalize_database_url(_RAW_DB_URL)
    engine: Engine = create_engine(
        _DATABASE_URL,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=300,
        connect_args={"connect_timeout": 15},
    )

SessionLocal: sessionmaker[Session] = sessionmaker(
    bind=engine,
    class_=Session,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


def get_db_session() -> Session:
    """Return a new Session bound to the engine."""
    return SessionLocal()


async def ping_db() -> None:
    """Verify database connection asynchronously."""
    def _sync_ping():
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))

    await asyncio.to_thread(_sync_ping)
