"""
backend/app/routers/translate.py

FastAPI router providing on-the-fly agricultural translations into Indian languages
(Hindi, Telugu, Marathi) powered by Groq LLM with in-memory caching.
"""

from __future__ import annotations

import hashlib
import logging
import os
from typing import Dict

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from groq import Groq
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.models.user import UserORM

load_dotenv()

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/translate", tags=["Translation"])

# In-memory translation cache to provide instant responses
_TRANSLATION_CACHE: Dict[str, str] = {}

LANGUAGE_NAMES = {
    "hi": "Hindi (हिन्दी)",
    "te": "Telugu (తెలుగు)",
    "mr": "Marathi (मराठी)",
    "en": "English",
}


class TranslateRequest(BaseModel):
    text: str = Field(..., description="The agricultural advisory text to translate")
    target_language: str = Field(..., description="Target language code ('hi', 'te', 'mr', 'en')")


class TranslateResponse(BaseModel):
    translated_text: str
    target_language: str
    cached: bool = False


@router.post("", response_model=TranslateResponse)
async def translate_advisory(
    payload: TranslateRequest,
    current_user: UserORM = Depends(get_current_user),
) -> TranslateResponse:
    """
    Translates advisory text into Hindi, Telugu, or Marathi preserving agricultural
    domain terminology and formatting.
    """
    target = payload.target_language.lower().strip()
    if target == "en" or not payload.text.strip():
        return TranslateResponse(
            translated_text=payload.text,
            target_language="en",
            cached=True,
        )

    if target not in LANGUAGE_NAMES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language code '{target}'. Supported: hi, te, mr, en",
        )

    # Check cache
    cache_key = hashlib.md5(f"{target}:{payload.text}".encode("utf-8")).hexdigest()
    if cache_key in _TRANSLATION_CACHE:
        return TranslateResponse(
            translated_text=_TRANSLATION_CACHE[cache_key],
            target_language=target,
            cached=True,
        )

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not configured on server")

    lang_name = LANGUAGE_NAMES[target]

    system_prompt = f"""You are an expert bilingual agricultural extension specialist translating farm advisories into {lang_name}.
Your job is to translate the farmer advisory cleanly, naturally, and accurately.
Rules:
1. Preserve all markdown structure: headers (e.g. **Current Situation**, **Why We Made These Decisions**, **Action Plan**), bullet points (-), and numbered items (1., 2.).
2. Translate headers into appropriate respectful {lang_name} headings:
   - For Hindi: **वर्तमान स्थिति**, **यह निर्णय क्यों लिए गए**, **कार्य योजना**
   - For Telugu: **ప్రస్తుత పరిస్థితి**, **ఈ నిర్ణయాలు ఎందుకు తీసుకున్నాము**, **కార్యాచరణ ప్రణాళిక**
   - For Marathi: **सध्याची परिस्थिती**, **हे निर्णय का घेण्यात आले**, **कृती आराखडा**
3. Keep technical metric units intact (e.g., kg/ha, mm, %, °C, pH).
4. Use respectful and standard agricultural terms familiar to Indian farmers.
5. Return ONLY the translation, with no conversational preamble or postscript."""

    models_to_try = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"]
    last_err = None
    for model_name in models_to_try:
        try:
            client = Groq(api_key=api_key, timeout=20.0, max_retries=1)
            req_kwargs: Dict[str, object] = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": payload.text},
                ],
                "temperature": 0.2,
                "max_tokens": 2048,
            }
            if "gpt-oss" in model_name:
                req_kwargs["reasoning_effort"] = "low"
            completion = client.chat.completions.create(**req_kwargs)
            translated = (completion.choices[0].message.content or "").strip()
            if not translated:
                raise ValueError(f"Model {model_name} returned empty translation content")
            _TRANSLATION_CACHE[cache_key] = translated
            return TranslateResponse(
                translated_text=translated,
                target_language=target,
                cached=False,
            )
        except Exception as e:
            logger.warning("Translation model %s failed: %s", model_name, e)
            last_err = e

    logger.error("All translation models failed: %s", last_err)
    raise HTTPException(status_code=500, detail=f"Translation error: {str(last_err)}")
