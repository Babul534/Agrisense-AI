"""
E2E Integration Test against Deployed AgriSense AI Backend on Render.

Usage:
    python test_deployed_e2e.py --url https://<your-render-service>.onrender.com
    OR
    set DEPLOYED_URL=https://<your-render-service>.onrender.com
    python test_deployed_e2e.py
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
from datetime import date

import httpx

# Ensure UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


def _banner(title: str) -> None:
    sep = "=" * 80
    print(f"\n{sep}\n  {title}\n{sep}")


def run_deployed_test(base_url: str) -> None:
    base_url = base_url.rstrip("/")
    _banner(f"AGRISENSE AI — DEPLOYED BACKEND E2E TEST: {base_url}")

    with httpx.Client(base_url=base_url, timeout=180.0) as client:
        # ── Health & Docs Check ───────────────────────────────────────────────
        _banner("HEALTH & SWAGGER DOCS CHECK")
        r_docs = client.get("/docs")
        print(f"GET /docs -> status {r_docs.status_code}")
        assert r_docs.status_code == 200, f"/docs failed: {r_docs.status_code}"
        print("PASS: Swagger UI is live and responding.")

        # ── 1. Create and Fetch Farm ──────────────────────────────────────────
        _banner("STEP 1: CREATE & FETCH FARM (POST & GET /farms)")
        farm_payload = {
            "owner_name": "Ramesh Patel",
            "location": "Guntur District, Andhra Pradesh",
        }
        print("Sending POST /farms payload:")
        print(json.dumps(farm_payload, indent=2))
        r_create_farm = client.post("/farms", json=farm_payload)
        assert r_create_farm.status_code == 201, f"POST /farms failed: {r_create_farm.text}"
        created_farm = r_create_farm.json()
        farm_id = created_farm["farm_id"]
        print(f"\nCreated Farm (status {r_create_farm.status_code}):")
        print(json.dumps(created_farm, indent=2))

        print(f"\nSending GET /farms/{farm_id}...")
        r_get_farm = client.get(f"/farms/{farm_id}")
        assert r_get_farm.status_code == 200, f"GET /farms/{farm_id} failed: {r_get_farm.text}"
        fetched_farm = r_get_farm.json()
        print("Actual Returned Farm Data from Live Service:")
        print(json.dumps(fetched_farm, indent=2))

        # ── 2. Create and Fetch Field ─────────────────────────────────────────
        _banner("STEP 2: CREATE & FETCH FIELD (POST & GET /farms/{id}/fields)")
        field_payload = {
            "crop_type": "tomato",
            "sowing_date": str(date.today()),
            "soil_type": "clay_loam",
            "last_soil_test": {
                "ph": 6.8,
                "N": 195.0,
                "P": 28.0,
                "K": 210.0,
                "tested_on": str(date.today()),
            },
        }
        print(f"Sending POST /farms/{farm_id}/fields payload:")
        print(json.dumps(field_payload, indent=2))
        r_create_field = client.post(f"/farms/{farm_id}/fields", json=field_payload)
        assert r_create_field.status_code == 201, f"POST field failed: {r_create_field.text}"
        created_field_resp = r_create_field.json()
        if created_field_resp.get("fields"):
            field_id = created_field_resp["fields"][0]["field_id"]
        else:
            r_fields_list = client.get(f"/farms/{farm_id}/fields")
            field_id = r_fields_list.json()[0]["field_id"]
        print(f"\nCreated Field (status {r_create_field.status_code}): Field ID = {field_id}")

        print(f"\nSending GET /farms/{farm_id}/fields/{field_id}...")
        r_get_field = client.get(f"/farms/{farm_id}/fields/{field_id}")
        assert r_get_field.status_code == 200, f"GET field failed: {r_get_field.text}"
        fetched_field = r_get_field.json()
        print("Actual Returned Field Data from Live Service:")
        print(json.dumps(fetched_field, indent=2))

        # ── 3. Run and Fetch Decision Record ──────────────────────────────────
        _banner("STEP 3: RUN & FETCH DECISION RECORD (POST & GET /decisions)")
        decision_payload = {
            "field_id": field_id,
            "crop_type": "tomato",
            "sowing_date": str(date.today()),
            "soil_moisture_mm": 44.0,
            "soil_N_kg_ha": 195.0,
            "location": "Guntur, Andhra Pradesh",
            "disease_type": "late_blight",
            "risk_context": ["pest_risk", "market_risk"],
            "yield_kg_per_ha": 25000.0,
            "price_rs_per_kg": 14.0,
        }
        print("Sending POST /decisions/run payload:")
        print(json.dumps(decision_payload, indent=2))
        print("\nExecuting live multi-agent pipeline on Render...")
        r_dec = client.post("/decisions/run", json=decision_payload)
        assert r_dec.status_code == 201, f"POST /decisions/run failed: {r_dec.text}"
        created_decision = r_dec.json()
        dec_id = created_decision["decision_id"]
        print(f"\nDecision Pipeline Completed (status {r_dec.status_code}): Decision ID = {dec_id}")

        print(f"\nSending GET /decisions/{dec_id}...")
        r_get_dec = client.get(f"/decisions/{dec_id}")
        assert r_get_dec.status_code == 200, f"GET /decisions/{dec_id} failed: {r_get_dec.text}"
        fetched_decision = r_get_dec.json()
        summary_preview = {
            "decision_id": fetched_decision.get("decision_id"),
            "field_id": fetched_decision.get("field_id"),
            "timestamp": fetched_decision.get("timestamp"),
            "recommendations_count": len(fetched_decision.get("recommendations", [])),
            "recommendations": fetched_decision.get("recommendations", []),
            "synthesized_advisory": (fetched_decision.get("synthesized_advisory") or "")[:300] + "...",
        }
        print("Actual Returned Decision Record:")
        print(json.dumps(summary_preview, indent=2))

        # ── 4. Submit and Fetch Feedback ──────────────────────────────────────
        _banner("STEP 4: SUBMIT & FETCH FEEDBACK (POST & GET /feedback)")
        feedback_payload = {
            "decision_id": dec_id,
            "rating": "up",
            "note": "Decision verified against live Render deployment.",
        }
        print("Sending POST /feedback payload:")
        print(json.dumps(feedback_payload, indent=2))
        r_fb = client.post("/feedback", json=feedback_payload)
        assert r_fb.status_code == 201, f"POST /feedback failed: {r_fb.text}"
        submitted_fb = r_fb.json()
        print(f"\nSubmitted Feedback (status {r_fb.status_code}):")
        print(json.dumps(submitted_fb, indent=2))

        print("\nSending GET /feedback/summary...")
        r_summary = client.get("/feedback/summary")
        assert r_summary.status_code == 200, f"GET /feedback/summary failed: {r_summary.text}"
        fetched_summary = r_summary.json()
        print("Actual Returned Feedback Summary Data:")
        print(json.dumps(fetched_summary, indent=2))

        _banner("DEPLOYED BACKEND E2E VERIFICATION COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test deployed AgriSense backend")
    parser.add_argument("--url", default=os.environ.get("DEPLOYED_URL", "http://127.0.0.1:8000"))
    args = parser.parse_args()
    run_deployed_test(args.url)
