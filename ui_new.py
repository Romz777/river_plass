# streamlit_india_map.py
"""
Interactive India dashboard for per-river plastic leakage prediction.

Features:
- Live Open-Meteo predictions per river (no API key)
- Map visualization (pydeck) with color + radius by predicted kg/day
- Table + sorting
- Option to use an existing CSV (river_predictions_openmeteo.csv)
- Timeseries panel using your uploaded merged dataset at /mnt/data/merged_final_india_dynamic.csv
- Download CSV / GeoJSON
"""

import streamlit as st
import pandas as pd
import numpy as np
import joblib
import requests
import time
import pydeck as pdk
from shapely.geometry import Point
import geopandas as gpd
from datetime import datetime

st.set_page_config(page_title="India River Plastic Dashboard", layout="wide", page_icon="🌊")

# -------------------------
# CONFIG / FILES
# -------------------------
MODEL_FILE = "XGBoost_model.pkl"
SCALER_FILE = "scaler.pkl"
FEATURE_FILE = "feature_list.txt"

# Precomputed CSV (if you already ran the prediction script)
PRECOMPUTED_CSV = "river_predictions_openmeteo.csv"
PRECOMPUTED_GEOJSON = "river_predictions_openmeteo.geojson"

# User-upload path (from conversation /dev instruction)
UPLOADED_DYNAMIC_DATA_PATH = "/mnt/data/merged_final_india_dynamic.csv"  # <- used for timeseries / baseline

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Rivers and coordinates (mout h/representative)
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

SLEEP_BETWEEN_CALLS = 0.7

# -------------------------
# Helpers
# -------------------------
@st.cache_data(ttl=600)
def load_model_artifacts():
    try:
        model = joblib.load(MODEL_FILE)
        scaler = joblib.load(SCALER_FILE)
        features = [ln.strip() for ln in open(FEATURE_FILE).read().splitlines() if ln.strip()]
        return model, scaler, features
    except Exception as e:
        st.error("Model artifacts missing or failed to load. Ensure XGBoost_model.pkl, scaler.pkl, feature_list.txt exist.")
        st.stop()

def fetch_open_meteo_hourly(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "precipitation,soil_moisture_0_1cm,soil_moisture_1_3cm,soil_moisture_3_9cm,pressure_msl,windspeed_10m"
    }
    r = requests.get(OPEN_METEO_URL, params=params, timeout=20)
    r.raise_for_status()
    j = r.json()
    hourly = j.get("hourly", {})
    # use last available hour
    idx = -1
    def safe_get(k, default):
        arr = hourly.get(k, [])
        return arr[idx] if arr else default
    return {
        "precipitation": safe_get("precipitation", 0.0),
        "soil_top": safe_get("soil_moisture_0_1cm", safe_get("soil_moisture_1_3cm", 0.25)),
        "soil_prof": safe_get("soil_moisture_3_9cm", safe_get("soil_moisture_1_3cm", 0.35)),
        "pressure_pa": safe_get("pressure_msl", 101000.0),
        "windspeed_ms": safe_get("windspeed_10m", 0.0)
    }

def ms_to_knots(ms):
    return ms * 1.943844

def predict_for_river(model, scaler, features_order, lat, lon):
    # fetch open-meteo
    try:
        met = fetch_open_meteo_hourly(lat, lon)
    except Exception as e:
        # fallback defaults
        met = {
            "precipitation": 0.0,
            "soil_top": 0.25,
            "soil_prof": 0.35,
            "pressure_pa": 101000.0,
            "windspeed_ms": 2.0
        }
    precip = float(met["precipitation"])
    gwet_top = float(met["soil_top"])
    gwet_prof = float(met["soil_prof"])
    wind_ms = float(met["windspeed_ms"])
    pressure_hpa = float(met["pressure_pa"]) / 100.0

    # convert to model features
    evp = 1.4
    storm_max_wind = ms_to_knots(wind_ms)
    storm_min_pressure = pressure_hpa

    feature_values = {
        "EVPTRNS": evp,
        "GWETPROF": gwet_prof,
        "GWETTOP": gwet_top,
        "PRECTOTCORR": precip,
        "storm_max_wind": storm_max_wind,
        "storm_min_pressure": storm_min_pressure
    }
    X = np.array([[feature_values[f] for f in features_order]], dtype=float)
    Xs = scaler.transform(X)
    pred_kg = float(model.predict(Xs)[0])
    return {
        "precip_mm": precip,
        "gwet_top": gwet_top,
        "gwet_prof": gwet_prof,
        "wind_ms": wind_ms,
        "storm_max_wind": storm_max_wind,
        "storm_min_pressure": storm_min_pressure,
        "predicted_kg_day": pred_kg,
        "predicted_tons_day": pred_kg/1000.0
    }

# -------------------------
# UI Layout
# -------------------------
st.title("🌊 India River Plastic Leakage — Live Map")
st.markdown("Interactive map showing predicted plastic leakage (kg/day) per major river mouth. Data source: Open-Meteo (hourly).")

model, scaler, feature_order = load_model_artifacts()

col1, col2 = st.columns([3,1])

with col2:
    st.header("Controls")
    use_precomputed = st.checkbox("Use existing CSV if available", value=True)
    run_live = st.button("Run Live Predictions (Open-Meteo)")
    st.markdown("---")
    st.markdown("**Files**")
    st.write(f"- Local dynamic dataset (for timeseries): `/mnt/data/merged_final_india_dynamic.csv`")
    st.write(f"- Place model files in app folder: `XGBoost_model.pkl`, `scaler.pkl`, `feature_list.txt`")
    st.markdown("---")
    st.markdown("Legend:")
    st.markdown("- Circle size ~ predicted kg/day (bigger = worse)\n- Color: green → red (low → high)")

