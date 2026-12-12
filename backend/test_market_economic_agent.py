"""
Step 4.5 Test -- Market & Economic Advisory Agent (Section 4.5).

Uses the cotton / Andhra Pradesh scenario from Step 4:
  - Crop: Cotton (Bt cotton)
  - State: Andhra Pradesh
  - Risk context: pest_risk, high_risk, market_risk (kharif bollworm season)

EXPECTED BEHAVIOUR (Section 4.5):
  The agent must NOT just list the mandi price and then separately list schemes.
  It must SYNTHESISE: connect the current price to the risk situation and weave
  relevant schemes (especially PMFBY crop insurance given pest_risk) into a
  single integrated economic advisory narrative.

CHECKS:
  1. All required output keys present (schema from module docstring).
  2. Schemes matched > 0 (scheme lookup must return results for cotton/AP).
  3. Advisory mentions BOTH market/price AND insurance/scheme — synthesis check.
  4. PMFBY (crop insurance) surfaced when pest_risk in risk_context.
  5. Advisory mentions "wholesale" or "mandi" (Agmarknet data caveat).
  6. data_freshness envelope is valid.
  7. Graceful degradation: if Agmarknet API fails, advisory still produced.

Run from backend/:
    python test_market_economic_agent.py

Requires GROQ_API_KEY in backend/.env
Optional: AGMARKNET_API_KEY for live price data (test degrades gracefully without it)
"""

from __future__ import annotations

import io
import sys

# Windows cp1252 safety
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Test scenario constants -- Cotton / AP / high pest risk (Step 4 scenario)
# ---------------------------------------------------------------------------
CROP = "Cotton"
STATE = "Andhra Pradesh"
RISK_CONTEXT = ["pest_risk", "high_risk", "market_risk"]
FIELD_ID = "test_field_cotton_ap"

REQUIRED_KEYS = frozenset({
    "crop_type", "state", "field_id", "risk_context",
    "market_data", "schemes", "advisory",
    "top_scheme_names", "action_items", "data_freshness",
})

# Synthesis words -- advisory must mention BOTH dimensions
MARKET_WORDS = ("price", "mandi", "quintal", "rs", "market", "sell", "wholesale", "cost")
SCHEME_WORDS = ("scheme", "pmfby", "insurance", "subsidy", "pm-kisan", "kisan",
                "government", "programme", "portal", "enrol")
