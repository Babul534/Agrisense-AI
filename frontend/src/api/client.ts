/**
 * src/api/client.ts
 *
 * Base HTTP fetch wrapper for all AgriSense API calls.
 *
 * Rules enforced here (and NOWHERE else):
 *  - The backend base URL is read exactly once, from import.meta.env.VITE_API_URL.
 *    No other file may hardcode a URL or import.meta.env.VITE_API_URL directly.
 *  - All requests carry Content-Type: application/json by default.
 *  - Non-2xx responses are converted into a typed ApiError and thrown.
 *  - JWT token is auto-injected from localStorage; 401 triggers auto-logout.
 *
 * Usage:
 *   import { apiGet, apiPost } from './client';
 *   const data = await apiGet<MyType>('/health');
 *   const result = await apiPost<ResponseType>('/advisory/full', payload);
 */

const BASE_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000';

// ── Error type ────────────────────────────────────────────────────────────────

export class ApiError extends Error {
  readonly status: number;
  readonly statusText: string;
  readonly body: unknown;

  constructor(
    status: number,
    statusText: string,
    body: unknown,
    message?: string,
  ) {
    super(message || `API ${status} ${statusText}`);
    this.status = status;
    this.statusText = statusText;
    this.body = body;
    this.name = 'ApiError';
  }
}

// ── Internal helper ───────────────────────────────────────────────────────────

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  extraHeaders?: HeadersInit,
): Promise<T> {
  const url = `${BASE_URL}${path}`;

  // Inject auth token from localStorage on every request
  const token = localStorage.getItem('agrisense_token');
  const authHeader: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};

  const headers: HeadersInit = {
    'Content-Type': 'application/json',
    ...authHeader,
    ...extraHeaders,
  };

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (err: unknown) {
    const orig = err instanceof Error ? err.message : String(err);
    throw new Error(
      `Unable to connect to AgriSense AI backend at ${BASE_URL} (${orig}). Please verify the backend server is running.`
    );
  }

  // Auto-logout on 401 — token expired or invalid
  if (response.status === 401) {
    localStorage.removeItem('agrisense_token');
    localStorage.removeItem('agrisense_user');
    window.location.href = '/login';
    throw new ApiError(401, 'Unauthorized', null, 'Session expired. Please log in again.');
  }

  if (!response.ok) {
    let errorBody: unknown;
    try {
      errorBody = await response.json();
    } catch {
      errorBody = await response.text();
    }

    let detailMsg = '';
    if (errorBody && typeof errorBody === 'object' && 'detail' in errorBody) {
      const detail = (errorBody as { detail: unknown }).detail;
      detailMsg = typeof detail === 'string' ? detail : JSON.stringify(detail);
    }
    const msg = detailMsg ? `${response.status} ${response.statusText}: ${detailMsg}` : `API ${response.status} ${response.statusText}`;
    throw new ApiError(response.status, response.statusText, errorBody, msg);
  }

  // 204 No Content — return empty object cast to T
  if (response.status === 204) {
    return {} as T;
  }

  return response.json() as Promise<T>;
}

// ── Public helpers ────────────────────────────────────────────────────────────

/** GET  /path → T */
export function apiGet<T>(path: string, extraHeaders?: HeadersInit): Promise<T> {
  return request<T>('GET', path, undefined, extraHeaders);
}

/** POST /path with JSON body → T */
export function apiPost<T>(path: string, body: unknown, extraHeaders?: HeadersInit): Promise<T> {
  return request<T>('POST', path, body, extraHeaders);
}

/** PUT  /path with JSON body → T */
export function apiPut<T>(path: string, body: unknown, extraHeaders?: HeadersInit): Promise<T> {
  return request<T>('PUT', path, body, extraHeaders);
}

/** DELETE /path → T */
export function apiDelete<T>(path: string, extraHeaders?: HeadersInit): Promise<T> {
  return request<T>('DELETE', path, undefined, extraHeaders);
}