# -------------------------
# Load data (precomputed) or run live
# -------------------------
df = None
if use_precomputed:
    try:
        df = pd.read_csv(PRECOMPUTED_CSV)
        st.success(f"Loaded precomputed predictions from `{PRECOMPUTED_CSV}` (rows: {len(df)})")
    except Exception:
        df = None

if run_live or df is None:
    st.info("Running live predictions for each river (this calls Open-Meteo). This may take ~10-20s.")
    rows = []
    progress = st.progress(0)
    total = len(RIVERS)
    i = 0
    for river, (lat, lon) in RIVERS.items():
        i += 1
        try:
            res = predict_for_river(model, scaler, feature_order, lat, lon)
        except Exception as e:
            st.warning(f"{river} prediction failed: {e}")
            res = {
                "precip_mm": 0.0, "gwet_top": 0.25, "gwet_prof": 0.35,
                "wind_ms": 2.0, "storm_max_wind": 0.0, "storm_min_pressure": 1010.0,
                "predicted_kg_day": 0.0, "predicted_tons_day": 0.0
            }
        row = {
            "river": river,
            "lat": lat,
            "lon": lon,
            "precip_mm": res["precip_mm"],
            "gwet_top": res["gwet_top"],
            "gwet_prof": res["gwet_prof"],
            "wind_ms": res["wind_ms"],
            "storm_max_wind": res["storm_max_wind"],
            "storm_min_pressure": res["storm_min_pressure"],
            "predicted_kg_day": res["predicted_kg_day"],
            "predicted_tons_day": res["predicted_tons_day"]
        }
        rows.append(row)
        progress.progress(i/total)
        time.sleep(SLEEP_BETWEEN_CALLS)
    df = pd.DataFrame(rows)
    try:
        df.to_csv(PRECOMPUTED_CSV, index=False)
    except Exception:
        pass
    st.success("Live predictions complete and saved (if writable).")

# -------------------------
# Map + Table
# -------------------------
with col1:
    st.subheader("Map & Table")
    if df is None or df.empty:
        st.warning("No predictions available. Click 'Run Live Predictions'.")
        st.stop()

    # prepare map colors/radius
    vmax = max(1.0, df["predicted_kg_day"].max())
    df["fill_color"] = df["predicted_kg_day"].apply(lambda v: [min(255, int((v/vmax)*255)), 80, 200 - min(200, int((v/vmax)*200))])
    df["radius"] = df["predicted_kg_day"].apply(lambda v: 5000 + (v/vmax)*40000)

    # pydeck
    deck = pdk.Deck(
        initial_view_state=pdk.ViewState(latitude=21.0, longitude=78.0, zoom=4.6),
        layers=[
            pdk.Layer(
                "ScatterplotLayer",
                data=df,
                get_position=["lon", "lat"],
                get_fill_color="fill_color",
                get_radius="radius",
                pickable=True
            )
        ],
        tooltip={"text": "{river}\n{predicted_kg_day} kg/day\n{predicted_tons_day} tons/day"}
    )
    st.pydeck_chart(deck, use_container_width=True)

    st.markdown("### Prediction Table")
    st.dataframe(df.sort_values("predicted_kg_day", ascending=False).reset_index(drop=True))

    # Downloads
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button("Download predictions CSV", csv_bytes, file_name="river_predictions_openmeteo_live.csv", mime="text/csv")

    # GeoJSON export
    try:
        gdf = gpd.GeoDataFrame(df, geometry=[Point(xy) for xy in zip(df.lon, df.lat)], crs="EPSG:4326")
        gjson = gdf.to_json()
        st.download_button("Download GeoJSON", gjson.encode("utf-8"), file_name="river_predictions_openmeteo_live.geojson", mime="application/geo+json")
    except Exception as e:
        st.warning("GeoJSON export unavailable: " + str(e))

# -------------------------
# Timeseries / historical panel using your uploaded dataset
# -------------------------
st.markdown("---")
st.header("Historical / Timeseries (optional)")

try:
    hist_df = pd.read_csv(UPLOADED_DYNAMIC_DATA_PATH)
    st.markdown(f"Loaded uploaded dynamic dataset: `{UPLOADED_DYNAMIC_DATA_PATH}` (rows: {len(hist_df)})")
    # If file has date, plot plastic_leakage or dynamic target
    maybe_date_cols = [c for c in hist_df.columns if "date" in c.lower()]
    if maybe_date_cols:
        date_col = maybe_date_cols[0]
        hist_df[date_col] = pd.to_datetime(hist_df[date_col], errors="coerce")
        # choose target column
        target_col = "plastic_leakage" if "plastic_leakage" in hist_df.columns else ("dynamic_risk" if "dynamic_risk" in hist_df.columns else None)
        if target_col:
            plot_df = hist_df[[date_col, target_col]].dropna().sort_values(date_col)
            st.line_chart(plot_df.set_index(date_col)[target_col])
            st.caption("Timeseries of the dynamic plastic leakage target from your uploaded dataset.")
        else:
            st.info("No `plastic_leakage` or `dynamic_risk` column found in uploaded dataset to chart.")
    else:
        st.info("Uploaded dataset has no date-like column to plot.")
except FileNotFoundError:
    st.info(f"No uploaded dataset found at `{UPLOADED_DYNAMIC_DATA_PATH}` — skip timeseries.")
except Exception as e:
    st.warning("Failed to load uploaded dataset: " + str(e))

st.markdown("----")
st.caption("This dashboard uses Open-Meteo (free, no key) for hourly weather + soil moisture. Predictions are model outputs; treat them as decision-support estimates.")
