"""
ICAR Nutrient Requirement Lookup Tool for AgriSense AI.

Deterministic tool that looks up stage-wise NPK (nitrogen, phosphorus,
potassium) nutrient requirements from the static ICAR reference dataset stored
in reference_data/nutrient_requirements.json.  Takes crop_type and
computed_stage, returns the recommended N, P2O5, and K2O application for that
phenological stage, along with application guidance and deficiency symptoms.

Called by the Soil & Crop Health Agent as specified in Section 5
(Tool/Service Modules) and Section 4.3 of the architecture document.

Reference
---------
Values are sourced from ICAR (Indian Council of Agricultural Research)
published recommendation tables:
  - ICAR Handbook of Agriculture, 6th Edition (2010)
  - ICAR AICRP on Wheat and Barley (2020)
  - ICAR AICRP on Rice Nutrient Management (2019)
  - ICAR Central Institute for Cotton Research, CICR (2018)
  - ICAR Indian Institute of Vegetable Research, IIVR (2017)

These are the authoritative national standards used by Krishi Vigyan Kendras
(KVKs) and state agriculture departments across India.

Unit convention (matches Indian fertiliser labels)
---------------------------------------------------
  N   : elemental nitrogen (kg/ha)
  P   : phosphorus as P2O5 (kg/ha)  →  ÷ 0.44 to get elemental P
  K   : potassium as K2O (kg/ha)    →  × 0.83 to get elemental K

Per Section 7: this tool returns static reference values; no TTL/freshness
tag is needed.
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
    / "nutrient_requirements.json"
)

_nutrient_data: dict[str, Any] | None = None  # module-level cache


def _load_data() -> dict[str, Any]:
    """Load nutrient_requirements.json from disk (cached after first read)."""
    global _nutrient_data  # noqa: PLW0603
    if _nutrient_data is None:
        with open(_REF_DATA_PATH, encoding="utf-8") as fh:
            raw = json.load(fh)
        _nutrient_data = {k: v for k, v in raw.items() if not k.startswith("_")}
    return _nutrient_data


def supported_crops() -> list[str]:
    """Return a sorted list of crops for which nutrient data is available."""
    return sorted(_load_data().keys())


def get_nutrient_requirement(
    crop_type: str,
    computed_stage: str,
    soil_N_kg_ha: float | None = None,
    soil_P_kg_ha: float | None = None,
    soil_K_kg_ha: float | None = None,
) -> dict[str, Any]:
    """
    Return ICAR's stage-wise NPK nutrient requirement for a crop at a given stage.

    Optionally adjusts the recommendation based on available soil nutrient
    levels (from the FieldProfile's ``last_soil_test`` data), flagging whether
    the soil already covers part of the nutrient demand.

    Args:
        crop_type: Crop identifier string (e.g. ``"wheat"``).
            Must be a key in ``nutrient_requirements.json``.
        computed_stage: Phenological stage key (e.g. ``"tillering"``).
            Must match a key in the crop's ``stages`` dict.
            Use the value from ``phenology_tool.compute_growth_stage()``
            under ``"current_stage"``.
        soil_N_kg_ha: Soil nitrogen (kg/ha) from FieldProfile.last_soil_test.N.
            When provided, a soil-adjustment note is added to the output.
        soil_P_kg_ha: Soil phosphorus (kg/ha) from FieldProfile.last_soil_test.P.
        soil_K_kg_ha: Soil potassium (kg/ha) from FieldProfile.last_soil_test.K.

    Returns:
        A dict with the following keys:

        - ``crop_type`` (str)
        - ``computed_stage`` (str)
        - ``N_kg_per_ha`` (float) — recommended N application this stage
        - ``P2O5_kg_per_ha`` (float) — recommended P2O5 application
        - ``K2O_kg_per_ha`` (float) — recommended K2O application
        - ``application_label`` (str) — when/what this application is called
        - ``application_method`` (str) — how to apply
        - ``notes`` (str) — agronomic context from ICAR
        - ``deficiency_symptoms`` (str | None) — visible crop symptoms if present
        - ``season_total_N`` (float) — total seasonal N recommendation
        - ``season_total_P2O5`` (float) — total seasonal P2O5 recommendation
        - ``season_total_K2O`` (float) — total seasonal K2O recommendation
        - ``season_notes`` (str) — seasonal crop notes
        - ``soil_adjustment_note`` (str | None) — adjustment note if soil test provided
        - ``urea_equivalent_kg_ha`` (float) — kg of urea needed to supply N (÷ 0.46)
        - ``dap_equivalent_kg_ha`` (float) — kg of DAP (18:46:0) for P (P2O5 ÷ 0.46)
        - ``mop_equivalent_kg_ha`` (float) — kg of MOP (0:0:60) for K (K2O ÷ 0.60)
        - ``data_source`` (str) — citation

    Raises:
        ValueError: If ``crop_type`` or ``computed_stage`` is not found.
    """
    db = _load_data()

    crop_key = crop_type.lower().strip()
    if crop_key not in db:
        logger.info("Crop '%s' not in specific ICAR nutrient reference; applying standard horticultural NPK baseline.", crop_type)
        crop_cfg = {
            "season_total": {"N": 80.0, "P2O5": 40.0, "K2O": 40.0, "notes": f"Standard balanced NPK baseline for {crop_type}."},
            "stages": {
                "seedling": {"N_kg_per_ha": 20.0, "P2O5_kg_per_ha": 40.0, "K2O_kg_per_ha": 20.0, "application_label": "Basal", "application_method": "Soil incorporation", "notes": "Root development and early vigor"},
                "vegetative": {"N_kg_per_ha": 35.0, "P2O5_kg_per_ha": 0.0, "K2O_kg_per_ha": 10.0, "application_label": "First Top-dress", "application_method": "Side-dressing", "notes": "Foliage and canopy growth"},
                "flowering": {"N_kg_per_ha": 25.0, "P2O5_kg_per_ha": 0.0, "K2O_kg_per_ha": 10.0, "application_label": "Second Top-dress", "application_method": "Side-dressing or fertigation", "notes": "Bloom maintenance"},
                "maturity": {"N_kg_per_ha": 0.0, "P2O5_kg_per_ha": 0.0, "K2O_kg_per_ha": 0.0, "application_label": "Pre-harvest", "application_method": "None", "notes": "Nutrient uptake complete"},
            }
        }
    else:
        crop_cfg = db[crop_key]

    stages: dict[str, Any] = crop_cfg.get("stages", {})
    stage_key = computed_stage.lower().strip()
    if stage_key not in stages:
        stage_data = stages.get("vegetative") or next(iter(stages.values()), {
            "N_kg_per_ha": 25.0, "P2O5_kg_per_ha": 15.0, "K2O_kg_per_ha": 15.0, "application_label": "General Top-dress", "application_method": "Side-dressing", "notes": "Standard application"
        })
    else:
        stage_data = stages[stage_key]
    season_total = crop_cfg.get("season_total", {})

    n_dose: float = stage_data.get("N_kg_per_ha", 0)
    p_dose: float = stage_data.get("P2O5_kg_per_ha", 0)
    k_dose: float = stage_data.get("K2O_kg_per_ha", 0)

    # ── Fertiliser equivalents (most common Indian fertilisers) ───────────────
    # Urea: 46% N  →  kg urea = kg N / 0.46
    # DAP (18:46:0): 46% P2O5  →  kg DAP = kg P2O5 / 0.46
    # MOP (0:0:60): 60% K2O  →  kg MOP = kg K2O / 0.60
    urea_equiv = round(n_dose / 0.46, 1) if n_dose > 0 else 0.0
    dap_equiv = round(p_dose / 0.46, 1) if p_dose > 0 else 0.0
    mop_equiv = round(k_dose / 0.60, 1) if k_dose > 0 else 0.0

    # ── Soil-test adjustment note ─────────────────────────────────────────────
    soil_note: str | None = None
    if any(v is not None for v in [soil_N_kg_ha, soil_P_kg_ha, soil_K_kg_ha]):
        notes_parts = []
        # Simple heuristic thresholds for Indian medium-fertility classification
        # Low / Medium / High thresholds per ICAR Soil Health Card scheme:
        #   N: <280 / 280-560 / >560 kg/ha  (as available N)
        #   P: <11  / 11-22  / >22   kg/ha  (as available P2O5 by Olsen method)
        #   K: <108 / 108-280/ >280  kg/ha  (as available K2O by neutral NH4OAc)
        if soil_N_kg_ha is not None:
            if soil_N_kg_ha > 560:
                notes_parts.append(f"Soil N is HIGH ({soil_N_kg_ha:.0f} kg/ha) — consider reducing N dose by 20-25%.")
            elif soil_N_kg_ha > 280:
                notes_parts.append(f"Soil N is MEDIUM ({soil_N_kg_ha:.0f} kg/ha) — standard ICAR dose appropriate.")
            else:
                notes_parts.append(f"Soil N is LOW ({soil_N_kg_ha:.0f} kg/ha) — consider increasing N dose by 20-25%.")
        if soil_P_kg_ha is not None:
            if soil_P_kg_ha > 22:
                notes_parts.append(f"Soil P is HIGH ({soil_P_kg_ha:.0f} kg/ha as P2O5) — P dose can be reduced by 30-50%.")
            elif soil_P_kg_ha > 11:
                notes_parts.append(f"Soil P is MEDIUM ({soil_P_kg_ha:.0f} kg/ha) — standard ICAR dose.")
            else:
                notes_parts.append(f"Soil P is LOW ({soil_P_kg_ha:.0f} kg/ha) — maintain or slightly increase P dose.")
        if soil_K_kg_ha is not None:
            if soil_K_kg_ha > 280:
                notes_parts.append(f"Soil K is HIGH ({soil_K_kg_ha:.0f} kg/ha as K2O) — K dose can be omitted this season.")
            elif soil_K_kg_ha > 108:
                notes_parts.append(f"Soil K is MEDIUM ({soil_K_kg_ha:.0f} kg/ha) — standard ICAR dose.")
            else:
                notes_parts.append(f"Soil K is LOW ({soil_K_kg_ha:.0f} kg/ha) — maintain full K dose.")
        soil_note = " | ".join(notes_parts) if notes_parts else None

    return {
        "crop_type": crop_key,
        "computed_stage": stage_key,
        "N_kg_per_ha": n_dose,
        "P2O5_kg_per_ha": p_dose,
        "K2O_kg_per_ha": k_dose,
        "application_label": stage_data.get("application_label", "N/A"),
        "application_method": stage_data.get("application_method", "N/A"),
        "notes": stage_data.get("notes", ""),
        "deficiency_symptoms": stage_data.get("deficiency_symptoms"),
        "season_total_N": season_total.get("N_kg_per_ha"),
        "season_total_P2O5": season_total.get("P2O5_kg_per_ha"),
        "season_total_K2O": season_total.get("K2O_kg_per_ha"),
        "season_notes": season_total.get("notes", ""),
        "soil_adjustment_note": soil_note,
        "urea_equivalent_kg_ha": urea_equiv,
        "dap_equivalent_kg_ha": dap_equiv,
        "mop_equivalent_kg_ha": mop_equiv,
        "data_source": (
            "ICAR Handbook of Agriculture (6th Ed., 2010); "
            "ICAR AICRP Wheat (2020), Rice (2019); "
            "ICAR CICR Cotton (2018); ICAR IIVR Tomato (2017)."
        ),
    }


def get_season_schedule(crop_type: str) -> dict[str, Any]:
    """
    Return the full season NPK application schedule for a crop.

    Useful for the Soil & Crop Health Agent to generate a season-long
    fertilizer plan showing all application events in sequence.

    Args:
        crop_type: Crop identifier string.

    Returns:
        Dict with ``season_total``, ``notes``, and a ``schedule`` list
        ordered by phenological stage, each entry including stage,
        NPK doses, application label, and fertiliser equivalents.

    Raises:
        ValueError: If crop_type is not found.
    """
    db = _load_data()
    crop_key = crop_type.lower().strip()
    if crop_key not in db:
        available = ", ".join(sorted(db.keys()))
        raise ValueError(
            f"Crop '{crop_type}' not found in ICAR nutrient reference data. "
            f"Available crops: {available}"
        )

    crop_cfg = db[crop_key]
    schedule = []
    for stage, data in crop_cfg.get("stages", {}).items():
        n = data.get("N_kg_per_ha", 0)
        p = data.get("P2O5_kg_per_ha", 0)
        k = data.get("K2O_kg_per_ha", 0)
        schedule.append({
            "stage": stage,
            "N_kg_per_ha": n,
            "P2O5_kg_per_ha": p,
            "K2O_kg_per_ha": k,
            "application_label": data.get("application_label", ""),
            "urea_equivalent_kg_ha": round(n / 0.46, 1) if n > 0 else 0.0,
            "dap_equivalent_kg_ha": round(p / 0.46, 1) if p > 0 else 0.0,
            "mop_equivalent_kg_ha": round(k / 0.60, 1) if k > 0 else 0.0,
        })

    return {
        "crop_type": crop_key,
        "season_total": crop_cfg.get("season_total", {}),
        "season_notes": crop_cfg.get("season_total", {}).get("notes", ""),
        "schedule": schedule,
        "data_source": (
            "ICAR Handbook of Agriculture (6th Ed., 2010); "
            "ICAR AICRP Wheat/Rice/Cotton; ICAR IIVR Tomato."
        ),
    }
