/**
 * src/components/trace/ArbitrationLogView.tsx
 *
 * Section 8 — The most visually important component.
 * Renders each ArbitrationLogEntry with:
 *   - Large conflict/no-conflict banner
 *   - conflicting_agents in a visual "vs" layout
 *   - conflict_type decoded to a human label
 *   - resolution_tier with color-coded tier badge (Tier 1/2/3 hierarchy)
 *   - confidence_basis as a fill bar
 *   - Full resolution_explanation
 */

import type { ArbitrationLogEntry } from '../../types';

// ── Helpers ───────────────────────────────────────────────────────────────────

const CONFLICT_TYPE_LABELS: Record<string, string> = {
  irrigation_vs_rain:        'Irrigation vs. Incoming Rain',
  fertilizer_vs_price_dip:   'Fertilizer Application vs. Market Price Dip',
  irrigation_vs_foliar_disease: 'Overhead Irrigation vs. Foliar Disease Risk',
};

const TIER_INFO: Record<number, { label: string; description: string; cls: string }> = {
  1: {
    label: 'Tier 1 — Crop-Loss Prevention',
    description: 'Highest priority. Irreversible agronomic risks always outrank economic and convenience signals.',
    cls: 'tier-badge tier-badge--1',
  },
  2: {
    label: 'Tier 2 — Resource Efficiency',
    description: 'Outranks Tier 3 when triggering confidence > 70%. Balances agronomic and economic trade-offs.',
    cls: 'tier-badge tier-badge--2',
  },
  3: {
    label: 'Tier 3 — Market / Convenience',
    description: 'Lowest priority. Presented as a suggestion when no higher-tier conflict exists.',
    cls: 'tier-badge tier-badge--3',
  },
};

const AGENT_DISPLAY: Record<string, { icon: string; label: string }> = {
  soil_crop_health:    { icon: '🌱', label: 'Soil & Crop Health' },
  risk_yield_impact:   { icon: '⚠️', label: 'Risk & Yield Impact' },
  market_economic:     { icon: '📈', label: 'Market & Economic' },
  weather_context:     { icon: '🌤', label: 'Weather Context' },
  crop_vision:         { icon: '👁', label: 'Crop Vision' },
};

// ── Sub-components ────────────────────────────────────────────────────────────

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const barClass =
    pct >= 70 ? 'conf-bar__fill--high' :
    pct >= 40 ? 'conf-bar__fill--medium' :
                'conf-bar__fill--low';
  return (
    <div className="conf-bar" aria-label={`Confidence: ${pct}%`}>
      <div className="conf-bar__track">
        <div
          className={`conf-bar__fill ${barClass}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="conf-bar__label">{pct}%</span>
    </div>
  );
}

function AgentChip({ agentKey }: { agentKey: string }) {
  const info = AGENT_DISPLAY[agentKey] ?? { icon: '🤖', label: agentKey };
  return (
    <span className="agent-chip">
      <span>{info.icon}</span>
      <span>{info.label}</span>
    </span>
  );
}

// ── Main Entry component ──────────────────────────────────────────────────────

function ArbitrationEntry({
  entry,
  index,
}: {
  entry: ArbitrationLogEntry;
  index: number;
}) {
  const tier = TIER_INFO[entry.resolution_tier] ?? TIER_INFO[3];
  const conflictLabel = entry.conflict_type
    ? (CONFLICT_TYPE_LABELS[entry.conflict_type] ?? entry.conflict_type.replace(/_/g, ' '))
    : null;

  return (
    <div
      className={`arb-entry-full ${entry.conflict_detected ? 'arb-entry-full--conflict' : 'arb-entry-full--ok'}`}
      id={`arbitration-entry-${index}`}
    >
      {/* ── Status banner ── */}
      <div className="arb-banner">
        {entry.conflict_detected ? (
          <>
            <span className="arb-banner__icon">⚡</span>
            <div>
              <p className="arb-banner__title">Conflict Detected</p>
              {conflictLabel && (
                <p className="arb-banner__subtitle">{conflictLabel}</p>
              )}
            </div>
          </>
        ) : (
          <>
            <span className="arb-banner__icon arb-banner__icon--ok">✅</span>
            <div>
              <p className="arb-banner__title arb-banner__title--ok">No Conflict</p>
              <p className="arb-banner__subtitle">Agent recommendations were harmoniously fused.</p>
            </div>
          </>
        )}
      </div>

      {/* ── Conflicting agents ── */}
      {entry.conflict_detected && entry.conflicting_agents && (
        <div className="arb-agents">
          <p className="arb-section-label">Conflicting Agents</p>
          <div className="arb-agents__row">
            {entry.conflicting_agents.map((a, i) => (
              <span key={a}>
                <AgentChip agentKey={a} />
                {i < (entry.conflicting_agents?.length ?? 0) - 1 && (
                  <span className="arb-vs">vs</span>
                )}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* ── Tier + confidence ── */}
      <div className="arb-resolution">
        <div className="arb-resolution__tier">
          <p className="arb-section-label">Resolution</p>
          <span className={tier.cls}>{tier.label}</span>
          <p className="arb-tier-desc">{tier.description}</p>
        </div>
        <div className="arb-resolution__confidence">
          <p className="arb-section-label">
            Confidence basis
          </p>
          <ConfidenceBar value={entry.confidence_basis} />
        </div>
      </div>

      {/* ── Explanation ── */}
      <div className="arb-explanation">
        <p className="arb-section-label">Resolution Explanation</p>
        <p className="arb-explanation__text">{entry.resolution_explanation}</p>
      </div>
    </div>
  );
}

// ── Public export ─────────────────────────────────────────────────────────────

export function ArbitrationLogView({ log }: { log: ArbitrationLogEntry[] }) {
  if (!log || log.length === 0) {
    return (
      <div className="arb-empty">
        <p>No arbitration entries — pipeline produced harmonious recommendations with no conflicts.</p>
      </div>
    );
  }

  const conflictCount = log.filter(e => e.conflict_detected).length;

  return (
    <div className="arb-log">
      {/* ── Summary header ── */}
      <div className="arb-log__summary">
        <span className={conflictCount > 0 ? 'badge badge--red' : 'badge badge--green'}>
          {conflictCount > 0
            ? `${conflictCount} conflict${conflictCount > 1 ? 's' : ''} detected`
            : 'No conflicts detected'}
        </span>
        <span className="arb-log__count">{log.length} arbitration record{log.length !== 1 ? 's' : ''}</span>
      </div>

      {/* ── Entries ── */}
      {log.map((entry, i) => (
        <ArbitrationEntry key={i} entry={entry} index={i} />
      ))}
    </div>
  );
}
