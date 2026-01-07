"""
predict_live.py
Fetches real-time weather data from Open-Meteo and predicts daily plastic leakage.

This script:
1. Fetches current weather data for all 9 Indian river mouths
2. Uses physics-based formula to predict leakage
3. Generates CSV and GeoJSON outputs
4. Creates national summary

Output files:
- river_predictions_live.csv
- river_predictions_live.geojson
- national_summary_live.csv
"""

import requests
import pandas as pd
import geopandas as gpd
import numpy as np
from shapely.geometry import Point
from datetime import datetime
import time

from land_plastic_config import (
    load_state_plastic,
    compute_state_river_baselines,
    get_river_total_baselines,
)

# ============================================================
# CONFIGURATION
# ============================================================

# River coordinates (mouth locations)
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

# Open-Meteo API
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
SLEEP_BETWEEN_CALLS = 0.8

# Output files
OUTPUT_CSV = "river_predictions_live.csv"
OUTPUT_GEOJSON = "river_predictions_live.geojson"
OUTPUT_SUMMARY = "national_summary_live.csv"

# ============================================================
# FETCH WEATHER DATA
# ============================================================
def fetch_weather_data(lat, lon):
    """
    Fetch current weather data from Open-Meteo forecast API.
    
    Note: Forecast API doesn't support soil_moisture in daily aggregation,
    so we estimate it from precipitation.
    
    Returns dictionary with:
    - precipitation_sum (mm)
    - soil_moisture_0_1cm (0-1) - estimated from precipitation
    - soil_moisture_1_3cm (0-1) - estimated from precipitation
    - windspeed_10m_max (m/s)
    """
    # Request only parameters that are supported by forecast API
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "precipitation_sum,windspeed_10m_max",
        "timezone": "UTC"
    }
    
    try:
        response = requests.get(OPEN_METEO_URL, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        daily = data.get("daily", {})
        
        # Get today's values (first day in forecast)
        if daily.get("time") and len(daily["time"]) > 0:
            precip = daily.get("precipitation_sum", [0.0])[0] or 0.0
            wind = daily.get("windspeed_10m_max", [2.0])[0] or 2.0
            
            # Estimate soil moisture from precipitation
            # Higher precipitation = higher soil moisture
            # Base moisture + precipitation influence
            base_top = 0.25 + min(0.3, precip / 200.0)  # Cap at 0.55
            base_deep = 0.35 + min(0.25, precip / 250.0)  # Cap at 0.60
            soil_top = min(1.0, max(0.0, base_top))
            soil_deep = min(1.0, max(0.0, base_deep))
            
            return {
                "date": daily["time"][0],
                "precipitation_sum": precip,
                "soil_moisture_0_1cm": soil_top,
                "soil_moisture_1_3cm": soil_deep,
                "windspeed_10m_max": wind
            }
        else:
            # Fallback if no data
            return {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "precipitation_sum": 0.0,
                "soil_moisture_0_1cm": 0.25,
                "soil_moisture_1_3cm": 0.35,
                "windspeed_10m_max": 2.0
            }
            
    except requests.exceptions.HTTPError as e:
        # Try to get error details
        error_msg = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                error_msg += f" - {error_detail}"
            except:
                pass
        print(f"  ⚠ Error fetching weather for ({lat}, {lon}): {error_msg}")
        # Return default values
        return {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "precipitation_sum": 0.0,
            "soil_moisture_0_1cm": 0.25,
            "soil_moisture_1_3cm": 0.35,
            "windspeed_10m_max": 2.0
        }
    except Exception as e:
        print(f"  ⚠ Error fetching weather for ({lat}, {lon}): {e}")
        # Return default values
        return {
            "date": datetime.now().strftime("%Y-%m-%d"),
            "precipitation_sum": 0.0,
            "soil_moisture_0_1cm": 0.25,
            "soil_moisture_1_3cm": 0.35,
            "windspeed_10m_max": 2.0
        }

# ============================================================
# PREDICTION FORMULA
# ============================================================
def predict_leakage(baseline_kg_day, rain_mm, soil_top, soil_deep, wind_ms):
    """
    Predict plastic leakage using physics-based formula.
    
    Formula:
    Leakage = Baseline * (1 + Rain/150) * (1 + 0.6*TopSoil + 0.4*DeepSoil) * (1 + Wind/100)
    
    Args:
        baseline_kg_day: Baseline leakage for the river (kg/day)
        rain_mm: Precipitation sum (mm)
        soil_top: Top soil moisture 0-1cm (0-1)
        soil_deep: Deep soil moisture 1-3cm (0-1)
        wind_ms: Wind speed max (m/s) - will be converted to km/h
    
    Returns:
        Predicted leakage in kg/day (clamped to minimum 0)
    """
    # Convert wind from m/s to km/h
    wind_kmh = wind_ms * 3.6
    
    # Apply formula
    rain_factor = 1 + (rain_mm / 150.0)
    soil_factor = 1 + (0.6 * soil_top + 0.4 * soil_deep)
    wind_factor = 1 + (wind_kmh / 100.0)
    
    predicted = baseline_kg_day * rain_factor * soil_factor * wind_factor
    
    # Clamp to minimum 0
    return max(0.0, predicted)

# ============================================================
# MAIN EXECUTION
# ============================================================
def main():
    print("=" * 60)
    print("Real-Time Plastic Leakage Prediction for Indian Rivers")
    print("=" * 60)
    
    # Calculate river baselines from land plastic
    state_df, river_state_baselines, river_baselines = compute_state_river_baselines()
    total_land_plastic_kg_day = state_df["plastic_kg_day"].sum()
    
    print(f"\nIndia Total Land Plastic Baseline: {total_land_plastic_kg_day:,.0f} kg/day")
    print(f"Fetching real-time weather data from Open-Meteo...\n")
    
    # Collect predictions
    predictions = []
    
    for idx, (river, (lat, lon)) in enumerate(RIVERS.items(), 1):
        print(f"[{idx}/{len(RIVERS)}] Processing {river}...")
        
        # Fetch weather
        weather = fetch_weather_data(lat, lon)
        
        contributing = river_state_baselines.get(river, [])
        if not contributing:
            print(f"  ⚠ No contributing states mapped for {river}, skipping.")
            continue
        
        for contrib in contributing:
            state = contrib["state"]
            baseline_state_river = contrib["baseline_kg_day"]
            
            predicted_kg_day = predict_leakage(
                baseline_state_river,
                weather["precipitation_sum"],
                weather["soil_moisture_0_1cm"],
                weather["soil_moisture_1_3cm"],
                weather["windspeed_10m_max"]
            )
            
            predictions.append({
                "date": weather["date"],
                "state": state,
                "river": river,
                "lat": lat,
                "lon": lon,
                "precip_mm": weather["precipitation_sum"],
                "soil_top": weather["soil_moisture_0_1cm"],
                "soil_prof": weather["soil_moisture_1_3cm"],
                "wind_ms": weather["windspeed_10m_max"],
                "land_plastic_baseline_kg_day": baseline_state_river,
                "predicted_kg_day": predicted_kg_day,
                "predicted_tons_day": predicted_kg_day / 1000.0
            })
        
        time.sleep(SLEEP_BETWEEN_CALLS)
    
    # Create DataFrame
    df = pd.DataFrame(predictions)
    df = df.sort_values("predicted_kg_day", ascending=False).reset_index(drop=True)
    
    # Save CSV
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"\n✓ Saved {OUTPUT_CSV}")
    
    # Save GeoJSON
    gdf = gpd.GeoDataFrame(
        df,
        geometry=[Point(xy) for xy in zip(df["lon"], df["lat"])],
        crs="EPSG:4326"
    )
    gdf.to_file(OUTPUT_GEOJSON, driver="GeoJSON")
    print(f"✓ Saved {OUTPUT_GEOJSON}")
    
    # National summary (sum over all state-river pairs)
    national_total = df["predicted_kg_day"].sum()
    summary_df = pd.DataFrame([{
        "date": df["date"].iloc[0],
        "national_total_kg_day": national_total,
        "national_total_tons_day": national_total / 1000.0,
        "num_rivers": len(df)
    }])
    summary_df.to_csv(OUTPUT_SUMMARY, index=False)
    print(f"✓ Saved {OUTPUT_SUMMARY}")
    
    # Display results
    print("\n" + "=" * 60)
    print("Prediction Results")
    print("=" * 60)
    print(f"\nNational Total: {national_total:,.2f} kg/day ({national_total/1000:,.2f} tons/day)")
    print("\nRiver-wise Predictions (sorted by leakage):")
    print(df[["river", "predicted_kg_day", "predicted_tons_day", "precip_mm", "wind_ms"]].to_string(index=False))
    
    return df

if __name__ == "__main__":
    main()

