"""
Market & Economic Advisory Agent for AgriSense AI — Section 4.5.

LLM-driven reasoning agent. Calls two deterministic tools, then reasons over
BOTH outputs together using Groq to produce a single integrated advisory that
connects market price + government scheme context — NOT two separate summaries.

Tool call chain (Section 5):
  1. Agmarknet Price Fetch   → current mandi price, arrival_date, market
  2. Government Scheme Lookup → matched schemes with relevance scores

Groq then answers the farmer's implicit economic question:
  "Given today's price and my risk situation, what government programmes can
   protect me, and what should I do financially this season?"

Key synthesis rules:
  - When risk context includes "pest_risk" / "disease_risk" / "high_risk":
    surface PMFBY crop insurance prominently + link price to potential loss
  - When mandi price is below MSP or declining: flag price-support schemes
  - When Agmarknet API fails: degrade gracefully, still show scheme advice

Output schema (all keys always present):
  {
    "crop_type":          str,
    "state":              str,
    "field_id":           str | None,
    "risk_context":       list[str],
    "market_data":        dict,           # raw agmarknet_tool output
    "schemes":            dict,           # raw scheme_lookup_tool output
    "advisory":           str,            # Groq synthesis — core deliverable
    "top_scheme_names":   list[str],      # quick-access scheme name list
    "action_items":       list[str],      # extracted from advisory
    "data_freshness":     dict,           # Section 7 envelope
  }

Architecture notes
------------------
- Uses Groq compound-beta / compound-beta-mini.
- Agmarknet has 24-hour TTL (Section 7); scheme data has 30-day TTL.
- Per Section 12: Agmarknet formatting is inconsistent — normalised by the tool.
- Per Section 12: prices are wholesale mandi arrivals, NOT retail; the agent
  MUST surface this caveat in the advisory.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.tools.agmarknet_tool import fetch_mandi_price
from app.tools.scheme_lookup_tool import lookup_schemes

# ── Load environment variables ────────────────────────────────────────────────
load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger(__name__)

# ── Model config ──────────────────────────────────────────────────────────────
_GROQ_MODEL_PRIMARY = "openai/gpt-oss-20b"
_GROQ_MODEL_FALLBACK = "qwen/qwen3.8-27b"
_MAX_TOKENS = 1024
_TEMPERATURE = 0.15

# ── System prompt ─────────────────────────────────────────────────────────────
_SYSTEM_PROMPT = """\
You are an agricultural economist embedded in an AI advisory system for Indian farmers.

You will receive:
  - MARKET DATA: today's wholesale mandi price (from Agmarknet / data.gov.in), or
    an error if the API was unreachable. Prices are Rs per quintal (100 kg).
  - GOVERNMENT SCHEMES: matched subsidies, insurance, and income-support programmes
    relevant to this farmer's crop, state, and risk context, sorted by relevance.
  - RISK CONTEXT: the current season risk tags (pest_risk, drought, market_risk, etc.)

YOUR TASK is to write a single, integrated economic advisory that:
1. States the current mandi price and what it means for the farmer (above MSP? declining?).
   If price data was unavailable, say so and suggest checking eNAM.
2. Connects the price to the farmer's risk situation — e.g., "at Rs X/quintal with
   high pest risk, your financial exposure per hectare is approximately Rs Y."
3. Surfaces the MOST RELEVANT 2-3 schemes by name, with ONE actionable sentence each:
   what the scheme does AND how to apply (portal, CSC centre, bank).
4. When pest/disease/crop-loss risk is present, explicitly recommend PMFBY (crop
   insurance) if it appeared in the matched schemes, and explain the deadline urgency.
5. Close with 2-3 concrete action items for this week.

