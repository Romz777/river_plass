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
    STATE_RIVER_WEIGHTS,
)
# ============================================================
# CONFIGURATION
# ============================================================
st.set_page_config(
    page_title="India River Plastic Leakage Dashboard",
    layout="wide",
    page_icon="🌊"
)

# River mouth coordinates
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

# Approximate state centroids (for land hotspot visualization)
# These are coarse, but enough to show where plastic is generated on land.
STATE_CENTROIDS = {
    "Uttar Pradesh":     (26.5, 80.5),
    "Bihar":             (25.7, 85.4),
    "West Bengal":       (23.3, 87.3),
    "Uttarakhand":       (30.1, 79.0),
    "Haryana":           (29.2, 76.0),
    "Delhi":             (28.6, 77.2),
    "Assam":             (26.2, 92.9),
    "Arunachal Pradesh": (27.1, 93.6),
    "Odisha":            (20.3, 85.8),
    "Chhattisgarh":      (21.3, 82.0),
    "Jharkhand":         (23.6, 85.3),
    "Madhya Pradesh":    (23.5, 78.4),
    "Gujarat":           (22.7, 71.6),
    "Rajasthan":         (26.9, 73.8),
    "Maharashtra":       (19.8, 75.3),
    "Telangana":         (17.9, 79.6),
    "Andhra Pradesh":    (15.9, 79.7),
    "Karnataka":         (14.6, 75.9),
    "Tamil Nadu":        (11.1, 78.7),
    "Kerala":            (10.3, 76.3),
}

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Output files
OUTPUT_CSV = "river_predictions_live.csv"
OUTPUT_GEOJSON = "river_predictions_live.geojson"

# ============================================================
# HELPER FUNCTIONS
# ============================================================
def calculate_river_baselines():
    """Calculate baseline kg/day for each river from land plastic."""
    _, _, river_baselines = compute_state_river_baselines()
    return river_baselines


def build_land_hotspots_df() -> pd.DataFrame:
    """
    Build a DataFrame of land plastic hotspots using state centroids.

    Columns:
    - state
    - lat, lon
    - plastic_kg_day
    - contributing_rivers (comma-separated list of rivers)
    """
    state_df = load_state_plastic()
    rows = []
    for _, row in state_df.iterrows():
        state = row["state"]
        plastic_kg_day = row["plastic_kg_day"]
        coords = STATE_CENTROIDS.get(state)
        if not coords:
            continue
        lat, lon = coords
        
        # Get contributing rivers for this state
        river_weights = STATE_RIVER_WEIGHTS.get(state, {})
        if river_weights:
            contributing_rivers = ", ".join(sorted(river_weights.keys()))
        else:
            contributing_rivers = "N/A"
        
        rows.append({
            "state": state,
            "lat": lat,
            "lon": lon,
            "plastic_kg_day": plastic_kg_day,
            "plastic_tons_day": plastic_kg_day / 1000.0,
            "contributing_rivers": contributing_rivers,
        })
    return pd.DataFrame(rows)


def fetch_weather_data(lat, lon):
    """Fetch current weather data from Open-Meteo."""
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
        if daily.get("time") and len(daily["time"]) > 0:
            precip = daily.get("precipitation_sum", [0.0])[0] or 0.0
            wind = daily.get("windspeed_10m_max", [2.0])[0] or 2.0

            # Estimate soil moisture from precipitation
            base_top = 0.25 + min(0.3, precip / 200.0)
            base_deep = 0.35 + min(0.25, precip / 250.0)
            soil_top = min(1.0, max(0.0, base_top))
            soil_deep = min(1.0, max(0.0, base_deep))

            return {
                "date": daily["time"][0],
                "precipitation_sum": precip,
                "soil_moisture_0_1cm": soil_top,
                "soil_moisture_1_3cm": soil_deep,
                "windspeed_10m_max": wind
            }
    except Exception:
        pass

    # Fallback defaults
    return {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "precipitation_sum": 0.0,
        "soil_moisture_0_1cm": 0.25,
        "soil_moisture_1_3cm": 0.35,
        "windspeed_10m_max": 2.0
    }


def predict_leakage(baseline_kg_day, rain_mm, soil_top, soil_deep, wind_ms):
    """Predict plastic leakage using physics-based formula."""
    wind_kmh = wind_ms * 3.6
    rain_factor = 1 + (rain_mm / 150.0)
    soil_factor = 1 + (0.6 * soil_top + 0.4 * soil_deep)
    wind_factor = 1 + (wind_kmh / 100.0)
    predicted = baseline_kg_day * rain_factor * soil_factor * wind_factor
    return max(0.0, predicted)


