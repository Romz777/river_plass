import time, requests, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import Point
from datetime import datetime

# ---------------------------------------
# TRUSTED BASELINE TOTAL (your reference)
# ---------------------------------------
BASELINE_TOTAL_KG_DAY = 456000  # total to distribute daily

# ---------------------------------------
# TRUSTED BASELINE PROPORTIONS (normalized)
# ---------------------------------------
BASELINE_RIVER_SHARE = {
    "Ganga":        0.596,
    "Brahmaputra":  0.272,
    "Godavari":     0.0395,
    "Krishna":      0.0291,
    "Mahanadi":     0.0264,
    "Narmada":      0.0161,
    "Cauvery":      0.0101,
    "Tapti":        0.0095,
    "Sabarmati":    0.0028
}

# ---------------------------------------
# RIVER COORDS
# ---------------------------------------
RIVERS = {
    "Ganga": (21.65, 88.08),
    "Brahmaputra": (21.70, 90.45),
    "Godavari": (16.80, 82.22),
    "Krishna": (16.20, 81.13),
    "Narmada": (21.70, 72.05),
    "Mahanadi": (20.30, 86.60),
    "Cauvery": (11.22, 79.77),
    "Tapti": (21.63, 72.77),
    "Sabarmati": (21.45, 72.30)
}

# ---------------------------------------
# OPEN-METEO CONFIG
# ---------------------------------------
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
SLEEP = 0.8

# ---------------------------------------
# FUNCTION TO FETCH WEATHER
# ---------------------------------------
def fetch_open_meteo(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly":
        "precipitation,soil_moisture_0_1cm,soil_moisture_3_9cm,pressure_msl,windspeed_10m"
    }
    r = requests.get(OPEN_METEO_URL, params=params, timeout=20)
    r.raise_for_status()
    j = r.json()["hourly"]
    i = -1

    def safe(k, default):
        arr = j.get(k, [])
        return arr[i] if arr else default

    return dict(
        precip=safe("precipitation", 0.0),
        soil_top=safe("soil_moisture_0_1cm", 0.25),
        soil_prof=safe("soil_moisture_3_9cm", 0.35),
        pressure=safe("pressure_msl", 101000.0) / 100.0,
        wind=safe("windspeed_10m", 2.0)
    )

# ---------------------------------------
# REAL-TIME WEIGHT BOOST BASED ON WEATHER
# ---------------------------------------
def compute_weather_factor(m):
    return (
        1
        + (m["precip"] / 100)
        + (0.4 * m["soil_top"])
        + (0.3 * m["soil_prof"])
        + (m["wind"] / 40)
    )

# ---------------------------------------
# MAIN EXECUTION
# ---------------------------------------
def main():
    print("\nRunning REAL-TIME predictions using Open-Meteo...\n")

    rows = []
    weather_factors = {}

    # STEP 1: FETCH WEATHER + BUILD FACTORS
    for idx, (river, (lat, lon)) in enumerate(RIVERS.items(), 1):
        print(f"[{idx}/{len(RIVERS)}] {river}: fetching weather...")
        m = fetch_open_meteo(lat, lon)
        w = compute_weather_factor(m)
        weather_factors[river] = w
        rows.append({
            "river": river,
            "lat": lat,
            "lon": lon,
            "precip_mm": m["precip"],
            "gwet_top": m["soil_top"],
            "gwet_prof": m["soil_prof"],
            "wind_ms": m["wind"],
            "storm_min_pressure": m["pressure"],
            "weather_factor": w
        })
        time.sleep(SLEEP)

    df = pd.DataFrame(rows)

    # STEP 2: APPLY WEATHER BOOST TO BASELINE SHARES
    df["adjusted_weight"] = df.apply(
        lambda r: BASELINE_RIVER_SHARE[r["river"]] * r["weather_factor"], axis=1
    )

    # NORMALIZE SO SUM = 1
    df["adjusted_weight"] = df["adjusted_weight"] / df["adjusted_weight"].sum()

    # STEP 3: FINAL PREDICTION VALUES
    df["adjusted_predicted_kg_day"] = df["adjusted_weight"] * BASELINE_TOTAL_KG_DAY
    df["predicted_tons_day"] = df["adjusted_predicted_kg_day"] / 1000

    # SAVE CSV
    df.to_csv("river_predictions_openmeteo_live.csv", index=False)
    print("\nSaved: river_predictions_openmeteo_live.csv")

    # SAVE GEOJSON
    gdf = gpd.GeoDataFrame(
        df,
        geometry=[Point(xy) for xy in zip(df.lon, df.lat)],
        crs="EPSG:4326"
    )
    gdf.to_file("river_predictions_openmeteo_live.geojson", driver="GeoJSON")

    # NATIONAL SUMMARY
    pd.DataFrame([{
        "date_utc": datetime.utcnow().isoformat(),
        "national_total_kg_day": BASELINE_TOTAL_KG_DAY
    }]).to_csv("national_leakage_summary_live.csv", index=False)

    # PRINT SORTED OUTPUT LIKE YOUR TRUSTED STYLE
    print("\nTop rivers:")
    print(df.sort_values("adjusted_predicted_kg_day", ascending=False)[
        ["river","adjusted_predicted_kg_day"]
    ].to_string(index=False))


if __name__ == "__main__":
    main()
