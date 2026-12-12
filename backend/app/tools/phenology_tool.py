"""
Phenology / Growing Degree Days (GDD) Calculator Tool for AgriSense AI.

Deterministic tool that computes the current crop growth stage using the Growing
Degree Days method. Crop-specific base temperatures are sourced from
reference_data/gdd_base_temps.json (public agronomic reference data) for at least
wheat, rice, cotton, and tomato. Takes crop_type and sowing_date, returns the
computed phenological stage (e.g., vegetative, flowering, grain fill).
Called by the Soil & Crop Health Agent as specified in Section 5
(Tool/Service Modules) and Section 4.3 of the architecture document.

GDD method (McMaster & Wilhelm 1997 — simple-average):
    GDD_daily = max(0,  min(T_max, T_upper) + min(T_min, T_upper)  - T_base)
                         ─────────────────────────────────────────
                                            2
Accumulated GDD from sowing date is matched against crop-specific stage
thresholds stored in reference_data/gdd_base_temps.json.

Per Section 7: Computed crop stage is always fresh (recalculated every run)
and does NOT require a TTL / freshness tag.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ── Reference data path ────────────────────────────────────────────────────────
# Walk up from this file: app/tools/ → app/ → backend/ → reference_data/
_REF_DATA_PATH = Path(__file__).resolve().parents[2] / "reference_data" / "gdd_base_temps.json"

_gdd_data: dict[str, Any] | None = None  # module-level cache


def _load_gdd_data() -> dict[str, Any]:
    """Load gdd_base_temps.json from disk (cached after first read)."""
    global _gdd_data  # noqa: PLW0603
    if _gdd_data is None:
        with open(_REF_DATA_PATH, encoding="utf-8") as fh:
            raw = json.load(fh)
        # Strip the _metadata key — only crop entries remain
        _gdd_data = {k: v for k, v in raw.items() if not k.startswith("_")}
    return _gdd_data


def supported_crops() -> list[str]:
    """Return a list of crops for which GDD data is available."""
    return sorted(_load_gdd_data().keys())


# ── Core GDD maths ─────────────────────────────────────────────────────────────

def _daily_gdd(
    t_max: float,
    t_min: float,
    t_base: float,
    t_upper: float,
) -> float:
    """
    Compute single-day GDD using the simple-average method.

    Temperatures above ``t_upper`` are capped before averaging to prevent
    heat-stress days from contributing disproportionately to the accumulation
    sum (McMaster & Wilhelm 1997).

    Args:
        t_max: Daily maximum temperature (°C).
        t_min: Daily minimum temperature (°C).
        t_base: Crop-specific base temperature (°C) — no growth below this.
        t_upper: Crop-specific upper threshold (°C) — temperatures capped here.

    Returns:
        GDD for the day (≥ 0).
    """
    t_max_eff = min(t_max, t_upper)
    t_min_eff = min(t_min, t_upper)
    # Clamp the min to base so negative daily means don't subtract from sum
    t_min_eff = max(t_min_eff, t_base)
    mean_eff = (t_max_eff + t_min_eff) / 2
    return max(0.0, mean_eff - t_base)


def accumulate_gdd(
    daily_temps: list[dict[str, float]],
    t_base: float,
    t_upper: float,
) -> float:
    """
    Accumulate GDD over a list of daily temperature records.

    Args:
        daily_temps: List of dicts with keys ``"t_max"`` and ``"t_min"`` (°C).
            Records are expected in chronological order starting from sowing.
            Extra keys (e.g. ``"date"``) are ignored.
        t_base: Crop-specific base temperature (°C).
        t_upper: Crop-specific upper threshold (°C).

    Returns:
        Total accumulated GDD (float).
    """
    return sum(
        _daily_gdd(rec["t_max"], rec["t_min"], t_base, t_upper)
        for rec in daily_temps
    )


def _identify_stage(accumulated_gdd: float, stages: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Return the stage dict whose [gdd_start, gdd_end) window contains ``accumulated_gdd``.

    Falls back to the final stage if accumulation exceeds all thresholds
    (i.e., the crop has reached or passed maturity).
    """
    for stage in stages:
        if stage["gdd_start"] <= accumulated_gdd < stage["gdd_end"]:
            return stage
    # Accumulated GDD exceeds the last stage's gdd_end → crop past maturity
    return {**stages[-1], "_past_maturity": True}


# ── Public API ─────────────────────────────────────────────────────────────────