def run_live_predictions():
    """Run live predictions for all rivers."""
    river_baselines = calculate_river_baselines()
    predictions = []

    progress_bar = st.progress(0)
    status_text = st.empty()

    for idx, (river, (lat, lon)) in enumerate(RIVERS.items(), 1):
        status_text.text(f"Fetching data for {river}... ({idx}/{len(RIVERS)})")
        weather = fetch_weather_data(lat, lon)
        baseline = river_baselines[river]
        predicted_kg_day = predict_leakage(
            baseline,
            weather["precipitation_sum"],
            weather["soil_moisture_0_1cm"],
            weather["soil_moisture_1_3cm"],
            weather["windspeed_10m_max"]
        )
        predictions.append({
            "date": weather["date"],
            "river": river,
            "lat": lat,
            "lon": lon,
            "precip_mm": weather["precipitation_sum"],
            "soil_top": weather["soil_moisture_0_1cm"],
            "soil_prof": weather["soil_moisture_1_3cm"],
            "wind_ms": weather["windspeed_10m_max"],
            "baseline_kg_day": baseline,
            "predicted_kg_day": predicted_kg_day,
            "predicted_tons_day": predicted_kg_day / 1000.0
        })
        progress_bar.progress(idx / len(RIVERS))
        time.sleep(0.5)

    progress_bar.empty()
    status_text.empty()

    df = pd.DataFrame(predictions)
    df = df.sort_values("predicted_kg_day", ascending=False).reset_index(drop=True)

    # Save files
    df.to_csv(OUTPUT_CSV, index=False)
    gdf = gpd.GeoDataFrame(
        df,
        geometry=[Point(xy) for xy in zip(df["lon"], df["lat"])],
        crs="EPSG:4326"
    )
    gdf.to_file(OUTPUT_GEOJSON, driver="GeoJSON")

    return df

# ============================================================
# MAIN DASHBOARD
# ============================================================
def main():
    st.title("🌊 India River Plastic Leakage Prediction Dashboard")
    st.markdown("---")

    # Sidebar
    with st.sidebar:
        st.header("Navigation")
        mode = st.radio(
            "Select Mode",
            ["Live Predictions", "Manual Input", "View Saved Data"]
        )

    # Main content
    if mode == "Live Predictions":
        st.header("Real-Time Predictions")

        if st.button("🔄 Run Live Predictions", type="primary"):
            with st.spinner("Fetching weather data and computing predictions..."):
                df = run_live_predictions()
                st.session_state['predictions_df'] = df
                st.success("✅ Predictions completed!")

        if 'predictions_df' in st.session_state:
            df = st.session_state['predictions_df']
            display_results(df)

    elif mode == "Manual Input":
        st.header("Manual Input Prediction")

        col1, col2 = st.columns(2)

        with col1:
            river = st.selectbox("Select River", list(RIVERS.keys()))
            rain_mm = st.number_input("Rainfall (mm)", min_value=0.0, value=0.0, step=0.1)
            soil_top = st.slider("Top Soil Moisture (0-1)", 0.0, 1.0, 0.25, 0.01)

        with col2:
            soil_deep = st.slider("Deep Soil Moisture (0-1)", 0.0, 1.0, 0.35, 0.01)
            wind_ms = st.number_input("Wind Speed (m/s)", min_value=0.0, value=2.0, step=0.1)

        if st.button("Predict", type="primary"):
            river_baselines = calculate_river_baselines()
            baseline = river_baselines[river]
            predicted = predict_leakage(baseline, rain_mm, soil_top, soil_deep, wind_ms)

            st.success(f"**Predicted Leakage: {predicted:,.2f} kg/day ({predicted/1000:,.2f} tons/day)**")

            st.markdown("### Prediction Details")
            st.json({
                "River": river,
                "Baseline (kg/day)": f"{baseline:,.2f}",
                "Rainfall (mm)": rain_mm,
                "Top Soil Moisture": soil_top,
                "Deep Soil Moisture": soil_deep,
                "Wind Speed (m/s)": wind_ms,
                "Predicted Leakage (kg/day)": f"{predicted:,.2f}",
                "Predicted Leakage (tons/day)": f"{predicted/1000:,.2f}"
            })

    elif mode == "View Saved Data":
        st.header("View Saved Predictions")

        if os.path.exists(OUTPUT_CSV):
            df = pd.read_csv(OUTPUT_CSV)
            display_results(df)
        else:
            st.warning("No saved predictions found. Please run 'Live Predictions' first.")

    # Footer
    st.markdown("---")
    st.markdown("**Formula:** `Leakage = Baseline × (1 + Rain/150) × (1 + 0.6×TopSoil + 0.4×DeepSoil) × (1 + Wind/100)`")


