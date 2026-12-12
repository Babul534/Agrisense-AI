"""
Comparison test for Yield-Loss tool across High-Risk and Low-Risk scenarios.
"""

from __future__ import annotations

import json
from app.tools.risk_model_tool import assess_late_blight_risk
from app.tools.yield_loss_tool import get_yield_loss_estimate, get_economic_loss_estimate

def _pretty(obj: dict) -> None:
    print(json.dumps(obj, indent=2))

def run() -> None:
    print("=" * 70)
    print("SCENARIO 1: HIGH-RISK SMITH PERIOD (72h >90% RH, 17.0°C)")
    print("=" * 70)
    risk_high = assess_late_blight_risk(
        consecutive_hours_favourable=72,
        temperature_c=17.0,
        relative_humidity_pct=92.0,
    )
    print(f"Risk Output : risk_level={risk_high['risk_level']}, risk_score={risk_high['risk_score']}")
    
    yl_high = get_yield_loss_estimate(
        disease_type="late_blight",
        crop_stage="flowering",
        severity=risk_high["risk_level"],
        risk_score=risk_high["risk_score"],
    )
    _pretty(yl_high)

    print("\n" + "=" * 70)
    print("SCENARIO 2: LOW-RISK (2h, 20% RH, 35.0°C)")
    print("=" * 70)
    risk_low = assess_late_blight_risk(
        consecutive_hours_favourable=2,
        temperature_c=35.0,
        relative_humidity_pct=20.0,
    )
    print(f"Risk Output : risk_level={risk_low['risk_level']}, risk_score={risk_low['risk_score']}")
    
    yl_low = get_yield_loss_estimate(
        disease_type="late_blight",
        crop_stage="flowering",
        severity=risk_low["risk_level"],
        risk_score=risk_low["risk_score"],
    )
    _pretty(yl_low)

if __name__ == "__main__":
    run()
