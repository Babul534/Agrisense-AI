/**
 * src/api/decisions.ts
 *
 * Wrappers for POST /decisions/run and POST /decisions/run-with-photo.
 * All HTTP is delegated to client.ts.
 */

import { apiGet, apiPost } from './client';
import type { DecisionRecord, DecisionRunRequest } from '../types';

// ── POST /decisions/run ───────────────────────────────────────────────────────

/**
 * Trigger the full multi-agent pipeline without a photo.
 * Returns the raw DecisionRecord dict from the backend.
 */
export function runDecision(payload: DecisionRunRequest): Promise<DecisionRecord> {
  return apiPost<DecisionRecord>('/decisions/run', payload);
}

// ── POST /decisions/run-with-photo ────────────────────────────────────────────

/**
 * Trigger the multimodal pipeline including Gemini Vision.
 * The photo is uploaded as multipart/form-data, so we skip the JSON client
 * here and use fetch directly (the only place in the codebase where we do
 * multipart — client.ts handles JSON only).
 */
export async function runDecisionWithPhoto(
  params: Omit<DecisionRunRequest, 'field_id'> & { field_id: string },
  photoFile: File,
): Promise<DecisionRecord> {
  const BASE_URL =
    (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000';

  const form = new FormData();
  form.append('photo', photoFile);
  form.append('field_id', params.field_id);
  if (params.crop_type) form.append('crop_type', params.crop_type);
  if (params.location)  form.append('location', params.location);
  if (params.soil_moisture_mm != null)
    form.append('soil_moisture_mm', String(params.soil_moisture_mm));
  if (params.soil_N_kg_ha != null)
    form.append('soil_N_kg_ha', String(params.soil_N_kg_ha));

  const token = localStorage.getItem('agrisense_token');
  const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};

  const res = await fetch(`${BASE_URL}/decisions/run-with-photo`, {
    method: 'POST',
    headers,
    body: form,
    // No Content-Type header — browser sets multipart boundary automatically.
  });

  if (!res.ok) {
    let body: unknown;
    try { body = await res.json(); } catch { body = await res.text(); }
    throw new Error(`API ${res.status} ${res.statusText}: ${JSON.stringify(body)}`);
  }

  return res.json() as Promise<DecisionRecord>;
}

// ── GET /decisions ────────────────────────────────────────────────────────────

export function listDecisions(): Promise<DecisionRecord[]> {
  return apiGet<DecisionRecord[]>('/decisions');
}

// ── GET /decisions/{decision_id} ──────────────────────────────────────────────

export function getDecision(decisionId: string): Promise<DecisionRecord> {
  return apiGet<DecisionRecord>(`/decisions/${decisionId}`);
}
