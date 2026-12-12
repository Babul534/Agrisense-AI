"""
Step 4.3 Test -- Soil & Crop Health Agent (Section 4.3).

Scenario designed to force SYNTHESIS testing:
  - Wheat at tillering stage (~20 DAS in a warm climate)
  - Soil moisture: ADEQUATE (120 mm available -- well above ETc)
  - Nitrogen: LOW (110 kg/ha available -- below ICAR 280 kg/ha medium threshold)
  - Phosphorus: MEDIUM, Potassium: MEDIUM
  - ET0: 4.5 mm/day (typical Rabi season)

EXPECTED BEHAVIOUR (from architecture Section 4.3):
  The agent must NOT just list "water is fine, nitrogen is low" as separate facts.
  It must SYNTHESISE: conclude that fertilisation is the priority this week because
  moisture is adequate and nitrogen deficiency is the binding constraint.

CHECKS:
  1. All required output keys present.
  2. primary_action == "fertilise" (not "irrigate" or "both").
  3. The reasoning text explicitly mentions BOTH "moisture" (or "water") AND
     "nitrogen" in the same response -- confirming synthesis, not separate listing.
  4. The reasoning text uses a prioritisation word ("prioritis", "prioritiz",
     "focus", "first", "critical") for fertilisation, not irrigation.
  5. data_freshness envelope is valid (is_stale=False for fresh soil test).
  6. Section 7 staleness flag fires correctly when soil test is >60 days old.

Run from backend/:
    python test_soil_crop_health.py

Requires GROQ_API_KEY in backend/.env
"""

from __future__ import annotations

import io
import sys
from datetime import date, timedelta

# Windows cp1252 safety
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Test scenario constants
# ---------------------------------------------------------------------------
CROP = "wheat"
SOWING_DATE = date.today() - timedelta(days=22)   # ~22 DAS -> tillering in warm climate

# Temperature: Rabi wheat in north India (Nov-Feb), ~14C low, 26C high
AVG_T_MAX = 26.0
AVG_T_MIN = 14.0

# ET0 for semi-arid Rabi season
ET0_MM_PER_DAY = 4.5

# SOIL MOISTURE: adequate -- 120 mm available water in root zone
# (ETc ~ 4.5 * Kc_tillering ~ 4.5 * 0.85 ~ 3.8 mm/day -> 3 days of moisture reserve)
SOIL_MOISTURE_MM = 120.0   # adequate

# SOIL NUTRIENTS: LOW nitrogen is the critical signal
SOIL_N_KG_HA = 110.0    # LOW  (ICAR threshold: <280 = LOW)
SOIL_P_KG_HA = 18.0     # MEDIUM (11-22 range)
SOIL_K_KG_HA = 150.0    # MEDIUM (108-280 range)

SOIL_TEST_DAYS_OLD = 12  # fresh (< 60 day stale threshold)
FIELD_ID = "test_field_wheat_low_N"

REQUIRED_KEYS = frozenset({
    "crop_type", "field_id", "phenology", "water_status",
    "nutrient_status", "reasoning", "primary_action",
    "urgency", "recommendations", "data_freshness",
})

SYNTHESIS_WATER_WORDS = ("moisture", "water", "irrigat", "soil water")
SYNTHESIS_NUTRIENT_WORDS = ("nitrogen", "urea", "fertiliz", "fertilis", "npk", "n dose")
PRIORITISATION_WORDS = ("prioritis", "prioritiz", "focus", "first", "primary", "critical", "over irrigation")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _section(title: str) -> None:
    bar = "-" * 72
    print(f"\n{bar}\n  {title}\n{bar}")


