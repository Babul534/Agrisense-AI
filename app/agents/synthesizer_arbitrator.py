"""
Recommendation Synthesizer & Conflict Arbitrator Agent for AgriSense AI — Section 8.

The central decision-making agent in the AgriSense pipeline:
1. Detects conflicts between upstream agent outputs:
   - Direct contradictions (mutually exclusive actions)
   - Resource competitions (competing demands for limited farmer capital/time)
2. Applies the three formal priority tiers (Section 8.1):
   - Tier 1: Crop-loss prevention — always outranks Tier 2 and Tier 3
   - Tier 2: Resource-efficiency — outranks Tier 3 if triggering confidence > 70%
   - Tier 3: Convenience/cost optimisation — lowest priority, presented as suggestion
3. Enforces confidence-weighted resolution (e.g. >0.70 threshold for Tier 2 overrides;
   below threshold surfaces explicit trade-offs and hedges rather than silent overrides).
4. Produces the arbitration_log exactly matching Section 8.3 / Section 9 schema.
5. Generates ranked, conflict-resolved recommendations with full reasoning trace.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.models.decision import ArbitrationEntry, Recommendation

load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger(__name__)

# ── Groq Model Config ────────────────────────────────────────────────────────
_GROQ_MODEL_PRIMARY = "compound-beta"
_GROQ_MODEL_FALLBACK = "compound-beta-mini"
_MAX_TOKENS = 896
_TEMPERATURE = 0.15

# Confidence threshold for Tier 2 resource-efficiency overrides per Section 8.1
CONFIDENCE_THRESHOLD_TIER2 = 0.70


# ── Conflict Detection Engine ────────────────────────────────────────────────

def detect_conflicts(
    agent_outputs: Dict[str, Any],
    weather_context: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Inspect upstream agent outputs and environmental context to detect contradictions
    or resource competitions according to Section 8 specifications.

    Returns a list of raw conflict descriptors.
    """
    conflicts: List[Dict[str, Any]] = []

    soil = agent_outputs.get("soil_crop_health") or {}
    soil_val = soil.get("value", soil)

    risk = agent_outputs.get("risk_yield_impact") or {}
    risk_val = risk.get("value", risk)

    market = agent_outputs.get("market_economic") or {}
    market_val = market.get("value", market)

    vision = agent_outputs.get("vision") or {}
    vision_val = vision.get("value", vision)

    # Weather context can be explicitly passed or embedded
    weather = weather_context or agent_outputs.get("weather_context") or {}
    weather_val = weather.get("value", weather)

    # ── 1. Direct Contradiction: Irrigation vs Incoming Rain ──────────────────
    soil_action = (soil_val.get("primary_action") or "").lower()
    soil_recs = [r.lower() for r in soil_val.get("recommendations", [])]
    soil_recommends_irrigation = (
        "irrigate" in soil_action or
        any("irrigat" in r for r in soil_recs)
    )

    # Check rain forecast in weather
    precip_mm = 0.0
    precip_prob = 0.0

    if "forecast_7day" in weather_val and weather_val["forecast_7day"]:
        first_day = weather_val["forecast_7day"][0]
        precip_mm = float(first_day.get("precipitation_sum_mm") or first_day.get("precipitation_sum", 0.0))
        precip_prob = float(first_day.get("precipitation_probability_max") or 0.0) / 100.0
    elif "precipitation_mm" in weather_val:
        precip_mm = float(weather_val.get("precipitation_mm", 0.0))
        prob_val = weather_val.get("precipitation_probability_pct") or weather_val.get("forecast_confidence") or 0.0
        precip_prob = float(prob_val) / 100.0 if prob_val > 1.0 else float(prob_val)

    if soil_recommends_irrigation and precip_mm >= 10.0 and precip_prob > 0.30:
        conflicts.append({
            "type": "direct_contradiction",
            "agents": ["soil_crop_health", "weather_context"],
            "subtype": "irrigation_vs_rain",
            "soil_action": "irrigate",
            "rain_mm": precip_mm,
            "confidence": precip_prob,
        })

    # ── 2. Resource Competition: Fertilizer vs Market Price Dip ──────────────
    soil_recommends_fertilizer = (
        "fertilis" in soil_action or "fertiliz" in soil_action or
        any("fertilis" in r or "fertiliz" in r or "urea" in r or "nutrient" in r for r in soil_recs)
    )
    soil_urgency = (soil_val.get("urgency") or "medium").lower()

    market_advisory = (market_val.get("advisory") or "").lower()
    market_primary = (market_val.get("primary_advisory") or "").lower()
    market_flags_price_dip = (
        "conserve_cash" in market_primary or
        "dip" in market_advisory or
        "drop" in market_advisory or
        "plung" in market_advisory or
        "glut" in market_advisory or
        "conserve" in market_advisory or
        "defer" in market_advisory or
        market_val.get("market_trend") == "sharp_price_dip"
    )

    if soil_recommends_fertilizer and market_flags_price_dip:
        conflicts.append({
            "type": "resource_competition",
            "agents": ["soil_crop_health", "market_economic"],
            "subtype": "fertilizer_vs_price_dip",
            "soil_urgency": soil_urgency,
            "confidence": 0.85,  # High confidence based on agronomical stage urgency
        })

    # ── 3. Direct Contradiction: Overhead Irrigation vs Fungal Disease ────────
    vision_condition = (vision_val.get("condition") or "").lower()
    vision_conf = float(vision_val.get("confidence") or 0.0) / 100.0
    risk_level = (risk_val.get("risk", {}).get("risk_level") or "").lower()

    has_foliar_fungal = (
        "blight" in vision_condition or
        "rust" in vision_condition or
        "blast" in vision_condition or
        risk_level in ("high", "severe")
    )
    if soil_recommends_irrigation and has_foliar_fungal and vision_conf >= 0.60:
        conflicts.append({
            "type": "direct_contradiction",
            "agents": ["crop_vision", "soil_crop_health"],
            "subtype": "irrigation_vs_foliar_disease",
            "confidence": max(vision_conf, 0.80),
        })

    return conflicts


