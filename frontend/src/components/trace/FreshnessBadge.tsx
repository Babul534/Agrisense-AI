/**
 * src/components/trace/FreshnessBadge.tsx
 *
 * Section 7 — Data Freshness visualisation.
 * Shows a colored dot + "as of HH:MM UTC" label.
 * Red when is_stale=true, yellow when ttl expires within 30 min, green otherwise.
 */

import type { DataFreshnessEnvelope } from '../../types';

interface Props {
  freshness: DataFreshnessEnvelope;
  /** Compact mode: dot only, no text (for tight spaces) */
  compact?: boolean;
}

function formatTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      timeZone: 'UTC',
      hour12: false,
    }) + ' UTC';
  } catch {
    return iso;
  }
}

function freshState(f: DataFreshnessEnvelope): 'stale' | 'expiring' | 'fresh' {
  if (f.is_stale) return 'stale';
  if (f.ttl_seconds != null) {
    // Check if fetched_at + ttl_seconds expires within 30 min from now
    const fetchedMs = new Date(f.fetched_at).getTime();
    const expiresMs = fetchedMs + f.ttl_seconds * 1000;
    const nowMs = Date.now();
    if (expiresMs - nowMs < 30 * 60 * 1000) return 'expiring';
  }
  return 'fresh';
}

export function FreshnessBadge({ freshness, compact = false }: Props) {
  const state = freshState(freshness);

  const dotClass =
    state === 'stale'    ? 'freshness-dot freshness-dot--stale' :
    state === 'expiring' ? 'freshness-dot freshness-dot--expiring' :
                           'freshness-dot freshness-dot--fresh';

  const label =
    state === 'stale'    ? 'Stale' :
    state === 'expiring' ? 'Expiring' :
                           'Fresh';

  const tooltip =
    freshness.is_stale && freshness.stale_reason
      ? freshness.stale_reason
      : freshness.ttl_seconds != null
        ? `TTL: ${freshness.ttl_seconds}s · ${label}`
        : label;

  if (compact) {
    return (
      <span className={dotClass} title={tooltip} aria-label={`Data ${label}`} />
    );
  }

  return (
    <span className="freshness-badge" title={tooltip}>
      <span className={dotClass} />
      <span className="freshness-badge__text">
        as of {formatTime(freshness.fetched_at)}
        {freshness.is_stale && (
          <span className="freshness-badge__stale"> · Stale</span>
        )}
      </span>
    </span>
  );
}
