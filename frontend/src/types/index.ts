/**
 * src/types/index.ts
 *
 * TypeScript interfaces generated from:
 *   • Live OpenAPI schema: http://localhost:8000/openapi.json  (v1.0.0)
 *   • Backend agent source inspection (agent_outputs sub-types,
 *     arbitration_log entries, data_freshness envelopes)
 *
 * Generation date : 2026-09-09
 * Backend version : AgriSense AI Decision Gateway 1.0.0
 *
 * RULES:
 *  - All names match the exact Python keys from the backend (snake_case).
 *  - `unknown` is used only where the backend genuinely uses
 *    additionalProperties:true with no fixed schema.
 *  - Optional fields that may be null in the DB are typed `field | null`.
 */

// ─────────────────────────────────────────────────────────────────────────────
// Primitive / shared helpers
// ─────────────────────────────────────────────────────────────────────────────

/** ISO-8601 datetime string, e.g. "2026-09-09T08:33:51Z" */
type ISODateTime = string;

/** ISO-8601 date-only string, e.g. "2026-09-09" */
type ISODate = string;

// ─────────────────────────────────────────────────────────────────────────────
// Section 7 — Data Freshness Envelope
// Every agent output carries one of these.
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Source map inside a DataFreshnessEnvelope.
 * Keys differ per agent; all values are human-readable provenance strings.
 */
export interface DataFreshnessSources {
  /** Soil & Crop Health agent */
  phenology?: string;
  water?: string;
  nutrients?: string;
  reasoning?: string;
  /** Risk & Yield Impact agent */
  risk_model?: string;
  yield_loss?: string;
  statement?: string;
  /** Market & Economic agent */
  agmarknet?: unknown;
  schemes?: unknown;
  advisory?: string;
  /** Vision agent */
  source?: string;
  /** Catch-all for any other source key */
  [key: string]: unknown;
}

/**
 * Section 7 data-freshness envelope attached to every agent output.
 * Controls staleness warnings shown in the UI.
 */
export interface DataFreshnessEnvelope {
  /** UTC ISO-8601 timestamp when this data was fetched / computed. */
  fetched_at: ISODateTime;
  /**
   * Cache TTL in seconds.
   * null  → per-run data, not cached (Soil & Crop Health, Vision).
   * 21600 → 6 h (weather-derived Risk agent).
   * Positive integer → Market & Economic (Agmarknet + scheme freshness).
   */
  ttl_seconds: number | null;
  /**
   * True when the underlying data source is considered stale.
   * For Soil & Crop Health: soil test older than 60 days.
   * For Market: Agmarknet API returned an error.
   */
  is_stale: boolean;
  /** Human-readable reason for staleness, null when is_stale=false. */
  stale_reason?: string | null;
  /** Provenance map — keys vary per agent. */
  sources: DataFreshnessSources;
}

// ─────────────────────────────────────────────────────────────────────────────
// Farm & Field — OpenAPI components/schemas/FarmProfile, FieldProfile, SoilTest
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Most recent soil test result on a field (SoilTest).
 * Flagged stale by freshness.py after 60 days (architecture §7).
 */
export interface SoilTest {
  /** Soil pH value. */
  ph: number;
  /** Nitrogen content (kg/ha or %). */
  N: number;
  /** Phosphorus content (kg/ha or %). */
  P: number;
  /** Potassium content (kg/ha or %). */
  K: number;
  /** ISO date the test was conducted. Used to flag staleness. */
  tested_on: ISODate;
}

/**
 * Profile for a single agricultural field (FieldProfile).
 * Embedded inside FarmProfile as a list.
 */
export interface FieldProfile {
  /** Unique identifier for the field. Server-generated UUID if omitted. */
  field_id?: string;
  /** Crop currently grown, e.g. "wheat", "rice", "cotton". */
  crop_type: string;
  /** ISO date on which the crop was sown. */
  sowing_date: ISODate;
  /**
   * Current phenological growth stage.
   * Computed at runtime by the GDD Calculator tool (§5).
   * null before the first decision run.
   */
  computed_stage: string | null;
  /** Soil texture classification: "loamy" | "clayey" | "sandy" | etc. */
  soil_type: string;
  /** Most recent soil test, or null if no test has been recorded. */
  last_soil_test: SoilTest | null;
}