# ── Arbitration Logic Engine ─────────────────────────────────────────────────

def arbitrate_conflicts(
    conflicts: List[Dict[str, Any]],
    agent_outputs: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Applies Section 8 priority tiers and confidence weighting to resolve conflicts.

    Returns:
      (arbitration_log_entries, synthesized_recommendations)
    """
    arbitration_log: List[Dict[str, Any]] = []
    recommendations: List[Dict[str, Any]] = []

    soil = agent_outputs.get("soil_crop_health") or {}
    soil_val = soil.get("value", soil)

    risk = agent_outputs.get("risk_yield_impact") or {}
    risk_val = risk.get("value", risk)

    market = agent_outputs.get("market_economic") or {}
    market_val = market.get("value", market)

    vision = agent_outputs.get("vision") or {}
    vision_val = vision.get("value", vision)

    if not conflicts:
        # No conflict detected — clean pass through
        arbitration_log.append({
            "conflict_detected": False,
            "conflicting_agents": [],
            "conflict_type": "direct_contradiction",
            "resolution_tier": 1,
            "confidence_basis": 1.0,
            "resolution_explanation": "No conflicting recommendations detected across upstream agents. Recommendations fused harmoniously.",
        })
        return arbitration_log, recommendations

    for c in conflicts:
        ctype = c["type"]
        subtype = c.get("subtype")
        agents = c["agents"]
        conf_basis = float(c.get("confidence", 0.80))

        # ── Scenario 1: Irrigation vs Rain ────────────────────────────────────
        if subtype == "irrigation_vs_rain":
            rain_mm = c.get("rain_mm", 15.0)
            if conf_basis >= CONFIDENCE_THRESHOLD_TIER2:
                # Tier 2 override: rain confidence > 70%
                explanation = (
                    f"Soil & Crop Health recommended immediate irrigation, but weather forecast predicts "
                    f"{rain_mm:.1f}mm rainfall with {conf_basis * 100:.0f}% probability (exceeding the 70% threshold) "
                    f"within the next 12 hours. Irrigating now would waste water and risk root-zone waterlogging or "
                    f"nutrient leaching. In accordance with Priority Tier 2 (resource-efficiency), the immediate "
                    f"irrigation recommendation is overridden. Delay irrigation by 24 hours and re-assess soil "
                    f"moisture after the rainfall event."
                )
                resolution_tier = 2
                recommendations.append({
                    "text": f"Delay scheduled irrigation by 24 hours: Incoming rainfall ({rain_mm:.1f}mm, {conf_basis * 100:.0f}% probability) will adequately recharge root zone moisture.",
                    "confidence": conf_basis,
                    "contributing_agents": ["weather_context", "soil_crop_health"],
                    "reasoning_trace": "Tier 2 resource-efficiency override: weather forecast probability exceeds 70%.",
                    "triggered_by": "weather_rain_forecast",
                })
            else:
                # Below threshold: hedge / partial irrigation
                explanation = (
                    f"Soil & Crop Health recommended irrigation, but weather forecast indicates a moderate "
                    f"({conf_basis * 100:.0f}%) chance of {rain_mm:.1f}mm rain within 12 hours. Because precipitation "
                    f"probability is below the 70% confidence threshold, a unilateral override is not applied. "
                    f"Irrigating fully risks wasting water if rain arrives, while complete withholding risks drought "
                    f"stress if rain fails. Recommended action: apply a 50% partial irrigation today as an agronomic hedge."
                )
                resolution_tier = 2
                recommendations.append({
                    "text": f"Apply a 50% partial irrigation today: Moderate rain chance ({conf_basis * 100:.0f}%) presents a trade-off between drought stress and water waste; partial watering serves as an optimal hedge.",
                    "confidence": conf_basis,
                    "contributing_agents": ["weather_context", "soil_crop_health"],
                    "reasoning_trace": "Tier 2 trade-off hedge: rain probability below 70% threshold.",
                    "triggered_by": "uncertain_rain_probability",
                })

            arbitration_log.append({
                "conflict_detected": True,
                "conflicting_agents": agents,
                "conflict_type": ctype,
                "resolution_tier": resolution_tier,
                "confidence_basis": round(conf_basis, 2),
                "resolution_explanation": explanation,
            })

        # ── Scenario 2: Fertilizer vs Price Dip ────────────────────────────────
        elif subtype == "fertilizer_vs_price_dip":
            # Priority Tier 1: Crop-loss prevention / stage-critical nutrient timing outranks Tier 3 market cost optimization
            explanation = (
                "Soil & Crop Health recommends top-dress fertilizer application due to nitrogen deficit during "
                "a critical crop growth stage, while Market & Economic Advisory flags a temporary mandi price dip "
                "suggesting conserving working capital. Resolution: Crop nutrient demand during this phenological "
                "window is stage-critical and irreversible — delaying fertilizer will permanently reduce yield potential "
                "and crop vigor (Tier 1 crop-loss prevention). The market price dip is a secondary, short-term signal "
                "with temporal flexibility. Recommend proceeding with fertilizer application this week, while revisiting "
                "selling and expenditure timing once the harvest approaches."
            )
            resolution_tier = 1
            recommendations.append({
                "text": "Proceed with planned nitrogen fertilization this week: Crop growth stage is critical and delay causes irreversible yield loss, outranking the temporary market price dip.",
                "confidence": conf_basis,
                "contributing_agents": ["soil_crop_health", "market_economic"],
                "reasoning_trace": "Tier 1 crop-loss prevention priority outranks Tier 3 market cost optimization.",
                "triggered_by": "stage_critical_nutrient_deficit",
            })

            arbitration_log.append({
                "conflict_detected": True,
                "conflicting_agents": agents,
                "conflict_type": ctype,
                "resolution_tier": resolution_tier,
                "confidence_basis": round(conf_basis, 2),
                "resolution_explanation": explanation,
            })

        # ── Scenario 3: Overhead Irrigation vs Foliar Fungal Disease ──────────
        elif subtype == "irrigation_vs_foliar_disease":
            explanation = (
                "Crop Vision and Risk Model detected foliar fungal pathogens (e.g. Late Blight), whereas Soil & Crop "
                "Health recommended irrigation. Overhead sprinkler irrigation drastically prolongs leaf wetness hours, "
                "accelerating fungal spore germination and epidemic spread. Under Priority Tier 1 (crop-loss prevention), "
                "overhead irrigation is prohibited. Recommend switching strictly to ground/drip irrigation and applying "
                "targeted protective fungicide."
            )
            resolution_tier = 1
            recommendations.append({
                "text": "Do NOT apply overhead sprinkler irrigation: Fungal disease detected; switch strictly to ground/drip watering to avoid leaf wetness and disease spread.",
                "confidence": conf_basis,
                "contributing_agents": ["crop_vision", "soil_crop_health", "risk_yield_impact"],
                "reasoning_trace": "Tier 1 crop-loss prevention prohibits leaf wetness during fungal infection.",
                "triggered_by": "fungal_disease_leaf_wetness_risk",
            })

            arbitration_log.append({
                "conflict_detected": True,
                "conflicting_agents": agents,
                "conflict_type": ctype,
                "resolution_tier": resolution_tier,
                "confidence_basis": round(conf_basis, 2),
                "resolution_explanation": explanation,
            })

    return arbitration_log, recommendations


# ── Full Synthesis Engine (Groq LLM Integration) ─────────────────────────────

def _call_groq_synthesizer(
    agent_outputs: Dict[str, Any],
    arbitration_log: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
    api_key: Optional[str] = None,
) -> str:
    """
    Call Groq to weave all agent findings, resolved conflicts, and action items
    into a single cohesive, authoritative agronomic executive advisory.
    """
    key = api_key or os.environ.get("GROQ_API_KEY")
    if not key:
        logger.warning("GROQ_API_KEY missing; using deterministic fallback summary.")
        return _deterministic_fallback_advisory(agent_outputs, arbitration_log, recommendations)

    system_prompt = (
        "You are the Chief Agricultural Decision Arbitrator for AgriSense AI.\n"
        "Your role is to synthesise outputs from four specialist agents (Vision, Soil/Water, "
        "Disease Risk, Market/Schemes) into one unified, explainable advisory for the farmer.\n"
        "When conflicts were detected between agents, explain clearly how the system arbitrated "
        "them using priority tiers (Tier 1 crop-loss prevention > Tier 2 resource-efficiency > Tier 3 cost).\n"
        "Tone: authoritative, respectful, practical Indian agricultural extension officer.\n"
        "Length: 200-250 words. Plain text only."
    )

    context_lines = [
        "AGENT OUTPUTS SUMMARY:",
    ]
    for agent_k, v in agent_outputs.items():
        val = v.get("value", v) if isinstance(v, dict) else v
        if isinstance(val, dict):
            summary_snippet = str({k: val[k] for k in list(val.keys())[:4] if k != "data_freshness"})
            context_lines.append(f"  - {agent_k}: {summary_snippet[:160]}...")

    context_lines.append("\nARBITRATION LOG (Conflict Resolution Decisions):")
    for a in arbitration_log:
        context_lines.append(
            f"  - Conflict: {a.get('conflict_detected')} | Type: {a.get('conflict_type')} | "
            f"Tier: {a.get('resolution_tier')} | Reason: {a.get('resolution_explanation')}"
        )

    context_lines.append("\nPOST-ARBITRATION ACTION RECOMMENDATIONS:")
    for r in recommendations:
        context_lines.append(f"  - {r.get('text')}")

    user_message = "\n".join(context_lines) + "\n\nSynthesise the final unified farmer advisory:"

    for model_name in (_GROQ_MODEL_PRIMARY, _GROQ_MODEL_FALLBACK):
        try:
            llm = ChatGroq(
                model=model_name,
                api_key=key,
                max_tokens=_MAX_TOKENS,
                temperature=_TEMPERATURE,
            )
            res = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message),
            ])
            return res.content.strip()
        except Exception as exc:
            logger.warning("Groq model %s failed in arbitrator: %s", model_name, exc)

    return _deterministic_fallback_advisory(agent_outputs, arbitration_log, recommendations)


def _deterministic_fallback_advisory(
    agent_outputs: Dict[str, Any],
    arbitration_log: List[Dict[str, Any]],
    recommendations: List[Dict[str, Any]],
) -> str:
    """Deterministic fallback text when Groq is unavailable."""
    lines = [
        "AgriSense Farm Decision Summary:",
    ]
    if any(a.get("conflict_detected") for a in arbitration_log):
        lines.append("Key Arbitration Decisions:")
        for a in arbitration_log:
            if a.get("conflict_detected"):
                lines.append(f"- Tier {a['resolution_tier']}: {a['resolution_explanation']}")
    else:
        lines.append("All agent recommendations are consistent with current field conditions.")

    if recommendations:
        lines.append("\nRecommended Actions for this Week:")
        for i, r in enumerate(recommendations, 1):
            lines.append(f"{i}. {r['text']}")

    return "\n".join(lines)


# ── Public Interface ─────────────────────────────────────────────────────────

def synthesize_and_arbitrate(
    agent_outputs: Dict[str, Any],
    weather_context: Optional[Dict[str, Any]] = None,
    *,
    field_profile: Optional[Dict[str, Any]] = None,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Run the Recommendation Synthesizer & Conflict Arbitrator Agent (Section 8).

    Parameters
    ----------
    agent_outputs   : Dictionary of outputs from upstream reasoning agents
                      ('vision', 'soil_crop_health', 'risk_yield_impact', 'market_economic').
    weather_context : Optional weather dictionary containing rainfall forecast and probability.
    field_profile   : Optional field profile dictionary.
    api_key         : Optional Groq API key override.

    Returns
    -------
    Dictionary matching the DecisionRecord sub-structures:
      {
        "arbitration_log": [ArbitrationEntry dicts],
        "recommendations": [Recommendation dicts],
        "synthesized_advisory": str,
        "conflicts_detected": bool,
      }
    """
    # Step 1: Detect conflicts
    conflicts = detect_conflicts(agent_outputs, weather_context=weather_context)
    logger.debug("Detected %d conflict(s) across agent outputs", len(conflicts))

    # Step 2: Arbitrate according to priority tiers & confidence
    arbitration_log, base_recs = arbitrate_conflicts(conflicts, agent_outputs)

    # Step 3: Add non-conflicting baseline recommendations from upstream agents
    soil = agent_outputs.get("soil_crop_health") or {}
    soil_val = soil.get("value", soil)
    risk = agent_outputs.get("risk_yield_impact") or {}
    risk_val = risk.get("value", risk)
    market = agent_outputs.get("market_economic") or {}
    market_val = market.get("value", market)

    # If no irrigation conflict, add soil water recommendation
    if not any(c.get("subtype") == "irrigation_vs_rain" for c in conflicts):
        for rec in soil_val.get("recommendations", [])[:2]:
            base_recs.append({
                "text": rec,
                "confidence": 0.85,
                "contributing_agents": ["soil_crop_health"],
                "reasoning_trace": "Baseline soil and crop health agronomic assessment.",
                "triggered_by": "soil_crop_health_agent",
            })

    # Add disease risk action if elevated
    risk_level = risk_val.get("risk", {}).get("risk_level", "").lower()
    if risk_level in ("moderate", "high", "severe"):
        for action in risk_val.get("actions", [])[:1]:
            base_recs.append({
                "text": action,
                "confidence": 0.80,
                "contributing_agents": ["risk_yield_impact"],
                "reasoning_trace": f"Tier 1 crop protection: risk level is {risk_level}.",
                "triggered_by": "risk_yield_impact_agent",
            })

    # Add top market / scheme action item
    for item in market_val.get("action_items", [])[:1]:
        base_recs.append({
            "text": item,
            "confidence": 0.75,
            "contributing_agents": ["market_economic"],
            "reasoning_trace": "Market and economic intelligence guidance.",
            "triggered_by": "market_economic_agent",
        })

    # Step 4: Synthesise unified farmer advisory via Groq
    synthesized_advisory = _call_groq_synthesizer(
        agent_outputs, arbitration_log, base_recs, api_key=api_key
    )

    conflicts_found = any(a.get("conflict_detected", False) for a in arbitration_log)

    return {
        "arbitration_log": arbitration_log,
        "recommendations": base_recs,
        "synthesized_advisory": synthesized_advisory,
        "conflicts_detected": conflicts_found,
    }