CRITICAL RULES:
- DO NOT list schemes in a bullet-point catalogue — weave them into the market narrative.
- Mention that mandi prices are WHOLESALE (not retail) per Agmarknet data caveat.
- If Agmarknet data was stale or unavailable, acknowledge it honestly.
- Write as a trusted agricultural extension officer, not a generic chatbot.
- Maximum 300 words. Plain text only — no headers, no bullets, no markdown.
"""


def _build_user_message(
    crop_type: str,
    state: str,
    risk_context: list[str],
    market_data: dict[str, Any],
    schemes: dict[str, Any],
) -> str:
    """Build the structured context block sent to Groq."""
    # ── Market data section ────────────────────────────────────────────────────
    if market_data.get("error"):
        market_block = (
            f"  Status          : API ERROR — {market_data.get('error_message', 'unknown')}\n"
            f"  Fallback note   : {market_data.get('fallback_note', 'Check eNAM portal.')}"
        )
    else:
        records = market_data.get("records", [])
        if records:
            top = records[0]
            market_block = (
                f"  Commodity       : {top.get('commodity', crop_type)}\n"
                f"  Market          : {top.get('market', 'N/A')}, "
                f"{top.get('district', 'N/A')}, {top.get('state', state)}\n"
                f"  Arrival date    : {top.get('arrival_date', 'N/A')}\n"
                f"  Modal price     : Rs {top.get('modal_price_rs_quintal', 'N/A')}/quintal\n"
                f"  Min price       : Rs {top.get('min_price_rs_quintal', 'N/A')}/quintal\n"
                f"  Max price       : Rs {top.get('max_price_rs_quintal', 'N/A')}/quintal\n"
                f"  Price unit      : {top.get('price_unit', 'Rs/quintal')}\n"
                f"  Records found   : {market_data.get('record_count', 0)}"
            )
            if len(records) > 1:
                other_markets = ", ".join(
                    f"{r.get('market', '?')} Rs {r.get('modal_price_rs_quintal', '?')}"
                    for r in records[1:4]
                )
                market_block += f"\n  Other markets   : {other_markets}"
        else:
            market_block = "  Status          : No records returned for this query."

    # ── Schemes section ────────────────────────────────────────────────────────
    scheme_lines = []
    for s in schemes.get("matched_schemes", []):
        tags = ", ".join(s.get("matching_risk_tags", [])) or "universal"
        scheme_lines.append(
            f"  - {s['name']} (score={s['relevance_score']}, tags={tags})\n"
            f"    Type       : {s.get('type', 'N/A')}\n"
            f"    Benefit    : {s.get('benefit', 'N/A')}\n"
            f"    Eligibility: {s.get('eligibility', 'N/A')}\n"
            f"    How to apply: {s.get('how_to_apply', 'N/A')}\n"
            f"    Note       : {s.get('important_note', 'N/A')}"
        )
    scheme_block = "\n".join(scheme_lines) if scheme_lines else "  No matching schemes found."

    return f"""\
CROP: {crop_type}
STATE: {state}
RISK CONTEXT: {', '.join(risk_context) if risk_context else 'none (baseline)'}

MARKET DATA (Agmarknet — wholesale mandi prices):
{market_block}

GOVERNMENT SCHEMES (matched, sorted by relevance):
{scheme_block}

