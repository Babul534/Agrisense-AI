"""
LangGraph StateGraph wiring for AgriSense AI — Section 3.

Implements the multi-agent orchestration pipeline described in Section 3
(System Architecture) of the architecture document:
- Orchestrator Agent: Top-level router (pure routing / state management).
  Fetches weather context, resolves growth stage, and checks multimodal input.
- Conditional fan-out:
  * Crop Vision Agent (Section 4.2) — runs ONLY if a leaf/plant photo is uploaded.
  * Soil & Crop Health Agent (Section 4.3) — always dispatched.
  * Risk & Yield Impact Agent (Section 4.4) — always dispatched.
  * Market & Economic Advisory Agent (Section 4.5) — always dispatched.
- Parallel execution: Vision runs concurrently with weather-dependent agents.
- Fan-in:
  * Recommendation Synthesizer & Conflict Arbitrator (Section 4.6, Section 8).
    Gathers all upstream agent outputs and forms the DecisionRecord.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional, TypedDict, Union
from uuid import uuid4

from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph

from app.agents.market_economic_agent import assess_market_and_schemes
from app.agents.risk_yield_impact_agent import assess_risk_and_yield_impact
from app.agents.soil_crop_health_agent import assess_soil_crop_health
from app.agents.vision_agent import classify_image
from app.tools.phenology_tool import compute_growth_stage
from app.tools.weather_tool import fetch_weather

# Load environment
load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")

logger = logging.getLogger(__name__)


# ── State Merging Reducers ───────────────────────────────────────────────────

def _merge_lists(left: Optional[List[Any]], right: Optional[List[Any]]) -> List[Any]:
    res = list(left or [])
    if right:
        res.extend(right)
    return res


def _merge_dicts(left: Optional[Dict[str, Any]], right: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    merged = dict(left or {})
    if right:
        merged.update(right)
    return merged


# ── AgriSense Graph State Definition ─────────────────────────────────────────

class AgriSenseState(TypedDict, total=False):
    # Field & Farm inputs
    field_id: str
    crop_type: str
    sowing_date: Union[str, date]
    computed_stage: Optional[str]
    soil_type: Optional[str]
    soil_test: Optional[Dict[str, Any]]
    soil_moisture_mm: Optional[float]

    # Location & geography
    location: Optional[str]
    state: Optional[str]
    district: Optional[str]
    lat: Optional[float]
    lng: Optional[float]

    # Multimodal photo input
    image_path: Optional[Union[str, Path]]
    image_bytes: Optional[bytes]
    has_photo: bool

    # Agronomic / disease inputs
    disease_type: Optional[str]
    risk_context: List[str]
    yield_kg_per_ha: Optional[float]
    price_rs_per_kg: Optional[float]

    # Shared environmental / weather context
    weather_data: Optional[Dict[str, Any]]

    # Orchestration tracking & tracing
    dispatched_agents: List[str]
    completed_agents: Annotated[List[str], _merge_lists]
    execution_trace: Annotated[List[Dict[str, Any]], _merge_lists]

    # Parallel agent outputs (merged via dictionary reducer)
    agent_outputs: Annotated[Dict[str, Any], _merge_dicts]

    # Downstream synthesis & decision (Section 8 & 9)
    arbitration_log: List[Dict[str, Any]]
    recommendations: List[Dict[str, Any]]
    decision_record: Optional[Dict[str, Any]]


# ── Helpers ──────────────────────────────────────────────────────────────────

def _to_agent_output(raw: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Wrap raw agent output in the Section 7 AgentOutput freshness envelope."""
    if not raw:
        return None
    freshness = raw.get("data_freshness") or {}
    fetched_at = freshness.get("fetched_at") or datetime.now(timezone.utc).isoformat()
    ttl_seconds = freshness.get("ttl_seconds", 3600)
    is_stale = freshness.get("is_stale", False)
    return {
        "value": raw,
        "fetched_at": fetched_at,
        "ttl_seconds": ttl_seconds,
        "is_stale": is_stale,
    }


# ── Node Implementations ─────────────────────────────────────────────────────

