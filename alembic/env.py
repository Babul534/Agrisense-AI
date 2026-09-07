"""
Alembic migration environment for AgriSense AI.

Configured for SQLAlchemy's async engine (asyncpg driver) connecting to
Supabase PostgreSQL.  DATABASE_URL is read from the project's .env file so
that no credentials are ever stored in alembic.ini or version control.

Auto-generate support is enabled via `target_metadata = Base.metadata`.
This works because importing `app.db.repository` registers the ORM table
classes (_FarmRow, _FieldRow) with Base.metadata before Alembic inspects it.
"""

import asyncio
import os
from logging.config import fileConfig

from dotenv import load_dotenv
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Load .env so DATABASE_URL is available
load_dotenv()

# Alembic Config object
config = context.config

# Set up Python logging from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── Inject DATABASE_URL from environment ──────────────────────────────────────
# This overrides the blank `sqlalchemy.url =` in alembic.ini at runtime.
_raw_db_url = os.environ.get("DATABASE_URL", "")
_db_url = (
    _raw_db_url.replace("sslmode=require", "ssl=require")
    .replace("&channel_binding=require", "")
    .replace("?channel_binding=require", "?")
)
if _db_url.endswith("?"):
    _db_url = _db_url[:-1]
config.set_main_option("sqlalchemy.url", _db_url)

# ── Import ORM models so Base.metadata is populated ──────────────────────────
# The import of repository.py causes _FarmRow and _FieldRow to be registered
# with Base.metadata, enabling Alembic's --autogenerate to detect them.
from app.db.database import Base          # noqa: E402  (must be after load_dotenv)
import app.db.repository                  # noqa: E402, F401  (side-effect: registers ORM classes)

target_metadata = Base.metadata


# ─────────────────────────────────────────────────────────────────────────────
# Offline mode (generates SQL without a live DB connection)
# ─────────────────────────────────────────────────────────────────────────────

def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    Emits SQL to stdout rather than executing it, which is useful for
    reviewing migrations before applying them.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


# ─────────────────────────────────────────────────────────────────────────────
# Online mode (executes migrations against the live DB)
# ─────────────────────────────────────────────────────────────────────────────

def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations inside an async context."""
    connect_args = {}
    if "asyncpg" in _db_url:
        connect_args["statement_cache_size"] = 0

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using the async engine."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