def display_results(df):
    """Display prediction results with map and table."""
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("National Total", f"{df['predicted_kg_day'].sum():,.0f} kg/day")
    with col2:
        st.metric("National Total", f"{df['predicted_kg_day'].sum()/1000:,.2f} tons/day")
    with col3:
        st.metric("Top River", df.iloc[0]['river'])
    with col4:
        st.metric("Top River Leakage", f"{df.iloc[0]['predicted_kg_day']:,.0f} kg/day")

    # Map visualization
    st.subheader("Map Visualization")

    # Normalize river leakage values for visualization
    max_leakage = df['predicted_kg_day'].max()
    min_leakage = df['predicted_kg_day'].min()

    df['radius'] = 5000 + (df['predicted_kg_day'] / max_leakage) * 45000
    df['color_r'] = ((df['predicted_kg_day'] - min_leakage) / (max_leakage - min_leakage + 1)) * 255
    df['color_g'] = 50
    df['color_b'] = 255 - df['color_r']
    df['color_a'] = 180

    # 🔹 NEW: Land hotspots based on state-level land plastic
    land_df = build_land_hotspots_df()
    if not land_df.empty:
        max_plastic = land_df["plastic_kg_day"].max()
        min_plastic = land_df["plastic_kg_day"].min()
        # Smaller circles than rivers, orange-red scale
        land_df["radius"] = 15000 + (land_df["plastic_kg_day"] / max_plastic) * 35000
        land_df["color_r"] = 200 + ((land_df["plastic_kg_day"] - min_plastic) / (max_plastic - min_plastic + 1)) * 55
        land_df["color_g"] = 120
        land_df["color_b"] = 30
        land_df["color_a"] = 140
        land_df["plastic_kg_day_str"] = land_df["plastic_kg_day"].round(0).apply(lambda x: f"{x:,.0f}")
        land_df["plastic_tons_day_str"] = land_df["plastic_tons_day"].round(2).astype(str)

    # Pre-format strings for river tooltip (pydeck can't handle :,.0f)
    df["predicted_kg_day_str"] = df["predicted_kg_day"].round(0).apply(lambda x: f"{x:,.0f}")
    df["predicted_tons_day_str"] = (df["predicted_kg_day"] / 1000.0).round(2).apply(lambda x: f"{x:,.2f}")
    df["precip_mm_str"] = df["precip_mm"].round(1).astype(str)
    df["wind_ms_str"] = df["wind_ms"].round(1).astype(str)
    
    # Pre-format strings for land hotspot tooltip
    if not land_df.empty:
        land_df["plastic_kg_day_str"] = land_df["plastic_kg_day"].round(0).apply(lambda x: f"{x:,.0f}")
        land_df["plastic_tons_day_str"] = land_df["plastic_tons_day"].round(2).apply(lambda x: f"{x:,.2f}")

    # Create custom tooltip HTML columns for each layer
    df["tooltip_html"] = df.apply(
        lambda row: (
            f"<b>River:</b> {row['river']}<br/>"
            f"<b>Leakage:</b> {row['predicted_kg_day_str']} kg/day ({row['predicted_tons_day_str']} tons/day)<br/>"
            f"<b>Rain:</b> {row['precip_mm_str']} mm<br/>"
            f"<b>Wind:</b> {row['wind_ms_str']} m/s"
        ),
        axis=1
    )
    
    if not land_df.empty:
        land_df["tooltip_html"] = land_df.apply(
            lambda row: (
                f"<b>State:</b> {row['state']}<br/>"
                f"<b>Land Plastic:</b> {row['plastic_kg_day_str']} kg/day ({row['plastic_tons_day_str']} tons/day)<br/>"
                f"<b>Contributing to:</b> {row['contributing_rivers']}"
            ),
            axis=1
        )

    # River leakage layer (blue-ish circles along river mouths)
    river_layer = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position=["lon", "lat"],
        get_radius="radius",
        get_fill_color="[color_r, color_g, color_b, color_a]",
        pickable=True,
        auto_highlight=True,
        name="River Leakage",
    )

    # Land hotspot layer (orange-red circles along state centroids)
    layers = [river_layer]
    if not land_df.empty:
        land_layer = pdk.Layer(
            "ScatterplotLayer",
            data=land_df,
            get_position=["lon", "lat"],
            get_radius="radius",
            get_fill_color="[color_r, color_g, color_b, color_a]",
            pickable=True,
            auto_highlight=True,
            name="Land Plastic Hotspots",
        )
        layers.append(land_layer)

    # Set view over India
    view_state = pdk.ViewState(
        latitude=22.0,
        longitude=80.0,
        zoom=4.5,
        pitch=0
    )

    # Use tooltip_html column for both layers
    r = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        tooltip={
            "html": "{tooltip_html}",
            "style": {"backgroundColor": "rgba(0, 0, 0, 0.8)", "color": "white", "padding": "8px"},
        },
    )
    st.pydeck_chart(r)

    # Table
    st.subheader("River-wise Predictions")
    display_df = df[["river", "predicted_kg_day", "predicted_tons_day",
                     "precip_mm", "soil_top", "soil_prof", "wind_ms"]].copy()
    display_df.columns = ["River", "Leakage (kg/day)", "Leakage (tons/day)",
                          "Rainfall (mm)", "Top Soil", "Deep Soil", "Wind (m/s)"]
    st.dataframe(display_df, use_container_width=True)

    # Download buttons
    st.subheader("Download Results")
    col1, col2 = st.columns(2)

    with col1:
        csv_data = df.to_csv(index=False)
        st.download_button(
            label="📥 Download CSV",
            data=csv_data,
            file_name=OUTPUT_CSV,
            mime="text/csv"
        )

    with col2:
        if os.path.exists(OUTPUT_GEOJSON):
            with open(OUTPUT_GEOJSON, 'r') as f:
                geojson_data = f.read()
            st.download_button(
                label="📥 Download GeoJSON",
                data=geojson_data,
                file_name=OUTPUT_GEOJSON,
                mime="application/json"
            )


if __name__ == "__main__":
    main()