def orchestrator_node(state: AgriSenseState) -> Dict[str, Any]:
    """
    Top-level orchestrator node (Section 4.1).
    Validates input, fetches weather context, resolves growth stage if needed,
    and identifies which reasoning agents must be dispatched.
    """
    t0 = time.time()
    thread_id = threading.get_ident()

    # Determine photo presence
    has_photo = bool(state.get("image_path") or state.get("image_bytes"))

    # Resolve coordinates (defaulting to Guntur, Andhra Pradesh if missing)
    lat = state.get("lat")
    lng = state.get("lng")
    if lat is None or lng is None:
        lat = 16.3067
        lng = 80.4365

    # Fetch weather context if not already provided
    weather_data = state.get("weather_data")
    if not weather_data:
        try:
            weather_data = fetch_weather(lat, lng)
        except Exception as exc:
            logger.warning("Weather fetch failed in orchestrator: %s", exc)
            weather_data = {"error": True, "error_message": str(exc)}

    # Resolve growth stage via phenology if missing
    crop_type = state.get("crop_type", "tomato").lower()
    sowing_date = state.get("sowing_date")
    computed_stage = state.get("computed_stage")

    if not computed_stage and sowing_date and weather_data and not weather_data.get("error"):
        try:
            forecast = weather_data.get("forecast_7day", [])
            daily_temps = [
                {"t_max": d["temperature_max_c"], "t_min": d["temperature_min_c"]}
                for d in forecast if "temperature_max_c" in d and "temperature_min_c" in d
            ]
            if daily_temps:
                pheno = compute_growth_stage(crop_type, str(sowing_date), daily_temps=daily_temps)
                computed_stage = pheno.get("current_stage")
        except Exception as exc:
            logger.debug("Growth stage calculation skipped in orchestrator: %s", exc)

    # Dispatched agent list
    dispatched = ["soil_crop_health_agent", "risk_yield_impact_agent", "market_economic_agent"]
    if has_photo:
        dispatched.append("vision_agent")

    t1 = time.time()
    return {
        "has_photo": has_photo,
        "lat": lat,
        "lng": lng,
        "weather_data": weather_data,
        "computed_stage": computed_stage,
        "dispatched_agents": dispatched,
        "completed_agents": ["orchestrator"],
        "execution_trace": [{
            "agent": "orchestrator",
            "start_time": t0,
            "end_time": t1,
            "thread_id": thread_id,
            "dispatched": dispatched,
        }],
    }


def route_orchestrator(state: AgriSenseState) -> List[str]:
    """
    Conditional routing edge from Orchestrator.
    If a photo is uploaded: runs vision_agent, soil_crop_health_agent, and market_economic_agent.
    (vision_agent then cascades into risk_yield_impact_agent so risk has the visual diagnosis).
    If no photo is uploaded: runs risk_yield_impact_agent directly alongside
    soil_crop_health_agent and market_economic_agent.
    """
    targets = ["soil_crop_health_agent", "market_economic_agent"]
    if state.get("has_photo"):
        targets.append("vision_agent")
    else:
        targets.append("risk_yield_impact_agent")
    return targets


def vision_node(state: AgriSenseState) -> Dict[str, Any]:
    """
    Crop Vision Agent node (Section 4.2).
    Calls Gemini Vision to diagnose plant leaf photo.
    """
    t0 = time.time()
    thread_id = threading.get_ident()
    image = state.get("image_path") or state.get("image_bytes")
    if not image:
        return {}

    logger.debug("Vision Agent started (thread=%s)", thread_id)
    result = classify_image(image)
    t1 = time.time()
    logger.debug("Vision Agent completed in %.2fs (thread=%s)", t1 - t0, thread_id)

    return {
        "agent_outputs": {"vision": result},
        "completed_agents": ["vision_agent"],
        "execution_trace": [{
            "agent": "vision_agent",
            "start_time": t0,
            "end_time": t1,
            "thread_id": thread_id,
            "duration": t1 - t0,
        }],
    }