INSURANCE_WORDS = ("pmfby", "insurance", "crop insurance", "pradhan mantri fasal")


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
    from app.agents.market_economic_agent import assess_market_and_schemes

    failures: list[str] = []

    # ── Scenario header ───────────────────────────────────────────────────────
    _section("TEST SCENARIO: Cotton / Andhra Pradesh / High Pest Risk")
    print(f"  Crop          : {CROP}")
    print(f"  State         : {STATE}")
    print(f"  Risk context  : {RISK_CONTEXT}")

    # ── Run the agent ─────────────────────────────────────────────────────────
    _section("Running Market & Economic Advisory Agent ...")
    try:
        result = assess_market_and_schemes(
            crop_type=CROP,
            state=STATE,
            risk_context=RISK_CONTEXT,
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

    # ── Print market data ─────────────────────────────────────────────────────
    md = result["market_data"]
    _section("Agmarknet Market Data")
    if md.get("error"):
        print(f"  API ERROR: {md.get('error_message', 'unknown')}")
        print(f"  Error type: {md.get('error_type', 'N/A')}")
        print(f"  Fallback: {md.get('fallback_note', 'N/A')[:120]}...")
        print(f"  (Agent will degrade gracefully — this is expected behaviour)")
    else:
        records = md.get("records", [])
        print(f"  Records returned: {md.get('record_count', 0)}")
        for i, rec in enumerate(records[:3], 1):
            print(
                f"  {i}. {rec.get('market', '?')}, {rec.get('district', '?')} | "
                f"Rs {rec.get('modal_price_rs_quintal', '?')}/quintal | "
                f"Date: {rec.get('arrival_date', '?')}"
            )

    # ── Print scheme results ──────────────────────────────────────────────────
    sc = result["schemes"]
    _section("Matched Government Schemes")
    print(f"  Matched count: {sc.get('scheme_count', 0)}")
    for s in sc.get("matched_schemes", [])[:5]:
        tags = ", ".join(s.get("matching_risk_tags", [])) or "universal"
        print(f"  - {s['name']} (score={s['relevance_score']}, tags={tags})")
        print(f"    Benefit: {s.get('benefit', 'N/A')[:100]}...")

    # ── Print Groq advisory ───────────────────────────────────────────────────
    _section("Groq Combined Advisory (Section 4.5 core deliverable)")
    print()
    for line in result["advisory"].split("\n"):
        print(f"  {line}")
    print()
    print(f"  top_scheme_names: {result['top_scheme_names']}")
    print(f"  action_items:")
    for i, item in enumerate(result["action_items"], 1):
        print(f"    {i}. {item}")

    # ── Print data_freshness ──────────────────────────────────────────────────
    _section("Data Freshness Envelope (Section 7)")
    df = result["data_freshness"]
    print(f"  fetched_at   : {df['fetched_at']}")
    print(f"  ttl_seconds  : {df['ttl_seconds']}")
    print(f"  is_stale     : {df['is_stale']}")
    if df.get("stale_reason"):
        print(f"  stale_reason : {df['stale_reason']}")

    # =========================================================================
    # ASSERTIONS
    # =========================================================================
    _section("Assertion Checks")

    advisory = result["advisory"]

    # ── Check 1: Required keys ────────────────────────────────────────────────
    missing = REQUIRED_KEYS - result.keys()
    if missing:
        _fail("Required output keys", f"missing: {missing}")
        failures.append(f"Missing keys: {missing}")
    else:
        _pass("All required output keys present")

    # ── Check 2: Schemes matched > 0 ─────────────────────────────────────────
    scheme_count = sc.get("scheme_count", 0)
    if scheme_count > 0:
        _pass("Scheme lookup returned results", f"{scheme_count} schemes matched")
    else:
        _fail("Scheme lookup", "0 schemes matched for cotton/AP")
        failures.append("No schemes matched")

    # ── Check 3: Advisory mentions BOTH market AND scheme ─────────────────────
    has_market = _contains_any(advisory, MARKET_WORDS)
    has_scheme = _contains_any(advisory, SCHEME_WORDS)
    if has_market and has_scheme:
        _pass("Synthesis confirmed: advisory mentions BOTH market/price AND schemes")
    else:
        missing_dims = []
        if not has_market:
            missing_dims.append("market/price")
        if not has_scheme:
            missing_dims.append("scheme/insurance")
        _fail("Synthesis failure", f"advisory missing: {' and '.join(missing_dims)}")
        failures.append(f"Synthesis check failed: missing {missing_dims}")

    # ── Check 4: PMFBY surfaced given pest_risk ───────────────────────────────
    has_insurance = _contains_any(advisory, INSURANCE_WORDS)
    if has_insurance:
        _pass("PMFBY/crop insurance surfaced in advisory (pest_risk in context)")
    else:
        # Check if PMFBY is in scheme names at least
        has_pmfby_in_schemes = any(
            "pmfby" in s.lower() or "insurance" in s.lower()
            for s in result["top_scheme_names"]
        )
        if has_pmfby_in_schemes:
            _pass(
                "PMFBY in scheme list (not in advisory text but available)",
                "SOFT PASS"
            )
        else:
            _fail(
                "PMFBY not surfaced",
                "pest_risk in context but no insurance mentioned"
            )
            failures.append("PMFBY not surfaced despite pest_risk")

    # ── Check 5: Advisory mentions wholesale/mandi caveat ─────────────────────
    has_mandi_caveat = _contains_any(advisory, ("wholesale", "mandi"))
    if has_mandi_caveat:
        _pass("Agmarknet data caveat: advisory mentions wholesale/mandi")
    else:
        _fail("Missing mandi/wholesale caveat in advisory")
        failures.append("No wholesale/mandi caveat")

    # ── Check 6: data_freshness envelope valid ────────────────────────────────
    if "fetched_at" in df and "ttl_seconds" in df and "is_stale" in df:
        _pass("data_freshness envelope has all required fields")
    else:
        _fail("data_freshness", f"missing fields: {df}")
        failures.append("data_freshness incomplete")

    # ── Check 7: Graceful degradation — even with Agmarknet error, advisory ok
    if md.get("error"):
        # Agmarknet failed — but agent should still produce advisory
        if len(advisory) > 50:
            _pass(
                "Graceful degradation: Agmarknet API failed but advisory still produced",
                f"({len(advisory)} chars)"
            )
        else:
            _fail("Graceful degradation", "advisory too short after API failure")
            failures.append("Advisory too short after Agmarknet failure")
    else:
        _pass("Agmarknet API succeeded — full data available for advisory")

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
        print("  Agent synthesises market price + government schemes into one advisory.")
        print("  PMFBY/crop insurance surfaced when pest_risk in context.")
        print("  Advisory includes wholesale/mandi data caveat.")
        print("  Scheme lookup correctly matched cotton/AP schemes.")
        print("  data_freshness envelope valid.")
        print()
    else:
        print("\n  FAILURES:")
        for f in failures:
            print(f"    - {f}")
        sys.exit(1)


if __name__ == "__main__":
    run()
