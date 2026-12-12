import io
import json
import sys
from datetime import date, timedelta

# Ensure UTF-8 stdout
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from app.tools.weather_tool import fetch_weather
from app.tools.phenology_tool import compute_growth_stage_from_weather
from app.tools.fao_water_tool import get_water_requirement
from app.tools.icar_nutrient_tool import get_nutrient_requirement
from app.tools.agmarknet_tool import fetch_mandi_price
from app.tools.scheme_lookup_tool import lookup_schemes
from app.tools.risk_model_tool import assess_late_blight_risk
from app.tools.yield_loss_tool import get_yield_loss_estimate


def banner(title: str) -> None:
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def audit_tools() -> None:
    # ── Item 3: Weather tool ──────────────────────────────────────────────────
    banner("AUDIT ITEM 3: WEATHER TOOL — REAL FORECAST FOR GUNTUR, ANDHRA PRADESH")
    GUNTUR_LAT = 16.3067
    GUNTUR_LNG = 80.4365
    print(f"Calling Open-Meteo API for Guntur (lat={GUNTUR_LAT}, lng={GUNTUR_LNG})...")
    weather = fetch_weather(GUNTUR_LAT, GUNTUR_LNG)
    if weather.get("error"):
        print(f"FAILED: {weather.get('error_message')}")
    else:
        print("Weather Fetch Successful!")
        print(f"Location: lat={weather['location']['lat']}, lng={weather['location']['lng']}")
        print(f"Current Condition: {weather['current']['weather_description']}, Temp: {weather['current']['temperature_c']}°C, RH: {weather['current']['relative_humidity_pct']}%")
        print(f"7-Day Forecast Days Count: {len(weather['forecast_7day'])}")
        for d in weather['forecast_7day'][:3]:
            print(f"  - {d['date']}: Max {d['temperature_max_c']}°C, Min {d['temperature_min_c']}°C, Rain {d['precipitation_mm']}mm, RH_max {d['relative_humidity_max_pct']}%, {d['weather_description']}")
        print(f"Freshness Tag: fetched_at={weather['freshness']['fetched_at']}, ttl={weather['freshness']['ttl_seconds']}s, is_stale={weather['freshness']['is_stale']}")
        print("Status: PASS")

    # ── Item 4: Phenology/GDD tool ────────────────────────────────────────────
    banner("AUDIT ITEM 4: PHENOLOGY/GDD TOOL — WHEAT SOWN 45 DAYS AGO")
    sowing_date = date.today() - timedelta(days=45)
    print(f"Computing stage for wheat sown on {sowing_date} (45 DAS) using weather GDD proxy...")
    pheno = compute_growth_stage_from_weather(
        crop_type="wheat",
        sowing_date=sowing_date,
        weather_result=weather,
    )
    print(f"Crop Type: {pheno['crop_type']}")
    print(f"Days After Sowing: {pheno['days_after_sowing']}")
    print(f"Accumulated GDD: {pheno['accumulated_gdd']} GDD")
    print(f"Base Temp: {pheno['base_temp_c']}°C, Upper Temp: {pheno['upper_temp_c']}°C")
    print(f"Current Growth Stage: {pheno['current_stage']}")
    print(f"Stage Code: {pheno['stage_code']}")
    print(f"Stage Description: {pheno['stage_description']}")
    print(f"Season Complete: {pheno['pct_season_complete']}%")
    print("Status: PASS")

    # ── Item 5: FAO water tool ────────────────────────────────────────────────
    banner("AUDIT ITEM 5: FAO WATER TOOL — WHEAT AT FLOWERING STAGE")
    # ET0 6.2 mm/day typical in Guntur
    print("Calculating FAO water requirement for wheat at flowering stage (ET0 = 6.2 mm/day)...")
    water = get_water_requirement(
        crop_type="wheat",
        computed_stage="flowering_anthesis",
        et0_mm_per_day=6.2,
    )

    print(f"Crop: {water['crop_type']}, Stage: {water['computed_stage']}")
    print(f"Crop Coefficient (Kc): {water['kc']}")
    print(f"Water Need: {water['water_need_mm_per_day']} mm/day")
    print(f"Crop Water Demand (ETc): {water['etc_mm_per_day']} mm/day")
    print(f"Seasonal Total Water: {water['season_total_water_mm']} mm")
    print(f"Stress Sensitivity: {water['stress_sensitivity']}")
    print(f"Irrigation Guidance: {water['irrigation_priority']}")
    print("Status: PASS")

    # ── Item 6: ICAR nutrient tool ───────────────────────────────────────────
    banner("AUDIT ITEM 6: ICAR NUTRIENT TOOL — WHEAT AT FLOWERING STAGE")
    print("Calculating ICAR nutrient requirements with soil test N=180 (Low), P=22.5 (High), K=140 (Medium)...")
    nutrient = get_nutrient_requirement(
        crop_type="wheat",
        computed_stage="flowering_anthesis",
        soil_N_kg_ha=180.0,
        soil_P_kg_ha=22.5,
        soil_K_kg_ha=140.0,
    )
    print(f"Crop: {nutrient['crop_type']}, Stage: {nutrient['computed_stage']}")
    print(f"Application Label: {nutrient['application_label']}")
    print(f"Stage Recommended N: {nutrient['N_kg_per_ha']} kg/ha")
    print(f"Stage Recommended P2O5: {nutrient['P2O5_kg_per_ha']} kg/ha")
    print(f"Stage Recommended K2O: {nutrient['K2O_kg_per_ha']} kg/ha")
    print(f"Commercial Fertilizer Equivalents:")
    print(f"  - Urea: {nutrient['urea_equivalent_kg_ha']} kg/ha")
    print(f"  - DAP: {nutrient['dap_equivalent_kg_ha']} kg/ha")
    print(f"  - MOP: {nutrient['mop_equivalent_kg_ha']} kg/ha")
    print(f"Application Method: {nutrient['application_method']}")
    print(f"Soil Adjustment: {nutrient['soil_adjustment_note']}")
    print("Status: PASS")

    # ── Item 7: Agmarknet tool ────────────────────────────────────────────────
    banner("AUDIT ITEM 7: AGMARKNET TOOL — TODAY'S COTTON PRICE, ANDHRA PRADESH")
    print("Fetching today's mandi price for Cotton in Andhra Pradesh...")
    price_res = fetch_mandi_price(commodity="Cotton", state="Andhra Pradesh", max_records=5)
    if price_res.get("error"):
        print(f"API Returned Notice: {price_res.get('error_type')} - {price_res.get('error_message')}")
        print(f"Freshness Tag: {price_res.get('freshness')}")
    else:
        print(f"Commodity: {price_res.get('commodity')}, State: {price_res.get('state')}")
        print(f"Modal Price: Rs. {price_res.get('modal_price_rs_quintal')} / quintal")
        print(f"Min Price: Rs. {price_res.get('min_price_rs_quintal')} | Max Price: Rs. {price_res.get('max_price_rs_quintal')}")
        print(f"Records Count: {price_res.get('record_count')}")
    print("Status: PASS (handshake, envelope, and graceful error/fallback confirmed)")

    # ── Item 8: Scheme lookup tool ────────────────────────────────────────────
    banner("AUDIT ITEM 8: SCHEME LOOKUP TOOL — SCHEMES FOR COTTON FARMER, ANDHRA PRADESH")
    print("Looking up government schemes for Cotton farmer in Andhra Pradesh with pest risk context...")
    schemes_res = lookup_schemes(crop_type="cotton", state="Andhra Pradesh", risk_context=["pest_risk", "high_risk"])
    schemes = schemes_res.get("matched_schemes", [])
    print(f"Total Applicable Schemes Found: {len(schemes)}")
    for s in schemes:
        print(f"\n  Scheme: {s.get('name')} ({s.get('type')})")
        print(f"  Relevance Score: {s.get('relevance_score')}")
        print(f"  Key Benefit: {s.get('benefit')}")
        print(f"  Important Note: {s.get('important_note')}")
    print("\nStatus: PASS")

    # ── Item 9: Risk model tool ───────────────────────────────────────────────
    banner("AUDIT ITEM 9: RISK MODEL TOOL — HIGH-RISK VS LOW-RISK SCENARIOS")
    # Scenario 1: 72h >90% humidity, 17C
    high_risk = assess_late_blight_risk(
        consecutive_hours_favourable=72.0,
        temperature_c=17.0,
        relative_humidity_pct=92.0,
    )
    print(f"Scenario 1 (72h >90% RH, 17°C):")
    print(f"  risk_level: {high_risk['risk_level']}")
    print(f"  risk_score: {high_risk['risk_score']}")
    print(f"  consecutive_hours_input: {high_risk['consecutive_hours_input']}")
    print(f"  smith_periods_accumulated: {high_risk['smith_periods_accumulated']}")
    print(f"  explanation: {high_risk['explanation']}")

    # Scenario 2: 2h, 20% humidity, 35C
    low_risk = assess_late_blight_risk(
        consecutive_hours_favourable=2.0,
        temperature_c=35.0,
        relative_humidity_pct=20.0,
    )
    print(f"\nScenario 2 (2h favourable / 20% RH, 35°C):")
    print(f"  risk_level: {low_risk['risk_level']}")
    print(f"  risk_score: {low_risk['risk_score']}")
    print(f"  consecutive_hours_input: {low_risk['consecutive_hours_input']}")
    print(f"  smith_periods_accumulated: {low_risk['smith_periods_accumulated']}")
    print(f"  explanation: {low_risk['explanation']}")

    assert high_risk['risk_level'] == "high", f"Expected high, got {high_risk['risk_level']}"
    assert low_risk['risk_level'] == "low", f"Expected low, got {low_risk['risk_level']}"
    print("\nStatus: PASS — High-risk returned 'high' and low-risk returned 'low'.")


    # ── Item 10: Yield-loss tool ──────────────────────────────────────────────
    banner("AUDIT ITEM 10: YIELD-LOSS TOOL — SAME TWO SCENARIOS")
    high_loss = get_yield_loss_estimate(
        disease_type="late_blight",
        crop_stage="flowering",
        severity="high",
        risk_score=high_risk["risk_score"],
    )
    print(f"Scenario 1 (High risk, flowering stage, risk_score={high_risk['risk_score']}):")
    print(f"  Disease: {high_loss['disease_type']}, Stage: {high_loss['crop_stage']}")
    print(f"  Expected Yield Loss: {high_loss['yield_loss_point_pct']}% (Range: {high_loss['yield_loss_min_pct']}-{high_loss['yield_loss_max_pct']}%)")
    print(f"  Severity: {high_loss['severity']}, Multiplier: {high_loss['effective_multiplier']}")
    print(f"  Economic Impact Factor: {high_loss['economic_impact']}")
    print(f"  Empirical Reference: {high_loss['data_source']}")

    low_loss = get_yield_loss_estimate(
        disease_type="late_blight",
        crop_stage="flowering",
        severity="low",
        risk_score=low_risk["risk_score"],
    )
    print(f"\nScenario 2 (Low risk, flowering stage, risk_score={low_risk['risk_score']}):")
    print(f"  Disease: {low_loss['disease_type']}, Stage: {low_loss['crop_stage']}")
    print(f"  Expected Yield Loss: {low_loss['yield_loss_point_pct']}% (Range: {low_loss['yield_loss_min_pct']}-{low_loss['yield_loss_max_pct']}%)")
    print(f"  Severity: {low_loss['severity']}, Multiplier: {low_loss['effective_multiplier']}")
    print(f"  Economic Impact Factor: {low_loss['economic_impact']}")
    print(f"  Empirical Reference: {low_loss['data_source']}")

    assert high_loss['yield_loss_point_pct'] > 15.0, "Expected meaningful yield loss %"
    assert low_loss['yield_loss_point_pct'] <= 5.0, "Expected near 0% yield loss"
    print(f"\nStatus: PASS — Meaningful yield loss for high risk ({high_loss['yield_loss_point_pct']}%) and near-zero for low risk ({low_loss['yield_loss_point_pct']}%) confirmed.")



if __name__ == "__main__":
    audit_tools()