def soil_crop_health_node(state: AgriSenseState) -> Dict[str, Any]:
    """
    Soil & Crop Health Agent node (Section 4.3).
    Calls Phenology, FAO Water, and ICAR Nutrient tools, synthesising with Groq.
    """
    t0 = time.time()
    thread_id = threading.get_ident()
    logger.debug("Soil & Crop Health Agent started (thread=%s)", thread_id)

    crop_type = state.get("crop_type", "tomato").lower()
    sowing_date = state.get("sowing_date")
    if not sowing_date:
        sowing_date = str(date.today() - timedelta(days=45))

    weather = state.get("weather_data") or {}
    forecast = weather.get("forecast_7day") or []
    daily_temps = [
        {"t_max": d["temperature_max_c"], "t_min": d["temperature_min_c"]}
        for d in forecast if "temperature_max_c" in d and "temperature_min_c" in d
    ] or None

    avg_t_max = 30.0 if not daily_temps else None
    avg_t_min = 20.0 if not daily_temps else None
    et0_mm = forecast[0].get("et0_mm") if forecast else None

    # Soil test inputs
    soil_test = state.get("soil_test") or {}
    soil_N = soil_test.get("N")
    soil_P = soil_test.get("P")
    soil_K = soil_test.get("K")

    soil_test_days_old = None
    tested_on = soil_test.get("tested_on")
    if tested_on:
        if isinstance(tested_on, str):
            try:
                soil_test_days_old = (date.today() - date.fromisoformat(tested_on)).days
            except Exception:
                pass
        elif isinstance(tested_on, date):
            soil_test_days_old = (date.today() - tested_on).days

    result = assess_soil_crop_health(
        crop_type=crop_type,
        sowing_date=sowing_date,
        daily_temps=daily_temps,
        avg_t_max=avg_t_max,
        avg_t_min=avg_t_min,
        et0_mm_per_day=et0_mm,
        soil_moisture_mm=state.get("soil_moisture_mm"),
        soil_N_kg_ha=soil_N,
        soil_P_kg_ha=soil_P,
        soil_K_kg_ha=soil_K,
        soil_test_days_old=soil_test_days_old,
        field_id=state.get("field_id"),
    )
    t1 = time.time()
    logger.debug("Soil & Crop Health Agent completed in %.2fs (thread=%s)", t1 - t0, thread_id)

    return {
        "agent_outputs": {"soil_crop_health": result},
        "completed_agents": ["soil_crop_health_agent"],
        "execution_trace": [{
            "agent": "soil_crop_health_agent",
            "start_time": t0,
            "end_time": t1,
            "thread_id": thread_id,
            "duration": t1 - t0,
        }],
    }


def risk_yield_impact_node(state: AgriSenseState) -> Dict[str, Any]:
    """
    Risk & Yield Impact Agent node (Section 4.4).
    Calls Smith/BLITECAST risk model and yield-loss table, synthesising with Groq.
    """
    t0 = time.time()
    thread_id = threading.get_ident()
    logger.debug("Risk & Yield Impact Agent started (thread=%s)", thread_id)

    crop_type = state.get("crop_type", "tomato").lower()
    crop_stage = state.get("computed_stage") or "flowering"

    # 1. First inspect Vision Agent output if present in state
    vision_out = (state.get("agent_outputs") or {}).get("vision")
    detected_condition = None
    if vision_out:
        val = vision_out.get("value", vision_out) if isinstance(vision_out, dict) else vision_out
        if isinstance(val, dict) and val.get("condition") and not val.get("inconclusive"):
            detected_condition = val.get("condition")

    if detected_condition:
        disease_type = detected_condition
        logger.info("Risk & Yield Impact Agent using Vision detected condition: '%s'", disease_type)
    else:
        disease_type = state.get("disease_type")
        if not disease_type or (disease_type == "late_blight" and crop_type not in ("tomato", "potato")):
            if crop_type in ("tomato", "potato"):
                disease_type = "late_blight"
            elif crop_type == "wheat":
                disease_type = "wheat_rust"
            elif crop_type == "rice":
                disease_type = "rice_blast"
            elif crop_type in ("maize", "corn"):
                disease_type = "northern_leaf_blight"
            else:
                disease_type = "generic_fungal"

    weather = state.get("weather_data") or {}
    current = weather.get("current") or {}
    temperature_c = current.get("temperature_c") or 22.0
    relative_humidity_pct = current.get("relative_humidity_pct") or 82.0
    consecutive_hours = 48.0 if relative_humidity_pct >= 80 else 12.0

    result = assess_risk_and_yield_impact(
        disease_type=disease_type,
        crop_stage=crop_stage,
        consecutive_hours_favourable=consecutive_hours,
        temperature_c=temperature_c,
        relative_humidity_pct=relative_humidity_pct,
        yield_kg_per_ha=state.get("yield_kg_per_ha"),
        price_rs_per_kg=state.get("price_rs_per_kg"),
        field_id=state.get("field_id"),
    )
    t1 = time.time()
    logger.debug("Risk & Yield Impact Agent completed in %.2fs (thread=%s)", t1 - t0, thread_id)

    return {
        "agent_outputs": {"risk_yield_impact": result},
        "completed_agents": ["risk_yield_impact_agent"],
        "execution_trace": [{
            "agent": "risk_yield_impact_agent",
            "start_time": t0,
            "end_time": t1,
            "thread_id": thread_id,
            "duration": t1 - t0,
        }],
    }


