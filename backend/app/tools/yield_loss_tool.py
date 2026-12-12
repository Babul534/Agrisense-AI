"""
Yield-Loss Lookup Tool for AgriSense AI.

Deterministic tool that estimates yield loss percentage for a given disease,
crop growth stage, and severity level, using the static published lookup tables
in reference_data/yield_loss_tables.json.

ALL VALUES ARE ESTIMATES from peer-reviewed agronomic literature.
They must NOT be presented to farmers as guaranteed predictions.
The tool tags every output with an explicit estimate_disclaimer.

Architecture doc reference
--------------------------
Section 5  : Tool/Service Modules — Yield-Loss Lookup
Section 4.4: Called by Risk & Yield Impact Agent
Section 12 : "Stated as estimates" — enforced via estimate_disclaimer field

Sources (see yield_loss_tables.json _metadata for full citations)
-----------------------------------------------------------------
- Savary S. et al. (2019). Nature Ecology & Evolution 3:430-439.
- Oerke E.C. (2006). Journal of Agricultural Science 144:31-43.
- Fry W.E. (1977). Phytopathology 67:415-420. [Late blight]
- CABI Crop Protection Compendium. [Multiple diseases]
- ICAR crop loss appraisal reports (2015-2022).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_REF_DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "reference_data"
    / "yield_loss_tables.json"
)

_ESTIMATE_DISCLAIMER = (
    "ESTIMATE ONLY — values derived from published field trials under conditions "
    "that may differ from this farm. Actual losses vary with cultivar susceptibility, "
    "management, local pathotype, and microclimate. Do NOT present to farmer as a "
    "guaranteed loss figure."
)

_yield_loss_data: dict[str, Any] | None = None


def _load_data() -> dict[str, Any]:
    global _yield_loss_data  # noqa: PLW0603
    if _yield_loss_data is None:
        with open(_REF_DATA_PATH, encoding="utf-8") as fh:
            raw = json.load(fh)
        _yield_loss_data = {k: v for k, v in raw.items() if not k.startswith("_")}
    return _yield_loss_data


def supported_diseases() -> list[str]:
    """Return sorted list of diseases for which loss tables exist."""
    return sorted(_load_data().keys())


def get_yield_loss_estimate(
    disease_type: str,
    crop_stage: str,
    severity: str,
    risk_score: float | None = None,
) -> dict[str, Any]:
    """
    Estimate yield loss for a given disease, growth stage, and severity.

    The raw range from the table (e.g. [20, 60]) is multiplied by the
    severity multiplier to scale the loss to the specific severity level.
    If ``risk_score`` (0.0 - 1.0 from risk_model_tool) is provided, the loss
    is further scaled by the risk probability, allowing 0.0% expected loss
    for zero-risk conditions. A point estimate (midpoint of the scaled range)
    is also provided for agent reasoning.

    Args:
        disease_type: Disease key in yield_loss_tables.json.
            Use ``supported_diseases()`` for valid options.
            e.g. ``"late_blight"``, ``"wheat_rust"``, ``"rice_blast"``,
            ``"cotton_bollworm"``, ``"generic_fungal"``.
        crop_stage: Growth stage key matching the disease's stages dict.
            Must match the stage keys used in ``gdd_base_temps.json`` and
            ``crop_water_requirements.json`` for the crop.
            e.g. ``"flowering"``, ``"flowering_anthesis"``, ``"grain_fill_early"``.
        severity: One of ``"trace"``, ``"low"``, ``"moderate"``, ``"high"``,
            ``"severe"``, or ``"none"``. Matches ``risk_level`` output from risk_model_tool.
        risk_score: Optional continuous risk score (0.0 to 1.0) from risk_model_tool.
            When provided, modulates expected yield loss by pathogen risk probability.

    Returns:
        {
            "disease_type":         str,
            "crop_stage":           str,
            "severity":             str,
            "risk_score":           float | None,
            "raw_range_pct":        [float, float]  — base range from literature
            "severity_multiplier":  float — base multiplier for this severity
            "effective_multiplier": float — combined multiplier (severity × risk_score)
            "yield_loss_min_pct":   float — lower bound of scaled estimate
            "yield_loss_max_pct":   float — upper bound of scaled estimate
            "yield_loss_point_pct": float — midpoint (for agent reasoning)
            "confidence":           str   — "high" | "medium" | "low"
            "notes":                str   — agronomic context
            "pathogen":             str   — causative organism
            "primary_hosts":        list[str]
            "severity_definition":  str   — what this severity level means
            "economic_impact":      str   — "negligible"/"low"/"medium"/"high"/"critical"
            "estimate_disclaimer":  str   — mandatory disclaimer per Section 12
            "data_source":          str   — citation
        }

    Raises:
        ValueError: If disease_type or severity is not found.
        KeyError: If crop_stage is not found for the disease.
    """
    db = _load_data()

    disease_key = disease_type.lower().strip()
    disease_specific_model_available = True
    model_limitation = None

    if disease_key not in db:
        logger.info(
            "Disease '%s' not found in yield_loss_tables. Falling back to generic_fungal.",
            disease_type,
        )
        disease_specific_model_available = False
        model_limitation = (
            f"No pathogen-specific stage-loss reference table exists for '{disease_type}' in agronomic database; "
            f"evaluated using generic fungal disease baseline (Agrios 2005 / Oerke 2006)."
        )
        disease_cfg = db["generic_fungal"]
    else:
        disease_cfg = db[disease_key]
    stages: dict[str, Any] = disease_cfg.get("stages", {})
    severity_multipliers: dict[str, float] = disease_cfg.get("severity_multipliers", {})

    severity_key = severity.lower().strip()
    valid_severities = list(severity_multipliers.keys()) + ["none", "zero"]
    if severity_key not in valid_severities:
        raise ValueError(
            f"Severity '{severity}' not recognised. "
            f"Valid values: {', '.join(valid_severities)}"
        )

    # ── Stage lookup — try exact match first, then closest fallback ──────────
    stage_key = crop_stage.lower().strip()
    if stage_key not in stages:
        # Try to find the closest stage by name (e.g. "flowering" matches
        # "flowering_anthesis" or "heading_flowering")
        candidates = [s for s in stages if stage_key in s or s in stage_key]
        if candidates:
            stage_key = candidates[0]
            logger.info(
                "Stage '%s' not found for '%s'; using closest match '%s'.",
                crop_stage, disease_type, stage_key,
            )
        else:
            # Fall back to generic_fungal if the disease has no stage match
            available_stages = ", ".join(sorted(stages.keys()))
            raise KeyError(
                f"Stage '{crop_stage}' not found for disease '{disease_type}'. "
                f"Available stages: {available_stages}"
            )

    stage_data = stages[stage_key]
    raw_range: list[float] = stage_data["yield_loss_pct"]
    base_multiplier: float = 0.0 if severity_key in ["none", "zero"] else severity_multipliers[severity_key]

    # If risk_score is provided, scale by risk probability
    if risk_score is not None:
        clamped_risk = max(0.0, min(float(risk_score), 1.0))
        effective_multiplier = round(base_multiplier * clamped_risk, 4)
    else:
        effective_multiplier = base_multiplier

    # Scale raw range by effective multiplier
    loss_min = round(raw_range[0] * effective_multiplier, 1)
    loss_max = round(raw_range[1] * effective_multiplier, 1)
    loss_point = round((loss_min + loss_max) / 2, 1)

    # Economic impact label (for agent decision-making)
    if loss_point < 1:
        economic_impact = "negligible"
    elif loss_point < 15:
        economic_impact = "low"
    elif loss_point < 30:
        economic_impact = "medium"
    elif loss_point < 55:
        economic_impact = "high"
    else:
        economic_impact = "critical"

    # Severity definition from metadata
    severity_definitions: dict = {}
    raw_meta = {}
    with open(_REF_DATA_PATH, encoding="utf-8") as fh:
        raw_meta = json.load(fh)
    severity_definitions = raw_meta.get("_metadata", {}).get("severity_definitions", {})
    severity_def = severity_definitions.get(severity_key, "No disease symptoms present." if severity_key in ["none", "zero"] else "")

    return {
        "disease_type":                     disease_type,
        "disease_queried":                  disease_type,
        "disease_specific_model_available": disease_specific_model_available,
        "model_limitation":                 model_limitation,
        "crop_stage":                       stage_key,
        "severity":             severity_key,
        "risk_score":           risk_score,
        "raw_range_pct":        raw_range,
        "severity_multiplier":  base_multiplier,
        "effective_multiplier": effective_multiplier,
        "yield_loss_min_pct":   loss_min,
        "yield_loss_max_pct":   loss_max,
        "yield_loss_point_pct": loss_point,
        "confidence":           stage_data.get("confidence", "medium"),
        "notes":                stage_data.get("notes", ""),
        "pathogen":             disease_cfg.get("pathogen", ""),
        "primary_hosts":        disease_cfg.get("primary_hosts", []),
        "severity_definition":  severity_def,
        "economic_impact":      economic_impact,
        "estimate_disclaimer":  _ESTIMATE_DISCLAIMER,
        "data_source": (
            "Yield-loss estimates from: Savary et al. (2019) Nature Ecology & "
            "Evolution 3:430-439; Oerke E.C. (2006) J. Agricultural Science "
            "144:31-43; Fry (1977) Phytopathology 67:415-420; CABI Crop "
            "Protection Compendium; ICAR crop loss appraisal reports (2015-2022)."
        ),
    }


def get_economic_loss_estimate(
    disease_type: str,
    crop_stage: str,
    severity: str,
    yield_kg_per_ha: float,
    price_rs_per_kg: float,
    risk_score: float | None = None,
) -> dict[str, Any]:
    """
    Extend yield-loss estimate with monetary value for farmer communication.

    Combines the yield-loss percentage estimate with the farmer's actual yield
    and current mandi price (from agmarknet_tool) to compute an indicative
    economic loss in Rupees per hectare.

    Args:
        disease_type: See ``get_yield_loss_estimate()``.
        crop_stage:   See ``get_yield_loss_estimate()``.
        severity:     See ``get_yield_loss_estimate()``.
        yield_kg_per_ha: Expected healthy yield (kg/ha). From FieldProfile or
            district average.
        price_rs_per_kg: Current mandi price (Rs/kg). Convert from
            agmarknet_tool output (Rs/quintal ÷ 100).
        risk_score:   Optional risk score (0.0 to 1.0) from risk_model_tool.

    Returns:
        The same dict as ``get_yield_loss_estimate()`` plus:
        - ``yield_kg_per_ha``       — input
        - ``price_rs_per_kg``       — input
        - ``loss_kg_min_per_ha``    — lower bound kg loss per ha
        - ``loss_kg_max_per_ha``    — upper bound kg loss per ha
        - ``loss_rs_min_per_ha``    — lower bound monetary loss (Rs/ha)
        - ``loss_rs_max_per_ha``    — upper bound monetary loss (Rs/ha)
        - ``loss_rs_point_per_ha``  — midpoint monetary loss (Rs/ha)
        - ``economic_urgency``      — "immediate" | "high" | "medium" | "low"
    """
    base = get_yield_loss_estimate(disease_type, crop_stage, severity, risk_score=risk_score)

    loss_kg_min = round(yield_kg_per_ha * base["yield_loss_min_pct"] / 100, 1)
    loss_kg_max = round(yield_kg_per_ha * base["yield_loss_max_pct"] / 100, 1)
    loss_kg_pt  = round(yield_kg_per_ha * base["yield_loss_point_pct"] / 100, 1)

    loss_rs_min = round(loss_kg_min * price_rs_per_kg, 0)
    loss_rs_max = round(loss_kg_max * price_rs_per_kg, 0)
    loss_rs_pt  = round(loss_kg_pt  * price_rs_per_kg, 0)

    if loss_rs_pt > 50_000:
        urgency = "immediate"
    elif loss_rs_pt > 20_000:
        urgency = "high"
    elif loss_rs_pt > 5_000:
        urgency = "medium"
    else:
        urgency = "low"

    base.update({
        "yield_kg_per_ha":      yield_kg_per_ha,
        "price_rs_per_kg":      price_rs_per_kg,
        "loss_kg_min_per_ha":   loss_kg_min,
        "loss_kg_max_per_ha":   loss_kg_max,
        "loss_rs_min_per_ha":   loss_rs_min,
        "loss_rs_max_per_ha":   loss_rs_max,
        "loss_rs_point_per_ha": loss_rs_pt,
        "economic_urgency":     urgency,
    })
    return base
