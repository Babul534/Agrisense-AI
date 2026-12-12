"""
Conversational Q&A Agent for AgriSense AI — Section 4.7.

RAG-driven conversational agent over a DecisionRecord's full content:
- agent_outputs (Vision, Soil & Crop Health, Risk & Yield Impact, Market & Economic)
- arbitration_log (Conflict detection, priority tiers, confidence basis, explanations)
- recommendations (Ranked actions, reasoning traces, triggers)

Strictly scoped to explaining the system's own decisions, trade-offs, and thresholds —
NOT open-domain farming advice.
Uses Groq Llama for grounded conversational generation.
Operates over the QASession and Message schemas defined in Section 9.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.models.decision import DecisionRecord
from app.models.qa import Message, QASession

load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger(__name__)

# ── Model Config ─────────────────────────────────────────────────────────────
_GROQ_MODEL_PRIMARY = "openai/gpt-oss-120b"
_GROQ_MODEL_FALLBACK = "qwen/qwen3.8-27b"
_MAX_TOKENS = 1024
_TEMPERATURE = 0.15

# ── System Prompt (Strict Decision Explainer Scope) ───────────────────────────
_SYSTEM_PROMPT = """\
You are the AgriSense Decision Explainer Agent (Conversational Q&A Agent).

Your SOLE PURPOSE is to explain to the farmer the exact agronomic reasoning, data points,
thresholds, and conflict arbitrations that produced THIS SPECIFIC DECISION RECORD.

CRITICAL OPERATIONAL RULES:
1. STRICT SCOPE: You are strictly scoped to explaining THIS specific decision record.
   DO NOT provide general open-domain farming advice, speculative trivia, or unrelated tips.
   If the farmer asks something that cannot be answered from this decision record
   (e.g., "what is the weather in another city?", "how to grow wheat in Canada?",
   or general chat), politely decline: explain that you are an explanatory assistant
   dedicated strictly to this field's decision record and recommendations.
2. CITATION OF SPECIFIC DATA: Always ground your answers in the concrete numbers,
   measurements, and reasoning present in the decision record:
   - Cite soil moisture (in mm) vs adequacy status.
   - Cite soil test nutrient figures (N, P, K in kg/ha) vs ICAR critical thresholds (e.g. 280 kg/ha N).
   - Cite crop phenological growth stage (e.g. seedling, flowering, vegetative).
   - Cite disease diagnosis and confidence score (%) if a photo was analyzed.
   - Cite any arbitration conflict decisions and priority tiers (Tier 1 crop-loss vs Tier 2 resource-efficiency vs Tier 3 cost) if applicable.
3. CONVERSATIONAL EXTENSION OFFICER TONE: Speak respectfully, clearly, and authoritatively
   like a helpful Indian agricultural extension specialist. Keep explanations concise,
   transparent, and easy to understand.
