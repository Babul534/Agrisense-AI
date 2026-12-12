"""
Risk & Yield Impact Agent for AgriSense AI — Section 4.4.

LLM-driven reasoning agent. Calls two deterministic tools in sequence, then
reasons over BOTH outputs together using Groq to produce a single combined
risk + yield-impact statement — NOT raw scores or a plain list of facts.

Tool call chain (Section 5):
  1. Agronomic Risk Model Tool  → risk_level, risk_score, explanation
     - late blight : Smith Period / BLITECAST (Smith 1956; Krause et al. 1975)
     - generic fungal : humidity-temperature band rule (Agrios 2005)
  2. Yield-Loss Lookup Tool     → yield_loss_min_pct, yield_loss_max_pct,
                                   yield_loss_point_pct, economic_impact

Groq then answers the key agronomic question:
  "Given the risk level and the estimated yield loss at this stage, how urgent
   is intervention, what should the farmer do, and what is the financial stake?"

Output schema (all keys always present):
  {
    "disease_type":     str,
    "crop_stage":       str,
    "field_id":         str | None,
    "risk":             dict,   # raw risk_model_tool output
    "yield_impact":     dict,   # raw yield_loss_tool output
    "economic_loss":    dict | None,  # only when yield_kg_per_ha + price supplied
    "statement":        str,    # Groq synthesis — the core deliverable
    "action_urgency":   str,    # "immediate" | "high" | "medium" | "low" | "none"
    "recommended_actions": list[str],
    "data_freshness":   dict,   # Section 7 envelope
  }

Architecture notes
------------------
- Uses Groq compound-beta for reasoning (fast, available on this API key).
- compound-beta-mini is the fallback.
- Per Section 12: all yield-loss figures are ESTIMATES and must be presented
  as ranges, never as guaranteed predictions.
- Per Section 7: weather-derived risk is time-sensitive (TTL: 6 h). Yield-loss
  tables are static (no TTL needed).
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

from app.tools.risk_model_tool import (
    assess_generic_fungal_risk,
    assess_late_blight_risk,
)
from app.tools.yield_loss_tool import (
    get_economic_loss_estimate,
    get_yield_loss_estimate,
)

# ── Load environment variables ────────────────────────────────────────────────
load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger(__name__)

# ── Model config ──────────────────────────────────────────────────────────────
_GROQ_MODEL_PRIMARY = "openai/gpt-oss-20b"
_GROQ_MODEL_FALLBACK = "qwen/qwen3.8-27b"
_MAX_TOKENS = 1024
_TEMPERATURE = 0.15   # low → consistent, factual statements

# ── Section 7: data freshness TTL for weather-derived risk ────────────────────
_WEATHER_RISK_TTL_SECONDS = 6 * 3600   # 6 hours

# ── System prompt ─────────────────────────────────────────────────────────────
# Designed to produce a COMBINED statement, not two separate paragraphs.
# Must mention: risk level + mechanism + yield-loss range + financial stake +
# specific action with timing.
_SYSTEM_PROMPT = """\
You are an expert plant pathologist and crop economist embedded in an AI advisory system for Indian farmers.

You will receive:
  - RISK ASSESSMENT: the computed disease risk level, risk score, model explanation, and spray recommendation
  - YIELD IMPACT: the estimated yield loss percentage range at the current crop stage and severity, with economic impact label
  - Optional: actual farm economics (yield per hectare, current mandi price, computed monetary loss range)

YOUR TASK is to write a single, integrated advisory statement that:
1. States the risk level AND its probable yield consequence in ONE opening sentence.
   Example: "High late blight risk (BLITECAST: 1.5 Smith Periods, risk score 0.87) threatens an estimated 20–40% yield loss if untreated."
2. Explains WHY this stage is critical — what biological process is under threat.
3. States the specific intervention with timing: WHAT to apply, HOW MUCH, and WHEN.
4. If economic figures are provided, quantify the financial stake (e.g., "Rs 45,000–90,000 per hectare at current mandi prices").
5. Closes with the action urgency level (Immediate / High / Medium / Low).

