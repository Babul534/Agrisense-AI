"""
Step 4.4 Test -- Risk & Yield Impact Agent (Section 4.4).

Uses the SAME high-humidity scenario from Step 5 / Section 6.2 golden test case:
  - 72 consecutive hours >90% RH + 10-24 deg C
  - Late blight (Phytophthora infestans)
  - Crop at flowering stage (most sensitive stage for yield loss)
  - Tomato farmer: 60,000 kg/ha yield, Rs 18/kg mandi price

EXPECTED BEHAVIOUR (Section 4.4):
  The agent must NOT just print the raw risk score and yield-loss table values
  as separate facts. It must SYNTHESISE: produce a combined advisory statement
  that connects risk probability to yield consequence and financial stake in
  a single integrated narrative.

CHECKS:
  1. All required output keys present (schema from module docstring).
  2. risk.risk_level == "high" (the golden test case MUST produce high risk).
  3. action_urgency is "immediate" or "high" (high risk + high econ impact).
  4. Statement mentions BOTH "risk" AND "yield"/"loss" — confirms synthesis.
  5. Statement mentions specific fungicide or spray action (practical advice).
  6. Statement includes "(estimate)" disclaimer per Section 12.
  7. data_freshness envelope is valid with ttl_seconds == 21600 (6 h).
  8. Economic loss figures are present when yield + price supplied.

Run from backend/:
    python test_risk_yield_impact_agent.py

Requires GROQ_API_KEY in backend/.env
"""

from __future__ import annotations

import io
import sys
from datetime import date

# Windows cp1252 safety
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Test scenario constants -- Section 6.2 golden test case
# ---------------------------------------------------------------------------
DISEASE_TYPE = "late_blight"
CROP_STAGE = "flowering"               # most vulnerable stage for yield loss
CONSECUTIVE_HOURS = 72.0               # 72 h >90% RH + 10-24C (golden case)
TEMPERATURE_C = 17.0                   # within 10-24C BLITECAST range
RELATIVE_HUMIDITY_PCT = 92.0           # >= 90% Smith Period threshold

# Farm economics (Andhra Pradesh tomato farmer -- typical figures)
YIELD_KG_PER_HA = 60_000.0            # 60 t/ha fresh tomato (irrigated, AP)
PRICE_RS_PER_KG = 18.0                # Rs 18/kg = Rs 1800/quintal (AP mandi)
FIELD_ID = "test_field_tomato_blight"

REQUIRED_KEYS = frozenset({
    "disease_type", "crop_stage", "field_id",
    "risk", "yield_impact", "economic_loss",
    "statement", "action_urgency", "recommended_actions",
    "data_freshness",
})

