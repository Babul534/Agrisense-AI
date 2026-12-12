"""
Crop Vision Agent for AgriSense AI — Section 4.2.

Accepts a leaf or plant photo (bytes, file-path, or PIL Image), calls the
Gemini Vision API with a structured-JSON prompt, and returns:

    {
        "condition":         str,            # e.g. "Tomato Late Blight"
        "confidence":        float,          # 0-100 (%), as reported by the model
        "affected_area_pct": float | None,   # estimated % of leaf area affected
        "likely_causes":     list[str],      # pathogen / abiotic factors
        "inconclusive":      bool,           # True when confidence < CONFIDENCE_THRESHOLD
        "notes":             str,            # model's brief reasoning or caveat
        "raw_model_text":    str,            # verbatim model response (for debugging)
        "data_freshness":    dict,           # TTL envelope per Section 7
    }

Confidence < CONFIDENCE_THRESHOLD (60 %) → the agent sets inconclusive=True
and does NOT force a guess — it returns condition="inconclusive" instead.

Architecture notes
──────────────────
- Calls only the Gemini Vision API (Section 2 tool column).
- Output carries a data_freshness envelope (Section 7): per-upload, never cached.
- Validated against PlantVillage sample images in test_vision_agent.py (Section 6.1).
- Uses google-generativeai with genai.GenerativeModel.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Union

import google.genai as genai
from google.genai import types as genai_types
from dotenv import load_dotenv

# ── Load environment variables ────────────────────────────────────────────────
load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────
CONFIDENCE_THRESHOLD = 60.0   # below this → inconclusive (architecture doc §4.2)
GEMINI_MODEL = "gemini-3.6-flash"  # fast multimodal model, free-tier friendly

# ── Structured-JSON prompt sent to Gemini Vision ──────────────────────────────
# Carefully designed so the model:
#   1. Produces a machine-parseable JSON blob (no prose before/after).
#   2. Expresses genuine uncertainty via low confidence rather than guessing.
#   3. Estimates affected_area_pct from visual inspection.
#   4. Lists multiple plausible causes when uncertain.
SYSTEM_PROMPT = """\
You are an expert plant pathologist AI assistant integrated into an agricultural
decision-support system. Your task is to diagnose plant / leaf conditions from a
single photograph.

IMPORTANT RULES:
1. Respond ONLY with a single valid JSON object — no prose, no markdown fences,
   no explanation outside the JSON.
2. Use the EXACT field names shown in the schema below; do not add or rename fields.
3. If you are not confident about the diagnosis (confidence < 60), set
   "condition" to "inconclusive" and explain briefly in "notes".
4. "affected_area_pct" must be a number 0-100 representing the percentage of
   the visible leaf/plant area that shows symptoms. Use null if the image does
   not show a clear symptom area.
5. "likely_causes" must be a non-empty list of strings even if inconclusive;
   list the most plausible pathogen(s) or abiotic causes in ranked order.
6. Express "confidence" as a number 0-100. Be honest — under-confidence is
   far better than over-confidence in a farming context.

RESPONSE SCHEMA (JSON only, no markdown fences):
{
    "condition":         "<disease name, e.g. 'Tomato Late Blight', or 'Healthy', or 'inconclusive'>",
    "confidence":        <number 0-100>,
    "affected_area_pct": <number 0-100 or null>,
    "likely_causes":     ["<cause 1>", "<cause 2>"],
    "notes":             "<brief reasoning, uncertainty, or caveat>"
}

Examples of valid condition strings:
  "Tomato Late Blight", "Maize Northern Leaf Blight", "Potato Early Blight",
  "Healthy", "inconclusive"
