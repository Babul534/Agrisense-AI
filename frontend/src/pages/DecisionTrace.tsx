/**
 * src/pages/DecisionTrace.tsx
 *
 * Full decision trace page (Section 4 explainability view).
 * Route: /farms/:farmId/fields/:fieldId/decisions/:decisionId
 *
 * Fetches the DecisionRecord from GET /decisions/:decisionId and renders:
 *  1. Header — decision ID, timestamp, field
 *  2. Synthesized Advisory banner (most prominent)
 *  3. Section 8 Arbitration Log (ArbitrationLogView) — visually distinct
 *  4. Ranked Recommendations (RecommendationList)
 *  5. Agent Output Panels grid (AgentOutputPanel — one per agent)
 */

import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getDecision } from '../api/decisions';
import UserBadge from '../components/UserBadge';
import { ErrorState, LoadingState } from '../components/common/StateBox';
import {
  MarketEconomicPanel,
  RiskYieldPanel,
  SoilCropHealthPanel,
  VisionPanel,
} from '../components/trace/AgentOutputPanel';
import { ArbitrationLogView } from '../components/trace/ArbitrationLogView';
import { FeedbackWidget } from '../components/trace/FeedbackWidget';
import { QAChatBox } from '../components/trace/QAChatBox';
import { RecommendationList } from '../components/trace/RecommendationList';
import type {
  DecisionRecord,
  MarketEconomicAgentOutput,
  RiskYieldImpactAgentOutput,
  SoilCropHealthAgentOutput,
  VisionAgentOutput,
} from '../types';

// ── helpers ───────────────────────────────────────────────────────────────────

/** The backend wraps each agent output in a {value, fetched_at, ...} envelope */
function unwrap<T>(raw: unknown): T | null {
  if (!raw) return null;
  const r = raw as Record<string, unknown>;
  // If the "value" key exists, the backend wrapped it (Section 7 envelope)
  return (r.value !== undefined ? r.value : raw) as T;
}

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString('en-IN', {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZone: 'Asia/Kolkata',
    });
  } catch {
    return iso;
  }
}