/**
 * Top-level farm document (FarmProfile).
 * Stored in the Neon `farms` table. Fields (crop plots) are embedded.
 */
export interface FarmProfile {
  /** Server-generated UUID. Optional on create, present on read. */
  farm_id?: string;
  /** Full name of the farm owner. */
  owner_name: string;
  /** Human-readable location, e.g. "Guntur, Andhra Pradesh". */
  location: string;
  /** All crop fields/plots belonging to this farm. */
  fields: FieldProfile[];
}

// ─────────────────────────────────────────────────────────────────────────────
// Agent Outputs — sub-types of DecisionRecord.agent_outputs
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Output of the Crop Vision Agent (vision_agent.py).
 * Present only when a leaf photo was uploaded via /decisions/run-with-photo.
 * null when no photo was provided.
 */
export interface VisionAgentOutput {
  /** Disease / condition name, e.g. "Tomato Late Blight", "Healthy", "inconclusive". */
  condition: string;
  /** Model confidence 0-100 %. Values below 60 % → inconclusive=true. */
  confidence: number;
  /** Estimated percentage of the leaf area affected. null if inconclusive. */
  affected_area_pct: number | null;
  /** Probable causal factors identified by the model. */
  likely_causes: string[];
  /** Additional notes from the model, especially when inconclusive. */
  notes: string;
  /** True when confidence < 60 % threshold. Diagnosis should be treated as uncertain. */
  inconclusive: boolean;
  /** Raw text returned by the Gemini Vision API before JSON parsing. */
  raw_model_text: string;
  /** Section 7 data-freshness envelope (per-upload, never cached). */
  data_freshness: DataFreshnessEnvelope;
}

/**
 * Output of the Soil & Crop Health Agent (soil_crop_health_agent.py).
 */
export interface SoilCropHealthAgentOutput {
  /** Crop name in lowercase, e.g. "wheat". */
  crop_type: string;
  /** Pass-through field identifier, null if not provided. */
  field_id: string | null;
  /** Phenology/GDD computation result — growth stage, GDD accumulated, etc. */
  phenology: Record<string, unknown>;
  /** FAO-56 water requirement status object. */
  water_status: Record<string, unknown>;
  /** ICAR nutrient requirement status object. */
  nutrient_status: Record<string, unknown>;
  /** Full LLM reasoning text produced by the Groq model. */
  reasoning: string;
  /**
   * Primary agronomic action inferred from the reasoning.
   * One of: "irrigate" | "fertilise" | "monitor" | "both"
   */
  primary_action: 'irrigate' | 'fertilise' | 'monitor' | 'both';
  /**
   * Urgency level for the primary action.
   * One of: "high" | "medium" | "low"
   */
  urgency: 'high' | 'medium' | 'low';
  /** Extracted list of recommendation strings from the LLM reasoning. */
  recommendations: string[];
  /**
   * Section 7 data-freshness envelope.
   * ttl_seconds=null (per-run); is_stale=true if soil test > 60 days old.
   */
  data_freshness: DataFreshnessEnvelope;
}

/**
 * Raw risk assessment from the risk model tool — nested inside RiskYieldImpactAgentOutput.
 */
export interface RiskAssessment {
  /** "low" | "moderate" | "high" | "critical" */
  risk_level: string;
  /** Numeric risk score (0.0 – 1.0). */
  risk_score: number;
  /** Human-readable explanation from the risk model. */
  explanation: string;
  /** Name of the risk model used, e.g. "smith_period" or "blitecast". */
  model: string;
  /** Any additional fields returned by the risk model. */
  [key: string]: unknown;
}

/**
 * Raw yield-loss estimate — nested inside RiskYieldImpactAgentOutput.
 */
export interface YieldImpact {
  /** Lower bound of yield loss estimate (%). */
  yield_loss_min_pct: number;
  /** Upper bound of yield loss estimate (%). */
  yield_loss_max_pct: number;
  /** Point estimate / midpoint of yield loss (%). */
  yield_loss_point_pct: number;
  /** Economic impact classification: "low" | "medium" | "high" | "critical". */
  economic_impact: string;
  /** Any additional fields from the yield-loss lookup table. */
  [key: string]: unknown;
}

