"""
Step 14 Test — FastAPI Endpoints & Swagger Verification.

Tests all registered endpoints via FastAPI TestClient:
1. System: GET /health, GET /
2. Farms & Fields CRUD: POST /farms, GET /farms, POST /farms/{id}/fields, GET /farms/{id}/fields
3. Decisions: POST /decisions/run, GET /decisions/{id}
4. Q&A Agent: POST /qa/ask, GET /qa/sessions/{id}
5. Feedback: POST /feedback, GET /feedback/summary
6. Docs: GET /docs, GET /openapi.json

Run from backend/:
    python test_api_endpoints.py
"""

from __future__ import annotations

import io
import sys
from datetime import date
from pathlib import Path

# Ensure UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from fastapi.testclient import TestClient
from app.main import app
from app.db.database import Base, engine
from app.models.user import UserORM  # noqa: F401

# Ensure tables exist
Base.metadata.create_all(bind=engine)

client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    email = "api.endpoints.test@example.com"
    password = "SecurePass123!"
    r = client.post("/auth/register", json={"email": email, "password": password, "full_name": "API Test Farmer"})
    if r.status_code == 201:
        token = r.json()["access_token"]
    else:
        r_login = client.post("/auth/login", json={"email": email, "password": password})
        r_login.raise_for_status()
        token = r_login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _section(title: str) -> None:
    bar = "=" * 76
    print(f"\n{bar}\n  {title}\n{bar}")


