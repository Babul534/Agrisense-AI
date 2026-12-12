"""
Soil & Crop Health Agent for AgriSense AI — Section 4.3.

LLM-driven reasoning agent. Calls three deterministic tools in sequence, then
reasons over ALL three outputs together using Groq Llama to produce a single
synthesised recommendation — NOT a bullet-point list of separate facts.

Tool call chain (Section 5):
  1. Phenology/GDD Calculator   → current_stage, accumulated_gdd
  2. FAO Water Requirement Lookup → Kc, ETc, irrigation_priority
  3. ICAR Nutrient Requirement Lookup → N/P/K doses, soil_adjustment_note

Groq then answers the agronomist's core question:
  "Given what we know about water and nutrient status at this crop stage,
   what should the farmer do first, and why?"

The architecture requires genuine synthesis (§4.3):
  "moisture is adequate but nitrogen is deficient at this stage —
   prioritise fertiliser over irrigation this week."

Output schema (all keys always present):
  {
    "crop_type":           str,
    "field_id":            str | None,
    "phenology":           dict,   # raw phenology_tool output
    "water_status":        dict,   # raw fao_water_tool output
    "nutrient_status":     dict,   # raw icar_nutrient_tool output
    "reasoning":           str,    # Groq synthesis — the core deliverable
    "primary_action":      str,    # "irrigate" | "fertilise" | "monitor" | "both"
    "urgency":             str,    # "high" | "medium" | "low"
    "recommendations":     list[str],   # ordered action items
    "data_freshness":      dict,   # Section 7 envelope
  }

Architecture notes
------------------
- Uses Groq llama-3.1-8b-instant for low-latency, cost-effective reasoning.
  Falls back to llama-3.3-70b-versatile if 8b is unavailable.
- data_freshness TTL: computed stage is always fresh; soil test data staleness
  must be passed in by the caller (FieldProfile.last_soil_test.tested_on).
- Per Section 7: this agent always propagates is_stale=True if soil test is
  > 60 days old, with an explicit warning in the reasoning output.
"""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.tools.fao_water_tool import get_water_requirement
from app.tools.icar_nutrient_tool import get_nutrient_requirement
from app.tools.phenology_tool import compute_growth_stage

# ── Load environment variables ────────────────────────────────────────────────
load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger(__name__)

# ── Groq model config ─────────────────────────────────────────────────────────
_GROQ_MODEL_PRIMARY = "openai/gpt-oss-20b"        # Fast active Groq reasoning model
_GROQ_MODEL_FALLBACK = "qwen/qwen3.8-27b"          # Ultra-fast fallback if primary unavailable
_MAX_TOKENS = 1024
_TEMPERATURE = 0.2   # low temperature → factual, consistent agronomic advice

# ── ICAR soil-test freshness threshold (Section 7) ────────────────────────────
_SOIL_TEST_STALE_DAYS = 60

# ── System prompt ─────────────────────────────────────────────────────────────
# Carefully designed to force SYNTHESIS not listing.
# Key instruction: the model must explicitly state which constraint is more
# urgent and justify the prioritisation — not just report both facts.
_SYSTEM_PROMPT = """\
You are an expert agronomist embedded in an AI decision-support system for Indian farmers.

You will receive structured data from three tools:
  - PHENOLOGY: current crop growth stage and GDD accumulation
  - WATER: FAO-56 crop water requirement and current soil moisture status
  - NUTRIENTS: ICAR-recommended NPK doses, actual soil levels, and deficiency signals

YOUR TASK is to reason over all three together and produce:
1. A clear primary recommendation: what should the farmer do FIRST this week?
2. An honest prioritisation: if both irrigation AND fertilisation are needed, which
   is more urgent and why? Do NOT list both as equal priorities — always rank them.
3. A brief mechanistic explanation: why this stage makes one action more critical.
4. Practical guidance: specific dose/timing if possible.

CRITICAL RULES:
- NEVER just list water facts then nutrient facts separately — that is NOT synthesis.
- ALWAYS state explicitly: "moisture is adequate / deficient" AND "nitrogen is
  adequate / deficient" in the same sentence, then conclude which matters more.
- If soil moisture is adequate (current ETc covered by rain/irrigation) AND
  nitrogen is low, your conclusion MUST be: prioritise fertiliser over irrigation.
  Applying minimal water solely to dissolve/incorporate broadcast urea is an
  application technique, NOT an independent irrigation event; state clearly that
  the primary action is fertilisation.
- If both are deficient, explain the trade-off and still rank them.
- Be specific: name the nutrient, the dose, the application method.
- Keep the response under 300 words. Write as a competent agronomist, not a chatbot.
- Output plain text only — no bullet points, no headers, no markdown.
"""


