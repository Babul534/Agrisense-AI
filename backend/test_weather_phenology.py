"""
Step 2 test — Weather Fetch Tool + Phenology/GDD Calculator.

Tests:
  1. Fetch real 7-day weather forecast for Guntur, Andhra Pradesh (lat/lng)
     from the Open-Meteo API and print the full forecast.
  2. Compute the current growth stage for a wheat crop sown 45 days ago,
     using today's actual forecast temperatures.

Run from the backend/ directory:
    python test_weather_phenology.py

No API key or .env required — Open-Meteo is free and unauthenticated.
"""

from __future__ import annotations

import io
import json
import sys
from datetime import date, timedelta

if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr.encoding and sys.stderr.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from app.tools.weather_tool import fetch_weather
from app.tools.phenology_tool import compute_growth_stage_from_weather, supported_crops

# ── Location: Guntur, Andhra Pradesh, India ───────────────────────────────────
GUNTUR_LAT = 16.3067
GUNTUR_LNG = 80.4365


def _section(title: str) -> None:
    print(f"\n{'-' * 65}")
    print(f"  {title}")
    print(f"{'-' * 65}")


def _pretty(obj: dict) -> None:
    print(json.dumps(obj, indent=2, default=str))


def run() -> None:

    # ── 1. Fetch weather ──────────────────────────────────────────────────────
    _section("Step 1 — Fetch 7-day weather forecast  |  Guntur, Andhra Pradesh")
    print(f"  Coordinates : lat={GUNTUR_LAT}, lng={GUNTUR_LNG}")
    print("  Calling Open-Meteo API …")

    weather = fetch_weather(GUNTUR_LAT, GUNTUR_LNG)

    if weather.get("error"):
        print(f"\n❌  Weather fetch failed: {weather['error_message']}")
        return

    print(f"\n✅  Fetch successful.  Source: {weather['source']}")

    # ── Freshness block ───────────────────────────────────────────────────────
    _section("Freshness metadata")
    _pretty(weather["freshness"])

    # ── Current conditions ────────────────────────────────────────────────────
    _section("Current conditions (right now)")
    _pretty(weather["current"])

    # ── 7-day forecast ────────────────────────────────────────────────────────
    _section("7-day daily forecast")
    for day in weather["forecast_7day"]:
        print(
            f"  {day['date']}  "
            f"max={day['temperature_max_c']}°C  "
            f"min={day['temperature_min_c']}°C  "
            f"rain={day['precipitation_mm']}mm  "
            f"RH_max={day['relative_humidity_max_pct']}%  "
            f"{day['weather_description']}"
        )

    # ── 2. Phenology / GDD stage ──────────────────────────────────────────────
    sowing_date = date.today() - timedelta(days=45)

    _section(
        f"Step 2 — GDD growth-stage calculation  |  wheat, sown {sowing_date} (45 DAS)"
    )

    print(f"  Supported crops: {', '.join(supported_crops())}")
    print(f"  Using today's Open-Meteo temperatures as the climatological proxy.")
    print(f"  Sowing date: {sowing_date}")

    stage_result = compute_growth_stage_from_weather(
        crop_type="wheat",
        sowing_date=sowing_date,
        weather_result=weather,
    )

    # ── Core result ───────────────────────────────────────────────────────────
    _section("GDD result — current stage")
    print(f"  crop_type           : {stage_result['crop_type']}")
    print(f"  sowing_date         : {stage_result['sowing_date']}")
    print(f"  days_after_sowing   : {stage_result['days_after_sowing']}")
    print(f"  accumulated_gdd     : {stage_result['accumulated_gdd']} GDD")
    print(f"  base_temp           : {stage_result['base_temp_c']}°C")
    print(f"  upper_temp          : {stage_result['upper_temp_c']}°C")
    print(f"  {'-' * 61}")
    print(f"  current_stage       : {stage_result['current_stage']}")
    print(f"  stage_code          : {stage_result['stage_code']}")
    print(f"  stage_description   : {stage_result['stage_description']}")
    print(f"  stage_notes         : {stage_result['stage_notes']}")
    print(f"  gdd_to_next_stage   : {stage_result['gdd_to_next_stage']} GDD")
    print(f"  pct_season_complete : {stage_result['pct_season_complete']}%")
    print(f"  is_past_maturity    : {stage_result['is_past_maturity']}")
    print(f"  temperature_source  : {stage_result['temperature_source']}")

    # ── 7-day stage progression ───────────────────────────────────────────────
    _section("7-day stage progression (forward look from today)")
    for entry in stage_result.get("forecast_stage_progression", []):
        print(
            f"  {entry['date']}  "
            f"acc_gdd={entry.get('accumulated_gdd', '?')}  "
            f"stage={entry['stage']}  "
            f"({entry.get('pct_season_complete', '?')}% of season)"
        )

    _section("✅  ALL STEPS COMPLETE — Weather + Phenology tool working end to end")


if __name__ == "__main__":
    run()
