"""
Step 3 test -- FAO Water Tool + ICAR Nutrient Tool.

Demonstrates both lookup tools for wheat at the 'flowering_anthesis' stage
(the stage key used in gdd_base_temps.json for wheat flowering).
Also shows a soil-test-adjusted nutrient output and the full season schedule.

Run from the backend/ directory:
    python test_fao_icar.py

No API key or DB connection required -- pure static lookup.
"""

from __future__ import annotations

import json

from app.tools.fao_water_tool import (
    get_water_requirement,
    get_season_summary,
    supported_crops as water_crops,
)
from app.tools.icar_nutrient_tool import (
    get_nutrient_requirement,
    get_season_schedule,
    supported_crops as nutrient_crops,
)

CROP = "wheat"
STAGE = "flowering_anthesis"   # matches gdd_base_temps.json stage key for wheat flowering

# Hypothetical ET0 from weather tool (typical Guntur September value)
ET0_MM_DAY = 6.2

# Hypothetical soil test values from FieldProfile.last_soil_test (test_db.py scenario)
SOIL_N = 180.0   # kg/ha  -- LOW band (<280)
SOIL_P = 22.5    # kg/ha  -- HIGH band (>22)
SOIL_K = 140.0   # kg/ha  -- MEDIUM band (108-280)


def _section(title: str) -> None:
    print(f"\n{'-' * 65}")
    print(f"  {title}")
    print(f"{'-' * 65}")


def _pretty(obj: dict) -> None:
    print(json.dumps(obj, indent=2, default=str))


def run() -> None:

    _section("Supported crops (FAO water tool)")
    print(f"  {', '.join(water_crops())}")

    _section("Supported crops (ICAR nutrient tool)")
    print(f"  {', '.join(nutrient_crops())}")

    # ── 1. FAO Water lookup ───────────────────────────────────────────────────
    _section(f"FAO Water Requirement -- {CROP} / stage: {STAGE}  (ET0 = {ET0_MM_DAY} mm/day)")

    water = get_water_requirement(CROP, STAGE, et0_mm_per_day=ET0_MM_DAY)

    print(f"\n  crop_type              : {water['crop_type']}")
    print(f"  stage                  : {water['computed_stage']}")
    print(f"  Kc (crop coefficient)  : {water['kc']}")
    print(f"  water_need (range)     : {water['water_need_mm_per_day']} mm/day")
    print(f"  ETc = Kc x ET0         : {water['etc_mm_per_day']} mm/day  (ET0={ET0_MM_DAY})")
    print(f"  season total water     : {water['season_total_water_mm']} mm")
    print(f"  season fraction        : ~{water['season_fraction_pct']}% of season")
    print(f"  stress_sensitivity     : {water['stress_sensitivity']}")
    print(f"  irrigation_priority    : {water['irrigation_priority']}")
    print(f"\n  Notes:")
    for line in water['notes'].split('. '):
        if line.strip():
            print(f"    {line.strip()}.")
    print(f"\n  Source: {water['data_source']}")

    # ── 2. ICAR Nutrient lookup (standard, no soil test) ─────────────────────
    _section(f"ICAR Nutrient Requirement -- {CROP} / stage: {STAGE}  (no soil test)")

    nutrient_std = get_nutrient_requirement(CROP, STAGE)

    print(f"\n  crop_type              : {nutrient_std['crop_type']}")
    print(f"  stage                  : {nutrient_std['computed_stage']}")
    print(f"  N   (kg/ha this stage) : {nutrient_std['N_kg_per_ha']}")
    print(f"  P2O5(kg/ha this stage) : {nutrient_std['P2O5_kg_per_ha']}")
    print(f"  K2O (kg/ha this stage) : {nutrient_std['K2O_kg_per_ha']}")
    print(f"  Application label      : {nutrient_std['application_label']}")
    print(f"  Season total N/P2O5/K2O: {nutrient_std['season_total_N']} / "
          f"{nutrient_std['season_total_P2O5']} / {nutrient_std['season_total_K2O']} kg/ha")
    print(f"\n  Notes:")
    for line in nutrient_std['notes'].split('. '):
        if line.strip():
            print(f"    {line.strip()}.")
    if nutrient_std.get("deficiency_symptoms"):
        print(f"\n  Deficiency symptoms: {nutrient_std['deficiency_symptoms']}")

    # ── 3. ICAR Nutrient lookup with soil-test adjustment ────────────────────
    _section(
        f"ICAR Nutrient -- {CROP} / {STAGE}  WITH soil test "
        f"(N={SOIL_N}, P={SOIL_P}, K={SOIL_K} kg/ha)"
    )

    nutrient_adj = get_nutrient_requirement(
        CROP, STAGE,
        soil_N_kg_ha=SOIL_N,
        soil_P_kg_ha=SOIL_P,
        soil_K_kg_ha=SOIL_K,
    )

    print(f"\n  N   this stage         : {nutrient_adj['N_kg_per_ha']} kg/ha")
    print(f"  P2O5 this stage        : {nutrient_adj['P2O5_kg_per_ha']} kg/ha")
    print(f"  K2O  this stage        : {nutrient_adj['K2O_kg_per_ha']} kg/ha")
    print(f"  Urea equivalent        : {nutrient_adj['urea_equivalent_kg_ha']} kg/ha")
    print(f"  DAP  equivalent        : {nutrient_adj['dap_equivalent_kg_ha']} kg/ha")
    print(f"  MOP  equivalent        : {nutrient_adj['mop_equivalent_kg_ha']} kg/ha")
    print(f"\n  Soil-test adjustment note:")
    print(f"    {nutrient_adj['soil_adjustment_note']}")

    # ── 4. Full season schedule ───────────────────────────────────────────────
    _section(f"Full season NPK schedule -- {CROP}")
    schedule = get_season_schedule(CROP)
    print(f"\n  Season total: N={schedule['season_total']['N_kg_per_ha']} | "
          f"P2O5={schedule['season_total']['P2O5_kg_per_ha']} | "
          f"K2O={schedule['season_total']['K2O_kg_per_ha']} kg/ha\n")
    print(f"  {'Stage':<25} {'N':>6} {'P2O5':>6} {'K2O':>6}  Application")
    print(f"  {'-'*25} {'-'*6} {'-'*6} {'-'*6}  {'-'*30}")
    for row in schedule["schedule"]:
        print(
            f"  {row['stage']:<25} "
            f"{row['N_kg_per_ha']:>6.0f} "
            f"{row['P2O5_kg_per_ha']:>6.0f} "
            f"{row['K2O_kg_per_ha']:>6.0f}  "
            f"{row['application_label']}"
        )

    # ── 5. Full season water summary ──────────────────────────────────────────
    _section(f"Full season water summary -- {CROP}")
    water_sum = get_season_summary(CROP)
    print(f"\n  Total season water: {water_sum['total_season_water_mm']} mm")
    print(f"  {water_sum['notes']}\n")
    print(f"  {'Stage':<25} {'Kc':>5} {'mm/day range':>14}  Priority")
    print(f"  {'-'*25} {'-'*5} {'-'*14}  {'-'*30}")
    for s in water_sum["stages"]:
        print(
            f"  {s['stage']:<25} "
            f"{s['kc']:>5.2f} "
            f"{s.get('water_need_mm_per_day','N/A'):>14}  "
            f"{s.get('irrigation_priority','')[:45]}"
        )

    _section("ALL STEPS PASSED -- FAO Water + ICAR Nutrient tools working end to end")


if __name__ == "__main__":
    run()
