"""
Weather Fetch Tool for AgriSense AI.

Deterministic tool that fetches current weather data and a 7-day forecast from
the Open-Meteo API (free, no API key required) for a given latitude and longitude.
Returns temperature, humidity, and precipitation data tagged with the data-freshness
schema { fetched_at, ttl_seconds: 3600, is_stale } as specified in Section 7
(Data Freshness & Staleness Handling). Called by the Soil & Crop Health Agent and
the Risk & Yield Impact Agent (Section 5 — Tool/Service Modules table).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# ── Open-Meteo API configuration ──────────────────────────────────────────────
_BASE_URL = "https://api.open-meteo.com/v1/forecast"

# Variables requested for the daily forecast
_DAILY_VARIABLES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "et0_fao_evapotranspiration",
    "windspeed_10m_max",
    "relative_humidity_2m_max",
    "relative_humidity_2m_min",
    "weathercode",
]

# Variables requested for the current-hour snapshot
_CURRENT_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "windspeed_10m",
    "weathercode",
    "apparent_temperature",
]

# TTL per Section 7: Weather forecast TTL = 1 hour
_WEATHER_TTL_SECONDS = 3600

# WMO Weather interpretation codes (subset relevant to agriculture)
_WMO_DESCRIPTIONS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def _wmo_description(code: int | None) -> str:
    """Return a human-readable description for a WMO weather code."""
    if code is None:
        return "Unknown"
    return _WMO_DESCRIPTIONS.get(int(code), f"WMO code {code}")


def _make_freshness_tag(fetched_at: datetime) -> dict[str, Any]:
    """
    Build the freshness metadata block per Section 7 schema.

    Returns:
        {
            "fetched_at": ISO-8601 UTC string,
            "ttl_seconds": 3600,
            "is_stale": bool  # True if data is older than TTL
        }
    """
    now_utc = datetime.now(timezone.utc)
    age_seconds = (now_utc - fetched_at).total_seconds()
    return {
        "fetched_at": fetched_at.isoformat(),
        "ttl_seconds": _WEATHER_TTL_SECONDS,
        "is_stale": age_seconds > _WEATHER_TTL_SECONDS,
    }


def _parse_daily_forecast(daily: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Parse the Open-Meteo 'daily' response block into a list of per-day dicts.

    Each entry contains both the raw numeric values and a human-readable
    weather description derived from the WMO code.
    """
    dates: list[str] = daily.get("time", [])
    days = []
    for i, date_str in enumerate(dates):
        def _get(key: str) -> Any:
            vals = daily.get(key, [])
            return vals[i] if i < len(vals) else None

        t_max = _get("temperature_2m_max")
        t_min = _get("temperature_2m_min")
        t_mean = round((t_max + t_min) / 2, 2) if t_max is not None and t_min is not None else None

        days.append({
            "date": date_str,
            "temperature_max_c": t_max,
            "temperature_min_c": t_min,
            "temperature_mean_c": t_mean,
            "precipitation_mm": _get("precipitation_sum"),
            "precipitation_probability_pct": _get("precipitation_probability_max"),
            "et0_mm": _get("et0_fao_evapotranspiration"),
            "windspeed_max_kmh": _get("windspeed_10m_max"),
            "relative_humidity_max_pct": _get("relative_humidity_2m_max"),
            "relative_humidity_min_pct": _get("relative_humidity_2m_min"),
            "weather_code": _get("weathercode"),
            "weather_description": _wmo_description(_get("weathercode")),
        })
    return days


def _parse_current_conditions(current: dict[str, Any]) -> dict[str, Any]:
    """Parse the Open-Meteo 'current' response block into a flat dict."""
    code = current.get("weathercode")
    return {
        "temperature_c": current.get("temperature_2m"),
        "apparent_temperature_c": current.get("apparent_temperature"),
        "relative_humidity_pct": current.get("relative_humidity_2m"),
        "precipitation_mm": current.get("precipitation"),
        "windspeed_kmh": current.get("windspeed_10m"),
        "weather_code": code,
        "weather_description": _wmo_description(code),
    }