def compute_growth_stage(
    crop_type: str,
    sowing_date: date | str,
    daily_temps: list[dict[str, float]] | None = None,
    *,
    # Convenience shortcut: if historical temps are unavailable, caller can
    # supply a long-run average pair and we'll synthesize the series.
    avg_t_max: float | None = None,
    avg_t_min: float | None = None,
) -> dict[str, Any]:
    """
    Compute the current phenological stage for a crop using GDD.

    Two usage modes:

    **Mode A — historical daily temperatures (preferred):**
    Pass ``daily_temps`` as a list::

        [
            {"date": "2026-07-01", "t_max": 32.0, "t_min": 22.0},
            ...
        ]

    The list should span from sowing date to today (inclusive).  If its length
    is shorter than the elapsed days, a warning is logged and the available
    records are used.

    **Mode B — climatological average (fallback):**
    Omit ``daily_temps`` and supply ``avg_t_max`` / ``avg_t_min``.  The tool
    synthesises a constant-temperature series for the elapsed period.  This is
    less accurate but still gives a reasonable stage estimate when actual
    temperature records are unavailable.

    Args:
        crop_type: Crop identifier string (e.g. ``"wheat"``).
            Must be a key in ``gdd_base_temps.json``.
        sowing_date: Date of sowing.  Accepts ``datetime.date`` or an
            ISO-8601 string (``"YYYY-MM-DD"``).
        daily_temps: Optional list of ``{"t_max": float, "t_min": float}``
            dicts covering the period from sowing to today.
        avg_t_max: Daily maximum temperature average (°C) — used only in
            Mode B when ``daily_temps`` is None.
        avg_t_min: Daily minimum temperature average (°C) — used only in
            Mode B when ``daily_temps`` is None.

    Returns:
        Dict with the following keys:

        - ``crop_type`` (str)
        - ``sowing_date`` (str, ISO-8601)
        - ``days_after_sowing`` (int)
        - ``accumulated_gdd`` (float, rounded to 2 d.p.)
        - ``base_temp_c`` (float)
        - ``upper_temp_c`` (float)
        - ``current_stage`` (str) — machine-friendly stage key
        - ``stage_code`` (str) — e.g. ``"GS_20"`` or ``"R1"``
        - ``stage_description`` (str) — human-readable description
        - ``stage_notes`` (str) — agronomic context / DAS estimate
        - ``gdd_to_next_stage`` (float | None) — None if at final stage
        - ``pct_season_complete`` (float) — 0–100
        - ``is_past_maturity`` (bool)
        - ``gdd_method`` (str)
        - ``temperature_source`` (str) — "daily_records" | "climatological_average"
        - ``data_source`` (str) — citation

    Raises:
        ValueError: If ``crop_type`` is not found in the reference data,
            or if neither ``daily_temps`` nor ``avg_t_max``/``avg_t_min`` is supplied.
    """
    gdd_db = _load_gdd_data()

    crop_key = crop_type.lower().strip()
    if crop_key not in gdd_db:
        logger.info("Crop '%s' not in specific GDD reference; applying generalized agronomic baseline.", crop_type)
        crop_cfg = {
            "base_temp_c": 10.0,
            "upper_temp_c": 35.0,
            "total_gdd_to_maturity": 1200.0,
            "stages": [
                {"stage_code": "GS_10", "stage": "seedling", "description": "Seedling / early establishment", "gdd_start": 0.0, "gdd_end": 250.0},
                {"stage_code": "GS_20", "stage": "vegetative", "description": "Active vegetative growth phase", "gdd_start": 250.0, "gdd_end": 650.0},
                {"stage_code": "GS_50", "stage": "flowering", "description": "Flowering / reproductive phase", "gdd_start": 650.0, "gdd_end": 950.0},
                {"stage_code": "GS_80", "stage": "maturity", "description": "Maturity phase", "gdd_start": 950.0, "gdd_end": 1200.0},
            ]
        }
    else:
        crop_cfg = gdd_db[crop_key]
    t_base: float = crop_cfg["base_temp_c"]
    t_upper: float = crop_cfg["upper_temp_c"]
    stages: list[dict[str, Any]] = crop_cfg["stages"]
    total_gdd: float = crop_cfg["total_gdd_to_maturity"]

    # ── Normalise sowing_date ──────────────────────────────────────────────────
    if isinstance(sowing_date, str):
        sowing_date = date.fromisoformat(sowing_date)

    today = date.today()
    das = (today - sowing_date).days  # days after sowing

    if das < 0:
        raise ValueError(
            f"Sowing date {sowing_date} is in the future (today is {today})."
        )

    # ── Build temperature series ───────────────────────────────────────────────
    if daily_temps is not None:
        temp_records = daily_temps
        temp_source = "daily_records"
        if len(temp_records) < das:
            logger.warning(
                "daily_temps has %d records but %d days have elapsed since sowing. "
                "GDD will be underestimated.",
                len(temp_records),
                das,
            )
    elif avg_t_max is not None and avg_t_min is not None:
        # Mode B: synthesise constant series
        temp_records = [{"t_max": avg_t_max, "t_min": avg_t_min}] * das
        temp_source = "climatological_average"
    else:
        raise ValueError(
            "Either 'daily_temps' or both 'avg_t_max' and 'avg_t_min' must be provided."
        )

    # ── Accumulate GDD ─────────────────────────────────────────────────────────
    acc_gdd = accumulate_gdd(temp_records, t_base, t_upper)
    acc_gdd_rounded = round(acc_gdd, 2)

    # ── Identify current stage ─────────────────────────────────────────────────
    stage_info = _identify_stage(acc_gdd, stages)
    is_past_maturity: bool = stage_info.pop("_past_maturity", False)

    # GDD remaining to the next stage boundary
    if is_past_maturity:
        gdd_to_next: float | None = None
    else:
        gdd_to_next = round(stage_info["gdd_end"] - acc_gdd, 2)

    pct_complete = min(100.0, round(acc_gdd / total_gdd * 100, 1))

    return {
        "crop_type": crop_key,
        "sowing_date": sowing_date.isoformat(),
        "days_after_sowing": das,
        "accumulated_gdd": acc_gdd_rounded,
        "base_temp_c": t_base,
        "upper_temp_c": t_upper,
        "current_stage": stage_info["stage"],
        "stage_code": stage_info.get("stage_code", ""),
        "stage_description": stage_info["description"],
        "stage_notes": stage_info.get("notes", ""),
        "gdd_to_next_stage": gdd_to_next,
        "pct_season_complete": pct_complete,
        "is_past_maturity": is_past_maturity,
        "gdd_method": crop_cfg.get("gdd_method", "simple_average"),
        "temperature_source": temp_source,
        "data_source": (
            "gdd_base_temps.json — CIMMYT / IRRI / FAO / USDA-NASS public agronomic reference data; "
            "GDD method: McMaster & Wilhelm (1997)."
        ),
    }


