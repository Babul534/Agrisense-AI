/**
 * src/components/trace/AgentOutputPanel.tsx
 *
 * One card per contributing agent showing reasoning text, key metrics,
 * and a Section 7 FreshnessBadge in the header.
 *
 * Handles: Vision · Soil & Crop Health · Risk & Yield Impact · Market & Economic
 */

import { FreshnessBadge } from './FreshnessBadge';
import type {
  DataFreshnessEnvelope,
  MarketEconomicAgentOutput,
  RiskYieldImpactAgentOutput,
  SoilCropHealthAgentOutput,
  VisionAgentOutput,
} from '../../types';

// ── Shared card shell ─────────────────────────────────────────────────────────

function AgentCard({
  icon,
  title,
  freshness,
  children,
  absent,
}: {
  icon: string;
  title: string;
  freshness?: { fetched_at: string; ttl_seconds: number | null; is_stale: boolean; stale_reason?: string | null; sources: Record<string, unknown> };
  children?: React.ReactNode;
  absent?: boolean;
}) {
  return (
    <div className={`agent-card ${absent ? 'agent-card--absent' : ''}`}>
      <div className="agent-card__header">
        <span className="agent-card__icon">{icon}</span>
        <span className="agent-card__title">{title}</span>
        {freshness && !absent && (
          <FreshnessBadge freshness={freshness} />
        )}
        {absent && <span className="badge badge--gray">Not run</span>}
      </div>
      {!absent && <div className="agent-card__body">{children}</div>}
      {absent && (
        <p className="agent-card__absent-note">
          This agent did not run (no leaf photo was provided).
        </p>
      )}
    </div>
  );
}

function MetaRow({ label, value, highlight }: { label: string; value: React.ReactNode; highlight?: boolean }) {
  return (
    <div className={`meta-row ${highlight ? 'meta-row--highlight' : ''}`}>
      <span className="meta-row__label">{label}</span>
      <span className="meta-row__value">{value}</span>
    </div>
  );
}

// ── Vision Agent ──────────────────────────────────────────────────────────────

export function VisionPanel({ output }: { output: VisionAgentOutput | null }) {
  if (!output) {
    return (
      <AgentCard icon="👁" title="Crop Vision Agent" absent>
        {null}
      </AgentCard>
    );
  }

  // Defensive unwrap if passed as wrapped envelope
  const rawData = (output as unknown as { value?: VisionAgentOutput })?.value ?? output;
  const freshness = rawData.data_freshness || (output as unknown as { fetched_at?: string; ttl_seconds?: number | null; is_stale?: boolean });

  const conf = Math.round(rawData.confidence ?? 0);
  const confClass = conf >= 75 ? 'conf--high' : conf >= 50 ? 'conf--medium' : 'conf--low';

  return (
    <AgentCard icon="👁" title="Crop Vision Agent" freshness={freshness as DataFreshnessEnvelope}>
      <MetaRow
        label="Diagnosis"
        value={<span className="capitalize">{rawData.condition || 'Condition Detected'}</span>}
        highlight
      />
      <MetaRow
        label="Confidence"
        value={
          <span className={`conf-value ${confClass}`}>{conf}%</span>
        }
      />
      {rawData.affected_area_pct != null && (
        <MetaRow label="Affected Area" value={`${rawData.affected_area_pct}%`} />
      )}
      {rawData.inconclusive && (
        <div className="agent-card__warning">
          ⚠️ Below 60% confidence threshold — diagnosis inconclusive
        </div>
      )}
      {rawData.likely_causes && rawData.likely_causes.length > 0 && (
        <div className="agent-card__causes">
          <p className="agent-card__sublabel">Likely causes</p>
          <ul>
            {rawData.likely_causes.map((c, i) => <li key={i}>{c}</li>)}
          </ul>
        </div>
      )}
      {rawData.notes && (
        <p className="agent-card__notes">{rawData.notes}</p>
      )}
    </AgentCard>
  );
}