def fetch_weather(
    lat: float,
    lng: float,
    timeout_seconds: float = 15.0,
) -> dict[str, Any]:
    """
    Fetch the current conditions and a 7-day daily forecast from Open-Meteo.

    This is a **deterministic tool** — no LLM judgment is exercised here.
    Agents that call this function should inspect ``freshness.is_stale`` before
    using the returned data in any recommendation.

    Args:
        lat: Latitude of the farm location (decimal degrees).
        lng: Longitude of the farm location (decimal degrees).
        timeout_seconds: HTTP request timeout in seconds.

    Returns:
        A dict with the structure::

            {
                "location": {"lat": float, "lng": float},
                "current": { ... current-hour snapshot ... },
                "forecast_7day": [ ... list of 7 daily dicts ... ],
                "freshness": {
                    "fetched_at": "<ISO-8601 UTC>",
                    "ttl_seconds": 3600,
                    "is_stale": false
                },
                "units": { ... variable units from Open-Meteo ... },
                "source": "Open-Meteo (https://open-meteo.com/) — free, no API key"
            }

        On API failure the function returns an error envelope::

            {
                "error": true,
                "error_message": "<description>",
                "location": {"lat": float, "lng": float},
                "freshness": { "fetched_at": ..., "ttl_seconds": 3600, "is_stale": true }
            }

    Raises:
        Does not raise — errors are caught and returned in the envelope so that
        calling agents can degrade gracefully rather than crashing the pipeline.
    """
    params: dict[str, Any] = {
        "latitude": lat,
        "longitude": lng,
        "daily": ",".join(_DAILY_VARIABLES),
        "current": ",".join(_CURRENT_VARIABLES),
        "timezone": "Asia/Kolkata",  # IST — appropriate for Indian farm locations
        "forecast_days": 7,
    }

    fetched_at = datetime.now(timezone.utc)

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            response = client.get(_BASE_URL, params=params)
            response.raise_for_status()
        data = response.json()
    except httpx.TimeoutException as exc:
        logger.error("Open-Meteo request timed out: %s", exc)
        return {
            "error": True,
            "error_message": f"Request timed out after {timeout_seconds}s — using stale cache if available.",
            "location": {"lat": lat, "lng": lng},
            "freshness": _make_freshness_tag(fetched_at - timedelta(seconds=_WEATHER_TTL_SECONDS + 1)),
        }
    except httpx.HTTPStatusError as exc:
        logger.error("Open-Meteo HTTP error %s: %s", exc.response.status_code, exc)
        return {
            "error": True,
            "error_message": f"HTTP {exc.response.status_code} from Open-Meteo API.",
            "location": {"lat": lat, "lng": lng},
            "freshness": _make_freshness_tag(fetched_at - timedelta(seconds=_WEATHER_TTL_SECONDS + 1)),
        }
    except Exception as exc:  # noqa: BLE001
        logger.error("Unexpected error fetching weather: %s", exc)
        return {
            "error": True,
            "error_message": str(exc),
            "location": {"lat": lat, "lng": lng},
            "freshness": _make_freshness_tag(fetched_at - timedelta(seconds=_WEATHER_TTL_SECONDS + 1)),
        }

    # ── Parse response ─────────────────────────────────────────────────────────
    current_raw = data.get("current", {})
    daily_raw = data.get("daily", {})
    units_raw = data.get("daily_units", {})

    return {
        "location": {"lat": lat, "lng": lng},
        "current": _parse_current_conditions(current_raw),
        "forecast_7day": _parse_daily_forecast(daily_raw),
        "freshness": _make_freshness_tag(fetched_at),
        "units": {
            "temperature": "°C",
            "precipitation": "mm",
            "et0": "mm/day",
            "windspeed": "km/h",
            "humidity": "%",
            "raw_api_units": units_raw,
        },
        "source": "Open-Meteo (https://open-meteo.com/) — free, no API key required",
    }