/**
 * Economic loss quantification — nested inside RiskYieldImpactAgentOutput.
 * Present only when yield_kg_per_ha and price_rs_per_kg were supplied.
 */
export interface EconomicLoss {
  /** Expected yield in kg/ha. */
  yield_kg_per_ha: number;
  /** Current mandi price in Rs/kg. */
  price_rs_per_kg: number;
  /** Economic urgency classification. */
  economic_urgency: string;
  /** Any additional computed monetary loss fields. */
  [key: string]: unknown;
}

/**
 * Output of the Risk & Yield Impact Agent (risk_yield_impact_agent.py).
 */
export interface RiskYieldImpactAgentOutput {
  /** Disease type used to drive the risk model selection. */
  disease_type: string | null;
  /** Crop growth stage key used for yield-loss lookup. */
  crop_stage: string;
  /** Pass-through field identifier, null if not provided. */
  field_id: string | null;
  /** Raw risk model output. */
  risk: RiskAssessment;
  /** Raw yield-loss lookup result. */
  yield_impact: YieldImpact;
  /** Economic loss quantification, null when no price data was available. */
  economic_loss: EconomicLoss | null;
  /** Full LLM reasoning statement from the Groq model. */
  statement: string;
  /**
   * Action urgency derived from risk_level and economic_impact.
   * One of: "immediate" | "high" | "medium" | "low" | "none"
   */
  action_urgency: 'immediate' | 'high' | 'medium' | 'low' | 'none';
  /** Action strings extracted from the LLM statement. */
  recommended_actions: string[];
  /**
   * Section 7 data-freshness envelope.
   * ttl_seconds=21600 (6 hours — weather-derived data).
   */
  data_freshness: DataFreshnessEnvelope;
}

/**
 * Output of the Market & Economic Advisory Agent (market_economic_agent.py).
 */
export interface MarketEconomicAgentOutput {
  /** Crop name in lowercase. */
  crop_type: string;
  /** Indian state used for Agmarknet and scheme lookup. */
  state: string;
  /** Pass-through field identifier, null if not provided. */
  field_id: string | null;
  /** Risk context tags, e.g. ["pest_risk", "market_risk"]. */
  risk_context: string[];
  /** Raw Agmarknet API response object. */
  market_data: Record<string, unknown>;
  /** Government scheme lookup result. */
  schemes: Record<string, unknown>;
  /** Full LLM advisory text from the Groq model. */
  advisory: string;
  /** Top scheme names extracted from the advisory LLM response. */
  top_scheme_names: string[];
  /** Action items extracted from the advisory LLM response. */
  action_items: string[];
  /**
   * Section 7 data-freshness envelope.
   * ttl_seconds = min(agmarknet_ttl, scheme_ttl).
   * is_stale=true when Agmarknet API returned an error.
   */
  data_freshness: DataFreshnessEnvelope;
}

/**
 * Map of all agent outputs stored inside a DecisionRecord.
 * `vision` is null when no photo was uploaded.
 */
export interface AgentOutputs {
  vision: VisionAgentOutput | null;
  soil_crop_health: SoilCropHealthAgentOutput | null;
  risk_yield_impact: RiskYieldImpactAgentOutput | null;
  market_economic: MarketEconomicAgentOutput | null;
}

// ─────────────────────────────────────────────────────────────────────────────
// Section 8 — Arbitration Log & Recommendations
// ─────────────────────────────────────────────────────────────────────────────

/**
 * A single entry in the arbitration_log array (Section 8.3).
 * Produced by the Synthesizer & Conflict Arbitrator.
 */
export interface ArbitrationLogEntry {
  /** Whether a conflict was detected between agent recommendations. */
  conflict_detected: boolean;
  /**
   * Agent names that produced conflicting signals.
   * Present only when conflict_detected=true.
   * e.g. ["soil_crop_health", "weather_context"]
   */
  conflicting_agents?: string[];
  /**
   * Conflict type key, e.g. "irrigation_vs_rain_forecast",
   * "fertilizer_vs_price_dip", "irrigation_vs_foliar_disease".
   */
  conflict_type?: string;
  /**
   * Priority tier that resolved the conflict.
   * 1 = Crop-loss prevention (highest)
   * 2 = Resource-efficiency
   * 3 = Market cost optimization (lowest)
   * Present when conflict_detected=false too (tier=1 = harmonious fusion).
   */
  resolution_tier: 1 | 2 | 3;
  /**
   * Confidence score used to determine the resolution path (0.0 – 1.0).
   * e.g. 0.75 means rain probability was 75 % when resolving the
   * irrigation-vs-rain-forecast conflict.
   */
  confidence_basis: number;
  /** Full human-readable explanation of why and how the conflict was resolved. */
  resolution_explanation: string;
}