export default function DecisionTrace() {
  const { farmId, fieldId, decisionId } = useParams<{
    farmId: string;
    fieldId: string;
    decisionId: string;
  }>();

  const [decision, setDecision] = useState<DecisionRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDecisionData = useCallback(async () => {
    if (!decisionId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getDecision(decisionId);
      setDecision(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [decisionId]);

  useEffect(() => {
    if (!decisionId) return;
    let cancelled = false;
    getDecision(decisionId)
      .then(data => {
        if (!cancelled) setDecision(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [decisionId]);

  // ── loading / error ──
  if (loading) {
    return (
      <div className="field-page">
        <div className="dashboard-bg-image" aria-hidden="true" />
        <div className="dashboard-bg-overlay" aria-hidden="true" />
        <div className="field-container">
          <LoadingState
            message="Loading decision trace & multi-agent reasoning…"
            submessage="Retrieving telemetry, arbitration log, and ranked recommendations"
          />
        </div>
      </div>
    );
  }

  if (error || !decision) {
    return (
      <div className="field-page">
        <div className="dashboard-bg-image" aria-hidden="true" />
        <div className="dashboard-bg-overlay" aria-hidden="true" />
        <div className="field-container">
          <ErrorState
            title="Failed to Load Decision Trace"
            error={error ?? 'Decision record not found'}
            onRetry={loadDecisionData}
            backLink={{
              to: `/farms/${farmId}/fields/${fieldId}`,
              label: 'Back to Field',
            }}
          />
        </div>
      </div>
    );
  }

  // Unwrap agent outputs from their Section 7 freshness envelopes
  const soilOutput    = unwrap<SoilCropHealthAgentOutput>(decision.agent_outputs?.soil_crop_health);
  const riskOutput    = unwrap<RiskYieldImpactAgentOutput>(decision.agent_outputs?.risk_yield_impact);
  const marketOutput  = unwrap<MarketEconomicAgentOutput>(decision.agent_outputs?.market_economic);
  const visionOutput  = unwrap<VisionAgentOutput>(decision.agent_outputs?.vision);

  const conflictCount = (decision.arbitration_log ?? []).filter(e => e.conflict_detected).length;
  const conflictType  = (decision.arbitration_log ?? []).find(e => e.conflict_detected)?.conflict_type ?? null;
  const primaryAction = soilOutput?.primary_action ?? null;

  return (
    <div className="field-page trace-page">
      <div className="dashboard-bg-image" aria-hidden="true" />
      <div className="dashboard-bg-overlay" aria-hidden="true" />

      <div className="field-container">
        {/* ── Top Navigation Bar ── */}
        <header className="field-navbar">
          <nav className="field-breadcrumb" aria-label="Breadcrumb">
            <Link to="/">🌾 Dashboard</Link>
            <span className="field-breadcrumb__sep">/</span>
            <Link to={`/farms/${farmId}`}>📍 Farm</Link>
            <span className="field-breadcrumb__sep">/</span>
            <Link to={`/farms/${farmId}/fields/${fieldId}`}>🌿 Field</Link>
            <span className="field-breadcrumb__sep">/</span>
            <span className="field-breadcrumb__current">📊 Decision Trace</span>
          </nav>

          <div className="field-navbar__actions">
            <Link to={`/farms/${farmId}/fields/${fieldId}`} className="btn-nav-back">
              Back to Field
            </Link>
            <UserBadge compact={true} />
          </div>
        </header>

        {/* ── Trace Hero Header ── */}
        <section className="field-hero" aria-label="Decision Trace Header">
          <div className="field-hero__left">
            <div className="field-hero__icon-halo">📊</div>
            <div className="field-hero__titles">
              <h1 className="field-hero__title">Decision Trace &amp; Arbitration</h1>
              <div className="field-hero__tags">
                <span className="field-hero-chip">🕒 {formatDateTime(decision.timestamp)}</span>
                <span className="field-hero-chip field-hero-chip--code">🌿 Field: {decision.field_id}</span>
                <span className="field-hero-chip field-hero-chip--code">🆔 {decision.decision_id.slice(0, 8)}…</span>
              </div>
            </div>
          </div>

          <div className="trace-header__badges">
            {conflictCount > 0 ? (
              <span className="badge badge--red">
                ⚡ {conflictCount} conflict{conflictCount > 1 ? 's' : ''} arbitrated
              </span>
            ) : (
              <span className="badge badge--green">✅ No conflicts</span>
            )}
            {visionOutput && (
              <span className="badge badge--yellow">👁 Vision active</span>
            )}
          </div>
        </section>

      <main className="page-main">

        {/* ══ 1. Synthesized Advisory ══════════════════════════════════════════ */}
        {decision.synthesized_advisory && (
          <section className="trace-section">
            <h2 className="trace-section__title">💬 Synthesized Advisory</h2>
            <div className="advisory-banner advisory-banner--trace">
              <p className="advisory-banner__text">{decision.synthesized_advisory}</p>
            </div>
          </section>
        )}

        {/* ══ 2. Arbitration Log (Section 8) — most important ═════════════════ */}
        <section className="trace-section trace-section--arbitration">
          <div className="trace-section__header">
            <h2 className="trace-section__title">⚖️ Conflict Arbitration Log</h2>
            <span className="trace-section__badge badge badge--gray">Section 8</span>
          </div>
          <p className="trace-section__desc">
            The Synthesizer & Conflict Arbitrator scans all agent outputs for contradictions
            and resolves them using the three formal priority tiers before recommendations are issued.
          </p>
          <ArbitrationLogView log={decision.arbitration_log ?? []} />
        </section>

        {/* ══ 3. Recommendations ══════════════════════════════════════════════ */}
        <section className="trace-section">
          <h2 className="trace-section__title">
            ✅ Recommendations
            <span className="trace-count">({(decision.recommendations ?? []).length})</span>
          </h2>
          <RecommendationList recommendations={decision.recommendations ?? []} />
        </section>

        {/* ══ 4. Agent Output Panels ══════════════════════════════════════════ */}
        <section className="trace-section">
          <h2 className="trace-section__title">🧠 Agent Outputs</h2>
          <p className="trace-section__desc">
            Each agent ran in parallel within the LangGraph pipeline.
            Hover each freshness badge to see TTL and source metadata (Section 7).
          </p>
          <div className="agent-grid">
            <SoilCropHealthPanel output={soilOutput} />
            <RiskYieldPanel      output={riskOutput} />
            <MarketEconomicPanel output={marketOutput} />
            <VisionPanel         output={visionOutput} />
          </div>
        </section>

        {/* ══ 5. Decision Explainer Q&A (Section 4.7) ═══════════════════════════ */}
        <section className="trace-section trace-section--qa">
          <QAChatBox
            decisionId={decision.decision_id}
            conflictType={conflictType}
            primaryAction={primaryAction}
          />
        </section>

        {/* ══ 6. Farmer Feedback & Rating (Section 4.8) ════════════════════════ */}
        <section className="trace-section trace-section--feedback">
          <FeedbackWidget
            decisionId={decision.decision_id}
            existingFeedback={decision.farmer_feedback}
          />
        </section>

      </main>
      </div>
    </div>
  );
}
