/**
 * src/api/feedback.ts
 *
 * API functions for farmer feedback endpoints (/feedback, /feedback/summary)
 * per Section 4.8.
 *
 * Uses apiGet and apiPost from client.ts — never hardcodes URLs.
 */

import { apiGet, apiPost } from './client';
import type { FeedbackSubmitRequest, FeedbackSummaryResponse } from '../types';

export interface SubmitFeedbackResponse {
  status: string;
  message: string;
  feedback: {
    feedback_id: string;
    decision_id: string;
    rating: 'up' | 'down';
    note?: string | null;
    timestamp: string;
  };
}

/**
 * POST /feedback
 * Records farmer rating ('up' | 'down') and optional note against a DecisionRecord.
 */
export function submitFeedback(payload: FeedbackSubmitRequest): Promise<SubmitFeedbackResponse> {
  return apiPost<SubmitFeedbackResponse>('/feedback', payload);
}

/**
 * GET /feedback/summary
 * Retrieves aggregate satisfaction metrics (total_feedback, thumbs_up_count,
 * thumbs_down_count, satisfaction_rate_pct, recent_feedback).
 */
export function getFeedbackSummary(): Promise<FeedbackSummaryResponse> {
  return apiGet<FeedbackSummaryResponse>('/feedback/summary');
}