/**
 * A single conflict-resolved recommendation in the recommendations array.
 * Produced by the Synthesizer & Conflict Arbitrator.
 */
export interface Recommendation {
  /** Full recommendation text suitable for display to the farmer. */
  text: string;
  /** Confidence in this recommendation (0.0 – 1.0). */
  confidence: number;
  /** Agent names whose outputs contributed to this recommendation. */
  contributing_agents: string[];
  /** Step-by-step reasoning trace used to derive this recommendation. */
  reasoning_trace: string;
  /**
   * Key that triggered this recommendation, e.g.:
   * "weather_rain_forecast" | "uncertain_rain_probability" |
   * "stage_critical_nutrient_deficit" | "fungal_disease_leaf_wetness_risk"
   */
  triggered_by: string;
}

// ─────────────────────────────────────────────────────────────────────────────
// Farmer Feedback
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Farmer feedback stored on a DecisionRecord (Section 4.8).
 * null until the farmer submits a rating.
 */
export interface FarmerFeedback {
  /** Thumbs up / down rating. */
  rating: 'up' | 'down';
  /** Optional qualitative farmer comment or field observation. */
  note: string | null;
  /** UTC ISO-8601 timestamp when the feedback was submitted. */
  submitted_at: ISODateTime;
}

// ─────────────────────────────────────────────────────────────────────────────
// DecisionRecord — the core domain object
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Full DecisionRecord as returned by GET /decisions/{decision_id}.
 *
 * The OpenAPI schema marks this as `additionalProperties:true` because the
 * backend returns a raw dict. This interface maps every real field from the
 * backend's graph.py synthesizer node.
 */
export interface DecisionRecord {
  /** Server-generated UUID for this decision run. */
  decision_id: string;
  /** Field ID that this decision was run for. */
  field_id: string;
  /** UTC ISO-8601 timestamp of when the pipeline completed. */
  timestamp: ISODateTime;
  /** All four agent outputs. vision=null when no photo was uploaded. */
  agent_outputs: AgentOutputs;
  /**
   * Ordered list of conflict-arbitration log entries (Section 8.3).
   * One entry per pair of conflicting signals detected; may be empty.
   */
  arbitration_log: ArbitrationLogEntry[];
  /**
   * Ranked, conflict-resolved list of agronomic recommendations.
   * Produced by the Synthesizer & Conflict Arbitrator.
   */
  recommendations: Recommendation[];
  /**
   * Full synthesized advisory text written by the Groq LLM.
   * Weaves together all agent findings, resolved conflicts, and action items.
   */
  synthesized_advisory: string;
  /**
   * Farmer feedback submitted after the decision was delivered.
   * null until the farmer rates the decision via POST /feedback.
   */
  farmer_feedback: FarmerFeedback | null;
}

// ─────────────────────────────────────────────────────────────────────────────
// Q&A Session — OpenAPI components/schemas/QASession, Message
// ─────────────────────────────────────────────────────────────────────────────

/**
 * A single turn in the Q&A conversation (Message schema).
 */
export interface Message {
  /** "user" for the farmer's question, "assistant" for the Q&A agent's reply. */
  role: 'user' | 'assistant';
  /** Text content of the message. */
  content: string;
  /** UTC ISO-8601 timestamp when this message was produced. */
  timestamp: ISODateTime;
}

/**
 * Conversational Q&A session tied to a specific DecisionRecord (QASession schema).
 *
 * The Q&A Agent uses RAG over agent_outputs, arbitration_log, and
 * recommendations to answer the farmer's follow-up questions (§4.7).
 * Scoped strictly to explaining the linked decision — not open-domain chat.
 */
export interface QASession {
  /**
   * Unique identifier for this session.
   * Generated by the server on the first POST /qa/ask call.
   * Undefined before the session has been created.
   */
  session_id?: string;
  /** decision_id of the DecisionRecord this session is scoped to. */
  decision_id: string;
  /** Ordered list of conversation turns between the farmer and the Q&A agent. */
  messages: Message[];
}

