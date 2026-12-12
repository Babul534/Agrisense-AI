/**
 * src/components/trace/FeedbackWidget.tsx
 *
 * Section 4.8 — Farmer Feedback & Recommendation Rating.
 * Allows farmers to rate a DecisionRecord (thumbs up/down + optional note)
 * and displays immediate confirmation plus live aggregate satisfaction metrics.
 */

import { useEffect, useState } from 'react';
import { getFeedbackSummary, submitFeedback } from '../../api/feedback';
import type { FeedbackSummaryResponse, FarmerFeedback } from '../../types';

interface FeedbackWidgetProps {
  decisionId: string;
  existingFeedback?: FarmerFeedback | {
    rating: number | 'up' | 'down';
    note?: string | null;
    timestamp?: string;
  } | null;
  onFeedbackSubmitted?: (summary: FeedbackSummaryResponse) => void;
}

export function FeedbackWidget({
  decisionId,
  existingFeedback,
  onFeedbackSubmitted,
}: FeedbackWidgetProps) {
  const initialRating = existingFeedback
    ? typeof existingFeedback.rating === 'string'
      ? existingFeedback.rating
      : (existingFeedback.rating as number) > 0
        ? 'up'
        : 'down'
    : null;

  const [rating, setRating] = useState<'up' | 'down' | null>(initialRating);
  const [note, setNote] = useState(existingFeedback?.note ?? '');
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(Boolean(existingFeedback));
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<FeedbackSummaryResponse | null>(null);

  // Load summary on mount if already submitted, or when user submits
  useEffect(() => {
    if (existingFeedback) {
      getFeedbackSummary().then(setSummary).catch(() => {});
    }
  }, [existingFeedback]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!rating) return;

    setError(null);
    setSubmitting(true);

    try {
      await submitFeedback({
        decision_id: decisionId,
        rating,
        note: note.trim() || null,
      });

      // Fetch fresh summary stats to display immediately
      const freshSummary = await getFeedbackSummary();
      setSummary(freshSummary);
      setSubmitted(true);
      if (onFeedbackSubmitted) {
        onFeedbackSubmitted(freshSummary);
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      setError(`Failed to submit feedback: ${msg}`);
    } finally {
      setSubmitting(false);
    }
  }

  function handleReset() {
    setSubmitted(false);
  }

  return (
    <div className="feedback-widget" id="feedback-widget">
      <div className="feedback-widget__header">
        <div className="feedback-widget__header-left">
          <span className="feedback-widget__icon">⭐</span>
          <div>
            <h3 className="feedback-widget__title">Farmer Feedback & Validation</h3>
            <p className="feedback-widget__subtitle">
              Section 4.8 · Help refine future AI advisories for your field
            </p>
          </div>
        </div>
        {submitted && (
          <span className="feedback-badge feedback-badge--success">
            ✓ Feedback Recorded
          </span>
        )}
      </div>

      {error && (
        <div className="feedback-alert feedback-alert--error" role="alert">
          ⚠️ {error}
        </div>
      )}

      {submitted ? (
        <div className="feedback-submitted-view">
          <div className="feedback-confirmation-box">
            <div className="feedback-confirmation-box__status">
              <span className="feedback-confirmation-box__icon">
                {rating === 'up' ? '👍' : '👎'}
              </span>
              <div>
                <p className="feedback-confirmation-box__title">
                  Thank you! Your feedback has been recorded.
                </p>
                <p className="feedback-confirmation-box__desc">
                  Rated as <strong>{rating === 'up' ? 'Helpful / Actionable' : 'Not Helpful'}</strong>
                  {note ? ` with note: “${note}”` : ''}
                </p>
              </div>
            </div>
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              onClick={handleReset}
              id="edit-feedback-btn"
            >
              ✎ Edit Response
            </button>
          </div>

          {/* Aggregate Stats Section */}
          {summary && (
            <div className="feedback-summary-card">
              <div className="feedback-summary-card__header">
                <h4 className="feedback-summary-card__title">
                  📊 Overall System Satisfaction (Live)
                </h4>
                <span className="feedback-summary-card__tag">
                  {summary.satisfaction_rate_pct}% Positive
                </span>
              </div>

              <div className="feedback-metrics-grid">
                <div className="feedback-metric">
                  <span className="feedback-metric__num feedback-metric__num--green">
                    {summary.satisfaction_rate_pct}%
                  </span>
                  <span className="feedback-metric__lbl">Satisfaction Rate</span>
                </div>
                <div className="feedback-metric">
                  <span className="feedback-metric__num" id="feedback-stat-total">
                    {summary.total_feedback}
                  </span>
                  <span className="feedback-metric__lbl">Total Responses</span>
                </div>
                <div className="feedback-metric">
                  <span className="feedback-metric__num" id="feedback-stat-up">
                    👍 {summary.thumbs_up_count}
                  </span>
                  <span className="feedback-metric__lbl">Helpful</span>
                </div>
                <div className="feedback-metric">
                  <span className="feedback-metric__num" id="feedback-stat-down">
                    👎 {summary.thumbs_down_count}
                  </span>
                  <span className="feedback-metric__lbl">Unhelpful</span>
                </div>
              </div>
            </div>
          )}
        </div>
      ) : (
        <form className="feedback-form" onSubmit={handleSubmit}>
          <p className="feedback-prompt">
            Did this advisory make sense for your field conditions and operational constraints?
          </p>

          <div className="feedback-rating-buttons">
            <button
              type="button"
              id="feedback-thumbs-up"
              className={`feedback-rate-btn feedback-rate-btn--up ${
                rating === 'up' ? 'feedback-rate-btn--selected' : ''
              }`}
              onClick={() => setRating('up')}
              aria-pressed={rating === 'up'}
            >
              <span className="feedback-rate-btn__icon">👍</span>
              <div className="feedback-rate-btn__text">
                <strong>Helpful & Actionable</strong>
                <span>Sound agronomic reasoning</span>
              </div>
            </button>

            <button
              type="button"
              id="feedback-thumbs-down"
              className={`feedback-rate-btn feedback-rate-btn--down ${
                rating === 'down' ? 'feedback-rate-btn--selected' : ''
              }`}
              onClick={() => setRating('down')}
              aria-pressed={rating === 'down'}
            >
              <span className="feedback-rate-btn__icon">👎</span>
              <div className="feedback-rate-btn__text">
                <strong>Needs Revision</strong>
                <span>Unfeasible or inaccurate</span>
              </div>
            </button>
          </div>

          <div className="feedback-note-group">
            <label htmlFor="feedback-note" className="feedback-note-label">
              Field observations or comments (optional)
            </label>
            <textarea
              id="feedback-note"
              className="feedback-note-input"
              rows={2}
              placeholder="e.g. Soil was already moist from morning dews; rain arrived exactly as predicted..."
              value={note}
              onChange={e => setNote(e.target.value)}
              disabled={submitting}
            />
          </div>

          <div className="feedback-actions">
            <button
              type="submit"
              id="submit-feedback-btn"
              className="btn btn--primary"
              disabled={!rating || submitting}
            >
              {submitting ? 'Submitting…' : 'Submit Feedback'}
            </button>
            {!rating && (
              <span className="feedback-hint">
                Please select 👍 or 👎 above to rate
              </span>
            )}
          </div>
        </form>
      )}
    </div>
  );
}
