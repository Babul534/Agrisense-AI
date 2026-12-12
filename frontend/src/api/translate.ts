/**
 * src/api/translate.ts
 *
 * Client API for multilingual agricultural advisory translation (Hindi, Telugu, Marathi).
 */

import { apiPost } from './client';

export interface TranslateRequest {
  text: string;
  target_language: string; // 'hi' | 'te' | 'mr' | 'en'
}

export interface TranslateResponse {
  translated_text: string;
  target_language: string;
  cached: boolean;
}

export async function translateAdvisory(
  text: string,
  target_language: string
): Promise<TranslateResponse> {
  return apiPost<TranslateResponse>('/translate', {
    text,
    target_language,
  });
}
