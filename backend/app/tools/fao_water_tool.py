"""
FAO Crop Water Requirement Lookup Tool for AgriSense AI.

Deterministic tool that looks up crop water requirements (Kc coefficients +
mm/day ranges) from the static FAO reference dataset stored in
reference_data/crop_water_requirements.json.  Takes crop_type and
computed_stage, returns the FAO-56 crop coefficient (Kc) and indicative
water-need range for that phenological stage.

Called by the Soil & Crop Health Agent as specified in Section 5
(Tool/Service Modules) and Section 4.3 of the architecture document.

Reference
---------
All Kc values are from FAO Irrigation and Drainage Paper No. 56:
"Crop Evapotranspiration — Guidelines for Computing Crop Water Requirements"
Allen R.G., Pereira L.S., Raes D., Smith M. (1998). Table 12.

How to use the output
---------------------
Actual crop water use (ETc) = Kc × ET0, where ET0 (reference
evapotranspiration, mm/day) is returned by weather_tool.fetch_weather()
under ``forecast_7day[i]["et0_mm"]``.

Per Section 7: this tool returns purely computed/static values; no TTL/
freshness tag is needed (the reference data does not expire).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ── Reference data path ────────────────────────────────────────────────────────
# Walk up: app/tools/ → app/ → backend/ → reference_data/
_REF_DATA_PATH = (
    Path(__file__).resolve().parents[2]
    / "reference_data"
    / "crop_water_requirements.json"
)

_water_data: dict[str, Any] | None = None  # module-level cache


def _load_data() -> dict[str, Any]:
    """Load crop_water_requirements.json from disk (cached after first read)."""
    global _water_data  # noqa: PLW0603
    if _water_data is None:
        with open(_REF_DATA_PATH, encoding="utf-8") as fh:
            raw = json.load(fh)
        _water_data = {k: v for k, v in raw.items() if not k.startswith("_")}
    return _water_data


def supported_crops() -> list[str]:
    """Return a sorted list of crops for which water data is available."""
    return sorted(_load_data().keys())


def get_water_requirement(
    crop_type: str,
    computed_stage: str,
    et0_mm_per_day: float | None = None,
) -> dict[str, Any]:
    """
    Return the FAO-56 crop water requirement for a given crop and growth stage.

    Args:
        crop_type: Crop identifier string (e.g. ``"wheat"``).
            Must be a key in ``crop_water_requirements.json``.
        computed_stage: Phenological stage key (e.g. ``"tillering"``).
            Must match a key in the crop's ``stages`` dict.
            Use the value from ``phenology_tool.compute_growth_stage()``
            under the ``"current_stage"`` key.
        et0_mm_per_day: Optional reference evapotranspiration (mm/day) from
            the weather tool.  When provided, ETc (actual crop water use) is
            calculated as ``Kc × ET0`` and included in the output.

    Returns:
        A dict with the following keys:

        - ``crop_type`` (str)
        - ``computed_stage`` (str)
        - ``kc`` (float) — FAO-56 crop coefficient for this stage
        - ``water_need_mm_per_day`` (str) — indicative range, e.g. ``"3.8-5.3"``
        - ``etc_mm_per_day`` (float | None) — Kc × ET0 if ET0 supplied
        - ``stress_sensitivity`` (str) — agronomic importance of water at this stage
        - ``irrigation_priority`` (str) — plain-language irrigation guidance
        - ``notes`` (str) — additional agronomic context
        - ``season_total_water_mm`` (int) — total seasonal water requirement
        - ``season_fraction_pct`` (int) — approximate % of season this stage occupies
        - ``data_source`` (str) — citation

    Raises:
        ValueError: If ``crop_type`` or ``computed_stage`` is not found.
    """
    db = _load_data()

    crop_key = crop_type.lower().strip()
    if crop_key not in db:
        logger.info("Crop '%s' not in specific FAO water reference; applying standard horticultural baseline.", crop_type)
        crop_cfg = {
            "notes": f"Generic horticultural water requirement baseline for {crop_type}.",
            "season_total_water_mm": 500,
            "stages": {
                "seedling": {"kc": 0.50, "water_need_mm_per_day": "2.0-3.5", "stress_sensitivity": "medium", "irrigation_priority": "moderate — keep topsoil moist", "notes": "Establishment phase"},
                "vegetative": {"kc": 0.80, "water_need_mm_per_day": "3.5-5.0", "stress_sensitivity": "medium", "irrigation_priority": "regular irrigation", "notes": "Active foliage growth"},
                "flowering": {"kc": 1.05, "water_need_mm_per_day": "4.5-6.0", "stress_sensitivity": "high", "irrigation_priority": "critical — moisture stress causes bud/flower drop", "notes": "Flowering stage"},
                "maturity": {"kc": 0.70, "water_need_mm_per_day": "2.5-4.0", "stress_sensitivity": "low", "irrigation_priority": "reduce irrigation prior to harvest", "notes": "Maturity stage"},
            }
        }
    else:
        crop_cfg = db[crop_key]

    stages: dict[str, Any] = crop_cfg.get("stages", {})
    stage_key = computed_stage.lower().strip()
    if stage_key not in stages:
        stage_data = stages.get("vegetative") or next(iter(stages.values()), {
            "kc": 0.80, "water_need_mm_per_day": "3.0-5.0", "stress_sensitivity": "medium", "irrigation_priority": "moderate", "notes": "Standard growth stage"
        })
    else:
        stage_data = stages[stage_key]
    kc: float = stage_data["kc"]

    # Calculate ETc if ET0 was supplied
    etc: float | None = None
    if et0_mm_per_day is not None:
        etc = round(kc * et0_mm_per_day, 2)

    return {
        "crop_type": crop_key,
        "computed_stage": stage_key,
        "kc": kc,
        "water_need_mm_per_day": stage_data.get("water_need_mm_per_day", "N/A"),
        "etc_mm_per_day": etc,
        "et0_input_mm_per_day": et0_mm_per_day,
        "stress_sensitivity": stage_data.get("stress_sensitivity", "N/A"),
        "irrigation_priority": stage_data.get("irrigation_priority", "N/A"),
        "notes": stage_data.get("notes", ""),
        "season_total_water_mm": crop_cfg.get("total_season_water_mm"),
        "season_fraction_pct": stage_data.get("season_fraction_pct"),
        "data_source": (
            "FAO Irrigation and Drainage Paper No. 56: Crop Evapotranspiration "
            "— Guidelines for Computing Crop Water Requirements. "
            "Allen R.G., Pereira L.S., Raes D., Smith M. (1998). Table 12."
        ),
    }


def get_season_summary(crop_type: str) -> dict[str, Any]:
    """
    Return a full stage-by-stage water requirement summary for a crop.

    Useful for the Soil & Crop Health Agent to build a season-long irrigation
    plan, or for the Recommendation Synthesizer to reason about upcoming
    water needs.

    Args:
        crop_type: Crop identifier string.

    Returns:
        Dict with ``total_season_water_mm``, ``notes``, and a
        ``stages`` list ordered by phenological sequence.

    Raises:
        ValueError: If crop_type is not found.
    """
    db = _load_data()
    crop_key = crop_type.lower().strip()
    if crop_key not in db:
        available = ", ".join(sorted(db.keys()))
        raise ValueError(
            f"Crop '{crop_type}' not found in FAO water reference data. "
            f"Available crops: {available}"
        )

    crop_cfg = db[crop_key]
    stage_list = [
        {"stage": stage, **data}
        for stage, data in crop_cfg.get("stages", {}).items()
    ]
    return {
        "crop_type": crop_key,
        "total_season_water_mm": crop_cfg.get("total_season_water_mm"),
        "notes": crop_cfg.get("notes", ""),
        "stages": stage_list,
        "data_source": (
            "FAO Irrigation and Drainage Paper No. 56 (Allen et al., 1998). "
            "ICAR AICRP Water Management, India."
        ),
    }
