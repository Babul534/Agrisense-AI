# AgriSense AI — Smart Agriculture Decision Agent
### Full Architecture & Agent Design Document (v3)

**Domain:** Agriculture / Multimodal AI / Agentic AI
**Type:** Portfolio project (AI/ML + full-stack)

---

## Changelog: v2 → v3 (recruiter-facing fixes)

- **Restructured "11 agents" into 7 true reasoning agents + 8 tool/service modules.** A deterministic rule-lookup (nutrient tables, scheme matching) is a *tool*, not an *agent* — labeling every function an "agent" reads as inflated scope to anyone who actually works in agentic AI. Reasoning agents now each orchestrate 1-3 tools, which is the correct, defensible tool-use pattern.
- **Added a real Evaluation Strategy** (Section 6) — per-component metrics, a golden test-scenario set, and ablation testing. Previously there was no way to answer "how do you know it works."
- **Added Data Freshness & Staleness Handling** (Section 7) — every data point now carries a TTL and freshness flag; the system explicitly tells the farmer when data is stale rather than silently using old numbers.
- **Replaced the single-example conflict override with a formal Conflict Arbitration design** (Section 8) — priority tiers, confidence-weighted resolution, and explicit trade-off surfacing when agents compete rather than contradict.

---

## 1. Problem & Objective

Farm decisions depend on crop condition, soil, weather, irrigation, pest/disease risk, and market conditions. Farmers get these signals fragmented across apps and word-of-mouth. AgriSense fuses them into one **explainable, conflict-aware** recommendation — not just "irrigate now" but *why*, what it's worth economically, and how the system resolved competing signals to get there.

---

## 2. Reasoning Agents vs. Tool/Service Modules

This is the core structural fix. An **agent** here means: an LLM-driven node that exercises judgment, synthesizes multiple inputs, or handles ambiguity. A **tool** is a deterministic function — a calculation or a lookup with no judgment involved. Agents call tools; tools don't call each other.

| # | Reasoning Agent | Calls these tools |
|---|---|---|
| 1 | **Orchestrator Agent** | routes state, no domain tools |
| 2 | **Crop Vision Agent** | Gemini Vision API |
| 3 | **Soil & Crop Health Agent** | FAO Water Requirement Lookup, ICAR Nutrient Requirement Lookup, Phenology/GDD Calculator |
| 4 | **Risk & Yield Impact Agent** | Agronomic Risk Model (Smith Period/BLITECAST), Yield-Loss Lookup Table |
| 5 | **Market & Economic Advisory Agent** | Agmarknet Price Fetch, Government Scheme Lookup |
| 6 | **Recommendation Synthesizer & Conflict Arbitrator** | reads all agent outputs, no external tools |
| 7 | **Conversational Q&A Agent** | RAG retrieval over the DecisionRecord |

**Tool/Service Modules (deterministic, no LLM judgment):**
- Weather Fetch Tool (Open-Meteo)
- Phenology/GDD Calculator
- FAO Crop Water Requirement Lookup
- ICAR Nutrient Requirement Lookup
- Agronomic Risk Model (Smith Period/BLITECAST + humidity-temp bands)
- Yield-Loss-by-Severity Lookup
- Agmarknet Price Fetch
- Government Scheme/Insurance Lookup

**Why this matters for a recruiter conversation:** "7 orchestrated reasoning agents, each with tool access" is an accurate, defensible description of a genuinely agentic system. "11 agents" invites the question of whether half of them do anything an agent needs to do. This restructure doesn't remove a single feature from your original scope — it just names things correctly.

---

## 3. System Architecture

```
                              ┌─────────────────────────┐
                              │      React Frontend      │
                              └────────────┬─────────────┘
                              ┌────────────▼─────────────┐
                              │     FastAPI Gateway       │
                              └────────────┬─────────────┘
                              ┌────────────▼─────────────┐
                              │    Orchestrator Agent      │
                              │   (LangGraph StateGraph)   │
                              └─────────────┬─────────────┘
        ┌───────────────┬──────────────────┼──────────────────┐
        ▼               ▼                  ▼                  ▼
┌───────────────┐┌──────────────────┐┌──────────────────┐┌──────────────────┐
│ Crop Vision    ││ Soil & Crop        ││ Risk & Yield       ││ Market & Economic  │
│ Agent          ││ Health Agent        ││ Impact Agent        ││ Advisory Agent      │
│ [tool: Gemini] ││ [tools: FAO, ICAR,  ││ [tools: risk model, ││ [tools: Agmarknet,  │
│                ││  GDD calc]          ││  yield-loss table]  ││  scheme lookup]     │
└───────┬───────┘└─────────┬─────────┘└─────────┬─────────┘└─────────┬─────────┘
        │                   │                     │                     │
        │      (each carries a data_freshness + confidence tag)         │
        └───────────────────┴──────────┬──────────┴─────────────────────┘
                                        ▼
                          ┌─────────────────────────────┐
                          │  Recommendation Synthesizer &  │
                          │  Conflict Arbitrator (Groq)     │
                          │  — detects contradictions,       │
                          │    applies priority tiers,        │
                          │    logs arbitration reasoning     │
                          └──────────────┬────────────────┘
                                         ▼
                          ┌─────────────────────────────┐
                          │  Conversational Q&A Agent      │
                          │  (RAG over decision trace)       │
                          └──────────────┬────────────────┘
                                         ▼
                          ┌─────────────────────────────┐
                          │  Farmer Feedback Loop           │
                          └─────────────────────────────┘
```