# Synthesis words -- statement must mention BOTH dimensions
RISK_WORDS = ("risk", "blight", "blitecast", "smith period", "disease")
YIELD_WORDS = ("yield", "loss", "impact", "damage", "production")
ACTION_WORDS = ("spray", "fungicid", "mancozeb", "metalaxyl", "chlorothalonil",
                "apply", "treatment", "copper")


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
    from app.agents.risk_yield_impact_agent import assess_risk_and_yield_impact

    failures: list[str] = []

    # ── Scenario header ───────────────────────────────────────────────────────
    _section(
        "TEST SCENARIO: Section 6.2 Golden Case -- 72h High-Humidity Late Blight"
    )
    print(f"  Disease       : {DISEASE_TYPE}")
    print(f"  Crop stage    : {CROP_STAGE}")
    print(f"  Hours >= 90%  : {CONSECUTIVE_HOURS} h  (at 10-24C)")
    print(f"  Temperature   : {TEMPERATURE_C} C")
    print(f"  Humidity      : {RELATIVE_HUMIDITY_PCT}%")
    print(f"  Yield         : {YIELD_KG_PER_HA:,.0f} kg/ha")
    print(f"  Mandi price   : Rs {PRICE_RS_PER_KG}/kg")

    # ── Run the agent ─────────────────────────────────────────────────────────
    _section("Running Risk & Yield Impact Agent ...")
    try:
        result = assess_risk_and_yield_impact(
            disease_type=DISEASE_TYPE,
            crop_stage=CROP_STAGE,
            consecutive_hours_favourable=CONSECUTIVE_HOURS,
            temperature_c=TEMPERATURE_C,
            relative_humidity_pct=RELATIVE_HUMIDITY_PCT,
            yield_kg_per_ha=YIELD_KG_PER_HA,
            price_rs_per_kg=PRICE_RS_PER_KG,
            field_id=FIELD_ID,
        )
    except EnvironmentError as exc:
        print(f"\n  SKIPPED: {exc}", file=sys.stderr)
        print("  Set GROQ_API_KEY in backend/.env and rerun.", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f"\n  ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # ── Print deterministic tool outputs ──────────────────────────────────────
    rk = result["risk"]
    yi = result["yield_impact"]

    _section("Tool Outputs (deterministic, pre-LLM)")
    print(f"  RISK MODEL ({rk.get('model', 'N/A')})")
    print(f"    risk_level             : {rk['risk_level']}")
    print(f"    risk_score             : {rk['risk_score']}")
    print(f"    smith_periods          : {rk.get('smith_periods_accumulated', 'N/A')}")
    print(f"    explanation            : {rk.get('explanation', 'N/A')[:120]}...")
    print(f"    recommendation         : {rk.get('recommendation', 'N/A')[:120]}...")
    print(f"  YIELD LOSS")
    print(f"    severity               : {yi['severity']}")
    print(f"    yield_loss_range       : {yi['yield_loss_min_pct']}% - {yi['yield_loss_max_pct']}%")
    print(f"    yield_loss_point       : {yi['yield_loss_point_pct']}%  (estimate)")
    print(f"    economic_impact        : {yi['economic_impact']}")
    print(f"    pathogen               : {yi.get('pathogen', 'N/A')}")

    el = result.get("economic_loss")
    if el:
        print(f"  ECONOMIC LOSS")
        print(f"    loss_rs_range          : Rs {el.get('loss_rs_min_per_ha', 0):,.0f} - {el.get('loss_rs_max_per_ha', 0):,.0f} /ha")
        print(f"    loss_rs_point          : Rs {el.get('loss_rs_point_per_ha', 0):,.0f} /ha  (estimate)")
        print(f"    economic_urgency       : {el.get('economic_urgency', 'N/A')}")

    # ── Print Groq combined statement ─────────────────────────────────────────
    _section("Groq Combined Statement (Section 4.4 core deliverable)")
    print()
    for line in result["statement"].split("\n"):
        print(f"  {line}")
    print()
    print(f"  action_urgency     : {result['action_urgency']}")
    print(f"  recommended_actions:")
    for i, act in enumerate(result["recommended_actions"], 1):
        print(f"    {i}. {act}")

    # ── Print data_freshness ──────────────────────────────────────────────────
    _section("Data Freshness Envelope (Section 7)")
    df = result["data_freshness"]
    print(f"  fetched_at  : {df['fetched_at']}")
    print(f"  ttl_seconds : {df['ttl_seconds']}")
    print(f"  is_stale    : {df['is_stale']}")

    # =========================================================================
    # ASSERTIONS
    # =========================================================================
    _section("Assertion Checks")

    statement = result["statement"]

    # ── Check 1: Required keys ────────────────────────────────────────────────
    missing = REQUIRED_KEYS - result.keys()
    if missing:
        _fail("Required output keys", f"missing: {missing}")
        failures.append(f"Missing keys: {missing}")
    else:
        _pass("All required output keys present")

    # ── Check 2: risk_level == "high" (golden test case) ──────────────────────
    rl = rk["risk_level"]
    if rl == "high":
        _pass("Section 6.2 golden case risk_level", "high")
    else:
        _fail("risk_level", f"expected 'high' for 72h golden case, got '{rl}'")
        failures.append(f"risk_level={rl!r}, expected 'high'")

    # ── Check 3: action_urgency is "immediate" or "high" ──────────────────────
    au = result["action_urgency"]
    if au in ("immediate", "high"):
        _pass("action_urgency for high-risk + high-econ scenario", au)
    else:
        _fail("action_urgency", f"expected 'immediate' or 'high', got '{au}'")
        failures.append(f"action_urgency={au!r}")

    # ── Check 4: Statement mentions BOTH risk AND yield/loss ──────────────────
    has_risk = _contains_any(statement, RISK_WORDS)
    has_yield = _contains_any(statement, YIELD_WORDS)
    if has_risk and has_yield:
        _pass("Synthesis confirmed: statement mentions BOTH risk AND yield/loss")
    else:
        missing_dims = []
        if not has_risk:
            missing_dims.append("risk/blight/disease")
        if not has_yield:
            missing_dims.append("yield/loss/impact")
        _fail("Synthesis failure", f"statement missing: {' and '.join(missing_dims)}")
        failures.append(f"Synthesis check failed: missing {missing_dims}")

    # ── Check 5: Statement includes specific action (fungicide/spray) ─────────
    has_action = _contains_any(statement, ACTION_WORDS)
    if has_action:
        _pass("Practical advice: statement includes specific spray/fungicide action")
    else:
        _fail(
            "Missing practical advice",
            f"statement does not mention any of {ACTION_WORDS}"
        )
        failures.append("No specific action/fungicide mentioned in statement")

    # ── Check 6: Statement includes "(estimate)" disclaimer (Section 12) ──────
    has_estimate = "estimate" in statement.lower()
    if has_estimate:
        _pass("Section 12 compliance: '(estimate)' disclaimer present in statement")
    else:
        _fail("Section 12 compliance", "'(estimate)' not found in statement")
        failures.append("Missing (estimate) disclaimer in statement")

    # ── Check 7: data_freshness TTL == 21600 (6 hours) ────────────────────────
    ttl = df.get("ttl_seconds")
    if ttl == 21600:
        _pass("data_freshness TTL", f"{ttl} seconds (6 hours) for weather-derived risk")
    else:
        _fail("data_freshness TTL", f"expected 21600, got {ttl}")
        failures.append(f"TTL={ttl}, expected 21600")

    # ── Check 8: Economic loss figures present ────────────────────────────────
    if el and el.get("loss_rs_point_per_ha") is not None and el["loss_rs_point_per_ha"] > 0:
        _pass(
            "Economic loss computed",
            f"Rs {el['loss_rs_point_per_ha']:,.0f}/ha at current mandi prices"
        )
    else:
        _fail("Economic loss", "loss_rs_point_per_ha missing or zero")
        failures.append("Economic loss not computed")

    # =========================================================================
    # RESULTS
    # =========================================================================
    _section(
        "RESULTS SUMMARY"
        if not failures else
        f"RESULTS SUMMARY -- {len(failures)} FAILURE(S)"
    )

    if not failures:
        print()
        print("  ALL CHECKS PASSED.")
        print("  Section 6.2 golden case (72h >90% RH) produces HIGH risk as expected.")
        print("  Agent synthesises risk + yield impact into a single combined statement.")
        print("  Statement includes practical fungicide action and (estimate) disclaimer.")
        print("  Economic loss computed correctly with farm yield + mandi price.")
        print("  data_freshness TTL correctly set to 6 hours for weather-derived risk.")
        print()
    else:
        print("\n  FAILURES:")
        for f in failures:
            print(f"    - {f}")
        sys.exit(1)


if __name__ == "__main__":
    run()