// ─────────────────────────────────────────────────────────────────────────────
// API Request shapes
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Request body for POST /decisions/run (DecisionRunRequest).
 * All fields except field_id are optional and fall back to backend defaults.
 */
export interface DecisionRunRequest {
  /** Target field ID — required. */
  field_id: string;
  /** Crop name, e.g. "tomato", "wheat", "cotton". Default: "tomato". */
  crop_type?: string;
  /** ISO-8601 sowing date. Used by GDD Calculator. */
  sowing_date?: string | null;
  /** Optional growth stage override (skips GDD computation). */
  computed_stage?: string | null;
  /** Soil texture. Default: "loamy". */
  soil_type?: string | null;
  /** Available root-zone soil moisture (mm). Default: 40.0. */
  soil_moisture_mm?: number | null;
  /** Soil Nitrogen test (kg/ha). Default: 185.0. */
  soil_N_kg_ha?: number | null;
  /** Soil Phosphorus test (kg/ha). Default: 24.0. */
  soil_P_kg_ha?: number | null;
  /** Soil Potassium test (kg/ha). Default: 195.0. */
  soil_K_kg_ha?: number | null;
  /** Age of the soil test in days. Default: 12. */
  soil_test_days_old?: number | null;
  /** Farm location string. Default: "Guntur, Andhra Pradesh". */
  location?: string | null;
  /** Latitude. Default: 16.3067. */
  lat?: number | null;
  /** Longitude. Default: 80.4365. */
  lng?: number | null;
  /** Optional known disease hint, e.g. "late_blight". */
  disease_type?: string | null;
  /** Seasonal risk tags. Default: ["pest_risk", "market_risk"]. */
  risk_context?: string[] | null;
  /** Expected crop yield (kg/ha). Default: 18000.0. */
  yield_kg_per_ha?: number | null;
  /** Expected market price (Rs/kg). Default: 25.0. */
  price_rs_per_kg?: number | null;
}

/**
 * POST /qa/ask request body (AskQuestionRequest).
 */
export interface AskQuestionRequest {
  /** Target DecisionRecord ID to question. */
  decision_id: string;
  /** Follow-up question, e.g. "Why did you prioritize fertilizer?" */
  question: string;
  /**
   * Optional existing session ID for continuing chat history.
   * Omit to start a new session.
   */
  session_id?: string | null;
}

/**
 * POST /feedback request body (FeedbackSubmitRequest).
 */
export interface FeedbackSubmitRequest {
  /** The ID of the decision being rated. */
  decision_id: string;
  /** "up" for helpful, "down" for unhelpful. */
  rating: 'up' | 'down';
  /** Optional qualitative farmer comment. */
  note?: string | null;
}

// ─────────────────────────────────────────────────────────────────────────────
// API Response shapes
// ─────────────────────────────────────────────────────────────────────────────

/**
 * POST /qa/ask response (AskQuestionResponse).
 */
export interface AskQuestionResponse {
  /** Session ID (new or existing). Pass this back for follow-up questions. */
  session_id: string;
  /** decision_id this answer is scoped to. */
  decision_id: string;
  /** The Q&A agent's answer to the farmer's question. */
  answer: string;
  /** Full conversation history including the new question and answer. */
  messages: Message[];
}

/**
 * GET /feedback/summary response (FeedbackSummaryResponse).
 */
export interface FeedbackSummaryResponse {
  total_feedback: number;
  thumbs_up_count: number;
  thumbs_down_count: number;
  /** Overall satisfaction rate as a percentage (0 – 100). */
  satisfaction_rate_pct: number;
  /** Recent raw feedback entries. */
  recent_feedback: Record<string, unknown>[];
}

/**
 * GET /health response shape.
 */
export interface HealthResponse {
  status: string;
  docs: string;
  redoc: string;
  [key: string]: string;
}

// ─────────────────────────────────────────────────────────────────────────────
// Validation error (returned on 422)
// ─────────────────────────────────────────────────────────────────────────────

export interface ValidationErrorDetail {
  loc: (string | number)[];
  msg: string;
  type: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

export interface HTTPValidationError {
  detail: ValidationErrorDetail[];
}
