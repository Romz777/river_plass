import requests
import pandas as pd
from datetime import datetime, timedelta

# ------------ CONFIG ------------
NUM_DAYS = 250
TIMEZONE = "Asia/Kolkata"

# ------------ STEP 1: LOAD MISMANAGED PLASTIC DATA ------------
df = pd.read_csv("C:\\Users\\Sarka\\OneDrive\\Desktop\\Plastic prediction\\mismanaged_plasticwaste.csv")

india_row = df[df["Country"] == "India"]
if india_row.empty:
    raise ValueError("India not found in dataset")

# ✅ Correct unit handling:
# The column is in tonnes/year, NOT million tonnes.
mpw_2019_tonnes = india_row["Total_MismanagedPlasticWaste_2019 (millionT)"].values[0]

# ✅ Convert tonnes/year → kg/day
mpw_kg_per_day_india = (mpw_2019_tonnes * 1000) / 365.0

# ------------ STEP 2: RIVERS & COORDINATES ------------
rivers = {
    "Ganga": (25.3, 82.9),
    "Brahmaputra": (26.1, 91.7),
    "Godavari": (17.0, 81.8),
    "Krishna": (16.4, 80.6),
    "Narmada": (22.9, 76.0),
    "Mahanadi": (21.5, 83.9),
    "Yamuna": (28.6, 77.2),
    "Kaveri": (12.1, 78.0),
    "Tapti": (21.2, 73.0)
}

num_rivers = len(rivers)

# ✅ Equal split (later we can replace with basin weighting)
base_kg_per_day_per_river = mpw_kg_per_day_india / num_rivers

# ------------ STEP 3: FETCH WEATHER ------------
def fetch_weather(lat, lon):
    end = datetime.today()
    start = end - timedelta(days=NUM_DAYS)
    
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}"
        f"&start_date={start.date()}&end_date={end.date()}"
        "&daily=precipitation_sum,wind_speed_10m_max"
        f"&timezone={TIMEZONE}"
    )
    
    r = requests.get(url)
    r.raise_for_status()
    data = r.json()
    
    daily = data["daily"]
    
    return pd.DataFrame({
        "date": daily["time"],
        "rain_mm": daily["precipitation_sum"],
        "wind_max_m_s": daily["wind_speed_10m_max"]
    })

# ------------ STEP 4: LEAKAGE MODEL ------------
def predict_leakage(base, rain, wind, alpha=0.015, beta=0.01):
    return base * (1 + alpha * rain + beta * wind)

# ------------ STEP 5: BUILD FINAL DATASET ------------
all_data = []

for river, (lat, lon) in rivers.items():
    print(f"Fetching weather for {river} ...")
    w = fetch_weather(lat, lon)
    
    w["river"] = river
    w["base_plastic_kg_day"] = base_kg_per_day_per_river
    w["predicted_leakage_kg_day"] = predict_leakage(
        base_kg_per_day_per_river,
        w["rain_mm"],
        w["wind_max_m_s"]
    )
    
    all_data.append(w)

result = pd.concat(all_data, ignore_index=True)

# Order columns
result = result[[
    "date",
    "river",
    "rain_mm",
    "wind_max_m_s",
    "base_plastic_kg_day",
    "predicted_leakage_kg_day"
]]

output_path = "predicted_river_plastic_250days_FIXED.csv"
result.to_csv(output_path, index=False)

print(f"\n✅ FIXED Dataset Saved: {output_path}")
print(result.head())