---

## 4. Reasoning Agent Specifications

### 4.1 Orchestrator Agent
Parses input, determines which agents are relevant (e.g., no photo → skip Vision), dispatches in dependency order, passes state to the Synthesizer. Pure LangGraph routing logic — minimal LLM use.

### 4.2 Crop Vision Agent
Input: leaf/plant photo. Output: `{ condition, confidence, affected_area_pct, likely_causes[] }` via Gemini Vision. Confidence <60% → "inconclusive," never a forced guess. Validate against a PlantVillage sample before any live demo.

### 4.3 Soil & Crop Health Agent
Merges what were separately "Soil/Irrigation" and "Nutrient" agents in v2 — a real agronomist assesses water and nutrient status together, not in isolation, so this merge is more realistic, not a cut feature. Calls the Phenology/GDD tool to get computed stage, then the FAO and ICAR lookup tools, and *reasons* over both together (e.g., "moisture is adequate but nitrogen is deficient at this stage — prioritize fertilizer application over irrigation this week").

### 4.4 Risk & Yield Impact Agent
Merges Pest/Disease Risk + Yield Impact from v2 — same logic: yield impact is meaningless without the risk score that produced it, so keeping them as one reasoning agent that calls two tools (risk model, yield-loss table) is both more efficient and more coherent than two separate nodes passing a single number between them.

### 4.5 Market & Economic Advisory Agent
Merges Market Intelligence + Government Scheme — both are "what's the farmer's economic context" questions. Calls Agmarknet for price trend and the Scheme Lookup tool for relevant subsidies/insurance (e.g., high pest risk this season → surface PMFBY crop insurance relevance).

### 4.6 Recommendation Synthesizer & Conflict Arbitrator
Takes all four upstream agents' outputs (each tagged with confidence + data freshness), detects contradictions and resource competitions, applies the arbitration logic in Section 8, and produces ranked recommendations with a full `reasoning_trace`.

### 4.7 Conversational Q&A Agent
Farmer asks "why this?" or "what if I skip X?" — answered via RAG over the current `DecisionRecord`, using the same retrieval pattern as AutoResearch Agent. Deliberately scoped to explaining *this system's own decisions*, not open-domain farming chat.

### 4.8 Farmer Feedback Loop
Thumbs up/down + note, stored against the decision trace. Not used for live retraining — surfaced as "recommendations farmers found useful."

---

## 5. Tool/Service Modules

| Tool | Called by | Source | Notes |
|---|---|---|---|
| Weather Fetch | Soil & Crop Health, Risk & Yield Impact | Open-Meteo | free, no key |
| Phenology/GDD Calculator | Soil & Crop Health | computed | base temps per crop are public reference data |
| FAO Water Requirement Lookup | Soil & Crop Health | FAO public tables | static dataset |
| ICAR Nutrient Requirement Lookup | Soil & Crop Health | ICAR public tables | static dataset |
| Agronomic Risk Model | Risk & Yield Impact | Smith Period/BLITECAST | real published formulas, not invented thresholds |
| Yield-Loss Lookup | Risk & Yield Impact | published yield-loss-by-severity tables | stated as estimates |
| Agmarknet Price Fetch | Market & Economic Advisory | data.gov.in | daily updates, formatting varies by state |
| Government Scheme Lookup | Market & Economic Advisory | curated static dataset | PM-KISAN, PMFBY, state subsidies |

---

## 6. Evaluation Strategy (new)

This was entirely missing before. An AI/ML portfolio project needs to answer "how do you know it works," not just "here's what it does."

**6.1 Crop Vision Agent**
- Hold out ~15% of the PlantVillage dataset as a test set never used in prompt design/validation.
- Report accuracy, precision/recall per disease class, and a confusion matrix.
- Report confidence calibration: does the agent's stated confidence actually track its correctness rate? (e.g., bucket predictions by confidence decile, check accuracy per bucket)

