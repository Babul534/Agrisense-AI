/**
 * src/components/common/StateBox.tsx
 *
 * Unified, responsive Loading, Error, and Empty state components.
 * Ensures consistent, informative feedback and instant retry recovery
 * across all pages (Dashboard, FarmDetail, FieldDetail, DecisionTrace).
 */

import { useState } from 'react';
import { Link } from 'react-router-dom';

// ── Loading State ─────────────────────────────────────────────────────────────

interface LoadingStateProps {
  message?: string;
  submessage?: string;
}

export function LoadingState({
  message = 'Loading…',
  submessage,
}: LoadingStateProps) {
  return (
    <div className="state-box state-box--loading" role="status" aria-live="polite">
      <span className="spinner spinner--lg" aria-hidden="true" />
      <div className="state-box__content">
        <p className="state-box__title">{message}</p>
        {submessage && <p className="state-box__subtitle">{submessage}</p>}
      </div>
    </div>
  );
}

// ── Error State ───────────────────────────────────────────────────────────────

interface ErrorStateProps {
  title?: string;
  error: string | Error | null;
  onRetry?: () => void | Promise<void>;
  backLink?: {
    to: string;
    label: string;
  };
}

export function ErrorState({
  title = '⚠️ Connection or Server Error',
  error,
  onRetry,
  backLink,
}: ErrorStateProps) {
  const [retrying, setRetrying] = useState(false);

  const errorString = error instanceof Error ? error.message : String(error ?? 'An unexpected error occurred');
  const isConnectionRefused = errorString.toLowerCase().includes('connect') ||
    errorString.toLowerCase().includes('failed to fetch') ||
    errorString.toLowerCase().includes('network');

  async function handleRetryClick() {
    if (!onRetry || retrying) return;
    setRetrying(true);
    try {
      await onRetry();
    } finally {
      setRetrying(false);
    }
  }

  return (
    <div className="state-box state-box--error" role="alert">
      <div className="state-box__icon-badge state-box__icon-badge--red">
        <span>⚠️</span>
      </div>

      <div className="state-box__content">
        <h3 className="state-box__title">{title}</h3>
        <p className="state-box__message">{errorString}</p>

        {isConnectionRefused && (
          <p className="state-box__hint">
            💡 <strong>Troubleshooting tip:</strong> Verify that the backend server is running locally on port 8000
            (<code>http://localhost:8000</code>). Once started, click <strong>Try Again</strong> below to recover immediately.
          </p>
        )}
      </div>

      <div className="state-box__actions">
        {onRetry && (
          <button
            type="button"
            className="btn btn--primary"
            onClick={handleRetryClick}
            disabled={retrying}
            id="error-retry-btn"
          >
            {retrying ? (
              <>
                <span className="spinner spinner--sm" aria-hidden="true" />
                <span>Reconnecting…</span>
              </>
            ) : (
              <>
                <span>🔄 Try Again</span>
              </>
            )}
          </button>
        )}

        {backLink && (
          <Link className="btn btn--ghost" to={backLink.to}>
            {backLink.label}
          </Link>
        )}
      </div>
    </div>
  );
}

// ── Empty State ───────────────────────────────────────────────────────────────

interface EmptyStateProps {
  icon?: string;
  title: string;
  description: string;
  action?: {
    label: string;
    onClick?: () => void;
    to?: string;
    id?: string;
  };
}

export function EmptyState({
  icon = '🌱',
  title,
  description,
  action,
}: EmptyStateProps) {
  return (
    <div className="state-box state-box--empty">
      <span className="state-box__icon">{icon}</span>
      <div className="state-box__content">
        <h3 className="state-box__title">{title}</h3>
        <p className="state-box__subtitle">{description}</p>
      </div>
      {action && (
        <div className="state-box__actions">
          {action.to ? (
            <Link className="btn btn--primary" to={action.to} id={action.id}>
              {action.label}
            </Link>
          ) : (
            <button
              type="button"
              className="btn btn--primary"
              onClick={action.onClick}
              id={action.id}
            >
              {action.label}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