CRITICAL RULES:
- DO NOT write separate paragraphs for risk and for yield impact — combine them in every sentence.
- If a pathogen-specific forecast model is not available for the detected disease (e.g., Rose Black Spot), you MUST state this limitation clearly in your opening (e.g., note that because no disease-specific model exists in the database, the analysis uses generic fungal environmental parameters).
- NEVER substitute an unrelated disease model (such as late blight or BLITECAST) for a different crop or disease.
- Risk scores and loss percentages must appear as ranges, never as single-point predictions.
- Mark all yield figures with "(estimate)" per regulatory guidelines.
- If risk is low, say so clearly — do not inflate urgency to sound important.
- Write in plain English as a field agronomist would speak to a farmer.
- Maximum 250 words. No headers, no bullet points, no markdown.
"""


def _build_user_message(
    disease_type: str,
    crop_stage: str,
    risk: dict[str, Any],
    yield_impact: dict[str, Any],
    economic_loss: dict[str, Any] | None,
) -> str:
    """Build the structured context block sent to Groq."""
    econ_block = ""
    if economic_loss is not None:
        econ_block = f"""
FARM ECONOMICS:
  Expected yield         : {economic_loss.get('yield_kg_per_ha', 'N/A'):,.0f} kg/ha
  Current mandi price    : Rs {economic_loss.get('price_rs_per_kg', 'N/A')}/kg
  Estimated monetary loss: Rs {economic_loss.get('loss_rs_min_per_ha', 0):,.0f} – {economic_loss.get('loss_rs_max_per_ha', 0):,.0f} /ha
  Monetary loss midpoint : Rs {economic_loss.get('loss_rs_point_per_ha', 0):,.0f} /ha  (estimate)
  Economic urgency       : {economic_loss.get('economic_urgency', 'N/A')}"""

    limitation_block = ""
    if not risk.get("disease_specific_model_available", True) or not yield_impact.get("disease_specific_model_available", True):
        limitation = risk.get("model_limitation") or yield_impact.get("model_limitation")
        limitation_block = f"""
MODEL LIMITATION NOTICE:
  Specific model status  : NOT AVAILABLE in database for '{disease_type}'.
  Fallback model used    : Generic fungal environmental infection model (Agrios 2005) & baseline yield loss table.
  Limitation details     : {limitation}
  MANDATORY INSTRUCTION : You MUST explicitly state in your opening that no specific predictive model exists in the reference database for '{disease_type}', and that this risk evaluation is based on generic fungal environmental criteria."""

    return f"""\
RISK ASSESSMENT ({risk.get('model', 'N/A')}):
  Disease type           : {disease_type}
  Risk level             : {risk['risk_level']}
  Risk score             : {risk['risk_score']} / 1.0
  Model explanation      : {risk.get('explanation', 'N/A')}
  Tool recommendation    : {risk.get('recommendation', 'N/A')}
{limitation_block}

YIELD IMPACT (at current stage: {crop_stage}):
  Severity               : {yield_impact['severity']}
  Yield loss range       : {yield_impact['yield_loss_min_pct']}% – {yield_impact['yield_loss_max_pct']}%  (estimate)
  Yield loss midpoint    : {yield_impact['yield_loss_point_pct']}%  (estimate)
  Economic impact label  : {yield_impact['economic_impact']}
  Pathogen               : {yield_impact.get('pathogen', 'N/A')}
  Stage notes            : {yield_impact.get('notes', 'N/A')}
  Confidence             : {yield_impact.get('confidence', 'N/A')}
{econ_block}