"""

USER_PROMPT = (
    "Analyse this leaf / plant image and return the JSON diagnosis per the schema above."
)


# ── Public interface ───────────────────────────────────────────────────────────

def classify_image(
    image: Union[str, Path, bytes],
    *,
    api_key: str | None = None,
) -> dict:
    """
    Classify a plant/leaf image using Gemini Vision.

    Parameters
    ----------
    image:
        Either a filesystem path (str / Path) or raw image bytes.
    api_key:
        Gemini API key.  Falls back to the GEMINI_API_KEY environment variable.

    Returns
    -------
    dict with keys:
        condition, confidence, affected_area_pct, likely_causes,
        inconclusive, notes, raw_model_text, data_freshness
    """
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise EnvironmentError(
            "GEMINI_API_KEY is not set. "
            "Add it to your .env file or pass api_key= explicitly."
        )

    client = genai.Client(api_key=key)

    # ── Load image bytes ──────────────────────────────────────────────────────
    image_bytes, mime_type = _load_image(image)

    # ── Build message parts for the new SDK ──────────────────────────────────
    image_part = genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

    logger.debug(
        "Sending image (%d bytes, %s) to Gemini Vision ...", len(image_bytes), mime_type
    )
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=[USER_PROMPT, image_part],
        config=genai_types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
        ),
    )
    raw_text: str = response.text.strip()
    logger.debug("Raw Gemini response: %s", raw_text)

    # ── Parse model output ────────────────────────────────────────────────────
    parsed = _parse_response(raw_text)

    # ── Apply inconclusive threshold (architecture §4.2) ─────────────────────
    confidence: float = float(parsed.get("confidence", 0))
    inconclusive: bool = confidence < CONFIDENCE_THRESHOLD

    if inconclusive:
        parsed["condition"] = "inconclusive"

    # ── Build data_freshness envelope (architecture §7) ───────────────────────
    data_freshness = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "ttl_seconds": None,      # per-upload; never cached (Section 7)
        "is_stale": False,        # always fresh — per-upload, not cached
        "source": "gemini_vision",
    }

    return {
        "condition":         parsed.get("condition", "inconclusive"),
        "confidence":        confidence,
        "affected_area_pct": parsed.get("affected_area_pct"),
        "likely_causes":     parsed.get("likely_causes", []),
        "notes":             parsed.get("notes", ""),
        "inconclusive":      inconclusive,
        "raw_model_text":    raw_text,
        "data_freshness":    data_freshness,
    }


# ── Internal helpers ──────────────────────────────────────────────────────────

def _load_image(image: Union[str, Path, bytes]) -> tuple[bytes, str]:
    """
    Normalize *image* to (bytes, mime_type).

    Accepts:
    - bytes  → used directly; mime type inferred from magic bytes
    - str / Path → read from disk; mime type inferred from extension
    """
    if isinstance(image, (str, Path)):
        path = Path(image)
        if not path.is_file():
            raise FileNotFoundError(f"Image file not found: {path}")
        raw = path.read_bytes()
        mime = _mime_from_extension(path.suffix.lower())
    elif isinstance(image, bytes):
        raw = image
        mime = _mime_from_magic(raw)
    else:
        raise TypeError(
            f"image must be a file path (str/Path) or bytes, got {type(image).__name__}"
        )
    return raw, mime


def _mime_from_extension(ext: str) -> str:
    """Map a file extension to a MIME type supported by Gemini Vision."""
    mapping = {
        ".jpg":  "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png":  "image/png",
        ".webp": "image/webp",
        ".gif":  "image/gif",
    }
    mime = mapping.get(ext)
    if mime is None:
        raise ValueError(
            f"Unsupported image extension '{ext}'. "
            f"Supported: {list(mapping.keys())}"
        )
    return mime


def _mime_from_magic(data: bytes) -> str:
    """Infer MIME type from file magic bytes (no external library required)."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    # Default to JPEG — Gemini is lenient with MIME hints
    logger.warning(
        "Could not infer MIME type from magic bytes; defaulting to image/jpeg"
    )
    return "image/jpeg"


def _parse_response(raw_text: str) -> dict:
    """
    Extract the JSON object from the model's response.

    Handles cases where the model wraps the JSON in markdown code fences
    (e.g., ```json ... ```) despite instructions not to.
    """
    text = raw_text

    # Strip markdown fences if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if fence_match:
        text = fence_match.group(1)

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Last resort: find the first {...} blob in the response
        obj_match = re.search(r"\{[\s\S]+\}", text)
        if obj_match:
            try:
                parsed = json.loads(obj_match.group())
            except json.JSONDecodeError:
                logger.error(
                    "Could not parse JSON from Gemini response:\n%s", raw_text
                )
                return _fallback_inconclusive(
                    f"Model returned unparseable output: {raw_text[:200]}"
                )
        else:
            logger.error("No JSON object found in Gemini response:\n%s", raw_text)
            return _fallback_inconclusive(
                f"Model returned no JSON object: {raw_text[:200]}"
            )

    # Normalise numeric types
    if "confidence" in parsed:
        try:
            parsed["confidence"] = float(parsed["confidence"])
        except (TypeError, ValueError):
            parsed["confidence"] = 0.0

    if "affected_area_pct" in parsed and parsed["affected_area_pct"] is not None:
        try:
            parsed["affected_area_pct"] = float(parsed["affected_area_pct"])
        except (TypeError, ValueError):
            parsed["affected_area_pct"] = None

    if "likely_causes" not in parsed or not isinstance(parsed["likely_causes"], list):
        parsed["likely_causes"] = ["unknown"]

    return parsed


def _fallback_inconclusive(reason: str) -> dict:
    """Return a safe inconclusive result when JSON parsing completely fails."""
    return {
        "condition": "inconclusive",
        "confidence": 0.0,
        "affected_area_pct": None,
        "likely_causes": ["parse error — model output could not be interpreted"],
        "notes": reason,
    }
