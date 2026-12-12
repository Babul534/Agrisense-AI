/**
 * src/api/farms.ts
 *
 * CRUD helpers for the /farms endpoint.
 * All HTTP is delegated to client.ts — no URL or fetch call lives here.
 */

import { apiDelete, apiGet, apiPost, apiPut } from './client';
import type { FarmProfile } from '../types';

// ── GET /farms ────────────────────────────────────────────────────────────────

/** Retrieve all farm profiles with their embedded field lists. */
export function listFarms(): Promise<FarmProfile[]> {
  return apiGet<FarmProfile[]>('/farms');
}

// ── GET /farms/{farm_id} ──────────────────────────────────────────────────────

/** Fetch a single farm profile by its unique farm_id. */
export function getFarm(farmId: string): Promise<FarmProfile> {
  return apiGet<FarmProfile>(`/farms/${farmId}`);
}

// ── POST /farms ───────────────────────────────────────────────────────────────

/**
 * Register a new farm profile.
 * @param payload  owner_name and location are required; fields defaults to [].
 */
export function createFarm(
  payload: Pick<FarmProfile, 'owner_name' | 'location'> & Partial<FarmProfile>,
): Promise<FarmProfile> {
  return apiPost<FarmProfile>('/farms', payload);
}

// ── PUT /farms/{farm_id} ──────────────────────────────────────────────────────

/**
 * Update top-level fields (owner_name, location, etc.) on a farm.
 * @param updates  Partial object of any top-level FarmProfile fields.
 */
export function updateFarm(
  farmId: string,
  updates: Partial<Omit<FarmProfile, 'farm_id' | 'fields'>>,
): Promise<FarmProfile> {
  return apiPut<FarmProfile>(`/farms/${farmId}`, updates);
}

// ── DELETE /farms/{farm_id} ───────────────────────────────────────────────────

/**
 * Delete a farm and all of its associated fields.
 * Backend returns 204 No Content on success.
 */
export function deleteFarm(farmId: string): Promise<void> {
  return apiDelete<void>(`/farms/${farmId}`);
}
