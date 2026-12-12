/**
 * src/api/fields.ts
 *
 * CRUD helpers for the /farms/{farm_id}/fields endpoint.
 * All HTTP is delegated to client.ts — no URL or fetch call lives here.
 */

import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type { FarmProfile, FieldProfile } from '../types';

// ── GET /farms/{farm_id}/fields ───────────────────────────────────────────────

/** Retrieve all fields registered under the specified farm. */
export function listFields(farmId: string): Promise<FieldProfile[]> {
  return apiGet<FieldProfile[]>(`/farms/${farmId}/fields`);
}

// ── GET /farms/{farm_id}/fields/{field_id} ────────────────────────────────────

/** Fetch details of a specific field. */
export function getField(farmId: string, fieldId: string): Promise<FieldProfile> {
  return apiGet<FieldProfile>(`/farms/${farmId}/fields/${fieldId}`);
}

// ── POST /farms/{farm_id}/fields ──────────────────────────────────────────────

/**
 * Add a new crop field/plot to the specified farm.
 * Returns the updated FarmProfile (with the new field embedded).
 *
 * @param payload  crop_type, sowing_date, and soil_type are required.
 */
export function addField(
  farmId: string,
  payload: Pick<FieldProfile, 'crop_type' | 'sowing_date' | 'soil_type'> &
    Partial<FieldProfile>,
): Promise<FarmProfile> {
  return apiPost<FarmProfile>(`/farms/${farmId}/fields`, payload);
}

// ── PUT /farms/{farm_id}/fields/{field_id} ────────────────────────────────────

/**
 * Update field attributes (crop_type, computed_stage, soil_type, etc.).
 * Returns the updated FarmProfile.
 */
export function updateField(
  farmId: string,
  fieldId: string,
  updates: Partial<Omit<FieldProfile, 'field_id'>>,
): Promise<FarmProfile> {
  return apiPut<FarmProfile>(`/farms/${farmId}/fields/${fieldId}`, updates);
}

// ── DELETE /farms/{farm_id}/fields/{field_id} ─────────────────────────────────

/**
 * Remove a field plot from the farm.
 * Returns the updated FarmProfile (field removed).
 */
export function deleteField(farmId: string, fieldId: string): Promise<FarmProfile> {
  return apiDelete<FarmProfile>(`/farms/${farmId}/fields/${fieldId}`);
}