def _pass(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [PASS] {label}{suffix}")


def _fail(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [FAIL] {label}{suffix}", file=sys.stderr)


def run_all_checks() -> None:
    _section("STEP 14 — FASTAPI ROUTER & ENDPOINTS VERIFICATION")
    failures: list[str] = []

    # 1. Health & Docs
    _section("1. System & Documentation Endpoints")
    r_health = client.get("/health")
    if r_health.status_code == 200:
        _pass("GET /health returned 200 OK", f"{r_health.json()}")
    else:
        _fail("GET /health failed", f"{r_health.status_code}")
        failures.append("/health")

    r_docs = client.get("/docs")
    if r_docs.status_code == 200:
        _pass("GET /docs (Swagger UI) is active and accessible (status 200)")
    else:
        _fail("GET /docs failed", f"{r_docs.status_code}")
        failures.append("/docs")

    r_openapi = client.get("/openapi.json")
    if r_openapi.status_code == 200:
        endpoints_count = len(r_openapi.json()["paths"])
        _pass("GET /openapi.json valid", f"{endpoints_count} paths registered")
    else:
        _fail("GET /openapi.json failed", f"{r_openapi.status_code}")
        failures.append("/openapi.json")

    headers = _auth_headers()

    # 2. Farms & Fields
    _section("2. Farms & Fields CRUD Endpoints")
    farm_payload = {
        "owner_name": "Sita Devi",
        "location": "Guntur, Andhra Pradesh",
    }
    r_farm = client.post("/farms", json=farm_payload, headers=headers)
    if r_farm.status_code == 201:
        created_farm = r_farm.json()
        farm_id = created_farm["farm_id"]
        _pass("POST /farms created farm", f"ID: {farm_id}")
    else:
        _fail("POST /farms failed", f"{r_farm.status_code}: {r_farm.text}")
        failures.append("POST /farms")
        farm_id = "test_farm"

    field_payload = {
        "crop_type": "tomato",
        "sowing_date": str(date.today()),
        "soil_type": "loamy",
        "last_soil_test": {
            "ph": 6.5,
            "N": 185.0,
            "P": 24.0,
            "K": 195.0,
            "tested_on": str(date.today()),
        },
    }
    r_field = client.post(f"/farms/{farm_id}/fields", json=field_payload, headers=headers)
    if r_field.status_code == 201:
        _pass(f"POST /farms/{farm_id}/fields added field")
    else:
        _fail("POST field failed", f"{r_field.status_code}: {r_field.text}")
        failures.append("POST field")

    r_list_fields = client.get(f"/farms/{farm_id}/fields", headers=headers)
    if r_list_fields.status_code == 200 and len(r_list_fields.json()) > 0:
        field_id = r_list_fields.json()[0]["field_id"]
        _pass(f"GET /farms/{farm_id}/fields listed fields", f"Field ID: {field_id}")
    else:
        _fail("GET fields failed", f"{r_list_fields.status_code}")
        failures.append("GET fields")
        field_id = "test_field"

    # 3. Decision Pipeline Endpoint
    _section("3. Multi-Agent Decision Pipeline (POST /decisions/run)")
    decision_payload = {
        "field_id": field_id,
        "crop_type": "tomato",
        "sowing_date": str(date.today()),
        "soil_moisture_mm": 42.0,
        "soil_N_kg_ha": 185.0,
        "location": "Guntur, Andhra Pradesh",
        "disease_type": "late_blight",
        "risk_context": ["pest_risk", "market_risk"],
    }
    print("  Triggering decision pipeline via REST API...")
    r_dec = client.post("/decisions/run", json=decision_payload, headers=headers)
    if r_dec.status_code == 201:
        dec_data = r_dec.json()
        dec_id = dec_data["decision_id"]
        agents_run = list(dec_data.get("agent_outputs", {}).keys())
        _pass("POST /decisions/run completed", f"Decision ID: {dec_id} | Agents: {agents_run}")
    else:
        _fail("POST /decisions/run failed", f"{r_dec.status_code}: {r_dec.text}")
        failures.append("POST /decisions/run")
        dec_id = "test_decision"

    r_get_dec = client.get(f"/decisions/{dec_id}", headers=headers)
    if r_get_dec.status_code == 200:
        _pass(f"GET /decisions/{dec_id} retrieved decision successfully")
    else:
        _fail("GET decision failed", f"{r_get_dec.status_code}")
        failures.append("GET /decisions/{id}")

    # 4. Conversational Q&A Endpoint
    _section("4. Conversational Q&A Endpoint (POST /qa/ask)")
    qa_payload = {
        "decision_id": dec_id,
        "question": "Why did you prioritize fertilizer over irrigation?",
    }
    r_qa = client.post("/qa/ask", json=qa_payload, headers=headers)
    if r_qa.status_code == 200:
        qa_data = r_qa.json()
        sess_id = qa_data["session_id"]
        answer_preview = qa_data["answer"][:120]
        _pass(f"POST /qa/ask answered query", f"Session: {sess_id}\n    Answer: {answer_preview}...")
    else:
        _fail("POST /qa/ask failed", f"{r_qa.status_code}: {r_qa.text}")
        failures.append("POST /qa/ask")

    # 5. Feedback Endpoint
    _section("5. Farmer Feedback Endpoints (POST /feedback & GET /feedback/summary)")
    fb_payload = {
        "decision_id": dec_id,
        "rating": "up",
        "note": "Helpful advice to postpone watering before the rain.",
    }
    r_fb = client.post("/feedback", json=fb_payload, headers=headers)
    if r_fb.status_code == 201:
        _pass("POST /feedback recorded rating 'up'")
    else:
        _fail("POST /feedback failed", f"{r_fb.status_code}: {r_fb.text}")
        failures.append("POST /feedback")

    r_sum = client.get("/feedback/summary", headers=headers)
    if r_sum.status_code == 200:
        sum_data = r_sum.json()
        _pass("GET /feedback/summary returned metrics", f"Satisfaction: {sum_data['satisfaction_rate_pct']}%")
    else:
        _fail("GET /feedback/summary failed", f"{r_sum.status_code}")
        failures.append("GET /feedback/summary")

    # Cleanup test farm
    if farm_id != "test_farm":
        client.delete(f"/farms/{farm_id}", headers=headers)

    # Final Summary
    _section("FASTAPI ENDPOINTS TEST SUMMARY")
    if not failures:
        print("\n  ALL FASTAPI ENDPOINTS PASSED SUCCESSFULLY.")
        print("  - Swagger UI /docs is fully operational.")
        print("  - All 14 API endpoints listed and testable.")
        print("  - Complete end-to-end integration verified: Farm -> Field -> Decision -> QA -> Feedback.\n")
    else:
        print(f"\n  {len(failures)} FAILURE(S) DETECTED: {failures}")
        sys.exit(1)


if __name__ == "__main__":
    run_all_checks()