**6.2 Risk & Yield Impact Agent**
- No ground truth exists for "novel" farm scenarios, so build a **golden test set**: 15-20 hand-constructed scenarios with a known correct risk level, derived directly from the Smith Period/BLITECAST literature (e.g., "72 consecutive hours >90% humidity + 10-24°C → high late blight risk" is a documented case). Verify the agent's output matches the documented expected output.

**6.3 Soil & Crop Health / Market & Economic Advisory**
- These are largely deterministic-tool-backed, so evaluation is mostly **tool correctness testing** (unit tests against FAO/ICAR table values) plus reasoning-quality spot checks (does the agent's synthesis actually reflect both inputs, or does it just parrot one?).

**6.4 Recommendation Synthesizer & Conflict Arbitrator**
- Build 8-10 deliberately conflicting scenarios (see Section 8 examples) and verify: (a) the conflict is detected at all, (b) the resolution matches the stated priority tier, (c) the reasoning_trace correctly names both conflicting agents and the resolution logic used.

**6.5 System-level**
- Latency budget per full decision run (target, e.g., <8s end-to-end) and cost per run (Groq + Gemini token cost) — both worth stating as numbers in your README, since "did you think about cost/latency in production" is a very common interview question for agentic systems.
- Ablation check: run the pipeline with one agent disabled at a time, show qualitatively how recommendation quality/completeness degrades. This is a strong demo artifact — it proves each agent has a measurable marginal contribution, which directly rebuts the "why 11/7 agents, couldn't this be simpler" question.
- Feedback-loop acceptance rate (% thumbs-up) as a soft usefulness proxy, clearly labeled as directional, not statistically rigorous, given small sample size in a portfolio demo.

---

## 7. Data Freshness & Staleness Handling (new)

Every tool output now carries `{ value, fetched_at, ttl_seconds, is_stale }`, and the Synthesizer surfaces staleness in the reasoning trace rather than silently trusting old data.

| Data source | TTL | Behavior on expiry |
|---|---|---|
| Weather forecast | 1 hour | Refetch; if API down, use last cached value and flag `is_stale: true` in the trace |
| Mandi prices (Agmarknet) | 24 hours (source updates daily) | Never claim real-time — always show "price as of [date]" explicitly to the farmer |
| Soil test values | flagged stale if `tested_on` > 60 days ago | Recommendation still generated, but with an explicit warning: "based on a soil test from X days ago — consider retesting" |
| Computed crop stage | recalculated every run (cheap) | always fresh, no caching needed |
| Government schemes | 30 days (schemes change infrequently) | low-risk to cache longer |
| Vision Agent result | per-upload, not cached | N/A — always a fresh classification |

**Why this matters:** a system that silently uses a 3-day-old weather forecast to justify "irrigate now" and presents it with full confidence is actively misleading. Surfacing freshness is both a real engineering concern and a direct extension of your explainability layer — "here's the recommendation, and here's how current the data behind it actually is."

---

## 8. Conflict Resolution & Arbitration Logic (new, replaces the single v2 example)

Two categories of conflict, handled differently:

**8.1 Direct contradictions** — two agents recommend mutually exclusive actions (e.g., Soil & Crop Health says "irrigate today," Weather-informed context says rain ≥10mm expected within 12 hours).

Resolution uses a **priority tier + confidence weighting**, not a flat override:
1. **Tier 1 — crop-loss prevention** (e.g., frost warning, severe disease risk) always outranks Tier 2/3.
2. **Tier 2 — resource-efficiency** (e.g., don't irrigate right before rain) outranks Tier 3 if the triggering forecast confidence is above a threshold (e.g., >70% precipitation probability).
3. **Tier 3 — convenience/cost optimization** (e.g., optimal sell timing) is lowest priority and is presented as a suggestion, never silently overriding Tier 1/2 outputs.

If the Tier 2 forecast confidence is *below* the threshold (e.g., 40% rain chance), the system does **not** silently pick one — it surfaces both options with the trade-off stated explicitly: "moderate rain chance (40%) in 12 hours — irrigating now risks water waste if rain arrives, delaying risks stress if it doesn't; recommend a partial irrigation as a hedge." This is the difference between real arbitration and a single if-statement.

**8.2 Resource competition (not contradiction)** — e.g., Soil & Crop Health recommends fertilizer application this week, Market & Economic Advisory flags a temporary price dip suggesting the farmer conserve cash. These aren't factually opposed, they compete for the farmer's limited resources.

Resolution here is **never silent** — the Synthesizer always surfaces both with relative urgency ("fertilizer timing is stage-critical and has a narrow window; the price dip is a soft signal with more flexibility — recommend proceeding with fertilizer, revisit selling timing next week").

**8.3 Every arbitration decision is logged** in the `reasoning_trace` as:
```
{
  conflict_detected: true,
  conflicting_agents: ["soil_crop_health", "weather_context"],
  conflict_type: "direct_contradiction" | "resource_competition",
  resolution_tier: 1 | 2 | 3,
  confidence_basis: 0.72,
  resolution_explanation: "..."
}
```

This is what actually earns the word "explainable" in your project name — not just "which agent said what" but "when agents disagreed, here's exactly how and why the system chose."

---

## 9. Core Data Schema

```
FarmProfile { farm_id, owner_name, location, fields: [FieldProfile] }

FieldProfile {
  field_id, crop_type, sowing_date, computed_stage,
  soil_type, last_soil_test: { ph, N, P, K, tested_on }
}

DecisionRecord {
  decision_id, field_id, timestamp,
  agent_outputs: {
    vision: { ...data_freshness },
    soil_crop_health: { ...data_freshness },
    risk_yield_impact: { ...data_freshness },
    market_economic: { ...data_freshness }
  },
  arbitration_log: [ { conflict_detected, conflicting_agents, conflict_type, resolution_tier, confidence_basis, resolution_explanation } ],
  recommendations: [ { text, confidence, contributing_agents[], reasoning_trace, triggered_by } ],
  farmer_feedback: { rating, note, timestamp }
}

QASession { session_id, decision_id, messages: [{ role, content, timestamp }] }
```

---

## 10. Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Orchestration | LangGraph | fan-out/fan-in + dependency-aware routing |
| LLM (reasoning agents) | Groq Llama 3.1-8B-Instant / 3.3-70B | already in your stack |
| Vision | Gemini Vision (free tier) | already used in AI Doubt Solver |
| Backend | FastAPI + Gunicorn | matches AutoResearch Agent |
| DB | PostgreSQL (via Supabase, free tier) | relational structure fits Farm→Field→Decision naturally; JSONB columns handle the flexible agent_outputs/arbitration_log/reasoning-trace data; Supabase's GUI table editor makes manual verification easy without writing queries |
| Frontend | React + Vite + Tailwind | consistent with your stack |
| Weather | Open-Meteo | free, no key |
| Market | Agmarknet | free, India-specific |
| Deployment | Vercel + Render | matches AutoResearch Agent |

---

## 11. MVP Scope vs. Stretch

**MVP — 7 reasoning agents + 8 tools, with evaluation, freshness, and arbitration built in from the start (not bolted on later):**
- Farm/field CRUD, all 7 reasoning agents, all 8 tools, golden test set for Risk & Yield Impact, freshness tags on every data point, formal arbitration logic, feedback capture.

**Stretch:**
- Fine-tuned PlantVillage classifier as offline fallback
- Historical multi-season trend dashboard
- SMS/WhatsApp delivery (Twilio free tier)
- Regional language output (reusing Hinglish work from AI Doubt Solver)
- Voice input for feedback/Q&A
- Offline-first mode for poor connectivity

---

## 12. Known Risks / Honest Caveats

- No reliable free live soil-sensor API for India at field granularity — soil input is manual.
- Vision accuracy depends on Gemini's free-tier quality — validate against PlantVillage before demoing.
- Agmarknet formatting is inconsistent across states — normalize early.
- Yield-loss and scheme data are curated/estimated — label clearly as estimates, not live-sourced.
- Arbitration priority tiers (Section 8) are a reasonable, defensible design choice, not a universally "correct" agronomic ranking — state this explicitly if asked in an interview; it's a modeling decision, not a claimed ground truth.

---

## 13. Suggested Build Order

1. Farm/Field CRUD + DB schema
2. Weather Fetch Tool + Phenology/GDD Calculator (fast, unlocks stage-dependent logic)
3. FAO + ICAR lookup tools, wired into Soil & Crop Health Agent
4. Agmarknet + Government Scheme tools, wired into Market & Economic Advisory Agent
5. Agronomic Risk Model + Yield-Loss tools, wired into Risk & Yield Impact Agent
6. Vision Agent (Gemini Vision)
7. Orchestrator wiring (LangGraph StateGraph, dependency ordering)
8. Recommendation Synthesizer & Conflict Arbitrator (Section 8 logic)
9. Build the golden test set + run Section 6 evaluation before frontend work
10. Conversational Q&A Agent
11. Frontend dashboard + decision-trace + arbitration-log UI
12. Feedback loop
