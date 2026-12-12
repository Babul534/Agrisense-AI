/**
 * src/api/qa.ts
 *
 * Conversational Q&A API calls — Section 4.7.
 * Calls POST /qa/ask and GET /qa/sessions/:session_id.
 * All other API files follow the same pattern: use apiGet/apiPost from client.ts,
 * never hardcode a URL.
 */

import { apiGet, apiPost } from './client';
import type { AskQuestionRequest, AskQuestionResponse, QASession } from '../types';

/**
 * POST /qa/ask
 * Sends a farmer question about a specific DecisionRecord.
 * Pass session_id on subsequent questions to maintain conversation history.
 */
export function askQuestion(payload: AskQuestionRequest): Promise<AskQuestionResponse> {
  return apiPost<AskQuestionResponse>('/qa/ask', payload);
}

/**
 * GET /qa/sessions/:session_id
 * Fetch the full conversation history for an active Q&A session.
 */
export function getQASession(sessionId: string): Promise<QASession> {
  return apiGet<QASession>(`/qa/sessions/${sessionId}`);
}