def _build_user_message(
    crop_type: str,
    phenology: dict[str, Any],
    water: dict[str, Any],
    nutrient: dict[str, Any],
    soil_moisture_mm: float | None,
    soil_test_days_old: int | None,
) -> str:
    """Construct the structured context block sent to Groq."""
    moisture_line = (
        f"Current soil moisture: {soil_moisture_mm:.1f} mm available in root zone."
        if soil_moisture_mm is not None
        else "Current soil moisture: not measured (assume field capacity from last rain 3 days ago)."
    )

    stale_warning = ""
    if soil_test_days_old is not None and soil_test_days_old > _SOIL_TEST_STALE_DAYS:
        stale_warning = (
            f"\nWARNING: Soil test data is {soil_test_days_old} days old "
            f"(>{_SOIL_TEST_STALE_DAYS} days — Section 7 staleness threshold). "
            "Flag this caveat in your recommendation."
        )

    etc_line = (
        f"ETc (crop water demand): {water['etc_mm_per_day']} mm/day "
        f"(Kc={water['kc']} x ET0 supplied)."
        if water.get("etc_mm_per_day") is not None
        else f"ETc: estimated from water need range {water.get('water_need_mm_per_day','N/A')} mm/day."
    )

    return f"""\
PHENOLOGY DATA:
  Crop          : {phenology['crop_type']}
  Stage         : {phenology['current_stage']} ({phenology['stage_description']})
  Stage code    : {phenology.get('stage_code', 'N/A')}
  GDD accumulated: {phenology['accumulated_gdd']} (of ~{int(phenology['accumulated_gdd'] / max(phenology['pct_season_complete'], 1) * 100)} total)
  Season %      : {phenology['pct_season_complete']}% complete
  Stage notes   : {phenology.get('stage_notes', 'N/A')}

WATER STATUS (FAO-56):
  {moisture_line}
  {etc_line}
  Stress sensitivity: {water.get('stress_sensitivity', 'N/A')}
  Irrigation priority: {water.get('irrigation_priority', 'N/A')}
  FAO notes     : {water.get('notes', 'N/A')}

NUTRIENT STATUS (ICAR):
  N recommended this stage : {nutrient['N_kg_per_ha']} kg/ha
  P2O5 recommended         : {nutrient['P2O5_kg_per_ha']} kg/ha
  K2O recommended          : {nutrient['K2O_kg_per_ha']} kg/ha
  Application label        : {nutrient.get('application_label', 'N/A')}
  Application method       : {nutrient.get('application_method', 'N/A')}
  Soil adjustment note     : {nutrient.get('soil_adjustment_note', 'None — no soil test provided')}
  Urea equivalent          : {nutrient['urea_equivalent_kg_ha']} kg/ha
  ICAR notes               : {nutrient.get('notes', 'N/A')}
  Deficiency symptoms      : {nutrient.get('deficiency_symptoms', 'None reported')}
{stale_warning}

Based on all of the above, provide your synthesised agronomic recommendation:
"""


def _call_groq(
    system_prompt: str,
    user_message: str,
    api_key: str,
) -> str:
    """Call Groq with primary model, fall back to 70B on failure."""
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
    raise RuntimeError(
        "Both Groq models failed. Check GROQ_API_KEY and network connectivity."
    )


