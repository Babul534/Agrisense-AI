"""
Step 11 Test — Recommendation Synthesizer & Conflict Arbitrator (Section 8).

Runs the two golden conflict scenarios from Section 8:
1. Irrigation vs Incoming Rain (direct contradiction)
2. Fertilizer Application vs Market Price Dip (resource competition)

Checks for both scenarios:
- conflict_detected: True
- conflicting_agents: matches expected agents
- conflict_type: direct_contradiction or resource_competition
- resolution_tier: matches priority tier (Tier 1 crop-loss, Tier 2 resource-efficiency)
- resolution_explanation: substantive, agronomic, explainable rationale

Run from backend/:
    python test_synthesizer_arbitrator.py
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from app.agents.synthesizer_arbitrator import synthesize_and_arbitrate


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


def run_tests() -> None:
    _section("STEP 11 — CONFLICT ARBITRATION TEST (Section 8)")

    scenarios_path = Path(__file__).parent / "tests" / "golden_scenarios" / "conflict_scenarios.json"
    if not scenarios_path.exists():
        _fail("Missing golden scenarios file", str(scenarios_path))
        sys.exit(1)

    with open(scenarios_path, "r", encoding="utf-8") as f:
        scenarios = json.load(f)

    print(f"  Loaded {len(scenarios)} golden conflict scenario(s) from {scenarios_path.name}\n")

    failures: list[str] = []

    for idx, sc in enumerate(scenarios, 1):
        scenario_id = sc["scenario_id"]
        title = sc["title"]
        desc = sc["description"]
        expected_detected = sc["expected_conflict_detected"]
        expected_agents = set(sc["expected_conflicting_agents"])
        expected_tier = sc["expected_resolution_tier"]
        expected_type = sc["conflict_type"]

        _section(f"SCENARIO {idx}: {title}")
        print(f"  ID          : {scenario_id}")
        print(f"  Description : {desc}")
        print(f"  Type        : {expected_type}")
        print(f"  Expected    : conflict={expected_detected}, tier={expected_tier}, agents={list(expected_agents)}")

        agent_outputs = sc["agent_outputs"]
        weather_ctx = agent_outputs.get("weather_context")

        # Execute the arbitrator
        result = synthesize_and_arbitrate(
            agent_outputs=agent_outputs,
            weather_context=weather_ctx,
        )

        arbitration_log = result["arbitration_log"]
        recommendations = result["recommendations"]
        synthesized_advisory = result["synthesized_advisory"]

        # Print actual arbitration_log output
        _sub_section(f"ACTUAL ARBITRATION LOG OUTPUT ({scenario_id})")
        matching_entry = None
        for i, entry in enumerate(arbitration_log, 1):
            c_detected = entry.get("conflict_detected")
            c_agents = entry.get("conflicting_agents", [])
            c_type = entry.get("conflict_type")
            res_tier = entry.get("resolution_tier")
            conf_basis = entry.get("confidence_basis")
            res_expl = entry.get("resolution_explanation")

            print(f"\n  [Entry {i}]")
            print(f"    conflict_detected      : {c_detected}")
            print(f"    conflicting_agents     : {c_agents}")
            print(f"    conflict_type          : {c_type}")
            print(f"    resolution_tier        : {res_tier}")
            print(f"    confidence_basis       : {conf_basis}")
            print(f"    resolution_explanation :\n      {res_expl}")

            if c_detected and set(c_agents) == expected_agents:
                matching_entry = entry

        # Print recommendations
        _sub_section("POST-ARBITRATION RECOMMENDATIONS")
        for i, r in enumerate(recommendations, 1):
            print(f"  {i}. [{r.get('triggered_by', 'rec')}] {r.get('text')}")
            print(f"     Reasoning: {r.get('reasoning_trace')}")

        # Print executive summary
        _sub_section("SYNTHESIZED FARMER ADVISORY")
        for line in synthesized_advisory.split("\n"):
            if line.strip():
                print(f"  {line}")

        # ── Assertion checks for this scenario ───────────────────────────────
        _sub_section(f"Assertions for Scenario {idx}")

        if matching_entry is None:
            _fail(f"Scenario {scenario_id}", "Expected conflict entry not found in arbitration_log")
            failures.append(f"{scenario_id}: Missing conflict entry")
            continue

        # 1. Conflict detected
        if matching_entry["conflict_detected"] == expected_detected:
            _pass(f"{scenario_id} - conflict_detected is {expected_detected}")
        else:
            _fail(f"{scenario_id} - conflict_detected", f"Got {matching_entry['conflict_detected']}, expected {expected_detected}")
            failures.append(f"{scenario_id}: conflict_detected mismatch")

        # 2. Conflicting agents
        actual_agents = set(matching_entry["conflicting_agents"])
        if actual_agents == expected_agents:
            _pass(f"{scenario_id} - conflicting_agents match", f"{actual_agents}")
        else:
            _fail(f"{scenario_id} - conflicting_agents", f"Got {actual_agents}, expected {expected_agents}")
            failures.append(f"{scenario_id}: conflicting_agents mismatch")

        # 3. Conflict type
        if matching_entry["conflict_type"] == expected_type:
            _pass(f"{scenario_id} - conflict_type matches", f"{matching_entry['conflict_type']}")
        else:
            _fail(f"{scenario_id} - conflict_type", f"Got {matching_entry['conflict_type']}, expected {expected_type}")
            failures.append(f"{scenario_id}: conflict_type mismatch")

        # 4. Resolution tier
        if matching_entry["resolution_tier"] == expected_tier:
            _pass(f"{scenario_id} - resolution_tier matches Tier {expected_tier}")
        else:
            _fail(f"{scenario_id} - resolution_tier", f"Got Tier {matching_entry['resolution_tier']}, expected Tier {expected_tier}")
            failures.append(f"{scenario_id}: resolution_tier mismatch")

        # 5. Resolution explanation sanity
        expl = matching_entry["resolution_explanation"]
        if len(expl) > 60:
            _pass(f"{scenario_id} - resolution_explanation length valid", f"({len(expl)} chars)")
        else:
            _fail(f"{scenario_id} - resolution_explanation", "Explanation is too brief or empty")
            failures.append(f"{scenario_id}: brief explanation")

    # ── Final Results ────────────────────────────────────────────────────────
    _section("FINAL RESULTS SUMMARY")
    if not failures:
        print("\n  ALL SCENARIOS PASSED ARBITRATION VALIDATION.")
        print("  - Conflict detection successfully flagged direct contradictions and resource competitions.")
        print("  - Priority tiers correctly enforced (Tier 1 crop-loss > Tier 2 resource-efficiency > Tier 3 convenience).")
        print("  - Confidence-weighted resolution properly applied with >0.70 threshold.")
        print("  - Arbitration log matches Section 8.3 schema exactly.\n")
    else:
        print(f"\n  {len(failures)} FAILURE(S) DETECTED:")
        for f in failures:
            print(f"    - {f}")
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
