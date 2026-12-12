/**
 * src/components/trace/RecommendationList.tsx
 *
 * Ranked list of conflict-resolved recommendations.
 * Shows: rank, text, confidence bar, contributing_agents chips,
 *        reasoning_trace, triggered_by pill.
 */

import type { Recommendation } from '../../types';

const TRIGGER_LABELS: Record<string, string> = {
  weather_rain_forecast:          '🌧 Rain forecast override',
  uncertain_rain_probability:     '⚖️ Uncertain rain — hedge',
  stage_critical_nutrient_deficit:'🌱 Stage-critical nutrient deficit',
  fungal_disease_leaf_wetness_risk:'🍄 Fungal disease / leaf wetness risk',
};

const AGENT_ICONS: Record<string, string> = {
  soil_crop_health:  '🌱',
  risk_yield_impact: '⚠️',
  market_economic:   '📈',
  weather_context:   '🌤',
  crop_vision:       '👁',
};

function ConfBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const cls =
    pct >= 70 ? 'rec-conf__fill--high' :
    pct >= 40 ? 'rec-conf__fill--medium' :
                'rec-conf__fill--low';
  return (
    <div className="rec-conf">
      <div className="rec-conf__track">
        <div className={`rec-conf__fill ${cls}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="rec-conf__label">{pct}% confidence</span>
    </div>
  );
}

export function RecommendationList({ recommendations }: { recommendations: Recommendation[] }) {
  if (!recommendations || recommendations.length === 0) {
    return (
      <div className="rec-empty">
        <p>No recommendations generated.</p>
      </div>
    );
  }

  return (
    <ol className="rec-list" aria-label="Ranked recommendations">
      {recommendations.map((rec, i) => {
        const triggerLabel = TRIGGER_LABELS[rec.triggered_by] ?? rec.triggered_by;

        return (
          <li key={i} className="rec-card" id={`recommendation-${i + 1}`}>
            {/* rank circle */}
            <div className="rec-card__rank" aria-label={`Rank ${i + 1}`}>
              {i + 1}
            </div>

            <div className="rec-card__content">
              {/* primary text */}
              <p className="rec-card__text">{rec.text}</p>

              {/* confidence */}
              <ConfBar value={rec.confidence} />

              {/* triggered_by */}
              <div className="rec-card__trigger">
                <span className="trigger-pill">{triggerLabel}</span>
              </div>

              {/* reasoning trace */}
              <div className="rec-card__trace">
                <span className="rec-card__trace-label">Reasoning trace</span>
                <span className="rec-card__trace-text">{rec.reasoning_trace}</span>
              </div>

              {/* contributing agents */}
              <div className="rec-card__agents">
                <span className="rec-card__agents-label">Agents</span>
                <div className="rec-card__agent-chips">
                  {rec.contributing_agents.map(agent => (
                    <span key={agent} className="agent-chip agent-chip--sm">
                      <span>{AGENT_ICONS[agent] ?? '🤖'}</span>
                      <span>{agent.replace(/_/g, ' ')}</span>
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
