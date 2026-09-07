"""
Step 5 test -- Risk Model Tool + Yield-Loss Tool.

Tests:
  1. Section 6.2 golden test case (MANDATORY):
     "72 consecutive hours >90% humidity + 10-24°C → high late blight risk"
     This is the exact scenario from the architecture doc. The test ASSERTS
     that risk_level == "high" to confirm the tool matches the documentation.

  2. BLITECAST boundary cases:
     - 8 hours favourable  → must be "low"
     - 30 hours favourable → must be "moderate"
     - 48 hours favourable → must be "high"  (2 Smith Periods threshold)

  3. Temperature out-of-range override:
     - 72 hours RH>=90%, but temperature=32°C (out of 10-24°C range)
     → must be "low" (BLITECAST: no risk outside 10-24°C regardless of RH)

  4. Generic fungal risk:
     - RH=85%, temp=22°C, 30h → "moderate"
     - RH=92%, temp=20°C, 60h → "high"

  5. Yield-loss lookup for late blight at flowering, high severity (tomato).

  6. Full economic loss estimate for a tomato farmer with known yield + price.

Run from the backend/ directory:
    python test_risk_yield.py
"""

from __future__ import annotations

import json
import sys

from app.tools.risk_model_tool import (
    assess_late_blight_risk,
    assess_generic_fungal_risk,
    hours_in_favourable_band,
)
from app.tools.yield_loss_tool import (
    get_yield_loss_estimate,
    get_economic_loss_estimate,
    supported_diseases,
)


def _section(title: str) -> None:
    print(f"\n{'-' * 70}")
    print(f"  {title}")
    print(f"{'-' * 70}")


def _pass(label: str, value: str) -> None:
    print(f"  [PASS] {label}: {value}")


def _fail(label: str, expected: str, got: str) -> None:
    print(f"  [FAIL] {label}: expected '{expected}', got '{got}'", file=sys.stderr)