Write your integrated market + scheme advisory now:
"""


def _call_groq(system_prompt: str, user_message: str, api_key: str) -> str | None:
    """Call Groq with primary model, fall back to mini. Returns None if all models fail."""
    for model_name in (_GROQ_MODEL_PRIMARY, _GROQ_MODEL_FALLBACK):
        try:
            llm_kwargs: dict[str, Any] = {
                "model": model_name,
                "api_key": api_key,
                "max_tokens": _MAX_TOKENS,
                "temperature": _TEMPERATURE,
                "timeout": 20.0,
            }
            if "gpt-oss" in model_name:
                llm_kwargs["reasoning_effort"] = "low"
            llm = ChatGroq(**llm_kwargs)
            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message),
            ])
            content = (response.content or "").strip()
            if not content:
                raise ValueError(f"Empty response from {model_name}")
            logger.debug("Groq responded with model=%s", model_name)
            return content
        except Exception as exc:
            logger.warning("Groq model %s failed: %s — trying fallback.", model_name, exc)
    logger.error("Both Groq models failed — will use deterministic fallback advisory.")
    return None


def _build_fallback_advisory(
    crop_type: str,
    state: str,
    market_data: dict[str, Any],
    schemes: dict[str, Any],
    risk_context: list[str],
) -> str:
    """Deterministic fallback advisory when Groq is unavailable."""
    parts: list[str] = []

    # Market price section
    if market_data.get("error"):
        parts.append(
            f"Agmarknet mandi price data is currently unavailable for {crop_type} in {state}. "
            "Please check the eNAM portal (enam.gov.in) for current wholesale prices before making selling decisions."
        )
    else:
        records = market_data.get("records", [])
        if records:
            top = records[0]
            modal = top.get("modal_price_rs_quintal", "N/A")
            market_name = top.get("market", "local mandi")
            parts.append(
                f"Current wholesale mandi price for {crop_type} at {market_name}, {state}: "
                f"Rs {modal}/quintal (Agmarknet wholesale rate — not retail price)."
            )

    # Scheme section
    matched = schemes.get("matched_schemes", [])
    if matched:
        scheme_names = ", ".join(s["name"] for s in matched[:3])
        parts.append(
            f"Relevant government schemes for your situation: {scheme_names}. "
            "Contact your nearest CSC centre or Krishi Vigyan Kendra to enrol."
        )
        if any("pmfby" in s.get("name", "").lower() or "fasal bima" in s.get("name", "").lower() for s in matched):
            parts.append(
                "PMFBY (Pradhan Mantri Fasal Bima Yojana) crop insurance is applicable — "
                "enrol before the season deadline through your bank branch or Common Service Centre."
            )

    # Risk context note
    if "pest_risk" in risk_context or "disease_risk" in risk_context:
        parts.append(
            "High pest/disease risk this season increases your financial exposure. "
            "Ensure crop insurance is active to protect against potential yield losses."
        )

    parts.append(
        "(Advisory generated from deterministic rules — Groq LLM was temporarily unavailable. "
        "Refresh for a full AI-generated economic analysis.)"
    )

    return " ".join(parts)


def _extract_action_items(advisory: str) -> list[str]:
    """Pull 2-4 actionable sentences from the Groq advisory."""
    sentences = [
        s.strip() for s in advisory.replace("\n", " ").split(". ")
        if len(s.strip()) > 20
    ]
    action_words = (
        "apply", "enrol", "enroll", "register", "visit", "contact", "check",
        "sell", "insure", "claim", "portal", "csc", "bank", "deadline",
        "submit", "ensure", "kisan", "enam", "mandi",
    )
    actions = [s for s in sentences if any(w in s.lower() for w in action_words)]
    return actions[:4] if actions else sentences[:3]


# ── Public interface ───────────────────────────────────────────────────────────

def assess_market_and_schemes(
    crop_type: str,
    state: str = "Andhra Pradesh",
    *,
    district: str | None = None,
    risk_context: list[str] | None = None,
    field_id: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """
    Run the Market & Economic Advisory Agent for a farmer's crop and region.

    Calls Agmarknet for the current mandi price, then the scheme lookup tool
    with crop, state, and risk context, and finally asks Groq to reason over
    both into a single integrated advisory.

    Parameters
    ----------
    crop_type : Commodity name for Agmarknet (e.g. "Cotton", "Wheat").
    state     : Farmer's state (default "Andhra Pradesh").
    district  : Optional district filter for Agmarknet.
    risk_context : List of risk tags for scheme matching and advisory tone.
        e.g. ["pest_risk", "high_risk", "market_risk"].
    field_id  : Optional pass-through identifier.
    api_key   : Groq API key; falls back to GROQ_API_KEY env var.

    Returns
    -------
    Dict matching the output schema documented in the module docstring.
    """
    key = api_key or os.environ.get("GROQ_API_KEY")
    if not key:
        raise EnvironmentError(
            "GROQ_API_KEY is not set. Add it to backend/.env or pass api_key=."
        )

    risk_context = risk_context or []

    # ── Step 1: Agmarknet price fetch ──────────────────────────────────────────
    logger.debug("Fetching mandi price: commodity=%s state=%s", crop_type, state)
    market_data = fetch_mandi_price(
        commodity=crop_type,
        state=state,
        district=district,
    )
    if market_data.get("error"):
        logger.warning(
            "Agmarknet API error: %s — agent will degrade gracefully.",
            market_data.get("error_message"),
        )
    else:
        logger.debug(
            "Agmarknet: %d records for %s/%s",
            market_data.get("record_count", 0), crop_type, state,
        )

    # ── Step 2: Scheme lookup ──────────────────────────────────────────────────
    logger.debug("Looking up schemes: crop=%s state=%s risk=%s", crop_type, state, risk_context)
    schemes = lookup_schemes(
        crop_type=crop_type,
        state=state,
        risk_context=risk_context,
    )
    logger.debug("Matched %d schemes.", schemes.get("scheme_count", 0))

    # ── Step 3: Groq reasoning ─────────────────────────────────────────────────
    logger.debug("Calling Groq for market-scheme synthesis …")
    groq_used = False
    advisory: str
    if key:
        user_msg = _build_user_message(
            crop_type=crop_type,
            state=state,
            risk_context=risk_context,
            market_data=market_data,
            schemes=schemes,
        )
        groq_result = _call_groq(_SYSTEM_PROMPT, user_msg, key)
        if groq_result:
            advisory = groq_result
            groq_used = True
            logger.debug("Groq advisory received (%d chars).", len(advisory))
        else:
            advisory = _build_fallback_advisory(crop_type, state, market_data, schemes, risk_context)
            logger.info("Using deterministic fallback advisory (Groq unavailable).")
    else:
        advisory = _build_fallback_advisory(crop_type, state, market_data, schemes, risk_context)
        logger.info("No GROQ_API_KEY — using deterministic fallback advisory.")

    # ── Step 4: Post-process ───────────────────────────────────────────────────
    top_scheme_names = [
        s["name"] for s in schemes.get("matched_schemes", [])[:4]
    ]
    action_items = _extract_action_items(advisory)

    # ── Step 5: Data freshness envelope (Section 7) ───────────────────────────
    # Take the MINIMUM TTL of the two data sources
    market_ttl = market_data.get("freshness", {}).get("ttl_seconds", 86400)
    scheme_ttl = schemes.get("freshness", {}).get("ttl_seconds", 30 * 86400)
    effective_ttl = min(market_ttl, scheme_ttl)

    # If Agmarknet returned an error OR Groq was unavailable, the overall envelope is stale
    is_stale = bool(market_data.get("error")) or not groq_used

    data_freshness = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": effective_ttl,
        "is_stale": is_stale,
        "stale_reason": (
            f"Agmarknet API error: {market_data.get('error_message', 'unknown')}"
            if is_stale else None
        ),
        "sources": {
            "agmarknet": market_data.get("freshness", {}),
            "schemes":   schemes.get("freshness", {}),
            "advisory":  "groq_compound-beta",
        },
    }

    return {
        "crop_type":        crop_type.lower(),
        "state":            state,
        "field_id":         field_id,
        "risk_context":     risk_context,
        "market_data":      market_data,
        "schemes":          schemes,
        "advisory":         advisory,
        "top_scheme_names": top_scheme_names,
        "action_items":     action_items,
        "data_freshness":   data_freshness,
    }
