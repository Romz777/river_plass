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

# Import Early-Warning System modules
from risk_engine import compute_risk_score, is_high_risk, get_risk_level
from basin_mapping import get_states_for_river
from alert_engine import notify_ngos

# ============================================================
# CONFIGURATION & THEME
# ============================================================
st.set_page_config(
    page_title="India River Plastic Leakage Monitor",
    layout="wide",
    page_icon="🌊",
)


def inject_global_styles() -> None:
    """
    Light-touch UI styling to make the dashboard feel more polished
    without looking over-designed or artificial.
    """
    st.markdown(
        """
        <style>
        /* Overall background and typography */
        .main {
            background-color: #0b1120;
            color: #e5e7eb;
        }
        section[data-testid="stSidebar"] {
            background-color: #020617;
            border-right: 1px solid #1f2937;
        }
        [data-testid="stHeader"] {
            background: linear-gradient(90deg, #020617, #0f172a);
            border-bottom: 1px solid #1f2937;
        }

        /* Headings */
        h1, h2, h3 {
            font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }

        /* Buttons */
        .stButton>button {
            border-radius: 999px;
            padding: 0.5rem 1.3rem;
            border: 1px solid #38bdf8;
            background: radial-gradient(circle at top left, #38bdf8, #0369a1);
            color: white;
            font-weight: 500;
        }
        .stButton>button:hover {
            border-color: #a5f3fc;
            box-shadow: 0 0 0 1px #0ea5e9;
        }

        /* Cards / metrics */
        [data-testid="stMetric"] {
            background-color: #020617;
            padding: 0.75rem 1rem;
            border-radius: 0.75rem;
            border: 1px solid #1f2937;
        }

        /* Tables */
        .stDataFrame {
            border-radius: 0.75rem;
            overflow: hidden;
            border: 1px solid #1f2937;
        }
        </style>
        """,
        unsafe_allow_html=True,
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
    "Sabarmati": (21.45, 72.30),
}

