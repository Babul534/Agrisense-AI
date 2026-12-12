"""
FastAPI application entrypoint for AgriSense AI — Section 10.

Initialises the FastAPI app, registers all domain routers (farms, fields, decisions,
qa, feedback), configures CORS, and exposes Swagger UI at /docs.
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Dict

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware

from app.db.database import Base, engine
from app.db.repository import ensure_neon_tables_and_migrate
from app.models.user import UserORM  # noqa: F401 — ensures table is registered with Base
from app.routers.auth import router as auth_router
from app.routers.decisions import router as decisions_router
from app.routers.farms import router as farms_router
from app.routers.feedback import router as feedback_router
from app.routers.fields import router as fields_router
from app.routers.qa import router as qa_router
from app.routers.translate import router as translate_router

# Configure root logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("agrisense")


from app.db.database import ping_db

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and shutdown lifecycle handler."""
    logger.info("Starting AgriSense AI Decision Gateway...")
    # Ensure all tables (including users) exist — safe to call repeatedly
    try:
        Base.metadata.create_all(bind=engine)
        ensure_neon_tables_and_migrate()
        logger.info("Database tables verified/created and Neon persistence synced.")
    except Exception as exc:
        logger.warning("Table creation notice: %s", exc)
    try:
        await ping_db()
        logger.info("Database connectivity verified successfully.")
    except Exception as exc:
        logger.warning("Database startup notice: %s", exc)

    yield


    logger.info("Shutting down AgriSense AI Decision Gateway...")
    engine.dispose()


app = FastAPI(
    title="AgriSense AI Decision Gateway",
    description=(
        "Autonomous multi-agent precision agriculture decision support system.\n\n"
        "Features:\n"
        "- **Farms & Fields**: Relational field and farm profile management.\n"
        "- **Multimodal Decisions**: Orchestrates Vision, Soil & Crop Health, Risk & Yield Impact, "
        "and Market & Economic Advisory reasoning agents via LangGraph.\n"
        "- **Conflict Arbitration**: Formal priority tiers resolving contradictory signals (Section 8).\n"
        "- **Conversational Q&A**: RAG over decision traces explaining agronomic decisions (Section 4.7).\n"
        "- **Farmer Feedback**: Captures validation ratings and notes (Section 4.8)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS configuration for frontend clients (supports any local dev port 5173, 5174, etc.)
_DEFAULT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
_extra_origins_env = os.environ.get("ALLOWED_ORIGINS", "")
_allowed_origins = _DEFAULT_ORIGINS + [
    origin.strip() for origin in _extra_origins_env.split(",") if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register domain routers
app.include_router(auth_router)
app.include_router(farms_router)
app.include_router(fields_router)
app.include_router(decisions_router)
app.include_router(qa_router)
app.include_router(feedback_router)
app.include_router(translate_router)


@app.get(
    "/health",
    tags=["System"],
    summary="Service health check",
    status_code=status.HTTP_200_OK,
)
async def health_check() -> Dict[str, str]:
    """Returns service availability and documentation links."""
    return {
        "status": "healthy",
        "service": "AgriSense AI Decision Gateway",
        "version": "1.0.0",
        "docs_url": "/docs",
    }


@app.get(
    "/",
    tags=["System"],
    summary="Root gateway redirect",
    status_code=status.HTTP_200_OK,
)
async def root_info() -> Dict[str, str]:
    """Welcome message and pointer to OpenAPI documentation."""
    return {
        "message": "Welcome to AgriSense AI API Gateway. Explore interactive documentation at /docs",
        "docs": "/docs",
        "health": "/health",
    }