// ── Soil & Crop Health Agent ──────────────────────────────────────────────────

export function SoilCropHealthPanel({ output }: { output: SoilCropHealthAgentOutput | null }) {
  if (!output) return null;

  // Defensive unwrap if passed as wrapped envelope
  const rawData = (output as unknown as { value?: SoilCropHealthAgentOutput })?.value ?? output;
  const freshness = rawData.data_freshness || (output as unknown as { fetched_at?: string; ttl_seconds?: number | null; is_stale?: boolean });

  const urgencyClass =
    rawData.urgency === 'high'   ? 'badge badge--red' :
    rawData.urgency === 'medium' ? 'badge badge--yellow' :
                                   'badge badge--green';

  const actionClass =
    rawData.primary_action === 'irrigate'  ? 'action-chip action-chip--blue' :
    rawData.primary_action === 'fertilise' ? 'action-chip action-chip--orange' :
    rawData.primary_action === 'both'      ? 'action-chip action-chip--purple' :
                                            'action-chip action-chip--gray';

  // Format phenology without JSON.stringify
  const pheno = (rawData.phenology && typeof rawData.phenology === 'object')
    ? (rawData.phenology as Record<string, unknown>)
    : {};
  const stageDesc = (pheno.stage_description as string)
    || (pheno.current_stage as string)
    || (pheno.stage as string)
    || 'Active growth phase';
  const stageCode = pheno.stage_code ? ` (${pheno.stage_code})` : '';

  // Format water status
  const water = (rawData.water_status && typeof rawData.water_status === 'object')
    ? (rawData.water_status as Record<string, unknown>)
    : {};
  const waterSummary = water.irrigation_priority
    ? `${water.irrigation_priority}${water.etc_mm_per_day ? ` · ETc: ${water.etc_mm_per_day} mm/day` : ''}`
    : null;

  // Format nutrient status
  const nutrient = (rawData.nutrient_status && typeof rawData.nutrient_status === 'object')
    ? (rawData.nutrient_status as Record<string, unknown>)
    : {};
  const nutrientSummary = (nutrient.soil_adjustment_note as string) || (nutrient.season_notes as string) || null;

  return (
    <AgentCard icon="🌱" title="Soil & Crop Health Agent" freshness={freshness as DataFreshnessEnvelope}>
      <MetaRow
        label="Growth Stage"
        value={<span className="capitalize">{stageDesc}{stageCode}</span>}
        highlight
      />
      <MetaRow
        label="Action & Urgency"
        value={
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <span className={actionClass}>
              {(rawData.primary_action || 'monitor').charAt(0).toUpperCase() + (rawData.primary_action || 'monitor').slice(1)}
            </span>
            <span className={urgencyClass}>
              {rawData.urgency || 'medium'} urgency
            </span>
          </div>
        }
      />
      {waterSummary && (
        <MetaRow label="Water Status" value={waterSummary} />
      )}
      {nutrientSummary && (
        <MetaRow label="Nutrient Balance" value={nutrientSummary} />
      )}

      {/* Reasoning Prose */}
      {rawData.reasoning && (
        <div className="agent-card__section">
          <p className="agent-card__sublabel">Agronomic Reasoning</p>
          <p className="agent-card__reasoning">{rawData.reasoning}</p>
        </div>
      )}

      {/* Recommendations */}
      {rawData.recommendations && rawData.recommendations.length > 0 && (
        <div className="agent-card__section">
          <p className="agent-card__sublabel">Field Recommendations</p>
          <ul className="agent-card__recs">
            {rawData.recommendations.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}
    </AgentCard>
  );
}

// ── Risk & Yield Impact Agent ─────────────────────────────────────────────────

export function RiskYieldPanel({ output }: { output: RiskYieldImpactAgentOutput | null }) {
  if (!output) return null;

  // Defensive unwrap if passed as wrapped envelope
  const rawData = (output as unknown as { value?: RiskYieldImpactAgentOutput })?.value ?? output;
  const freshness = rawData.data_freshness || (output as unknown as { fetched_at?: string; ttl_seconds?: number | null; is_stale?: boolean });

  const targetCondition = rawData.disease_type || 'Crop Pathogen';
  const riskObj = (rawData.risk && typeof rawData.risk === 'object') ? (rawData.risk as Record<string, unknown>) : {};
  const yieldObj = (rawData.yield_impact && typeof rawData.yield_impact === 'object') ? (rawData.yield_impact as Record<string, unknown>) : {};

  const riskLevel = (riskObj.risk_level as string) || 'low';
  const riskScore = riskObj.risk_score != null ? Math.round(Number(riskObj.risk_score) * 100) : 0;
  const yieldMin = yieldObj.yield_loss_min_pct != null ? yieldObj.yield_loss_min_pct : 0;
  const yieldMax = yieldObj.yield_loss_max_pct != null ? yieldObj.yield_loss_max_pct : 0;
  const modelLimitation = (riskObj.model_limitation as string) || (yieldObj.model_limitation as string);
  const specificModelAvailable = riskObj.disease_specific_model_available ?? yieldObj.disease_specific_model_available ?? (modelLimitation ? false : true);

  const riskClass =
    riskLevel === 'high' || riskLevel === 'critical'
      ? 'badge badge--red'
      : riskLevel === 'moderate'
        ? 'badge badge--yellow'
        : 'badge badge--green';

  const urgencyClass =
    rawData.action_urgency === 'immediate' || rawData.action_urgency === 'high'
      ? 'badge badge--red'
      : rawData.action_urgency === 'medium'
        ? 'badge badge--yellow'
        : 'badge badge--green';

  return (
    <AgentCard icon="⚠️" title="Risk & Yield Impact Agent" freshness={freshness as DataFreshnessEnvelope}>
      <MetaRow
        label="Target Condition"
        value={<span className="capitalize">{targetCondition.replace(/_/g, ' ')}</span>}
        highlight
      />
      <MetaRow
        label="Risk Assessment"
        value={
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <span className={riskClass}>
              Risk: {riskLevel.charAt(0).toUpperCase() + riskLevel.slice(1)}
            </span>
            <span className="conf-value conf--medium">{riskScore}%</span>
            <span className={urgencyClass}>
              {rawData.action_urgency || 'low'} urgency
            </span>
          </div>
        }
      />
      <MetaRow
        label="Yield Loss Range"
        value={`${yieldMin}–${yieldMax}% (estimate)`}
      />
      {yieldObj.loss_rs_point_per_ha != null && (
        <MetaRow
          label="Projected Economic Loss"
          value={
            <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
              <span className="conf-value" style={{ color: 'var(--alert-rust)', fontWeight: 700 }}>
                ₹{Number(yieldObj.loss_rs_min_per_ha).toLocaleString('en-IN')} – ₹{Number(yieldObj.loss_rs_max_per_ha).toLocaleString('en-IN')} / ha
              </span>
              <span className={urgencyClass}>
                {(yieldObj.economic_urgency as string) || 'high'} urgency
              </span>
            </div>
          }
          highlight
        />
      )}
      <MetaRow
        label="Model Applied"
        value={(riskObj.model as string) || 'Agronomic Risk Model'}
      />

      {/* Model Limitation Banner */}
      {specificModelAvailable === false && (
        <div
          className="agent-card__warning"
          style={{
            background: 'rgba(123, 158, 176, 0.12)',
            borderColor: 'rgba(123, 158, 176, 0.35)',
            color: '#2A556B',
            marginTop: '0.5rem',
          }}
        >
          ℹ️ {modelLimitation || `No dedicated forecast model in database for ${targetCondition}. Evaluated using generic fungal criteria.`}
        </div>
      )}

      {/* Statement Prose */}
      {rawData.statement && (
        <div className="agent-card__section">
          <p className="agent-card__sublabel">Pathology & Impact Statement</p>
          <p className="agent-card__reasoning">{rawData.statement}</p>
        </div>
      )}

      {/* Recommended Actions */}
      {rawData.recommended_actions && rawData.recommended_actions.length > 0 && (
        <div className="agent-card__section">
          <p className="agent-card__sublabel">Recommended Actions</p>
          <ul className="agent-card__recs">
            {rawData.recommended_actions.map((a, i) => <li key={i}>{a}</li>)}
          </ul>
        </div>
      )}
    </AgentCard>
  );
}

// ── Market & Economic Advisory Agent ─────────────────────────────────────────

export function MarketEconomicPanel({ output }: { output: MarketEconomicAgentOutput | null }) {
  if (!output) return null;

  // Defensive unwrap if passed as wrapped envelope
  const rawData = (output as unknown as { value?: MarketEconomicAgentOutput })?.value ?? output;
  const freshness = rawData.data_freshness || (output as unknown as { fetched_at?: string; ttl_seconds?: number | null; is_stale?: boolean });

  const marketData = (rawData.market_data && typeof rawData.market_data === 'object') ? (rawData.market_data as Record<string, unknown>) : {};
  const records = Array.isArray(marketData.records) ? (marketData.records as Array<Record<string, unknown>>) : [];
  const topRec = records[0] || {};
  const modalRate = marketData.modal_price_rs_quintal || topRec.modal_price_rs_quintal || marketData.modal_price_rs_per_quintal;
  const minRate = topRec.min_price_rs_quintal;
  const maxRate = topRec.max_price_rs_quintal;
  const mandiName = (topRec.market as string) || 'Regional APMC Mandi';
  const arrivalDate = (topRec.arrival_date as string) || '';

  return (
    <AgentCard icon="📈" title="Market & Economic Advisory Agent" freshness={freshness as DataFreshnessEnvelope}>
      {modalRate != null && (
        <>
          <MetaRow
            label="Wholesale Mandi Price"
            value={
              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                <span className="conf-value" style={{ color: 'var(--primary)', fontWeight: 700 }}>
                  ₹{Number(modalRate).toLocaleString('en-IN')} / quintal
                </span>
                <span className="badge badge--green" style={{ fontSize: '0.72rem' }}>
                  ₹{(Number(modalRate) / 100).toFixed(1)} / kg
                </span>
              </div>
            }
            highlight
          />
          {minRate != null && maxRate != null && (
            <MetaRow
              label="Mandi Price Range"
              value={`₹${Number(minRate).toLocaleString('en-IN')} – ₹${Number(maxRate).toLocaleString('en-IN')} / quintal`}
            />
          )}
          <MetaRow
            label="Reporting Mandi"
            value={`${mandiName}${topRec.district ? ` (${topRec.district})` : ''}${arrivalDate ? ` · Rate as of ${arrivalDate}` : ''}`}
          />
        </>
      )}

      {rawData.top_scheme_names && rawData.top_scheme_names.length > 0 && (
        <div className="agent-card__section">
          <p className="agent-card__sublabel">Government Schemes Flagged</p>
          <div className="agent-card__chips">
            {rawData.top_scheme_names.map((s, i) => (
              <span key={i} className="scheme-chip">{s}</span>
            ))}
          </div>
        </div>
      )}

      {rawData.advisory && (
        <div className="agent-card__section">
          <p className="agent-card__sublabel">Market Advisory</p>
          <p className="agent-card__reasoning">{rawData.advisory}</p>
        </div>
      )}

      {rawData.action_items && rawData.action_items.length > 0 && (
        <div className="agent-card__section">
          <p className="agent-card__sublabel">Action Items</p>
          <ul className="agent-card__recs">
            {rawData.action_items.map((a, i) => <li key={i}>{a}</li>)}
          </ul>
        </div>
      )}
    </AgentCard>
  );
}