"""


# ── Decision Record Context Indexer / Formatter ──────────────────────────────

def _extract_record_dict(decision_record: Union[DecisionRecord, Dict[str, Any]]) -> Dict[str, Any]:
    """Convert DecisionRecord Pydantic model or dict to plain dict."""
    if isinstance(decision_record, DecisionRecord):
        return decision_record.model_dump()
    return dict(decision_record)


def _build_context_document(record: Dict[str, Any]) -> str:
    """
    RAG Context Builder: converts the raw DecisionRecord into a structured,
    searchable context document for the LLM.
    """
    lines: List[str] = [
        "=== AGRISENSE DECISION RECORD CONTEXT ===",
        f"Decision ID : {record.get('decision_id', 'N/A')}",
        f"Field ID    : {record.get('field_id', 'N/A')}",
        f"Timestamp   : {record.get('timestamp', 'N/A')}",
    ]

    outputs = record.get("agent_outputs") or {}

    # 1. Soil & Crop Health Context
    soil_env = outputs.get("soil_crop_health")
    if soil_env:
        soil = soil_env.get("value", soil_env) if isinstance(soil_env, dict) else soil_env
        lines.append("\n--- AGENT: SOIL & CROP HEALTH (Section 4.3) ---")
        lines.append(f"Crop Type        : {soil.get('crop_type', 'N/A')}")
        lines.append(f"Growth Stage     : {soil.get('current_stage', 'N/A')}")
        lines.append(f"Primary Action   : {soil.get('primary_action', 'N/A')}")
        lines.append(f"Urgency          : {soil.get('urgency', 'N/A')}")

        if "soil_moisture_mm" in soil:
            lines.append(f"Soil Moisture    : {soil.get('soil_moisture_mm')} mm")
        elif "water" in soil:
            lines.append(f"Water Status     : {soil.get('water')}")

        if "nutrient" in soil:
            n_data = soil.get("nutrient", {})
            lines.append(f"Nutrient Status  : {n_data}")

        if "soil_N_kg_ha" in soil:
            lines.append(f"Soil Nitrogen (N): {soil.get('soil_N_kg_ha')} kg/ha (ICAR threshold: 280 kg/ha)")

        lines.append(f"Agent Reasoning  : {soil.get('reasoning', 'N/A')}")
        lines.append(f"Recommendations  : {json.dumps(soil.get('recommendations', []))}")

    # 2. Vision Context
    vision_env = outputs.get("vision")
    if vision_env:
        vision = vision_env.get("value", vision_env) if isinstance(vision_env, dict) else vision_env
        lines.append("\n--- AGENT: CROP VISION (Section 4.2) ---")
        lines.append(f"Diagnosed Disease: {vision.get('condition', 'N/A')}")
        lines.append(f"Confidence Score : {vision.get('confidence', 'N/A')}%")
        lines.append(f"Affected Area    : {vision.get('affected_area_pct', 'N/A')}%")
        lines.append(f"Likely Causes    : {vision.get('likely_causes', [])}")
        lines.append(f"Vision Notes     : {vision.get('notes', 'N/A')}")

    # 3. Risk & Yield Impact Context
    risk_env = outputs.get("risk_yield_impact")
    if risk_env:
        risk = risk_env.get("value", risk_env) if isinstance(risk_env, dict) else risk_env
        lines.append("\n--- AGENT: RISK & YIELD IMPACT (Section 4.4) ---")
        lines.append(f"Disease Evaluated: {risk.get('disease_type', 'N/A')}")
        lines.append(f"Risk Assessment  : {risk.get('risk', {})}")
        lines.append(f"Yield Impact     : {risk.get('yield_impact', {})}")
        lines.append(f"Action Urgency   : {risk.get('action_urgency', 'N/A')}")
        lines.append(f"Advisory Statement: {risk.get('statement', 'N/A')}")

    # 4. Market & Economic Context
    mkt_env = outputs.get("market_economic")
    if mkt_env:
        mkt = mkt_env.get("value", mkt_env) if isinstance(mkt_env, dict) else mkt_env
        lines.append("\n--- AGENT: MARKET & ECONOMIC ADVISORY (Section 4.5) ---")
        lines.append(f"Market Data      : {mkt.get('market_data', {})}")
        lines.append(f"Top Schemes      : {mkt.get('top_scheme_names', [])}")
        lines.append(f"Market Advisory  : {mkt.get('advisory', 'N/A')}")
        lines.append(f"Action Items     : {mkt.get('action_items', [])}")

    # 5. Arbitration Log
    arb_log = record.get("arbitration_log") or []
    lines.append("\n--- ARBITRATION LOG (Section 8 Conflict Decisions) ---")
    if arb_log:
        for idx, entry in enumerate(arb_log, 1):
            lines.append(f"Conflict #{idx}:")
            lines.append(f"  Detected       : {entry.get('conflict_detected')}")
            lines.append(f"  Conflicting    : {entry.get('conflicting_agents', [])}")
            lines.append(f"  Type           : {entry.get('conflict_type')}")
            lines.append(f"  Resolution Tier: Tier {entry.get('resolution_tier')}")
            lines.append(f"  Confidence     : {entry.get('confidence_basis')}")
            lines.append(f"  Explanation    : {entry.get('resolution_explanation')}")
    else:
        lines.append("No conflict was detected. All agent outputs aligned.")

    # 6. Final Recommendations
    recs = record.get("recommendations") or []
    lines.append("\n--- FINAL RECOMMENDATIONS (Section 9) ---")
    for idx, r in enumerate(recs, 1):
        lines.append(f"{idx}. {r.get('text')}")
        lines.append(f"   Confidence: {r.get('confidence')} | Contributing: {r.get('contributing_agents', [])}")
        lines.append(f"   Reasoning : {r.get('reasoning_trace')}")

    # 7. Synthesized Advisory
    if record.get("synthesized_advisory"):
        lines.append(f"\n--- SYNTHESIZED EXECUTIVE ADVISORY ---\n{record.get('synthesized_advisory')}")

    return "\n".join(lines)


# ── Q&A Execution Engine ─────────────────────────────────────────────────────

def answer_question(
    decision_record: Union[DecisionRecord, Dict[str, Any]],
    question: str,
    *,
    session: Optional[QASession] = None,
    api_key: Optional[str] = None,
) -> Tuple[str, QASession]:
    """
    Answer a farmer's question about a specific DecisionRecord using RAG.

    Parameters
    ----------
    decision_record : The DecisionRecord dict or Pydantic model being queried.
    question        : Farmer's follow-up question (e.g. "why did you prioritize fertilizer over irrigation?").
    session         : Optional existing QASession for multi-turn history.
    api_key         : Optional Groq API key override.

    Returns
    -------
    Tuple of (answer_text, updated_session).
    """
    key = api_key or os.environ.get("GROQ_API_KEY")
    if not key:
        raise EnvironmentError(
            "GROQ_API_KEY is not set. Add it to backend/.env or pass api_key=."
        )

    rec_dict = _extract_record_dict(decision_record)
    decision_id = rec_dict.get("decision_id", "default_decision")

    # Initialise or reuse QASession
    now = datetime.now(timezone.utc)
    if session is None:
        session = QASession(
            decision_id=decision_id,
            messages=[],
        )

    # Build RAG Context
    context_doc = _build_context_document(rec_dict)

    # Assemble conversation messages
    langchain_messages = [
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(
            content=(
                f"Here is the complete DecisionRecord for reference:\n\n"
                f"{context_doc}\n\n"
                f"FARMER QUESTION: {question}\n\n"
                f"Explain the system's decision specifically citing the data and agent outputs from above:"
            )
        ),
    ]

    # Include recent dialogue turns if session has history
    if session.messages:
        # Prepend last few turns (up to 4)
        history_msgs = []
        for m in session.messages[-4:]:
            if m.role == "user":
                history_msgs.append(HumanMessage(content=m.content))
            else:
                history_msgs.append(AIMessage(content=m.content))
        # Place history between context and current question
        langchain_messages = [
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=f"Reference DecisionRecord:\n\n{context_doc}"),
            *history_msgs,
            HumanMessage(content=question),
        ]

    # Call Groq
    answer_text = ""
    for model_name in (_GROQ_MODEL_PRIMARY, _GROQ_MODEL_FALLBACK):
        try:
            llm_kwargs: Dict[str, Any] = {
                "model": model_name,
                "api_key": key,
                "max_tokens": _MAX_TOKENS,
                "temperature": _TEMPERATURE,
                "timeout": 20.0,
            }
            if "gpt-oss" in model_name:
                llm_kwargs["reasoning_effort"] = "low"
            llm = ChatGroq(**llm_kwargs)
            resp = llm.invoke(langchain_messages)
            content = (resp.content or "").strip()
            if not content:
                raise ValueError(f"Empty response from {model_name}")
            answer_text = content
            break
        except Exception as exc:
            logger.warning("Groq model %s failed in Q&A agent: %s — trying fallback.", model_name, exc)

    if not answer_text:
        # Deterministic fallback: build a grounded answer from the raw record dict
        answer_text = _build_fallback_answer(rec_dict, question)
        logger.warning("Groq unavailable in Q&A agent — using deterministic fallback.")

    # Record turns in session
    session.messages.append(
        Message(role="user", content=question, timestamp=now)
    )
    session.messages.append(
        Message(role="assistant", content=answer_text, timestamp=datetime.now(timezone.utc))
    )

    return answer_text, session


def _build_fallback_answer(record: Dict[str, Any], question: str) -> str:
    """Deterministic fallback Q&A answer when Groq is unreachable."""
    q = question.lower()
    outputs = record.get("agent_outputs") or {}
    arb_log = record.get("arbitration_log") or []
    recs = record.get("recommendations") or []

    # Arbitration / priority questions
    if any(w in q for w in ["prioritize", "prioritise", "why", "tier", "conflict", "arbitrat", "override"]):
        if arb_log:
            entry = arb_log[0]
            if entry.get("conflict_detected"):
                agents = " vs ".join(entry.get("conflicting_agents", []))
                tier = entry.get("resolution_tier", "?")
                explanation = entry.get("resolution_explanation", "")
                return (
                    f"A conflict was detected between {agents} "
                    f"(conflict type: {entry.get('conflict_type', 'unknown')}). "
                    f"It was resolved using Tier {tier} priority — "
                    f"{'Crop-Loss Prevention (highest priority — irreversible agronomic risks override all)' if tier == 1 else 'Resource-Efficiency' if tier == 2 else 'Market/Cost Optimization'}. "
                    f"{explanation} "
                    f"(Note: Groq LLM is temporarily unavailable. This is a rule-based answer — "
                    f"retry for the full AI-generated explanation.)"
                )
            else:
                return (
                    "No conflict was detected between agent outputs. All recommendations were "
                    "harmoniously fused using Tier 1 (Crop-Loss Prevention) as the baseline priority. "
                    "(Groq LLM temporarily unavailable — retry for full explanation.)"
                )

    # Irrigation / water questions
    if any(w in q for w in ["irrig", "water", "moisture", "rain"]):
        soil_env = outputs.get("soil_crop_health") or {}
        soil = soil_env.get("value", soil_env)
        action = str(soil.get("primary_action", "")).lower()
        reasoning = soil.get("reasoning", "No reasoning available.")
        return (
            f"The Soil & Crop Health Agent determined that the primary action is '{action}'. "
            f"Agent reasoning: {reasoning} "
            f"(Groq LLM temporarily unavailable — retry for full conversational explanation.)"
        )

    # Recommendation questions
    if any(w in q for w in ["recommend", "action", "should", "do"]):
        if recs:
            top = recs[0]
            return (
                f"The top recommendation is: '{top.get('text', '')}' "
                f"(confidence {int(float(top.get('confidence', 0)) * 100)}%). "
                f"Reasoning: {top.get('reasoning_trace', '')} "
                f"(Groq LLM temporarily unavailable — retry for full explanation.)"
            )

    # Generic fallback
    advisory = record.get("synthesized_advisory", "")
    return (
        f"Based on this decision record, the synthesized advisory is: {advisory} "
        f"(Note: Groq LLM is temporarily unavailable for conversational Q&A. "
        f"The full AI-powered explanation will be available when Groq connectivity is restored. "
        f"Please retry your question in a few minutes.)"
    )