def _infer_primary_action(reasoning: str) -> str:
    """
    Heuristically extract the primary recommended action from the reasoning text.
    Returns one of: "irrigate", "fertilise", "both", "monitor".
    """
    text = reasoning.lower()

    # 1. Check for explicit prioritization statements first
    prioritise_fert = any(p in text for p in (
        "prioritise fertiliser", "prioritize fertilizer", "prioritise fertilisation",
        "prioritize fertilization", "nitrogen outweighs irrigation", "fertiliser outweighs irrigation",
        "fertilizer outweighs irrigation", "primary action is fertilis", "primary action is fertiliz",
        "primary action: fertilis", "primary action: fertiliz", "prioritise n over",
        "prioritize n over", "action is to apply nitrogen", "second nitrogen top",
    ))
    prioritise_irr = any(p in text for p in (
        "prioritise irrigation", "prioritize irrigation", "irrigation outweighs",
        "primary action is irrigat", "primary action: irrigat", "prioritise water over",
        "prioritize water over",
    ))

    if prioritise_fert and not prioritise_irr:
        return "fertilise"
    if prioritise_irr and not prioritise_fert:
        return "irrigate"

    # 2. General keyword heuristics
    fertilise_words = ("fertilis", "fertiliz", "urea", "npk", "nitrogen", "nutrient")
    irrigate_words = ("irrigat", "water stress", "soil moisture")
    both_words = ("both actions", "both are equal", "simultaneously and equally")

    has_fertilise = any(w in text for w in fertilise_words)
    has_irrigate = any(w in text for w in irrigate_words)
    has_both = any(w in text for w in both_words)

    if has_both and has_fertilise and has_irrigate:
        return "both"
    if has_fertilise and not has_irrigate:
        return "fertilise"
    if has_irrigate and not has_fertilise:
        return "irrigate"
    if has_fertilise and has_irrigate:
        first_f = min((text.find(w) for w in fertilise_words if w in text), default=9999)
        first_i = min((text.find(w) for w in irrigate_words if w in text), default=9999)
        return "fertilise" if first_f < first_i else "irrigate"
    return "monitor"


def _infer_urgency(reasoning: str, nutrient: dict, water: dict) -> str:
    """
    Infer urgency level from nutrient dose magnitude and irrigation priority.
    Returns "high", "medium", or "low".
    """
    text = reasoning.lower()
    high_words = ("critical", "urgent", "immediately", "essential", "severe", "deficient")
    low_words = ("adequate", "sufficient", "no immediate", "monitor only")

    n_dose = nutrient.get("N_kg_per_ha", 0) or 0
    irr_priority = (water.get("irrigation_priority") or "").lower()

    if any(w in text for w in high_words) or n_dose >= 40 or "critical" in irr_priority:
        return "high"
    if any(w in text for w in low_words):
        return "low"
    return "medium"


def _extract_recommendations(reasoning: str) -> list[str]:
    """
    Pull 2-4 actionable sentences from the reasoning text as a
    structured recommendation list. Falls back to the whole text split
    by '. ' if no clear sentences are found.
    """
    sentences = [s.strip() for s in reasoning.replace("\n", " ").split(". ") if len(s.strip()) > 20]
    # Return up to 4 sentences that contain action verbs
    action_words = ("apply", "irrigat", "fertiliz", "fertilis", "monitor", "avoid",
                    "ensure", "prioritis", "prioritiz", "reduce", "increase", "withhold")
    actions = [s for s in sentences if any(w in s.lower() for w in action_words)]
    return (actions[:4] if actions else sentences[:4])


# ── Public interface ───────────────────────────────────────────────────────────