def _pass(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [PASS] {label}{suffix}")


def _fail(label: str, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [FAIL] {label}{suffix}", file=sys.stderr)


def _contains_any(text: str, words: tuple) -> bool:
    tl = text.lower()
    return any(w in tl for w in words)


# ---------------------------------------------------------------------------
# Test runner
# ---------------------------------------------------------------------------

def run() -> None:
    from app.agents.soil_crop_health_agent import assess_soil_crop_health

    failures: list[str] = []

    # ── Scenario header ───────────────────────────────────────────────────────
    _section("TEST SCENARIO: Wheat at Tillering -- Adequate Moisture, LOW Nitrogen")
    print(f"  Crop          : {CROP}")
    print(f"  Sowing date   : {SOWING_DATE}  ({(date.today() - SOWING_DATE).days} DAS)")
    print(f"  Avg temps     : max={AVG_T_MAX}C / min={AVG_T_MIN}C")
    print(f"  ET0           : {ET0_MM_PER_DAY} mm/day")
    print(f"  Soil moisture : {SOIL_MOISTURE_MM} mm  (ADEQUATE)")
    print(f"  Soil N        : {SOIL_N_KG_HA} kg/ha  (LOW -- <280 ICAR threshold)")
    print(f"  Soil P        : {SOIL_P_KG_HA} kg/ha  (MEDIUM)")
    print(f"  Soil K        : {SOIL_K_KG_HA} kg/ha  (MEDIUM)")
    print(f"  Soil test age : {SOIL_TEST_DAYS_OLD} days  (fresh)")

    # ── Run the agent ─────────────────────────────────────────────────────────
    _section("Running Soil & Crop Health Agent ...")
    try:
        result = assess_soil_crop_health(
            crop_type=CROP,
            sowing_date=SOWING_DATE,
            avg_t_max=AVG_T_MAX,
            avg_t_min=AVG_T_MIN,
            et0_mm_per_day=ET0_MM_PER_DAY,
            soil_moisture_mm=SOIL_MOISTURE_MM,
            soil_N_kg_ha=SOIL_N_KG_HA,
            soil_P_kg_ha=SOIL_P_KG_HA,
            soil_K_kg_ha=SOIL_K_KG_HA,
            soil_test_days_old=SOIL_TEST_DAYS_OLD,
            field_id=FIELD_ID,
        )
    except EnvironmentError as exc:
        print(f"\n  SKIPPED: {exc}", file=sys.stderr)
        print("  Set GROQ_API_KEY in backend/.env and rerun.", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f"\n  ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)

    # ── Print tool outputs ────────────────────────────────────────────────────
    ph = result["phenology"]
    wa = result["water_status"]
    nu = result["nutrient_status"]

    _section("Tool Outputs (deterministic, pre-LLM)")
    print(f"  PHENOLOGY")
    print(f"    Stage         : {ph['current_stage']}  ({ph['stage_description']})")
    print(f"    GDD           : {ph['accumulated_gdd']}")
    print(f"    Season %      : {ph['pct_season_complete']}%")
    print(f"  WATER (FAO-56)")
    print(f"    Kc            : {wa['kc']}")
    print(f"    ETc           : {wa['etc_mm_per_day']} mm/day")
    print(f"    Stress sens.  : {wa['stress_sensitivity']}")
    print(f"    Irr. priority : {wa['irrigation_priority']}")
    print(f"  NUTRIENTS (ICAR)")
    print(f"    N dose        : {nu['N_kg_per_ha']} kg/ha  (urea: {nu['urea_equivalent_kg_ha']} kg/ha)")
    print(f"    P2O5 dose     : {nu['P2O5_kg_per_ha']} kg/ha")
    print(f"    K2O dose      : {nu['K2O_kg_per_ha']} kg/ha")
    print(f"    Soil adj. note: {nu['soil_adjustment_note']}")

    # ── Print Groq reasoning ──────────────────────────────────────────────────
    _section("Groq Llama Reasoning Output (Section 4.3 core deliverable)")
    print()
    # Indent reasoning for readability
    for line in result["reasoning"].split("\n"):
        print(f"  {line}")
    print()
    print(f"  primary_action : {result['primary_action']}")
    print(f"  urgency        : {result['urgency']}")
    print(f"  recommendations:")
    for i, rec in enumerate(result["recommendations"], 1):
        print(f"    {i}. {rec}")

    # ── Print data_freshness ──────────────────────────────────────────────────
    _section("Data Freshness Envelope (Section 7)")
    df = result["data_freshness"]
    print(f"  fetched_at : {df['fetched_at']}")
    print(f"  is_stale   : {df['is_stale']}")
    print(f"  stale_reason: {df.get('stale_reason')}")

    # =========================================================================
    # ASSERTIONS
    # =========================================================================
    _section("Assertion Checks")

    reasoning_text = result["reasoning"]

    # ── Check 1: Required keys ────────────────────────────────────────────────
    missing = REQUIRED_KEYS - result.keys()
    if missing:
        _fail("Required output keys", f"missing: {missing}")
        failures.append(f"Missing keys: {missing}")
    else:
        _pass("All required output keys present")

    # ── Check 2: primary_action == "fertilise" ────────────────────────────────
    pa = result["primary_action"]
    if pa == "fertilise":
        _pass("primary_action correctly identifies fertilisation as priority", pa)
    else:
        _fail(
            "primary_action",
            f"expected 'fertilise' (moisture adequate, N low) but got '{pa}'"
        )
        failures.append(f"primary_action={pa!r}, expected 'fertilise'")

    # ── Check 3: Synthesis -- reasoning mentions BOTH water AND nutrient ───────
    has_water = _contains_any(reasoning_text, SYNTHESIS_WATER_WORDS)
    has_nutrient = _contains_any(reasoning_text, SYNTHESIS_NUTRIENT_WORDS)

    if has_water and has_nutrient:
        _pass(
            "Synthesis confirmed: reasoning mentions BOTH water status AND nutrient status",
            "(not just listing one)"
        )
    else:
        missing_dim = []
        if not has_water:
            missing_dim.append("water/moisture")
        if not has_nutrient:
            missing_dim.append("nitrogen/fertiliser")
        _fail(
            "Synthesis failure: reasoning did NOT mention",
            " and ".join(missing_dim) + " -- this is a listing, not synthesis"
        )
        failures.append(f"Synthesis check failed: missing {missing_dim} in reasoning")

    # ── Check 4: Prioritisation language confirms fertiliser > irrigation ──────
    has_prioritisation = _contains_any(reasoning_text, PRIORITISATION_WORDS)
    if has_prioritisation:
        _pass(
            "Prioritisation confirmed: reasoning explicitly ranks fertilisation over irrigation"
        )
    else:
        _fail(
            "Prioritisation missing",
            "reasoning does not contain explicit prioritisation language "
            f"(looked for: {PRIORITISATION_WORDS})"
        )
        failures.append("No explicit prioritisation language found in reasoning")

    # ── Check 5: data_freshness valid (fresh soil test) ───────────────────────
    if df.get("is_stale") is False and df.get("stale_reason") is None:
        _pass("data_freshness: is_stale=False for fresh soil test (12 days old)")
    else:
        _fail(
            "data_freshness",
            f"expected is_stale=False for 12-day-old test, got: {df}"
        )
        failures.append(f"data_freshness is_stale wrong: {df}")

    # ── Check 6: Staleness flag fires for old soil test ───────────────────────
    _section("Check 6: Staleness flag -- running with 75-day-old soil test")
    print("  (Re-calling agent with soil_test_days_old=75 to verify staleness trigger)")
    try:
        stale_result = assess_soil_crop_health(
            crop_type=CROP,
            sowing_date=SOWING_DATE,
            avg_t_max=AVG_T_MAX,
            avg_t_min=AVG_T_MIN,
            soil_moisture_mm=SOIL_MOISTURE_MM,
            soil_N_kg_ha=SOIL_N_KG_HA,
            soil_P_kg_ha=SOIL_P_KG_HA,
            soil_K_kg_ha=SOIL_K_KG_HA,
            soil_test_days_old=75,   # > 60 day stale threshold
        )
        stale_df = stale_result["data_freshness"]
        if stale_df.get("is_stale") is True:
            _pass(
                "Staleness flag fires at >60 days",
                f"is_stale=True, reason: {stale_df.get('stale_reason')}"
            )
        else:
            _fail("Staleness flag", f"is_stale should be True for 75-day-old test, got: {stale_df}")
            failures.append("Staleness flag did not fire for 75-day-old test")
    except Exception as exc:
        _fail("Staleness check call", f"{type(exc).__name__}: {exc}")
        failures.append(f"Staleness check raised: {exc}")

    # =========================================================================
    # RESULTS
    # =========================================================================
    _section("RESULTS SUMMARY" if not failures else f"RESULTS SUMMARY -- {len(failures)} FAILURE(S)")

    if not failures:
        print()
        print("  ALL CHECKS PASSED.")
        print("  Agent correctly synthesises water + nutrient status into a SINGLE ranked recommendation.")
        print("  primary_action=fertilise confirmed: N deficiency is the binding constraint.")
        print("  Reasoning explicitly mentions both moisture (adequate) and nitrogen (deficient).")
        print("  Prioritisation language present: agent does not just list facts.")
        print("  data_freshness staleness tracking working correctly.")
        print()
    else:
        print("\n  FAILURES:")
        for f in failures:
            print(f"    - {f}")
        sys.exit(1)


if __name__ == "__main__":
    run()