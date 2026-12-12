"""
Golden Test Set Evaluation Runner for Risk & Yield Impact Agent (Section 6.2).

Loads the 16 hand-constructed scenarios from
tests/golden_scenarios/risk_scenarios.json (derived from published Smith
Period/BLITECAST literature with known correct risk levels) and runs each
through the Risk & Yield Impact Agent.

Outputs a detailed pass/fail table of actual vs expected risk levels,
precision/recall metrics per risk class, and saves the evaluation report.

Run from backend/:
    python evaluation/run_golden_tests.py
"""

from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

# Ensure UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# Ensure backend root is on sys.path
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.agents.risk_yield_impact_agent import assess_risk_and_yield_impact


def run_evaluation() -> None:
    print("=" * 90)
    print("  AGRISENSE AI — RISK & YIELD IMPACT AGENT GOLDEN EVALUATION (Section 6.2)")
    print("=" * 90)

    scenarios_path = Path(__file__).resolve().parents[1] / "tests" / "golden_scenarios" / "risk_scenarios.json"
    if not scenarios_path.exists():
        print(f"❌ Scenarios file missing: {scenarios_path}", file=sys.stderr)
        sys.exit(1)

    with open(scenarios_path, "r", encoding="utf-8") as f:
        scenarios: List[Dict[str, Any]] = json.load(f)

    print(f"  Loaded {len(scenarios)} golden scenarios derived from Smith (1956), Fry (1977), Agrios (2005).\n")

    results: List[Dict[str, Any]] = []
    passed_count = 0
    failed_count = 0

    # Header for the results table
    print(f"{'#':<3} | {'Scenario ID':<35} | {'Temp':<5} | {'RH%':<4} | {'Hours':<5} | {'Expected':<8} | {'Actual':<8} | {'Status'}")
    print("-" * 90)

    t0 = time.time()

    for idx, sc in enumerate(scenarios, 1):
        sc_id = sc["scenario_id"]
        disease = sc["disease_type"]
        stage = sc.get("crop_stage", "flowering")
        hours_fav = sc.get("consecutive_hours_favourable", 0.0)
        temp_c = sc.get("temperature_c", 20.0)
        rh_pct = sc.get("relative_humidity_pct", 80.0)
        hours_thresh = sc.get("consecutive_hours_above_threshold", hours_fav)
        expected_risk = sc["expected_risk_level"].lower()

        # Call the reasoning agent
        try:
            agent_res = assess_risk_and_yield_impact(
                disease_type=disease,
                crop_stage=stage,
                consecutive_hours_favourable=hours_fav,
                temperature_c=temp_c,
                relative_humidity_pct=rh_pct,
                consecutive_hours_above_threshold=hours_thresh,
            )
            actual_risk = agent_res.get("risk", {}).get("risk_level", "unknown").lower()
        except Exception as exc:
            actual_risk = f"error: {exc}"

        is_pass = (actual_risk == expected_risk)
        if is_pass:
            passed_count += 1
            status_str = "[PASS]"
        else:
            failed_count += 1
            status_str = "[FAIL]"

        results.append({
            "scenario_id": sc_id,
            "disease_type": disease,
            "temperature_c": temp_c,
            "relative_humidity_pct": rh_pct,
            "consecutive_hours": hours_fav,
            "expected_risk": expected_risk,
            "actual_risk": actual_risk,
            "status": "PASS" if is_pass else "FAIL",
            "literature_reference": sc.get("literature_reference", ""),
        })

        print(
            f"{idx:<3} | {sc_id:<35} | {temp_c:<5.1f} | {rh_pct:<4.0f} | {hours_fav:<5.0f} | "
            f"{expected_risk:<8} | {actual_risk:<8} | {status_str}"
        )

    total_time = time.time() - t0
    accuracy = (passed_count / len(scenarios)) * 100 if scenarios else 0.0

    print("-" * 90)
    print(f"\nEVALUATION SUMMARY:")
    print(f"  Total Scenarios : {len(scenarios)}")
    print(f"  Passed          : {passed_count}")
    print(f"  Failed          : {failed_count}")
    print(f"  Accuracy Rate   : {accuracy:.1f}%")
    print(f"  Evaluation Time : {total_time:.2f}s")

    # Class-level metrics
    classes = ["high", "moderate", "low"]
    print("\nPER-CLASS ACCURACY METRICS:")
    print(f"{'Class':<10} | {'Count':<6} | {'Correct':<8} | {'Recall'}")
    print("-" * 38)
    for c in classes:
        sub = [r for r in results if r["expected_risk"] == c]
        if sub:
            c_correct = sum(1 for r in sub if r["status"] == "PASS")
            recall = (c_correct / len(sub)) * 100
            print(f"{c.capitalize():<10} | {len(sub):<6} | {c_correct:<8} | {recall:.1f}%")

    # Save results artifact
    output_dir = Path(__file__).resolve().parent / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    report_file = output_dir / "golden_tests_results.json"

    report_payload = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_scenarios": len(scenarios),
        "passed": passed_count,
        "failed": failed_count,
        "accuracy_pct": round(accuracy, 2),
        "results": results,
    }

    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report_payload, f, indent=2)

    print(f"\n✅ Results report written to {report_file}")

    if failed_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    run_evaluation()