def assess_soil_crop_health(
    crop_type: str,
    sowing_date: date | str,
    *,
    # Temperature inputs for GDD (Mode A or Mode B — see phenology_tool)
    daily_temps: list[dict[str, float]] | None = None,
    avg_t_max: float | None = None,
    avg_t_min: float | None = None,
    # Optional weather ET0 for precise ETc calculation
    et0_mm_per_day: float | None = None,
    # Soil status inputs
    soil_moisture_mm: float | None = None,     # current available water in root zone (mm)
    soil_N_kg_ha: float | None = None,         # from FieldProfile.last_soil_test
    soil_P_kg_ha: float | None = None,
    soil_K_kg_ha: float | None = None,
    soil_test_days_old: int | None = None,     # days since last_soil_test.tested_on
    # Metadata
    field_id: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """
    Run the Soil & Crop Health Agent for a given field.

    Calls the three deterministic tools (Phenology → FAO → ICAR), then
    asks Groq Llama to reason over all three together, returning a
    synthesised recommendation that explicitly prioritises the most
    urgent intervention.

    Parameters
    ----------
    crop_type       : Crop string, e.g. "wheat". Must be in phenology/FAO/ICAR data.
    sowing_date     : ISO string or date.
    daily_temps     : List of {"t_max": float, "t_min": float} dicts (Mode A).
    avg_t_max/min   : Climatological averages (Mode B fallback).
    et0_mm_per_day  : Reference ET0 from weather tool for precise ETc.
    soil_moisture_mm: Available soil water in root zone (mm). None = unknown.
    soil_N/P/K_kg_ha: Soil nutrient levels from last soil test (kg/ha).
    soil_test_days_old: Age of the soil test (days). Staleness warning at >60 days.
    field_id        : Optional field identifier passed through to output.
    api_key         : Groq API key. Falls back to GROQ_API_KEY env var.

    Returns
    -------
    Dict matching the output schema documented in the module docstring.
    """
    key = api_key or os.environ.get("GROQ_API_KEY")
    if not key:
        raise EnvironmentError(
            "GROQ_API_KEY is not set. Add it to backend/.env or pass api_key=."
        )

    # ── Step 1: Phenology tool ─────────────────────────────────────────────────
    logger.debug("Running phenology tool for %s sown %s …", crop_type, sowing_date)
    phenology = compute_growth_stage(
        crop_type=crop_type,
        sowing_date=sowing_date,
        daily_temps=daily_temps,
        avg_t_max=avg_t_max,
        avg_t_min=avg_t_min,
    )
    current_stage: str = phenology["current_stage"]
    logger.debug("Stage resolved: %s", current_stage)

    # ── Step 2: FAO water tool ─────────────────────────────────────────────────
    logger.debug("Running FAO water tool for stage=%s …", current_stage)
    water = get_water_requirement(
        crop_type=crop_type,
        computed_stage=current_stage,
        et0_mm_per_day=et0_mm_per_day,
    )

    # ── Step 3: ICAR nutrient tool ─────────────────────────────────────────────
    logger.debug("Running ICAR nutrient tool for stage=%s …", current_stage)
    nutrient = get_nutrient_requirement(
        crop_type=crop_type,
        computed_stage=current_stage,
        soil_N_kg_ha=soil_N_kg_ha,
        soil_P_kg_ha=soil_P_kg_ha,
        soil_K_kg_ha=soil_K_kg_ha,
    )

    # ── Step 4: Groq reasoning ─────────────────────────────────────────────────
    logger.debug("Calling Groq for soil-crop reasoning …")
    user_msg = _build_user_message(
        crop_type=crop_type,
        phenology=phenology,
        water=water,
        nutrient=nutrient,
        soil_moisture_mm=soil_moisture_mm,
        soil_test_days_old=soil_test_days_old,
    )
    reasoning = _call_groq(_SYSTEM_PROMPT, user_msg, key)
    logger.debug("Groq reasoning received (%d chars).", len(reasoning))

    # ── Step 5: Post-process reasoning ────────────────────────────────────────
    primary_action = _infer_primary_action(reasoning)
    urgency = _infer_urgency(reasoning, nutrient, water)
    recommendations = _extract_recommendations(reasoning)

    # ── Step 6: Data freshness envelope (Section 7) ───────────────────────────
    is_stale = bool(
        soil_test_days_old is not None and soil_test_days_old > _SOIL_TEST_STALE_DAYS
    )
    data_freshness = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": None,       # per-run, not cached
        "is_stale": is_stale,
        "stale_reason": (
            f"Soil test is {soil_test_days_old} days old "
            f"(threshold: {_SOIL_TEST_STALE_DAYS} days)"
            if is_stale else None
        ),
        "sources": {
            "phenology":  "computed (always fresh — Section 7)",
            "water":      "FAO-56 static reference (no TTL needed)",
            "nutrients":  "ICAR static reference (no TTL needed)",
            "reasoning":  "groq_llama",
        },
    }

    return {
        "crop_type":       crop_type,
        "field_id":        field_id,
        "phenology":       phenology,
        "water_status":    water,
        "nutrient_status": nutrient,
        "reasoning":       reasoning,
        "primary_action":  primary_action,
        "urgency":         urgency,
        "recommendations": recommendations,
        "data_freshness":  data_freshness,
    }
