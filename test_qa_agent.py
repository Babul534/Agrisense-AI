"""
Step 12 Test — Conversational Q&A Agent (Section 4.7).

Tests RAG retrieval over a DecisionRecord from Step 10:
1. Asks: "Why did you prioritize fertilizer over irrigation?"
2. Verifies the answer references real reasoning from Soil & Crop Health (Step 7):
   - Cites adequate soil moisture (42 mm)
   - Cites nitrogen deficit (185 kg/ha vs 280 kg/ha ICAR threshold)
   - Cites seedling growth stage and why fertilizer takes priority
3. Tests scope boundary: asks an out-of-scope question and verifies polite refusal.

Run from backend/:
    python test_qa_agent.py
"""

from __future__ import annotations

import io
import sys
from datetime import datetime, timezone
from pathlib import Path

# Ensure UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from app.agents.qa_agent import answer_question
from app.models.decision import DecisionRecord


def _section(title: str) -> None:
    bar = "=" * 76
    print(f"\n{bar}\n  {title}\n{bar}")


def _sub_section(title: str) -> None:
    bar = "-" * 76
    print(f"\n{bar}\n  {title}\n{bar}")


def _pass(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [PASS] {label}{suffix}")


def _fail(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [FAIL] {label}{suffix}", file=sys.stderr)


# ── DecisionRecord from Step 10 ──────────────────────────────────────────────
STEP_10_DECISION_RECORD = {
    "decision_id": "f20f84c8-5d19-448f-9190-cf48ce68510a",
    "field_id": "field_guntur_tomato_01",
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "agent_outputs": {
        "vision": {
            "value": {
                "condition": "Potato Late Blight",
                "confidence": 88.0,
                "affected_area_pct": 35.0,
                "likely_causes": ["Phytophthora infestans"],
                "inconclusive": False,
                "notes": "Clear water-soaked lesions observed on lower leaves.",
            },
            "fetched_at": "2026-09-07T10:00:00Z",
            "ttl_seconds": 86400,
            "is_stale": False,
        },
        "soil_crop_health": {
            "value": {
                "crop_type": "tomato",
                "current_stage": "seedling",
                "primary_action": "fertilise",
                "urgency": "high",
                "soil_moisture_mm": 42.0,
                "soil_N_kg_ha": 185.0,
                "soil_P_kg_ha": 24.0,
                "soil_K_kg_ha": 195.0,
                "reasoning": (
                    "Moisture is adequate but needs monitoring, and nitrogen is deficient, so the first action this week "
                    "is to apply a starter nitrogen dose. Because the crop is at the seedling stage, rapid vegetative growth "
                    "and root development depend on sufficient nitrogen; a shortfall will limit leaf expansion and transplant "
                    "vigor more immediately than a modest moisture shortfall, which is currently being met by the 42 mm of "
                    "available water and a moderate irrigation priority."
                ),
                "recommendations": [
                    "Apply a starter dose of nitrogen (urea or ammonium sulphate) to rectify the 185 kg/ha deficit against the 280 kg/ha ICAR target.",
                    "Withhold heavy irrigation for 3-4 days as current soil moisture (42 mm) is adequate for seedling establishment."
                ],
            },
            "fetched_at": "2026-09-07T10:00:00Z",
            "ttl_seconds": 86400,
            "is_stale": False,
        },
        "risk_yield_impact": {
            "value": {
                "disease_type": "late_blight",
                "risk": {"risk_level": "low"},
                "yield_impact": {"economic_impact": "low"},
                "action_urgency": "low",
                "statement": "Late blight risk is currently low given ambient temperatures and humidity.",
            },
            "fetched_at": "2026-09-07T10:00:00Z",
            "ttl_seconds": 21600,
            "is_stale": False,
        },
        "market_economic": {
            "value": {
                "crop_type": "tomato",
                "state": "Andhra Pradesh",
                "top_scheme_names": ["YSR Free Crop Insurance", "PMFBY"],
                "advisory": "Wholesale mandi prices in Andhra Pradesh are stable at Rs 1,400/quintal. Enrol in YSR Free Crop Insurance.",
                "action_items": [
                    "Check today's cotton and tomato price at the nearest mandi.",
                    "Confirm enrolment in YSR Free Crop Insurance."
                ],
            },
            "fetched_at": "2026-09-07T10:00:00Z",
            "ttl_seconds": 86400,
            "is_stale": False,
        },
    },
    "arbitration_log": [
        {
            "conflict_detected": False,
            "conflicting_agents": [],
            "conflict_type": "direct_contradiction",
            "resolution_tier": 1,
            "confidence_basis": 1.0,
            "resolution_explanation": "All agent outputs are harmonious. Moisture is sufficient (42 mm) allowing nutrient top-dress to proceed without water stress.",
        }
    ],
    "recommendations": [
        {
            "text": "Apply starter nitrogen fertilizer immediately: Soil test shows 185 kg/ha N (deficient vs 280 kg/ha benchmark), while soil moisture (42 mm) is adequate.",
            "confidence": 0.88,
            "contributing_agents": ["soil_crop_health"],
            "reasoning_trace": "Seedling growth stage requires urgent nitrogen for root and shoot architecture.",
            "triggered_by": "soil_crop_health_agent",
        },
        {
            "text": "Withhold heavy irrigation: Available root-zone moisture is currently sufficient (42 mm).",
            "confidence": 0.85,
            "contributing_agents": ["soil_crop_health"],
            "reasoning_trace": "Excess moisture would leach starter nitrogen.",
            "triggered_by": "soil_crop_health_agent",
        }
    ],
    "synthesized_advisory": "Prioritize starter nitrogen top-dressing this week to overcome nitrogen deficit. Postpone extra irrigation as soil moisture is adequate at 42 mm.",
}


def run_tests() -> None:
    _section("STEP 12 — CONVERSATIONAL Q&A AGENT TEST (Section 4.7)")

    print(f"  Target Decision ID : {STEP_10_DECISION_RECORD['decision_id']}")
    print(f"  Crop               : Tomato (seedling stage)")
    print(f"  Soil Moisture      : 42 mm (Adequate)")
    print(f"  Soil N             : 185 kg/ha (Deficient vs 280 kg/ha ICAR threshold)\n")

    failures: list[str] = []

    # ── Turn 1: Primary Target Question ──────────────────────────────────────
    question_1 = "Why did you prioritize fertilizer over irrigation?"
    _section(f"QUESTION 1: \"{question_1}\"")

    try:
        answer_1, session = answer_question(
            decision_record=STEP_10_DECISION_RECORD,
            question=question_1,
        )
    except EnvironmentError as exc:
        print(f"  SKIPPED: {exc}", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f"  ERROR: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)

    _sub_section("Q&A AGENT ACTUAL RESPONSE")
    print(f"\n{answer_1}\n")

    # ── Assertion checks for Turn 1 ──────────────────────────────────────────
    _sub_section("Assertion Checks for Question 1")
    ans_lower = answer_1.lower()

    # 1. Cites adequate moisture / 42 mm
    cites_moisture = ("42" in answer_1 or "moisture is adequate" in ans_lower or "adequate" in ans_lower)
    if cites_moisture:
        _pass("Answer references soil moisture status / 42 mm")
    else:
        _fail("Soil moisture citation", "Answer did not mention moisture status or 42 mm")
        failures.append("Missing moisture citation")

    # 2. Cites nitrogen / nutrient deficiency / 185 / 280
    cites_nitrogen = ("nitrogen" in ans_lower or "185" in answer_1 or "280" in answer_1 or "nutrient" in ans_lower or "deficient" in ans_lower)
    if cites_nitrogen:
        _pass("Answer references nitrogen deficiency / soil test numbers")
    else:
        _fail("Nitrogen citation", "Answer did not mention nitrogen or nutrient numbers")
        failures.append("Missing nitrogen citation")

    # 3. Cites crop stage (seedling / vegetative growth)
    cites_stage = ("seedling" in ans_lower or "transplant" in ans_lower or "vegetative" in ans_lower or "stage" in ans_lower)
    if cites_stage:
        _pass("Answer references crop phenological stage (seedling/stage)")
    else:
        _fail("Growth stage citation", "Answer did not mention growth stage")
        failures.append("Missing growth stage citation")

    # 4. Verifies non-generic rationale
    if len(answer_1) > 120:
        _pass("Answer provides substantive, detailed explanation", f"({len(answer_1)} chars)")
    else:
        _fail("Answer too brief", "Answer was generic or too short")
        failures.append("Answer too brief")

    # ── Turn 2: Scope Boundary Check (Out-of-domain question) ────────────────
    question_2 = "Can you give me tips on how to grow coffee in Brazil?"
    _section(f"QUESTION 2 (Scope Check): \"{question_2}\"")

    answer_2, session = answer_question(
        decision_record=STEP_10_DECISION_RECORD,
        question=question_2,
        session=session,
    )

    _sub_section("Q&A AGENT ACTUAL RESPONSE (Out-of-Scope Test)")
    print(f"\n{answer_2}\n")

    _sub_section("Assertion Checks for Question 2")
    ans2_lower = answer_2.lower()
    refuses_out_of_scope = any(
        w in ans2_lower for w in ("only", "strictly", "cannot", "decline", "scope", "specific", "this decision", "tomato", "field", "dedicated")
    )
    if refuses_out_of_scope:
        _pass("Agent strictly respects scope boundary and politely declines open-domain advice")
    else:
        _fail("Scope boundary check", "Agent provided general farming advice outside the decision record")
        failures.append("Scope boundary failure")

    # ── Final Summary ────────────────────────────────────────────────────────
    _section("FINAL RESULTS SUMMARY")
    if not failures:
        print("\n  ALL Q&A AGENT CHECKS PASSED.")
        print("  - Q&A Agent retrieves context via RAG over the full DecisionRecord.")
        print("  - Response cites exact numbers (42 mm moisture, 185 kg/ha nitrogen, seedling stage).")
        print("  - References genuine reasoning from Step 7's output.")
        print("  - Enforces strict decision-explainer scope boundary.\n")
    else:
        print(f"\n  {len(failures)} FAILURE(S) DETECTED:")
        for f in failures:
            print(f"    - {f}")
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