# River paths for map visualization (approximate courses, upstream to mouth)
RIVER_PATHS = {
    "Ganga": [
        (30.0, 79.0),
        (28.6, 77.2),
        (26.5, 83.0),
        (24.0, 88.0),
        (21.65, 88.08),
    ],
    "Brahmaputra": [
        (28.0, 95.0),
        (27.0, 93.0),
        (26.0, 91.0),
        (24.0, 90.0),
        (21.70, 90.45),
    ],
    "Godavari": [
        (19.8, 73.5),
        (18.0, 76.5),
        (17.0, 79.5),
        (16.80, 82.22),
    ],
    "Krishna": [
        (18.3, 75.0),
        (17.2, 77.5),
        (16.20, 81.13),
    ],
    "Narmada": [
        (22.7, 81.8),
        (22.0, 76.0),
        (21.70, 72.05),
    ],
    "Mahanadi": [
        (21.5, 81.8),
        (20.5, 84.5),
        (20.30, 86.60),
    ],
    "Cauvery": [
        (12.4, 75.7),
        (11.5, 77.8),
        (11.22, 79.77),
    ],
    "Tapti": [
        (21.0, 78.5),
        (21.3, 74.5),
        (21.63, 72.77),
    ],
    "Sabarmati": [
        (23.4, 73.6),
        (22.8, 72.8),
        (21.45, 72.30),
    ],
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
        rows.append({
            "state": state,
            "lat": lat,
            "lon": lon,
            "plastic_kg_day": plastic_kg_day,
            "plastic_tons_day": plastic_kg_day / 1000.0,
        })
    return pd.DataFrame(rows)


def build_river_paths_df() -> pd.DataFrame:
    """Build a DataFrame of river paths for PathLayer (path = list of [lon, lat])."""
    rows = []
    for river, coords in RIVER_PATHS.items():
        rows.append({
            "river": river,
            "path": [[lon, lat] for lat, lon in coords],
            "tooltip_html": f"<b>River path:</b> {river}",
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
    """Run live predictions for all rivers with risk detection and alerts."""
    river_baselines = calculate_river_baselines()
    state_df = load_state_plastic()
    
    # Calculate max land plastic for normalization
    max_land_plastic = state_df["plastic_kg_day"].max() if not state_df.empty else 1.0
    
    predictions = []
    alert_results = []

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
        
        # Calculate land plastic for affected states
        affected_states = get_states_for_river(river)
        land_plastic_kg_day = state_df[
            state_df["state"].isin(affected_states)
        ]["plastic_kg_day"].sum() if affected_states else 0.0
        
        # Calculate risk score
        risk_score = compute_risk_score(
            predicted_kg_day,
            baseline,
            land_plastic_kg_day,
            weather["precipitation_sum"],
            max_land_plastic
        )
        
        # Check if high risk and send alerts
        is_high = is_high_risk(risk_score)
        risk_level = get_risk_level(risk_score)
        
        alert_info = None
        if is_high:
            status_text.text(f"⚠️ High risk detected for {river}! Sending alerts...")
            alert_info = notify_ngos(river, predicted_kg_day, risk_score)
            alert_results.append({
                "river": river,
                "risk_score": risk_score,
                "alert_sent": True,
                "ngos_notified": alert_info.get("ngos_notified", 0),
                "emails_sent": alert_info.get("emails_sent", 0),
                "sms_sent": alert_info.get("sms_sent", 0),
            })
        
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
            "predicted_tons_day": predicted_kg_day / 1000.0,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "is_high_risk": is_high
        })
        progress_bar.progress(idx / len(RIVERS))
        time.sleep(0.5)

    progress_bar.empty()
    status_text.empty()

    df = pd.DataFrame(predictions)
    df = df.sort_values("predicted_kg_day", ascending=False).reset_index(drop=True)

    # Store alert results in session state
    if alert_results:
        st.session_state['alert_results'] = alert_results

    # Save files
    df.to_csv(OUTPUT_CSV, index=False)
    gdf = gpd.GeoDataFrame(
        df,
        geometry=[Point(xy) for xy in zip(df["lon"], df["lat"])],
        crs="EPSG:4326"
    )
    gdf.to_file(OUTPUT_GEOJSON, driver="GeoJSON")

    return df

def main():
    inject_global_styles()

    # Top header
    st.markdown(
        """
        <div style="display:flex;flex-direction:column;gap:0.25rem;margin-bottom:0.75rem;">
          <div style="font-size:0.9rem;color:#9ca3af;letter-spacing:0.08em;text-transform:uppercase;">
            Early‑warning dashboard
          </div>
          <div style="font-size:1.9rem;font-weight:600;color:#e5e7eb;">
            India River Plastic Leakage
          </div>
          <div style="font-size:0.95rem;color:#9ca3af;max-width:720px;">
            Live estimates of river‑borne plastic leakage across major Indian rivers, with risk
            assessment and NGO alerting when thresholds are exceeded.
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("")

    # Sidebar navigation
    with st.sidebar:
        st.markdown("### Views")
        mode = st.radio(
            "Select a view",
            ["Live predictions", "Manual scenario", "Saved runs"],
            index=0,
        )

        st.markdown("---")
        st.markdown(
            "**Email alerts**\n\n"
            "If alerts are not sending, check:\n"
            "- `ALERT_EMAIL` and `ALERT_PASSWORD`\n"
            "- `data/ngos_india.csv` exists\n"
        )

    # Main content
    if mode == "Live predictions":
        st.subheader("Live predictions for all rivers")
        st.caption(
            "Fetches current weather from Open‑Meteo, runs the physics‑based model, "
            "computes risk scores, and sends NGO alerts when risk is high."
        )

        if st.button("Run live predictions", type="primary"):
            with st.spinner("Fetching weather data and computing predictions…"):
                df = run_live_predictions()
                st.session_state["predictions_df"] = df
                st.success("Predictions completed.")

                # Show alert notifications if any high-risk events detected
                if "alert_results" in st.session_state and st.session_state["alert_results"]:
                    st.warning(
                        f"{len(st.session_state['alert_results'])} high‑risk event(s) detected. "
                        "Email alerts have been triggered."
                    )
                    with st.expander("Alert details"):
                        for alert in st.session_state["alert_results"]:
                            st.write(
                                f"**{alert['river']}** — "
                                f"Risk score {alert['risk_score']:.2f}, "
                                f"{alert['ngos_notified']} NGOs notified, "
                                f"{alert['emails_sent']} emails sent, "
                                f"{alert.get('sms_sent', 0)} SMS sent"
                            )

        if "predictions_df" in st.session_state:
            df = st.session_state["predictions_df"]
            display_results(df)

    elif mode == "Manual scenario":
        st.subheader("Manual scenario")
        st.caption(
            "Test custom rainfall, soil moisture, and wind assumptions for a single river. "
            "If the scenario is high‑risk, you can trigger NGO alerts from here."
        )

        col1, col2 = st.columns(2)

        with col1:
            river = st.selectbox("River", list(RIVERS.keys()))
            rain_mm = st.number_input("Rainfall (mm)", min_value=0.0, value=0.0, step=0.1)
            soil_top = st.slider("Top soil moisture (0–1)", 0.0, 1.0, 0.25, 0.01)

        with col2:
            soil_deep = st.slider("Deep soil moisture (0–1)", 0.0, 1.0, 0.35, 0.01)
            wind_ms = st.number_input("Wind speed (m/s)", min_value=0.0, value=2.0, step=0.1)

        if st.button("Run scenario", type="primary"):
            river_baselines = calculate_river_baselines()
            baseline = river_baselines[river]
            predicted = predict_leakage(baseline, rain_mm, soil_top, soil_deep, wind_ms)

            # Calculate risk score
            state_df = load_state_plastic()
            affected_states = get_states_for_river(river)
            max_land_plastic = state_df["plastic_kg_day"].max() if not state_df.empty else 1.0
            land_plastic_kg_day = (
                state_df[state_df["state"].isin(affected_states)]["plastic_kg_day"].sum()
                if affected_states
                else 0.0
            )

            risk_score = compute_risk_score(
                predicted,
                baseline,
                land_plastic_kg_day,
                rain_mm,
                max_land_plastic,
            )
            risk_level = get_risk_level(risk_score)
            is_high = is_high_risk(risk_score)

            # Display results
            if is_high:
                st.error(f"High‑risk scenario. Risk score {risk_score:.2f} ({risk_level}).")
            else:
                st.success(
                    f"Estimated leakage: {predicted:,.2f} kg/day "
                    f"({predicted/1000:,.2f} tons/day)."
                )
                st.info(f"Risk score {risk_score:.2f} ({risk_level}).")

            st.markdown("### Scenario details")
            result_dict = {
                "River": river,
                "Baseline (kg/day)": f"{baseline:,.2f}",
                "Rainfall (mm)": rain_mm,
                "Top soil moisture": soil_top,
                "Deep soil moisture": soil_deep,
                "Wind speed (m/s)": wind_ms,
                "Predicted leakage (kg/day)": f"{predicted:,.2f}",
                "Predicted leakage (tons/day)": f"{predicted/1000:,.2f}",
                "Risk score": f"{risk_score:.2f}",
                "Risk level": risk_level,
                "High risk": is_high,
            }
            st.json(result_dict)

            # Option to send alert manually if high risk
            if is_high:
                if st.button("Send NGO alerts for this scenario", type="primary"):
                    with st.spinner("Sending alerts to NGOs…"):
                        alert_info = notify_ngos(river, predicted, risk_score)
                        emails_sent = alert_info.get("emails_sent", 0)
                        sms_sent = alert_info.get("sms_sent", 0)

                        if emails_sent > 0 or sms_sent > 0:
                            parts = []
                            if emails_sent > 0:
                                parts.append(f"{emails_sent} email(s)")
                            if sms_sent > 0:
                                parts.append(f"{sms_sent} SMS(s)")
                            st.success(f"Alerts sent: {', '.join(parts)}.")
                        else:
                            st.warning(
                                "No alerts sent. Check email credentials and NGO data "
                                "(`ALERT_EMAIL`, `ALERT_PASSWORD`, and `data/ngos_india.csv`)."
                            )

    elif mode == "Saved runs":
        st.subheader("Saved runs")
        st.caption("Reload and explore predictions saved to CSV from previous live runs.")

        if os.path.exists(OUTPUT_CSV):
            df = pd.read_csv(OUTPUT_CSV)
            display_results(df)
        else:
            st.warning("No saved predictions found. Run a live prediction first.")

    # Footer
    st.markdown("---")
    st.markdown(
        "Model formula: "
        "`Leakage = Baseline × (1 + Rain/150) × (1 + 0.6×TopSoil + 0.4×DeepSoil) × (1 + Wind/100)`"
    )


def display_results(df):
    """Display prediction results with map and table."""
    # Summary metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("National Total", f"{df['predicted_kg_day'].sum():,.0f} kg/day")
    with col2:
        st.metric("National Total", f"{df['predicted_kg_day'].sum()/1000:,.2f} tons/day")
    with col3:
        st.metric("Top River", df.iloc[0]['river'])
    with col4:
        st.metric("Top River Leakage", f"{df.iloc[0]['predicted_kg_day']:,.0f} kg/day")
    with col5:
        high_risk_count = df['is_high_risk'].sum() if 'is_high_risk' in df.columns else 0
        st.metric("High-Risk Events", high_risk_count, delta=None)

    # Map visualization
    st.subheader("Map Visualization")

    # Normalize river leakage values for visualization
    max_leakage = df['predicted_kg_day'].max()
    min_leakage = df['predicted_kg_day'].min()

    df['radius'] = 5000 + (df['predicted_kg_day'] / max_leakage) * 45000
    
    # Color coding: Red for high-risk, blue gradient for normal
    if 'is_high_risk' in df.columns:
        df['color_r'] = df.apply(
            lambda row: 255 if row['is_high_risk'] else ((row['predicted_kg_day'] - min_leakage) / (max_leakage - min_leakage + 1)) * 255,
            axis=1
        )
        df['color_g'] = df.apply(
            lambda row: 0 if row['is_high_risk'] else 50,
            axis=1
        )
        df['color_b'] = df.apply(
            lambda row: 0 if row['is_high_risk'] else 255 - ((row['predicted_kg_day'] - min_leakage) / (max_leakage - min_leakage + 1)) * 255,
            axis=1
        )
    else:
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
        land_df["tooltip_html"] = land_df.apply(
            lambda row: (
                f"<b>State:</b> {row['state']}<br/>"
                f"Land plastic: {row['plastic_kg_day_str']} kg/day<br/>"
                f"({row['plastic_tons_day_str']} tons/day)"
            ),
            axis=1,
        )

    # Pre-format strings for river tooltip (pydeck can't handle :,.0f)
    df["predicted_kg_day_str"] = df["predicted_kg_day"].round(0).apply(lambda x: f"{x:,.0f}")
    df["precip_mm_str"] = df["precip_mm"].round(1).astype(str)
    df["wind_ms_str"] = df["wind_ms"].round(1).astype(str)
    
    # Add risk score to tooltip if available
    if 'risk_score' in df.columns:
        df["risk_score_str"] = df["risk_score"].round(2).astype(str)
        df["risk_level_str"] = df["risk_level"].astype(str)

    # River path layer (lines showing approximate river courses)
    river_paths_df = build_river_paths_df()
    river_path_layer = pdk.Layer(
        "PathLayer",
        data=river_paths_df,
        get_path="path",
        get_color=[30, 144, 255, 160],
        width_min_pixels=2,
        pickable=False,
        auto_highlight=False,
        name="River paths",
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
    layers = [river_path_layer, river_layer]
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

    # Build a pre-rendered tooltip string.
    # This avoids pydeck not substituting multiple `{field}` placeholders.
    if "risk_score" in df.columns:
        df["tooltip_html"] = df.apply(
            lambda row: (
                f"<b>River:</b> {row['river']}<br/>"
                f"Leakage: {row['predicted_kg_day_str']} kg/day<br/>"
                f"Risk Score: {row['risk_score_str']} ({row['risk_level_str']})<br/>"
                f"Rain: {row['precip_mm_str']} mm<br/>"
                f"Wind: {row['wind_ms_str']} m/s"
            ),
            axis=1,
        )
    else:
        df["tooltip_html"] = df.apply(
            lambda row: (
                f"<b>River:</b> {row['river']}<br/>"
                f"Leakage: {row['predicted_kg_day_str']} kg/day<br/>"
                f"Rain: {row['precip_mm_str']} mm<br/>"
                f"Wind: {row['wind_ms_str']} m/s"
            ),
            axis=1,
        )

    tooltip = {
        "html": "{tooltip_html}",
        "style": {"backgroundColor": "rgba(0, 0, 0, 0.7)", "color": "white"},
    }

    r = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        tooltip=tooltip,
    )
    st.pydeck_chart(r)

    # Table
    st.subheader("River-wise Predictions")
    
    # Prepare display dataframe with risk information
    if 'risk_score' in df.columns:
        display_df = df[["river", "predicted_kg_day", "predicted_tons_day",
                         "risk_score", "risk_level", "is_high_risk",
                         "precip_mm", "soil_top", "soil_prof", "wind_ms"]].copy()
        display_df.columns = ["River", "Leakage (kg/day)", "Leakage (tons/day)",
                              "Risk Score", "Risk Level", "High Risk",
                              "Rainfall (mm)", "Top Soil", "Deep Soil", "Wind (m/s)"]
    else:
        display_df = df[["river", "predicted_kg_day", "predicted_tons_day",
                         "precip_mm", "soil_top", "soil_prof", "wind_ms"]].copy()
        display_df.columns = ["River", "Leakage (kg/day)", "Leakage (tons/day)",
                              "Rainfall (mm)", "Top Soil", "Deep Soil", "Wind (m/s)"]
    
    # Format dataframe for display with styling
    styled_df = display_df.copy()
    if 'High Risk' in styled_df.columns:
        def highlight_high_risk(row):
            if row['High Risk']:
                return ['background-color: #ffcccc'] * len(row)
            return [''] * len(row)
        styled_df = styled_df.style.apply(highlight_high_risk, axis=1)
    
    st.dataframe(styled_df, use_container_width=True)
    
    # Show high-risk rivers with badges
    if 'is_high_risk' in df.columns and df['is_high_risk'].any():
        st.subheader("⚠️ High-Risk Rivers")
        high_risk_df = df[df['is_high_risk']][["river", "predicted_kg_day", "risk_score", "risk_level"]].copy()
        for _, row in high_risk_df.iterrows():
            st.error(f"🚨 **{row['river']}**: Risk Score {row['risk_score']:.2f} ({row['risk_level']}) | "
                    f"Predicted Leakage: {row['predicted_kg_day']:,.0f} kg/day")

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