Write your combined risk + yield-impact advisory statement now:
"""


def _call_groq(system_prompt: str, user_message: str, api_key: str) -> str:
    """Call Groq with primary model, fall back to mini."""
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
            logger.warning("Groq model %s failed: %s", model_name, exc)
    raise RuntimeError(
        "Both Groq models failed. Check GROQ_API_KEY and network connectivity."
    )


def _infer_urgency(risk: dict, yield_impact: dict, economic_loss: dict | None) -> str:
    """
    Derive an action urgency label from risk level and economic impact.
    Returns "immediate" | "high" | "medium" | "low" | "none".
    """
    risk_level = risk.get("risk_level", "low")
    econ_impact = yield_impact.get("economic_impact", "low")

    if risk_level == "high" and econ_impact in ("high", "critical"):
        return "immediate"
    if risk_level == "high":
        return "high"
    if risk_level == "moderate" and econ_impact in ("high", "critical", "medium"):
        return "high"
    if risk_level == "moderate":
        return "medium"
    if risk_level == "low" and econ_impact in ("high", "critical"):
        return "medium"
    if risk_level == "low":
        return "low"
    return "none"


def _extract_actions(statement: str) -> list[str]:
    """Pull 2-4 actionable sentences from the Groq statement."""
    sentences = [s.strip() for s in statement.replace("\n", " ").split(". ") if len(s.strip()) > 20]
    action_words = ("apply", "spray", "scout", "monitor", "avoid", "fungicid",
                    "immediate", "within", "within 24", "do not", "ensure", "harvest")
    actions = [s for s in sentences if any(w in s.lower() for w in action_words)]
    return (actions[:4] if actions else sentences[:3])


# ── Public interface ───────────────────────────────────────────────────────────

def assess_risk_and_yield_impact(
    disease_type: str,
    crop_stage: str,
    *,
    # Risk model inputs — choose one mode:
    # Mode A: BLITECAST (late_blight)
    consecutive_hours_favourable: float | None = None,
    temperature_c: float | None = None,
    relative_humidity_pct: float | None = None,
    # Mode B: generic fungal (requires rh + temp, hours optional)
    consecutive_hours_above_threshold: float = 0.0,
    # Yield-loss inputs
    severity: str | None = None,          # override; if None, inferred from risk_level
    # Optional economic calculation
    yield_kg_per_ha: float | None = None,
    price_rs_per_kg: float | None = None,
    # Metadata
    field_id: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """
    Run the Risk & Yield Impact Agent for a given field and disease scenario.

    Calls risk_model_tool then yield_loss_tool, then asks Groq to reason over
    both together into a single combined advisory statement — not two separate
    outputs.

    Parameters
    ----------
    disease_type : "late_blight" or "generic_fungal" (or any disease in
        yield_loss_tables.json). Determines which risk model is called.
    crop_stage   : Growth stage key matching yield_loss_tables.json entries
        (e.g. "flowering", "vegetative", "grain_fill_early").
    consecutive_hours_favourable : Hours where BOTH temp in [10-24°C] AND RH
        >= 90% — used for late_blight BLITECAST model.
    temperature_c / relative_humidity_pct : Current conditions for either model.
    consecutive_hours_above_threshold : Hours in favourable band for generic_fungal.
    severity : Override the severity level derived from risk_level. If None, the
        risk_level from the risk tool maps to severity automatically.
    yield_kg_per_ha / price_rs_per_kg : When both supplied, monetary loss is
        computed and included in both the output and the Groq context.
    field_id : Optional pass-through identifier.
    api_key : Groq API key; falls back to GROQ_API_KEY env var.

    Returns
    -------
    Dict matching the output schema documented in the module docstring.
    """
    key = api_key or os.environ.get("GROQ_API_KEY")
    if not key:
        raise EnvironmentError(
            "GROQ_API_KEY is not set. Add it to backend/.env or pass api_key=."
        )

    # ── Step 1: Risk model tool ────────────────────────────────────────────────
    logger.debug("Running risk model tool: disease=%s", disease_type)

    normalized_disease = (disease_type or "").lower().strip()
    is_late_blight = normalized_disease in ("late_blight", "potato_late_blight", "tomato_late_blight")

    if is_late_blight:
        if consecutive_hours_favourable is None:
            raise ValueError(
                "consecutive_hours_favourable is required for disease_type='late_blight'."
            )
        risk = assess_late_blight_risk(
            consecutive_hours_favourable=consecutive_hours_favourable,
            temperature_c=temperature_c,
            relative_humidity_pct=relative_humidity_pct,
        )
        risk["disease_specific_model_available"] = True
        risk["model_limitation"] = None
    else:
        # generic_fungal or condition without dedicated model in reference data (e.g., Rose Black Spot)
        if relative_humidity_pct is None or temperature_c is None:
            raise ValueError(
                "relative_humidity_pct and temperature_c are required for "
                f"risk assessment of '{disease_type}'."
            )
        risk = assess_generic_fungal_risk(
            relative_humidity_pct=relative_humidity_pct,
            temperature_c=temperature_c,
            consecutive_hours_above_threshold=consecutive_hours_above_threshold,
        )
        if normalized_disease == "generic_fungal":
            risk["disease_specific_model_available"] = True
            risk["model_limitation"] = None
        else:
            risk["disease_specific_model_available"] = False
            risk["model_limitation"] = (
                f"No specific epidemiological forecast model exists for '{disease_type}'. "
                f"Evaluated environmental risk using generic fungal temperature-humidity rules (Agrios 2005)."
            )
            risk["model"] = f"Generic fungal humidity-temp model (Agrios 2005) [Specific model unavailable for {disease_type}]"
            risk["explanation"] = f"Note: Specific model unavailable for '{disease_type}'. Baseline generic fungal risk: " + risk.get("explanation", "")

    risk_level: str = risk["risk_level"]
    risk_score: float = risk["risk_score"]
    logger.debug("Risk result: level=%s score=%.3f", risk_level, risk_score)

    # ── Step 2: Yield-loss tool ────────────────────────────────────────────────
    # Map risk_level → severity if not overridden by caller
    # "low" risk → "low" severity; "moderate" → "moderate"; "high" → "high"
    effective_severity = severity or risk_level   # direct mapping works for these values
    logger.debug("Running yield-loss tool: stage=%s severity=%s", crop_stage, effective_severity)

    eff_yield = yield_kg_per_ha if yield_kg_per_ha is not None else 15000.0
    eff_price = price_rs_per_kg if price_rs_per_kg is not None else 25.0
    yield_impact = get_economic_loss_estimate(
        disease_type=disease_type,
        crop_stage=crop_stage,
        severity=effective_severity,
        yield_kg_per_ha=eff_yield,
        price_rs_per_kg=eff_price,
        risk_score=risk_score,
    )
    economic_loss: dict[str, Any] | None = yield_impact

    # ── Step 3: Groq reasoning ─────────────────────────────────────────────────
    logger.debug("Calling Groq for risk-yield synthesis …")
    user_msg = _build_user_message(
        disease_type=disease_type,
        crop_stage=crop_stage,
        risk=risk,
        yield_impact=yield_impact,
        economic_loss=economic_loss,
    )
    statement = _call_groq(_SYSTEM_PROMPT, user_msg, key)
    logger.debug("Groq statement received (%d chars).", len(statement))

    # ── Step 4: Post-process ───────────────────────────────────────────────────
    action_urgency = _infer_urgency(risk, yield_impact, economic_loss)
    recommended_actions = _extract_actions(statement)

    # ── Step 5: Data freshness envelope (Section 7) ───────────────────────────
    data_freshness = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": _WEATHER_RISK_TTL_SECONDS,   # weather-derived → 6 h
        "is_stale": False,
        "sources": {
            "risk_model":   f"computed — {risk.get('model', 'N/A')}",
            "yield_loss":   "static lookup table (no TTL needed)",
            "statement":    "groq_compound-beta",
        },
    }

    return {
        "disease_type":        disease_type,
        "crop_stage":          crop_stage,
        "field_id":            field_id,
        "risk":                risk,
        "yield_impact":        yield_impact,
        "economic_loss":       economic_loss,
        "statement":           statement,
        "action_urgency":      action_urgency,
        "recommended_actions": recommended_actions,
        "data_freshness":      data_freshness,
    }
