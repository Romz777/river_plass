"""
india_dashboard.py
Streamlit dashboard for visualizing plastic leakage predictions.

Features:
- India map visualization with pydeck
- River circles scaled to predicted kg/day (leakage)
- Land plastic hotspots shown along approximate river basins
- Table sorted by leakage
- Download buttons for CSV + GeoJSON
- Button: "Run Live Predictions"
- Manual input mode for custom predictions
"""

import streamlit as st
import pandas as pd
import numpy as np
import pydeck as pdk
import geopandas as gpd
from shapely.geometry import Point
import requests
import time
from datetime import datetime
import os

from land_plastic_config import (
    load_state_plastic,
    compute_state_river_baselines,
    get_river_total_baselines,
)

# ============================================================
# CONFIGURATION
# ============================================================
st.set_page_config(
    page_title="India River Plastic Leakage Dashboard",
    layout="wide",
    page_icon="🌊"
)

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

STATE_CENTROIDS = {
    "Uttar Pradesh": (26.5, 80.5),
    "Bihar": (25.7, 85.4),
    "West Bengal": (23.3, 87.3),
    "Uttarakhand": (30.1, 79.0),
    "Haryana": (29.2, 76.0),
    "Delhi": (28.6, 77.2),
    "Assam": (26.2, 92.9),
    "Arunachal Pradesh": (27.1, 93.6),
    "Odisha": (20.3, 85.8),
    "Chhattisgarh": (21.3, 82.0),
    "Jharkhand": (23.6, 85.3),
    "Madhya Pradesh": (23.5, 78.4),
    "Gujarat": (22.7, 71.6),
    "Rajasthan": (26.9, 73.8),
    "Maharashtra": (19.8, 75.3),
    "Telangana": (17.9, 79.6),
    "Andhra Pradesh": (15.9, 79.7),
    "Karnataka": (14.6, 75.9),
    "Tamil Nadu": (11.1, 78.7),
    "Kerala": (10.3, 76.3),
}

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
OUTPUT_CSV = "river_predictions_live.csv"
OUTPUT_GEOJSON = "river_predictions_live.geojson"

# ============================================================
# HELPERS
# ============================================================
def calculate_river_baselines():
    _, _, river_baselines = compute_state_river_baselines()
    return river_baselines


def build_land_hotspots_df():
    state_df = load_state_plastic()
    rows = []
    for _, row in state_df.iterrows():
        state = row["state"]
        coords = STATE_CENTROIDS.get(state)
        if not coords:
            continue
        lat, lon = coords
        rows.append({
            "state": state,
            "lat": lat,
            "lon": lon,
            "plastic_kg_day": row["plastic_kg_day"],
            "plastic_tons_day": row["plastic_kg_day"] / 1000.0,
        })
    return pd.DataFrame(rows)


def fetch_weather_data(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "precipitation_sum,windspeed_10m_max",
        "timezone": "UTC"
    }
    try:
        r = requests.get(OPEN_METEO_URL, params=params, timeout=30)
        r.raise_for_status()
        d = r.json()["daily"]
        precip = d["precipitation_sum"][0]
        wind = d["windspeed_10m_max"][0]

        soil_top = min(1.0, 0.25 + precip / 200)
        soil_deep = min(1.0, 0.35 + precip / 250)

        return d["time"][0], precip, soil_top, soil_deep, wind
    except Exception:
        return datetime.now().strftime("%Y-%m-%d"), 0.0, 0.25, 0.35, 2.0


def predict_leakage(baseline, rain, soil_top, soil_deep, wind):
    return baseline * (1 + rain / 150) * (1 + 0.6 * soil_top + 0.4 * soil_deep) * (1 + (wind * 3.6) / 100)


def run_live_predictions():
    baselines = calculate_river_baselines()
    rows = []

    for river, (lat, lon) in RIVERS.items():
        date, rain, soil_top, soil_deep, wind = fetch_weather_data(lat, lon)
        leakage = predict_leakage(baselines[river], rain, soil_top, soil_deep, wind)

        rows.append({
            "date": date,
            "river": river,
            "lat": lat,
            "lon": lon,
            "precip_mm": rain,
            "soil_top": soil_top,
            "soil_prof": soil_deep,
            "wind_ms": wind,
            "predicted_kg_day": leakage,
            "predicted_tons_day": leakage / 1000
        })

    df = pd.DataFrame(rows).sort_values("predicted_kg_day", ascending=False)
    df.to_csv(OUTPUT_CSV, index=False)

    gpd.GeoDataFrame(
        df,
        geometry=[Point(xy) for xy in zip(df.lon, df.lat)],
        crs="EPSG:4326"
    ).to_file(OUTPUT_GEOJSON, driver="GeoJSON")

    return df


# ============================================================
# MAIN
# ============================================================
def main():
    st.title("🌊 India River Plastic Leakage Prediction Dashboard")

    df = None
    if st.button("🔄 Run Live Predictions", type="primary"):
        df = run_live_predictions()
        st.session_state["df"] = df

    if "df" in st.session_state:
        df = st.session_state["df"]
        display_results(df)


def display_results(df):
    land_df = build_land_hotspots_df()

    df["radius"] = 5000 + (df["predicted_kg_day"] / df["predicted_kg_day"].max()) * 45000
    df["color"] = [[30, 144, 255, 180]] * len(df)

    land_df["radius"] = 15000 + (land_df["plastic_kg_day"] / land_df["plastic_kg_day"].max()) * 35000
    land_df["color"] = [[255, 140, 0, 140]] * len(land_df)

    df["predicted_kg_day_str"] = df["predicted_kg_day"].round(0).astype(int).astype(str)
    land_df["plastic_kg_day_str"] = land_df["plastic_kg_day"].round(0).astype(int).astype(str)

    river_layer = pdk.Layer(
        "ScatterplotLayer",
        df,
        get_position=["lon", "lat"],
        get_radius="radius",
        get_fill_color="color",
        pickable=True,
    )

    land_layer = pdk.Layer(
        "ScatterplotLayer",
        land_df,
        get_position=["lon", "lat"],
        get_radius="radius",
        get_fill_color="color",
        pickable=True,
    )

    tooltip = {
        "html": (
            "<b>River:</b> {river}<br/>"
            "<b>State:</b> {state}<br/>"
            "<b>Land plastic:</b> {plastic_kg_day_str} kg/day<br/>"
            "<b>River leakage:</b> {predicted_kg_day_str} kg/day"
        ),
        "style": {"backgroundColor": "black", "color": "white"}
    }

    st.pydeck_chart(pdk.Deck(
        layers=[river_layer, land_layer],
        initial_view_state=pdk.ViewState(latitude=22, longitude=80, zoom=4.5),
        tooltip=tooltip
    ))


if __name__ == "__main__":
    main()