def market_economic_node(state: AgriSenseState) -> Dict[str, Any]:
    """
    Market & Economic Advisory Agent node (Section 4.5).
    Calls Agmarknet price fetch and government scheme lookup, synthesising with Groq.
    """
    t0 = time.time()
    thread_id = threading.get_ident()
    logger.debug("Market & Economic Agent started (thread=%s)", thread_id)

    crop_type = state.get("crop_type", "Tomato").capitalize()
    state_name = state.get("state", "Andhra Pradesh")
    district = state.get("district")
    risk_context = state.get("risk_context") or ["pest_risk", "market_risk"]

    result = assess_market_and_schemes(
        crop_type=crop_type,
        state=state_name,
        district=district,
        risk_context=risk_context,
        field_id=state.get("field_id"),
    )
    t1 = time.time()
    logger.debug("Market & Economic Agent completed in %.2fs (thread=%s)", t1 - t0, thread_id)

    return {
        "agent_outputs": {"market_economic": result},
        "completed_agents": ["market_economic_agent"],
        "execution_trace": [{
            "agent": "market_economic_agent",
            "start_time": t0,
            "end_time": t1,
            "thread_id": thread_id,
            "duration": t1 - t0,
        }],
    }


from app.agents.synthesizer_arbitrator import synthesize_and_arbitrate


def synthesizer_node(state: AgriSenseState) -> Dict[str, Any]:
    """
    Fan-in synthesizer and aggregator node (Section 4.6 & Section 8).
    Arbitrates conflicts across upstream agent outputs and forms the formal DecisionRecord schema.
    """
    t0 = time.time()
    thread_id = threading.get_ident()
    logger.debug("Synthesizer node running (thread=%s)", thread_id)

    outputs = state.get("agent_outputs") or {}

    # Run Section 8 conflict detection and arbitration
    arbitration_result = synthesize_and_arbitrate(
        agent_outputs=outputs,
        weather_context=state.get("weather_data"),
        field_profile=state,
    )
    arbitration_log = arbitration_result.get("arbitration_log", [])
    recommendations = arbitration_result.get("recommendations", [])
    synthesized_advisory = arbitration_result.get("synthesized_advisory", "")

    # Wrap each agent output in freshness envelope per Section 7
    vision_out = _to_agent_output(outputs.get("vision"))
    soil_out = _to_agent_output(outputs.get("soil_crop_health"))
    risk_out = _to_agent_output(outputs.get("risk_yield_impact"))
    market_out = _to_agent_output(outputs.get("market_economic"))

    field_id = state.get("field_id") or str(uuid4())
    decision_id = str(uuid4())
    now = datetime.now(timezone.utc)

    # Base DecisionRecord representation matching models.decision
    decision_record = {
        "decision_id": decision_id,
        "field_id": field_id,
        "timestamp": now.isoformat(),
        "agent_outputs": {
            "vision": vision_out,
            "soil_crop_health": soil_out,
            "risk_yield_impact": risk_out,
            "market_economic": market_out,
        },
        "arbitration_log": arbitration_log,
        "recommendations": recommendations,
        "synthesized_advisory": synthesized_advisory,
        "farmer_feedback": None,
    }

    t1 = time.time()
    return {
        "decision_record": decision_record,
        "arbitration_log": arbitration_log,
        "recommendations": recommendations,
        "completed_agents": ["synthesizer"],
        "execution_trace": [{
            "agent": "synthesizer",
            "start_time": t0,
            "end_time": t1,
            "thread_id": thread_id,
            "duration": t1 - t0,
        }],
    }


# ── Graph Builder ─────────────────────────────────────────────────────────────

def create_agrisense_graph() -> StateGraph:
    """
    Build the LangGraph StateGraph pipeline per Section 3 architecture.
    """
    builder = StateGraph(AgriSenseState)

    # Register all nodes
    builder.add_node("orchestrator", orchestrator_node)
    builder.add_node("vision_agent", vision_node)
    builder.add_node("soil_crop_health_agent", soil_crop_health_node)
    builder.add_node("risk_yield_impact_agent", risk_yield_impact_node)
    builder.add_node("market_economic_agent", market_economic_node)
    builder.add_node("synthesizer", synthesizer_node)

    # Start -> Orchestrator
    builder.add_edge(START, "orchestrator")

    # Conditional fan-out: dispatches to domain agents (skips vision if no photo)
    builder.add_conditional_edges(
        "orchestrator",
        route_orchestrator,
        [
            "vision_agent",
            "soil_crop_health_agent",
            "risk_yield_impact_agent",
            "market_economic_agent",
        ],
    )

    # When vision runs, cascade directly to risk_yield_impact_agent so it has the diagnosis
    builder.add_edge("vision_agent", "risk_yield_impact_agent")

    # Fan-in: domain agents connect to synthesizer
    builder.add_edge("soil_crop_health_agent", "synthesizer")
    builder.add_edge("risk_yield_impact_agent", "synthesizer")
    builder.add_edge("market_economic_agent", "synthesizer")

    # Synthesizer -> End
    builder.add_edge("synthesizer", END)

    return builder


# Pre-compiled graph instance
compiled_graph = create_agrisense_graph().compile()
