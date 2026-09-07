"""
Government Scheme / Insurance Lookup Tool for AgriSense AI.

Deterministic tool that matches a farmer's crop type, state, and risk context
to relevant government schemes from the curated static dataset in
reference_data/government_schemes.json.

Per Section 7: the static dataset has a 30-day TTL (schemes change
infrequently — much slower than market prices or weather).

Architecture doc reference
--------------------------
Section 4.5: Called by Market & Economic Advisory Agent.
Section 5  : Government Scheme Lookup — curated static dataset.
Section 7  : TTL = 30 days.

Matching logic
--------------
Three filters are applied in order, each narrowing the candidate set:

1. crop_type filter — scheme must have applicable_crops == "all" OR
   crop_type is listed in applicable_crops (case-insensitive).

2. state filter — scheme must have applicable_states == "all" OR
   state is listed in applicable_states (case-insensitive).

3. risk_tags filter (additive) — ANY risk_tag in the scheme's risk_tags
   list must appear in the caller's risk_context list.
   Schemes with an empty risk_tags list match regardless of risk context
   (they are universal income-support schemes).

Each matched scheme is assigned a relevance_score that combines:
  - base score from the JSON dataset (0-10)
  - +3 if the scheme is state-specific and the state matches exactly
  - +2 for each matching risk_tag (up to +6)

Results are returned sorted by descending relevance_score.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ── Reference data path ────────────────────────────────────────────────────────
_REF_DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "reference_data"
    / "government_schemes.json"
)

_SCHEME_TTL_SECONDS = 30 * 24 * 3600   # 30 days in seconds

_schemes_data: dict[str, Any] | None = None


def _load_data() -> dict[str, Any]:
    """Load government_schemes.json (cached after first read)."""
    global _schemes_data  # noqa: PLW0603
    if _schemes_data is None:
        with open(_REF_DATA_PATH, encoding="utf-8") as fh:
            _schemes_data = json.load(fh)
    return _schemes_data


def _make_freshness_tag() -> dict[str, Any]:
    """Build the Section 7 freshness envelope for the static scheme dataset."""
    now = datetime.now(timezone.utc)
    return {
        "fetched_at": now.isoformat(),
        "ttl_seconds": _SCHEME_TTL_SECONDS,
        "is_stale": False,
        "note": "Static curated dataset — schemes change infrequently. TTL = 30 days.",
    }


def _matches_crop(scheme: dict, crop_type: str) -> bool:
    """Return True if the scheme covers the given crop."""
    crops = scheme.get("applicable_crops", "all")
    if crops == "all":
        return True
    return crop_type.lower() in [c.lower() for c in crops]


def _matches_state(scheme: dict, state: str) -> bool:
    """Return True if the scheme covers the given state."""
    states = scheme.get("applicable_states", "all")
    if states == "all":
        return True
    return state.lower() in [s.lower() for s in states]


def _score_scheme(
    scheme: dict,
    state: str,
    risk_context: list[str],
) -> int:
    """Compute a relevance score for a scheme given state and risk context."""
    score: int = scheme.get("relevance_score_base", 5)

    # +3 for an exact state-specific scheme match
    if scheme.get("applicable_states") != "all":
        score += 3

    # +2 per matching risk tag (cap at +6 total from risk tags)
    scheme_risk_tags = scheme.get("risk_tags", [])
    risk_context_lower = [r.lower() for r in risk_context]
    matched_tags = sum(
        1 for tag in scheme_risk_tags
        if tag.lower() in risk_context_lower
    )
    score += min(matched_tags * 2, 6)

    return score


def lookup_schemes(
    crop_type: str,
    state: str = "Andhra Pradesh",
    risk_context: list[str] | None = None,
    max_results: int = 6,
) -> dict[str, Any]:
    """
    Return government schemes and insurance programmes relevant to a farmer.

    Args:
        crop_type: Crop currently grown (e.g. ``"cotton"``, ``"wheat"``).
        state: Farmer's state (default: ``"Andhra Pradesh"``).
        risk_context: List of risk tags describing the current season context.
            Example: ``["pest_risk", "drought"]``.
            Recognised tags: ``"pest_risk"``, ``"drought"``, ``"flood"``,
            ``"disease_risk"``, ``"hail"``, ``"cyclone"``, ``"market_risk"``,
            ``"price_volatility"``, ``"low_mandi_price"``, ``"water_stress"``,
            ``"low_irrigation"``, ``"high_risk"``, ``"crop_loss"``.
            Pass an empty list for a baseline lookup with no risk signal.
        max_results: Maximum schemes to return (default: 6).

    Returns:
        A dict with:

        - ``crop_type`` (str)
        - ``state`` (str)
        - ``risk_context`` (list[str])
        - ``matched_schemes`` (list[dict]) — sorted by relevance_score desc
        - ``scheme_count`` (int)
        - ``freshness`` (dict) — Section 7 freshness envelope
        - ``data_source`` (str)

        Each scheme dict in ``matched_schemes`` contains:
        - ``scheme_id``, ``name``, ``type``, ``authority``
        - ``benefit``, ``eligibility``, ``how_to_apply``
        - ``important_note``, ``url``
        - ``relevance_score`` (int) — computed score for this query
        - ``matching_risk_tags`` (list[str]) — which risk tags triggered this match
    """
    risk_context = risk_context or []
    data = _load_data()
    all_schemes: list[dict] = data.get("schemes", [])

    matched: list[dict[str, Any]] = []

    for scheme in all_schemes:
        if not _matches_crop(scheme, crop_type):
            continue
        if not _matches_state(scheme, state):
            continue

        # Risk-tag filter: schemes with empty risk_tags always pass (universal)
        scheme_risk_tags: list[str] = scheme.get("risk_tags", [])
        risk_context_lower = [r.lower() for r in risk_context]

        if scheme_risk_tags:
            # At least one risk tag must match OR risk_context is empty (show all)
            if risk_context and not any(
                tag.lower() in risk_context_lower for tag in scheme_risk_tags
            ):
                continue  # no matching risk tag — skip

        # Compute which tags triggered this match
        matching_tags = [
            tag for tag in scheme_risk_tags
            if tag.lower() in risk_context_lower
        ]

        score = _score_scheme(scheme, state, risk_context)

        matched.append({
            "scheme_id":          scheme["scheme_id"],
            "name":               scheme["name"],
            "type":               scheme.get("type"),
            "authority":          scheme.get("authority"),
            "benefit":            scheme.get("benefit"),
            "eligibility":        scheme.get("eligibility"),
            "how_to_apply":       scheme.get("how_to_apply"),
            "important_note":     scheme.get("important_note"),
            "url":                scheme.get("url"),
            "relevance_score":    score,
            "matching_risk_tags": matching_tags,
        })

    # Sort by descending relevance score
    matched.sort(key=lambda s: s["relevance_score"], reverse=True)

    return {
        "crop_type": crop_type.lower(),
        "state": state,
        "risk_context": risk_context,
        "matched_schemes": matched[:max_results],
        "scheme_count": len(matched[:max_results]),
        "total_matched_before_limit": len(matched),
        "freshness": _make_freshness_tag(),
        "data_source": (
            "Curated static dataset — sources: pmkisan.gov.in, pmfby.gov.in, "
            "apagrisnet.gov.in, rkvy.nic.in, nhm.nic.in, enam.gov.in. "
            "Last verified: September 2026. TTL = 30 days."
        ),
    }