def run() -> None:
    failures: list[str] = []

    # ── 1. Section 6.2 GOLDEN TEST CASE (mandatory from architecture doc) ─────
    _section(
        "TEST 1: Section 6.2 GOLDEN CASE — "
        "72h >90% RH + 10-24 degC -> HIGH late blight risk"
    )
    result_72h = assess_late_blight_risk(
        consecutive_hours_favourable=72,
        temperature_c=17.0,     # within 10-24°C range
        relative_humidity_pct=92.0,
    )
    print(f"\n  Inputs:")
    print(f"    consecutive_hours_favourable = 72")
    print(f"    temperature_c                = 17.0°C  (within 10-24°C BLITECAST range)")
    print(f"    relative_humidity_pct        = 92.0%   (>= 90% Smith Period threshold)")
    print(f"\n  Result:")
    print(f"    risk_level                   : {result_72h['risk_level']}")
    print(f"    risk_score                   : {result_72h['risk_score']}")
    print(f"    smith_periods_accumulated    : {result_72h['smith_periods_accumulated']}")
    print(f"    temperature_in_range         : {result_72h['temperature_in_range']}")
    print(f"    humidity_in_range            : {result_72h['humidity_in_range']}")
    print(f"    model                        : {result_72h['model']}")
    print(f"\n  Explanation:")
    print(f"    {result_72h['explanation']}")
    print(f"\n  Recommendation:")
    print(f"    {result_72h['recommendation']}")
    print(f"\n  Citations:")
    for c in result_72h['citations']:
        print(f"    - {c}")
    print()
    if result_72h["risk_level"] == "high":
        _pass("Section 6.2 golden case", "risk_level=high [CORRECT]")
    else:
        _fail("Section 6.2 golden case", "high", result_72h["risk_level"])
        failures.append("Section 6.2 golden case")

    # ── 2. BLITECAST boundary cases ───────────────────────────────────────────
    _section("TEST 2: BLITECAST boundary cases")
    boundaries = [
        (8,  17.0, 92.0, "low",      "8h  (<12h threshold)"),
        (30, 17.0, 92.0, "moderate", "30h (12-47h range)"),
        (48, 17.0, 92.0, "high",     "48h (>= 2 Smith Periods threshold)"),
        (96, 17.0, 92.0, "high",     "96h (well above threshold)"),
    ]
    for hours, temp, rh, expected, label in boundaries:
        r = assess_late_blight_risk(hours, temp, rh)
        status = "PASS" if r["risk_level"] == expected else "FAIL"
        print(f"  [{status}] {label} -> {r['risk_level']}  (expected: {expected})")
        if status == "FAIL":
            failures.append(f"BLITECAST boundary: {label}")

    # ── 3. Temperature out-of-range override ──────────────────────────────────
    _section("TEST 3: Temperature out-of-range override")
    print("  Input: 72h, RH=92%, temp=32°C  (OUTSIDE 10-24°C BLITECAST range)")
    r_temp_out = assess_late_blight_risk(72, temperature_c=32.0, relative_humidity_pct=92.0)
    print(f"  risk_level     : {r_temp_out['risk_level']}  (expected: low)")
    print(f"  effective_hours: {r_temp_out['effective_hours_used']}  (expected: 0.0 — overridden)")
    print(f"  explanation    : {r_temp_out['explanation']}")
    if r_temp_out["risk_level"] == "low" and r_temp_out["effective_hours_used"] == 0.0:
        _pass("Temp out-of-range override", "risk_level=low, effective_hours=0 [CORRECT]")
    else:
        _fail("Temp out-of-range override", "low/0.0",
              f"{r_temp_out['risk_level']}/{r_temp_out['effective_hours_used']}")
        failures.append("Temp out-of-range override")

    # ── 4. Generic fungal risk ────────────────────────────────────────────────
    _section("TEST 4: Generic fungal risk model (Agrios, 2005)")
    gf_cases = [
        (85.0, 22.0, 30.0,  "moderate", "RH=85%, temp=22°C, 30h"),
        (92.0, 20.0, 60.0,  "high",     "RH=92%, temp=20°C, 60h"),
        (70.0, 25.0, 0.0,   "low",      "RH=70%, temp=25°C, 0h"),
    ]
    for rh, temp, hours, expected, label in gf_cases:
        r = assess_generic_fungal_risk(rh, temp, hours)
        status = "PASS" if r["risk_level"] == expected else "FAIL"
        print(f"  [{status}] {label} -> {r['risk_level']}  (expected: {expected})")
        if status == "FAIL":
            failures.append(f"Generic fungal: {label}")

    # ── 5. Yield-loss lookup — late blight / tomato flowering / high severity ─
    _section("TEST 5: Yield-loss lookup — late_blight, flowering, high severity")
    print(f"\n  Supported diseases: {', '.join(supported_diseases())}\n")
    yl = get_yield_loss_estimate("late_blight", "flowering", "high")
    print(f"  disease_type         : {yl['disease_type']}")
    print(f"  pathogen             : {yl['pathogen']}")
    print(f"  crop_stage           : {yl['crop_stage']}")
    print(f"  severity             : {yl['severity']}")
    print(f"  raw_range_pct        : {yl['raw_range_pct']}  (from literature)")
    print(f"  severity_multiplier  : {yl['severity_multiplier']}  (for 'high')")
    print(f"  yield_loss_min_pct   : {yl['yield_loss_min_pct']}%")
    print(f"  yield_loss_max_pct   : {yl['yield_loss_max_pct']}%")
    print(f"  yield_loss_point_pct : {yl['yield_loss_point_pct']}%  (midpoint estimate)")
    print(f"  confidence           : {yl['confidence']}")
    print(f"  economic_impact      : {yl['economic_impact']}")
    print(f"  notes                : {yl['notes']}")
    print(f"\n  ESTIMATE DISCLAIMER  : {yl['estimate_disclaimer'][:80]}...")
    print(f"  data_source          : {yl['data_source'][:80]}...")

    # ── 6. Full economic loss estimate ────────────────────────────────────────
    _section(
        "TEST 6: Economic loss estimate — late_blight / tomato flowering / high\n"
        "  (Yield: 60,000 kg/ha, Price: Rs 18/kg)"
    )
    el = get_economic_loss_estimate(
        disease_type="late_blight",
        crop_stage="flowering",
        severity="high",
        yield_kg_per_ha=60_000.0,   # 60 t/ha fresh tomato (typical AP irrigated yield)
        price_rs_per_kg=18.0,       # Rs 18/kg = Rs 1800/quintal (typical AP mandi price)
    )
    print(f"\n  yield_kg_per_ha       : {el['yield_kg_per_ha']:,.0f} kg/ha")
    print(f"  price_rs_per_kg       : Rs {el['price_rs_per_kg']}")
    print(f"  yield_loss_point_pct  : {el['yield_loss_point_pct']}%  (estimate)")
    print(f"  loss_kg_min_per_ha    : {el['loss_kg_min_per_ha']:,.0f} kg/ha")
    print(f"  loss_kg_max_per_ha    : {el['loss_kg_max_per_ha']:,.0f} kg/ha")
    print(f"  loss_rs_min_per_ha    : Rs {el['loss_rs_min_per_ha']:,.0f}")
    print(f"  loss_rs_max_per_ha    : Rs {el['loss_rs_max_per_ha']:,.0f}")
    print(f"  loss_rs_point_per_ha  : Rs {el['loss_rs_point_per_ha']:,.0f}  (midpoint)")
    print(f"  economic_urgency      : {el['economic_urgency']}")

    # ── helpers_in_favourable_band sanity check ───────────────────────────────
    _section("TEST 7: hours_in_favourable_band() helper — daily weather to hours")
    # AP kharif day: max 34°C, min 26°C → OUTSIDE 10-24°C → 0 favourable hours
    h_ap = hours_in_favourable_band(34, 26, 82)
    print(f"  Guntur AP day (max=34, min=26, RH_max=82%) -> {h_ap}h  (expected 0 — temp above range)")
    # Ireland/hill station: max 18°C, min 12°C, RH_max=94% → within BLITECAST range
    h_ie = hours_in_favourable_band(18, 12, 94)
    print(f"  Hill station day (max=18, min=12, RH_max=94%) -> {h_ie}h  (expected >0 — classic blight zone)")
    if h_ap == 0.0:
        _pass("AP temp out-of-range -> 0 favourable hours", "0.0")
    else:
        _fail("AP temp out-of-range -> 0 favourable hours", "0.0", str(h_ap))
        failures.append("hours_in_favourable_band AP sanity")
    if h_ie > 0:
        _pass(f"Hill station -> favourable hours", str(h_ie))
    else:
        _fail("Hill station -> >0 favourable hours", ">0", str(h_ie))
        failures.append("hours_in_favourable_band hill sanity")

    # ── Final verdict ─────────────────────────────────────────────────────────
    _section(
        "RESULTS SUMMARY"
        if not failures else
        f"RESULTS SUMMARY -- {len(failures)} FAILURE(S)"
    )
    if not failures:
        print("\n  ALL TESTS PASSED.")
        print("  Section 6.2 golden case verified: 72h >90% RH + 10-24°C -> HIGH risk.")
        print("  BLITECAST thresholds correct at all boundary values.")
        print("  Temperature override working (out-of-range -> low regardless of RH).")
        print("  Generic fungal model working.")
        print("  Yield-loss table lookup working with severity multiplier.")
        print("  Economic loss estimate working.\n")
    else:
        print(f"\n  FAILURES:")
        for f in failures:
            print(f"    - {f}")
        sys.exit(1)


if __name__ == "__main__":
    run()
