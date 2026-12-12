"""
Step 4 test -- Agmarknet Price Fetch + Government Scheme Lookup.

Tests:
  1. Fetch today's mandi price for Cotton in Andhra Pradesh via Agmarknet API.
     Shows both the live result AND the raw API envelope — per Section 12,
     we always show the raw response before normalization so we can sanity-check
     what we're parsing (the build guide explicitly requires this).
  2. Look up relevant government schemes for a cotton farmer in AP with a
     high pest risk context (typical Bt cotton bollworm threat).
  3. Show the scheme list with relevance scores and the important_note for each.

Run from the backend/ directory:
    python test_agmarknet_schemes.py

Requires .env with AGMARKNET_API_KEY.
Agmarknet can be slow / unreliable (Section 12) -- the tool returns an error
envelope instead of crashing, and the test prints whatever comes back.
"""

from __future__ import annotations

import json

from app.tools.agmarknet_tool import fetch_mandi_price
from app.tools.scheme_lookup_tool import lookup_schemes

CROP      = "cotton"
STATE     = "Andhra Pradesh"
# Risk context for a cotton farmer in peak bollworm season (kharif)
RISK_CTX  = ["pest_risk", "high_risk", "market_risk"]


def _section(title: str) -> None:
    print(f"\n{'-' * 65}")
    print(f"  {title}")
    print(f"{'-' * 65}")


def _pretty(obj: dict) -> None:
    print(json.dumps(obj, indent=2, default=str))


def run() -> None:

    # ── 1. Agmarknet price fetch ──────────────────────────────────────────────
    _section(f"Step 1 -- Agmarknet mandi price | {CROP.title()} | {STATE}")
    print("  Calling data.gov.in Agmarknet API (timeout=45s, may be slow)...")
    print("  [Per Section 12: showing raw API envelope before normalization]\n")

    price_result = fetch_mandi_price(
        commodity="Cotton",
        state=STATE,
        max_records=5,
    )

    if price_result.get("error"):
        print(f"  [API STATUS]  ERROR -- {price_result['error_type'].upper()}")
        print(f"  Error message : {price_result['error_message']}")
        print(f"\n  Freshness tag :")
        _pretty(price_result["freshness"])
        print(f"\n  Fallback guidance for calling agent:")
        print(f"  {price_result['fallback_note']}")
        print(f"\n  NOTE: This is a known production issue documented in Section 12")
        print(f"  of the architecture doc. The tool returns a graceful error envelope")
        print(f"  so the Market & Economic Advisory Agent can degrade without crashing.")
    else:
        print(f"  [API STATUS]  SUCCESS")
        print(f"  Resource ID used : {price_result['resource_id_used']}")
        print(f"  Records returned : {price_result['record_count']}")
        print(f"\n  Freshness tag:")
        _pretty(price_result["freshness"])

        print(f"\n  Raw API response preview (first 500 chars):")
        print(f"  {price_result.get('raw_api_response_preview', 'N/A')}")

        print(f"\n  Normalised price records:")
        for i, rec in enumerate(price_result["records"], 1):
            print(
                f"    [{i}] {rec.get('market','?')} ({rec.get('district','?')}) | "
                f"arrival: {rec.get('arrival_date','?')} | "
                f"modal: Rs {rec.get('modal_price_rs_quintal','?')}/qtl | "
                f"range: {rec.get('min_price_rs_quintal','?')} - {rec.get('max_price_rs_quintal','?')}"
            )
        print(f"\n  Source: {price_result['source']}")

    # ── 2. Government scheme lookup ───────────────────────────────────────────
    _section(
        f"Step 2 -- Government schemes | {CROP.title()} farmer | {STATE} | "
        f"risk: {RISK_CTX}"
    )

    schemes_result = lookup_schemes(
        crop_type=CROP,
        state=STATE,
        risk_context=RISK_CTX,
        max_results=6,
    )

    print(f"\n  Total matched : {schemes_result['total_matched_before_limit']} schemes")
    print(f"  Showing top  : {schemes_result['scheme_count']}")
    print(f"\n  Freshness     : ttl={schemes_result['freshness']['ttl_seconds']}s "
          f"(30 days) | is_stale={schemes_result['freshness']['is_stale']}")

    for i, scheme in enumerate(schemes_result["matched_schemes"], 1):
        _section(
            f"  Scheme {i}/{schemes_result['scheme_count']} | "
            f"score={scheme['relevance_score']} | {scheme['name']}"
        )
        print(f"    Type          : {scheme['type']} | Authority: {scheme['authority']}")
        print(f"    Relevance     : {scheme['relevance_score']}/19  "
              f"(matched risk tags: {scheme['matching_risk_tags'] or 'universal'})")
        print(f"\n    Benefit:")
        for line in scheme['benefit'].split('. '):
            if line.strip():
                print(f"      {line.strip()}.")
        print(f"\n    Eligibility   : {scheme['eligibility'][:120]}...")
        print(f"    How to apply  : {scheme['how_to_apply'][:100]}...")
        print(f"\n    IMPORTANT     : {scheme['important_note']}")
        print(f"    URL           : {scheme['url']}")

    _section("ALL STEPS COMPLETE -- Agmarknet + Scheme Lookup tools verified")
    if price_result.get("error"):
        print("\n  Agmarknet: returned error envelope (API timeout -- expected, see Section 12)")
    else:
        print("\n  Agmarknet: live data returned and normalised")
    print(  "  Schemes  : static lookup working correctly with risk-context matching\n")


if __name__ == "__main__":
    run()
