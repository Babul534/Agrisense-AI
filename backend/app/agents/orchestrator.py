"""
Orchestrator Agent for AgriSense AI — Section 4.1.

Top-level LangGraph routing and dispatch agent:
- Parses farm and field profile inputs
- Checks for presence of multimodal image/photo
- Determines relevant reasoning agents (pure LangGraph routing logic — no LLM overhead)
- Dispatches execution in dependency order via the StateGraph defined in app/graph.py
- Streams or collects agent outputs in real-time execution order
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable, Dict, Generator, List, Optional, Union

from app.graph import AgriSenseState, compiled_graph, create_agrisense_graph
from app.models.farm import FarmProfile
from app.models.field import FieldProfile

logger = logging.getLogger(__name__)


def determine_dispatched_agents(has_photo: bool) -> List[str]:
    """
    Pure deterministic routing logic (Section 4.1).
    Skips the Crop Vision Agent if no photo is uploaded.
    """
    agents = [
        "soil_crop_health_agent",
        "risk_yield_impact_agent",
        "market_economic_agent",
    ]
    if has_photo:
        agents.insert(0, "vision_agent")
    return agents


def build_initial_state(
    field_profile: Union[FieldProfile, Dict[str, Any]],
    farm_profile: Optional[Union[FarmProfile, Dict[str, Any]]] = None,
    *,
    image: Optional[Union[str, Path, bytes]] = None,
    disease_type: Optional[str] = None,
    risk_context: Optional[List[str]] = None,
    yield_kg_per_ha: Optional[float] = None,
    price_rs_per_kg: Optional[float] = None,
    soil_moisture_mm: Optional[float] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
) -> AgriSenseState:
    """
    Normalise farm, field, and multimodal inputs into an AgriSenseState dict.
    """
    if isinstance(field_profile, FieldProfile):
        fp = field_profile.model_dump()
    else:
        fp = dict(field_profile)

    farm_dict = {}
    if farm_profile:
        if isinstance(farm_profile, FarmProfile):
            farm_dict = farm_profile.model_dump()
        else:
            farm_dict = dict(farm_profile)

    image_path = None
    image_bytes = None
    if isinstance(image, (str, Path)):
        image_path = str(image)
    elif isinstance(image, bytes):
        image_bytes = image

    location_str = farm_dict.get("location") or "Guntur, Andhra Pradesh"
    state_str = "Andhra Pradesh"
    if "Andhra Pradesh" in location_str:
        state_str = "Andhra Pradesh"
    elif "Maharashtra" in location_str:
        state_str = "Maharashtra"
    elif "Punjab" in location_str:
        state_str = "Punjab"

    soil_test = fp.get("last_soil_test")

    return {
        "field_id": fp.get("field_id", "default_field"),
        "crop_type": fp.get("crop_type", "tomato"),
        "sowing_date": fp.get("sowing_date"),
        "computed_stage": fp.get("computed_stage"),
        "soil_type": fp.get("soil_type", "loamy"),
        "soil_test": soil_test,
        "soil_moisture_mm": soil_moisture_mm,
        "location": location_str,
        "state": state_str,
        "district": None,
        "lat": lat,
        "lng": lng,
        "image_path": image_path,
        "image_bytes": image_bytes,
        "has_photo": bool(image_path or image_bytes),
        "disease_type": disease_type,
        "risk_context": risk_context or ["pest_risk", "high_risk"],
        "yield_kg_per_ha": yield_kg_per_ha,
        "price_rs_per_kg": price_rs_per_kg,
        "agent_outputs": {},
        "completed_agents": [],
        "execution_trace": [],
        "arbitration_log": [],
        "recommendations": [],
    }


def stream_pipeline(
    field_profile: Union[FieldProfile, Dict[str, Any]],
    farm_profile: Optional[Union[FarmProfile, Dict[str, Any]]] = None,
    *,
    image: Optional[Union[str, Path, bytes]] = None,
    disease_type: Optional[str] = None,
    risk_context: Optional[List[str]] = None,
    yield_kg_per_ha: Optional[float] = None,
    price_rs_per_kg: Optional[float] = None,
    soil_moisture_mm: Optional[float] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
) -> Generator[Dict[str, Any], None, None]:
    """
    Run the pipeline in streaming mode, yielding updates as each agent completes.
    """
    initial_state = build_initial_state(
        field_profile,
        farm_profile,
        image=image,
        disease_type=disease_type,
        risk_context=risk_context,
        yield_kg_per_ha=yield_kg_per_ha,
        price_rs_per_kg=price_rs_per_kg,
        soil_moisture_mm=soil_moisture_mm,
        lat=lat,
        lng=lng,
    )

    for chunk in compiled_graph.stream(initial_state, stream_mode="updates"):
        yield chunk


def run_pipeline(
    field_profile: Union[FieldProfile, Dict[str, Any]],
    farm_profile: Optional[Union[FarmProfile, Dict[str, Any]]] = None,
    *,
    image: Optional[Union[str, Path, bytes]] = None,
    disease_type: Optional[str] = None,
    risk_context: Optional[List[str]] = None,
    yield_kg_per_ha: Optional[float] = None,
    price_rs_per_kg: Optional[float] = None,
    soil_moisture_mm: Optional[float] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    on_agent_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> AgriSenseState:
    """
    Run the full LangGraph pipeline to completion.
    Optionally calls on_agent_complete(node_name, output) as each node finishes.
    """
    initial_state = build_initial_state(
        field_profile,
        farm_profile,
        image=image,
        disease_type=disease_type,
        risk_context=risk_context,
        yield_kg_per_ha=yield_kg_per_ha,
        price_rs_per_kg=price_rs_per_kg,
        soil_moisture_mm=soil_moisture_mm,
        lat=lat,
        lng=lng,
    )

    final_state: AgriSenseState = dict(initial_state)

    for chunk in compiled_graph.stream(initial_state, stream_mode="updates"):
        for node_name, node_update in chunk.items():
            if on_agent_complete:
                on_agent_complete(node_name, node_update)
            # Update accumulated state
            for k, v in node_update.items():
                if k == "agent_outputs":
                    final_state.setdefault("agent_outputs", {}).update(v)
                elif k == "completed_agents":
                    final_state.setdefault("completed_agents", []).extend(v)
                elif k == "execution_trace":
                    final_state.setdefault("execution_trace", []).extend(v)
                else:
                    final_state[k] = v

    return final_state