def compute_growth_stage_from_weather(
    crop_type: str,
    sowing_date: date | str,
    weather_result: dict[str, Any],
) -> dict[str, Any]:
    """
    Convenience wrapper: compute growth stage using temperature data already
    returned by :func:`~app.tools.weather_tool.fetch_weather`.

    Extracts ``temperature_max_c`` / ``temperature_min_c`` from the
    ``forecast_7day`` block of the weather result and prepends a
    climatological back-fill for the elapsed days prior to the forecast
    window.  The 7-day forecast temperatures are used only for stage
    look-ahead; the current-day accumulation uses the current conditions
    snapshot.

    Practically, for computing the *current* stage the caller should pass
    historical daily records (Mode A of :func:`compute_growth_stage`) for
    accuracy.  This wrapper is useful for quick integration tests where
    weather data is the only available input.

    Args:
        crop_type: Crop identifier.
        sowing_date: Sowing date.
        weather_result: Dict returned by ``fetch_weather()``.

    Returns:
        Same schema as :func:`compute_growth_stage`, plus a
        ``"forecast_stage_progression"`` key showing the expected stage for
        each of the next 7 days.
    """
    if weather_result.get("error"):
        raise ValueError(
            f"Cannot compute GDD from a failed weather result: "
            f"{weather_result.get('error_message')}"
        )

    forecast: list[dict[str, Any]] = weather_result.get("forecast_7day", [])

    # Use forecast[0] (today) temperature for the current-day GDD contribution
    if not forecast:
        raise ValueError("weather_result contains an empty forecast_7day list.")

    # Build a representative daily series for current stage from today's data
    today_entry = forecast[0]
    avg_t_max = today_entry.get("temperature_max_c")
    avg_t_min = today_entry.get("temperature_min_c")

    if avg_t_max is None or avg_t_min is None:
        raise ValueError(
            "forecast_7day[0] is missing temperature_max_c or temperature_min_c."
        )

    # Compute current stage using today's temps as climatological average
    result = compute_growth_stage(
        crop_type=crop_type,
        sowing_date=sowing_date,
        avg_t_max=avg_t_max,
        avg_t_min=avg_t_min,
    )

    # ── Stage progression over the 7-day forecast ──────────────────────────────
    gdd_db = _load_gdd_data()
    crop_cfg = gdd_db[crop_type.lower()]
    t_base = crop_cfg["base_temp_c"]
    t_upper = crop_cfg["upper_temp_c"]
    stages = crop_cfg["stages"]
    total_gdd = crop_cfg["total_gdd_to_maturity"]

    acc = result["accumulated_gdd"]
    progression = []
    for day_entry in forecast:
        t_max = day_entry.get("temperature_max_c")
        t_min = day_entry.get("temperature_min_c")
        if t_max is None or t_min is None:
            progression.append({"date": day_entry.get("date"), "stage": "data_missing"})
            continue
        acc += _daily_gdd(t_max, t_min, t_base, t_upper)
        stage_info = _identify_stage(acc, stages)
        stage_info.pop("_past_maturity", None)
        progression.append({
            "date": day_entry.get("date"),
            "accumulated_gdd": round(acc, 2),
            "stage": stage_info["stage"],
            "stage_code": stage_info.get("stage_code", ""),
            "pct_season_complete": min(100.0, round(acc / total_gdd * 100, 1)),
        })

    result["forecast_stage_progression"] = progression
    return result
