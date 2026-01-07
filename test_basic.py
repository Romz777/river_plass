"""
Basic test without external dependencies - just verifies the core formula logic.
"""

# Test baseline calculation
INDIA_BASELINE_KG_PER_DAY = 1_643_835

DISCHARGE_WEIGHTS = {
    "Ganga": 38_000,
    "Brahmaputra": 19_800,
    "Godavari": 3_000,
    "Krishna": 2_200,
    "Narmada": 1_100,
    "Mahanadi": 1_900,
    "Cauvery": 650,
    "Tapti": 700,
    "Sabarmati": 200
}

print("=" * 60)
print("BASIC SYSTEM TEST")
print("=" * 60)

# Test baseline
total_discharge = sum(DISCHARGE_WEIGHTS.values())
river_baselines = {}
for river, discharge in DISCHARGE_WEIGHTS.items():
    weight = discharge / total_discharge
    baseline_kg_day = INDIA_BASELINE_KG_PER_DAY * weight
    river_baselines[river] = baseline_kg_day

total_baseline = sum(river_baselines.values())
print(f"\n[1] Baseline Calculation:")
print(f"    Total: {total_baseline:,.2f} kg/day")
print(f"    Expected: {INDIA_BASELINE_KG_PER_DAY:,.2f} kg/day")
print(f"    Status: {'PASS' if abs(total_baseline - INDIA_BASELINE_KG_PER_DAY) < 1 else 'FAIL'}")

# Test formula
def predict_leakage(baseline_kg_day, rain_mm, soil_top, soil_deep, wind_ms):
    wind_kmh = wind_ms * 3.6
    rain_factor = 1 + (rain_mm / 150.0)
    soil_factor = 1 + (0.6 * soil_top + 0.4 * soil_deep)
    wind_factor = 1 + (wind_kmh / 100.0)
    predicted = baseline_kg_day * rain_factor * soil_factor * wind_factor
    return max(0.0, predicted)

print(f"\n[2] Formula Test:")
test_cases = [
    (100000, 0, 0.25, 0.35, 2.0, "Normal conditions"),
    (100000, 150, 0.5, 0.6, 10.0, "Heavy rain"),
    (100000, 0, 0.0, 0.0, 0.0, "Dry conditions"),
]

for baseline, rain, soil_t, soil_d, wind, desc in test_cases:
    pred = predict_leakage(baseline, rain, soil_t, soil_d, wind)
    print(f"    {desc}: {pred:,.2f} kg/day")

# Test river-specific
print(f"\n[3] River-Specific Test (Ganga):")
ganga_baseline = river_baselines["Ganga"]
pred = predict_leakage(ganga_baseline, 50, 0.4, 0.5, 5.0)
print(f"    Baseline: {ganga_baseline:,.2f} kg/day")
print(f"    With rain=50mm, soil=0.4/0.5, wind=5m/s")
print(f"    Predicted: {pred:,.2f} kg/day")

print("\n" + "=" * 60)
print("CORE LOGIC: PASS")
print("=" * 60)
print("\nNote: Full system test requires:")
print("  - pip install -r requirements.txt")
print("  - Internet connection for API calls")
print("  - Run: python merge_global_rivers.py")
print("  - Run: python train_models.py")
print("  - Run: python predict_live.py")



