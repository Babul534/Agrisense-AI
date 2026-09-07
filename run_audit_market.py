import io, sys
from app.agents.market_economic_agent import assess_market_and_schemes

if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

print("================================================================================")
print("  AUDIT ITEM 14: MARKET & ECONOMIC ADVISORY AGENT (HIGH-RISK VS LOW-RISK)")
print("================================================================================")

print("\n--- RUNNING WITH HIGH-RISK CONTEXT (['pest_risk', 'high_risk']) ---")
res_high = assess_market_and_schemes(
    crop_type="Cotton",
    state="Andhra Pradesh",
    risk_context=["pest_risk", "high_risk"],
)
print(f"Top schemes in high-risk context:")
for s in res_high["schemes"].get("matched_schemes", []):
    print(f"  - {s['name']}: score={s['relevance_score']}, type={s['type']}")
print(f"\nAdvisory summary (first 300 chars):")
print(res_high["advisory"][:300] + "...")

print("\n\n--- RUNNING WITH LOW-RISK / BASELINE CONTEXT ([]) ---")
res_low = assess_market_and_schemes(
    crop_type="Cotton",
    state="Andhra Pradesh",
    risk_context=[],
)
print(f"Top schemes in low-risk / baseline context:")
for s in res_low["schemes"].get("matched_schemes", []):
    print(f"  - {s['name']}: score={s['relevance_score']}, type={s['type']}")
print(f"\nAdvisory summary (first 300 chars):")
print(res_low["advisory"][:300] + "...")

high_ins_score = next((s['relevance_score'] for s in res_high["schemes"].get("matched_schemes", []) if "YSR Free Crop Insurance" in s['name']), None)
low_ins_score = next((s['relevance_score'] for s in res_low["schemes"].get("matched_schemes", []) if "YSR Free Crop Insurance" in s['name']), None)
print(f"\nYSR Free Crop Insurance Score: High-risk context={high_ins_score} vs Low-risk context={low_ins_score}")
assert high_ins_score > low_ins_score, "High risk context must boost crop insurance score!"
print("Status: PASS (Scheme relevance score dynamically adjusts based on risk context)")
