"""
End-to-end database layer test for AgriSense AI.

Tests the full CRUD cycle for FarmProfile and FieldProfile:
  1. Connect to PostgreSQL (Supabase) and verify the connection (ping).
  2. Create one FarmProfile and save it.
  3. Create one FieldProfile and add it to the farm.
  4. Read the farm back from PostgreSQL.
  5. Read the specific field back from PostgreSQL.
  6. Print retrieved data clearly.
  7. Clean up the test rows.

Run from the backend/ directory:
    python test_db.py

Requires a real .env file containing DATABASE_URL (postgresql+asyncpg://...).
"""

import asyncio
import json
from datetime import date, datetime, timezone

from app.db.database import ping_db
from app.db.repository import (
    add_field,
    create_farm,
    delete_farm,
    get_farm,
    get_field,
)
from app.models.farm import FarmProfile
from app.models.field import FieldProfile, SoilTest


def _section(title: str) -> None:
    print(f"\n{'-' * 60}")
    print(f"  {title}")
    print(f"{'-' * 60}")


def _pretty(obj) -> None:
    """Print a Pydantic model as indented JSON."""
    print(json.dumps(obj.model_dump(mode="json"), indent=2, default=str))


async def run_test() -> None:
    # ── 1. Verify connection ──────────────────────────────────────────────────
    _section("Step 1 — Verify PostgreSQL connection (Supabase)")
    await ping_db()
    print("✅  PostgreSQL ping successful.")

    # ── 2. Build a FarmProfile ────────────────────────────────────────────────
    _section("Step 2 — Create FarmProfile")
    farm = FarmProfile(
        owner_name="Ravi Kumar",
        location="Guntur, Andhra Pradesh",
    )
    print(f"   farm_id  : {farm.farm_id}")
    print(f"   owner    : {farm.owner_name}")
    print(f"   location : {farm.location}")

    # ── 3. Save farm to PostgreSQL ────────────────────────────────────────────
    _section("Step 3 — Save FarmProfile to PostgreSQL")
    saved_farm = await create_farm(farm)
    print(f"✅  Inserted farm with farm_id = {saved_farm.farm_id}")

    # ── 4. Build a FieldProfile ───────────────────────────────────────────────
    _section("Step 4 — Create FieldProfile")
    field = FieldProfile(
        crop_type="wheat",
        sowing_date=date(2026, 11, 15),
        soil_type="loamy",
        last_soil_test=SoilTest(
            ph=6.8,
            N=180.0,
            P=22.5,
            K=140.0,
            tested_on=date(2026, 8, 1),
        ),
    )
    print(f"   field_id   : {field.field_id}")
    print(f"   crop_type  : {field.crop_type}")
    print(f"   sowing_date: {field.sowing_date}")
    print(f"   soil_type  : {field.soil_type}")
    print(f"   soil pH    : {field.last_soil_test.ph}")

    # ── 5. Add field to farm in PostgreSQL ───────────────────────────────────
    _section("Step 5 — Add FieldProfile to farm in PostgreSQL")
    updated_farm = await add_field(farm.farm_id, field)
    if updated_farm is None:
        raise RuntimeError("add_field returned None — farm not found in DB.")
    print(f"✅  Field added. Farm now has {len(updated_farm.fields)} field(s).")

    # ── 6. Read the farm back ─────────────────────────────────────────────────
    _section("Step 6 — Read FarmProfile back from PostgreSQL")
    retrieved_farm = await get_farm(farm.farm_id)
    if retrieved_farm is None:
        raise RuntimeError("get_farm returned None — row not found.")
    print("✅  Retrieved FarmProfile:")
    _pretty(retrieved_farm)

    # ── 7. Read the specific field back ───────────────────────────────────────
    _section("Step 7 — Read FieldProfile back from PostgreSQL")
    retrieved_field = await get_field(farm.farm_id, field.field_id)
    if retrieved_field is None:
        raise RuntimeError("get_field returned None — field not found.")
    print("✅  Retrieved FieldProfile:")
    _pretty(retrieved_field)

    # ── 8. Confirm data integrity ─────────────────────────────────────────────
    _section("Step 8 — Confirm data integrity")
    assert retrieved_farm.farm_id == farm.farm_id, "farm_id mismatch"
    assert retrieved_farm.owner_name == farm.owner_name, "owner_name mismatch"
    assert retrieved_field.field_id == field.field_id, "field_id mismatch"
    assert retrieved_field.crop_type == field.crop_type, "crop_type mismatch"
    assert retrieved_field.last_soil_test.ph == field.last_soil_test.ph, "ph mismatch"
    print("✅  All assertions passed — data round-trips correctly.")

    # ── 9. Cleanup ────────────────────────────────────────────────────────────
    _section("Step 9 — Clean up test document")
    deleted = await delete_farm(farm.farm_id)
    print(f"✅  Farm deleted: {deleted}")

    _section("ALL STEPS PASSED ✅")


if __name__ == "__main__":
    asyncio.run(run_test())
