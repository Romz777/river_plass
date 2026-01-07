# predict_and_allocate_openmeteo.py
"""
Updated version (only this file changed as requested).

WHAT THIS DOES (improvements):
 - Fetches Open-Meteo weather + soil moisture for each river mouth (no API key)
 - Builds per-river vulnerability scores from local weather + discharge
 - Uses your trained national ML model (scaler + model) to predict a national total (kg/day)
   then allocates that national total across rivers using the vulnerability scores so each
   river gets a realistic, dynamic share (instead of identical numbers).
 - Falls back to a scientifically-constructed dynamic formula if model/scaler not available.
 - Saves outputs:
    - river_predictions_openmeteo.csv
    - river_predictions_openmeteo.geojson
    - national_leakage_summary.csv

NOTES:
 - You must have the model files in the same folder:
     XGBoost_model.pkl  scaler.pkl  feature_list.txt
 - Local dataset path used to extract country plastic_value baseline:
     merged_final_india_dynamic.csv (path set below)
 - IBTrACS path optional; if present, we override local wind/pressure with true cyclone points.
 - Tunable parameters are commented below (BASE_RIVER_SHARE, ALLOCATION_WEIGHTS, etc.).
"""

import time
import math
import requests
import numpy as np
import pandas as pd
import joblib
import geopandas as gpd
from shapely.geometry import Point
from datetime import datetime, date
import os

# ---------------- USER / FILE CONFIG ----------------
MODEL_FILE = "XGBoost_model.pkl"
SCALER_FILE = "scaler.pkl"
FEATURE_FILE = "feature_list.txt"

# Use uploaded dynamic dataset path (you uploaded this earlier)
DATASET_PATH = r"C:\Users\Sarka\OneDrive\Desktop\Plastic prediction\merged_final_india_dynamic.csv"

# Optional: IBTrACS local CSV path (if you want storm matching)
IBTRACS_PATH = r"C:\Users\Sarka\OneDrive\Desktop\Plastic prediction\ibtracs.WP.list.v04r01.csv"

# Output files
OUT_RIVER_CSV = "river_predictions_openmeteo.csv"
OUT_RIVER_GEOJSON = "river_predictions_openmeteo.geojson"
OUT_NATIONAL_SUMMARY = "national_leakage_summary.csv"

# River mouth coordinates (India) — add/remove rivers as needed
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

# If you want to also compute allocation based on discharge, set realistic discharge values (m^3/s)
RIVER_DISCHARGE = {
    "Ganga": 38000.0,
    "Brahmaputra": 19800.0,
    "Godavari": 3000.0,
    "Krishna": 2200.0,
    "Narmada": 1100.0,
    "Mahanadi": 1900.0,
    "Cauvery": 650.0,
    "Tapti": 700.0,
    "Sabarmati": 200.0
}

# Open-Meteo hourly endpoint template (no API key)
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# pause between API calls (avoid being throttled)
SLEEP_BETWEEN_CALLS = 0.9

# ---------------- TUNABLE GLOBAL PARAMETERS ----------------
# Fraction of country's daily mismanaged plastic that is expected to be mobilized to rivers
# as a baseline on a "typical" day (before weather multipliers). Use conservative value.
BASE_RIVER_SHARE = 0.03   # 3% of country's mismanaged-plastic/day goes into river systems baseline

# How much the local weather/storm influences the river's vulnerability (used in allocation weights)
# These are relative multipliers (higher -> more influence)
ALPHA_PRECIP = 1.0    # weight for precipitation (normalized)
ALPHA_GWTOP = 0.8     # weight for topsoil wetness
ALPHA_GWPROF = 0.6    # weight for deep soil wetness
ALPHA_WIND = 0.6      # weight for storm wind intensity
ALPHA_PRESS = 0.6     # weight for low storm pressure (inverted)

# Minimum/maximum clamps for normalized terms
PRECIP_CLAMP = 150.0  # mm/day mapped to 1.0
WIND_CLAMP = 200.0    # knots mapped to 1.0
PRESS_REF = 1013.0    # reference pressure (hPa)

# ---------------- helpers ----------------
def ms_to_knots(ms):
    # 1 m/s = 1.943844 knots
    return ms * 1.943844

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1 = math.radians(lat1); phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1); dl = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dl/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def fetch_open_meteo(lat, lon):
    params = {
        "latitude": float(lat),
        "longitude": float(lon),
        "hourly": ",".join([
            "precipitation",
            "soil_moisture_0_1cm",
            "soil_moisture_1_3cm",
            "soil_moisture_3_9cm",
            "pressure_msl",
            "windspeed_10m"
        ]),
        "timezone":"UTC"
    }
    r = requests.get(OPEN_METEO_URL, params=params, timeout=20)
    r.raise_for_status()
    j = r.json()
    if "hourly" not in j or not j["hourly"]:
        raise RuntimeError("Open-Meteo returned no hourly block")
    # take the last hour available (closest to now)
    idx = -1
    hourly = j["hourly"]
    def safe_get(key):
        arr = hourly.get(key, None)
        if not arr:
            return None
        try:
            return arr[idx]
        except Exception:
            return None
    precip = safe_get("precipitation") or 0.0
    # soil moisture fallbacks (use best available)
    soil_01 = safe_get("soil_moisture_0_1cm")
    soil_13 = safe_get("soil_moisture_1_3cm")
    soil_39 = safe_get("soil_moisture_3_9cm")
    soil_top = soil_01 if soil_01 is not None else (soil_13 if soil_13 is not None else 0.25)
    soil_prof = soil_39 if soil_39 is not None else (soil_13 if soil_13 is not None else 0.35)
    pressure_pa = safe_get("pressure_msl") or 101000.0
    wind_ms = safe_get("windspeed_10m") or 0.0
    return {
        "precipitation_mm": float(precip),
        "soil_top": float(soil_top),
        "soil_prof": float(soil_prof),
        "pressure_pa": float(pressure_pa),
        "wind_ms": float(wind_ms)
    }

# IBTrACS loader (optional)
def load_ibtracs(path):
    if path is None or not os.path.exists(path):
        return None
    try:
        df = pd.read_csv(path, low_memory=False)
        df.columns = [c.upper() for c in df.columns]
        if "ISO_TIME" in df.columns:
            df["DATE"] = pd.to_datetime(df["ISO_TIME"], errors="coerce").dt.date
        return df
    except Exception:
        return None

def storm_params_from_ibtracs(ibdf, lat, lon, day, max_km=200):
    if ibdf is None:
        return None
    dfday = ibdf[ibdf.get("DATE") == pd.to_datetime(day).date()]
    if dfday.empty or "LAT" not in dfday.columns:
        return None
    dfday = dfday.copy()
    dfday["DIST_KM"] = dfday.apply(lambda r: haversine_km(lat, lon, float(r["LAT"]), float(r["LON"])), axis=1)
    near = dfday[dfday["DIST_KM"] <= max_km]
    if near.empty:
        return None
    wind_cols = [c for c in ["WMO_WIND","WIND","MWS","WIND_KT"] if c in near.columns]
    pres_cols = [c for c in ["WMO_PRES","PRESS","PRES"] if c in near.columns]
    max_wind = 0.0
    min_pres = 1012.0
    if wind_cols:
        max_wind = near[wind_cols[0]].max(skipna=True)
    if pres_cols:
        min_pres = near[pres_cols[0]].min(skipna=True)
    if pd.isna(max_wind):
        max_wind = 0.0
    if pd.isna(min_pres):
        min_pres = 1012.0
    return float(max_wind), float(min_pres)

# ---------------- MAIN ----------------
def main():
    # 1) Try to load the saved ML artifacts (model + scaler + feature list)
    model = None
    scaler = None
    feature_names = None
    try:
        if os.path.exists(MODEL_FILE) and os.path.exists(SCALER_FILE) and os.path.exists(FEATURE_FILE):
            model = joblib.load(MODEL_FILE)
            scaler = joblib.load(SCALER_FILE)
            with open(FEATURE_FILE) as f:
                feature_names = [ln.strip() for ln in f.readlines() if ln.strip()]
            print("Loaded ML artifacts.")
            print("Feature order:", feature_names)
        else:
            print("ML artifacts not found - will use fallback dynamic allocation formula.")
    except Exception as e:
        print("Failed to load ML artifacts:", e)
        model = None
        scaler = None
        feature_names = None

    # 2) Load local dataset (to get country-level plastic_value baseline if available)
    base_plastic_country = None
    try:
        if os.path.exists(DATASET_PATH):
            ds = pd.read_csv(DATASET_PATH)
            if "plastic_value" in ds.columns and len(ds) > 0:
                # use last non-null plastic_value
                pv = ds["plastic_value"].dropna()
                if len(pv) > 0:
                    base_plastic_country = float(pv.iloc[-1])
                    print("Found country-level plastic_value in local dataset:", base_plastic_country, "tons/year")
    except Exception as e:
        print("Error loading local dataset:", e)

    # If no country plast value, we can't invent it — use a conservative default (Lebreton India ~ ?)
    if base_plastic_country is None:
        # conservative fallback (tons/year) — you should replace with real Lebreton value if possible
        base_plastic_country = 500000.0   # example fallback (500k tons/year) — adjust as needed
        print("No country plastic_value found; using fallback base_plastic_country =", base_plastic_country, "tons/year")

    # convert to kg/day baseline for country
    country_daily_kg = (base_plastic_country * 1000.0) / 365.0

    # baseline river daily total (sum of all rivers baseline) = country_daily_kg * BASE_RIVER_SHARE
    baseline_total_rivers_kg = country_daily_kg * BASE_RIVER_SHARE

    # compute discharge-based weights for rivers (so bigger rivers receive larger share of baseline)
    discharges = np.array([RIVER_DISCHARGE.get(r, 1.0) for r in RIVERS.keys()], dtype=float)
    discharge_weights = discharges / discharges.sum()

    # load IBTrACS if present
    ibtracs = load_ibtracs(IBTRACS_PATH)
    if ibtracs is not None:
        print("Loaded IBTrACS rows:", len(ibtracs))
    else:
        print("IBTrACS not available or failed to load (storm matching disabled).")

    rows = []
    today = date.today()
    # iterate rivers and fetch Open-Meteo data
    for i, (river, (lat, lon)) in enumerate(RIVERS.items(), start=1):
        print(f"[{i}/{len(RIVERS)}] Fetching Open-Meteo for {river} ({lat},{lon}) ...", end=" ")
        try:
            met = fetch_open_meteo(lat, lon)
            precip = float(met["precipitation_mm"])
            gwet_top = float(met["soil_top"])
            gwet_prof = float(met["soil_prof"])
            pressure_hpa = float(met["pressure_pa"]) / 100.0
            wind_ms = float(met["wind_ms"])
            print("OK")
        except Exception as e:
            print("FAILED:", e)
            precip = 0.0
            gwet_top = 0.25
            gwet_prof = 0.35
            pressure_hpa = 1010.0
            wind_ms = 2.0

        # storm override from IBTrACS (if present)
        storm_override = None
        if ibtracs is not None:
            try:
                storm_override = storm_params_from_ibtracs(ibtracs, lat, lon, today)
            except Exception:
                storm_override = None
        if storm_override:
            storm_max_wind = storm_override[0]
            storm_min_pressure = storm_override[1]
        else:
            storm_max_wind = ms_to_knots(wind_ms)  # convert to knots to keep consistent units
            storm_min_pressure = pressure_hpa

        # Build per-river vulnerability score (higher -> river more likely to receive mobilized plastic)
        # Normalize precipitation and wind
        precip_norm = min(1.0, precip / PRECIP_CLAMP)
        wind_norm = min(1.0, storm_max_wind / WIND_CLAMP)
        press_norm_inv = max(0.0, min(1.0, (PRESS_REF - storm_min_pressure) / (PRESS_REF - 950.0)))  # relative low pressure effect

        # discharge weight for this river
        w_dis = discharge_weights[list(RIVERS.keys()).index(river)]

        # vulnerability combines discharge (transport capacity) and weather-driven mobilization
        vulnerability = (
            w_dis * (1.0 + ALPHA_PRECIP * precip_norm + ALPHA_GWTOP * gwet_top +
                    ALPHA_GWPROF * gwet_prof + ALPHA_WIND * wind_norm + ALPHA_PRESS * press_norm_inv)
        )

        rows.append({
            "river": river,
            "lat": lat,
            "lon": lon,
            "precip_mm": precip,
            "gwet_top": gwet_top,
            "gwet_prof": gwet_prof,
            "wind_ms": wind_ms,
            "storm_max_wind": storm_max_wind,
            "storm_min_pressure": storm_min_pressure,
            "discharge_m3s": RIVER_DISCHARGE.get(river, np.nan),
            "discharge_weight": w_dis,
            "vulnerability_raw": vulnerability
        })

        time.sleep(SLEEP_BETWEEN_CALLS)

    df = pd.DataFrame(rows)

    # Normalize vulnerability scores to get allocation fractions
    df["vul_sum"] = df["vulnerability_raw"].sum()
    if df["vul_sum"].iloc[0] == 0 or df["vul_sum"].sum() == 0:
        # avoid zero-division: fallback to discharge weights
        alloc_weights = discharge_weights
        print("Vulnerability sum is zero -> falling back to discharge-based allocation.")
    else:
        alloc_weights = (df["vulnerability_raw"] / df["vulnerability_raw"].sum()).values

    df["allocation_weight"] = alloc_weights

    # 3) Predict national total using ML model (if available). The ML model was trained earlier to predict
    #    India-level dynamic leakage (kg/day). We will use the last-row features from your dataset (if present)
    predicted_national_total = None
    if model is not None and scaler is not None and feature_names is not None:
        # try to get latest feature vector from your dataset (DATASET_PATH)
        try:
            ds = pd.read_csv(DATASET_PATH)
            # attempt to construct feature vector from last row (feature names must be present)
            last = ds.iloc[-1]
            Xvec = []
            missing_feature = False
            for fn in feature_names:
                if fn in last and not pd.isna(last[fn]):
                    Xvec.append(float(last[fn]))
                else:
                    # If feature missing in dataset, we try an aggregate: use mean across rivers from df we computed
                    if fn.lower() in ["prectotcorr","prectot","precipitation","precipitation_mm"]:
                        Xvec.append(float(df["precip_mm"].mean()))
                    elif fn.upper() in ["EVPTRNS","EVPTRN","EVAP","EVPTR"]:
                        # compute a simple proxy from wind_ms and solar approximation -> keep conservative
                        Xvec.append(1.2)
                    elif fn.upper() == "GWETTOP":
                        Xvec.append(float(df["gwet_top"].mean()))
                    elif fn.upper() == "GWETPROF":
                        Xvec.append(float(df["gwet_prof"].mean()))
                    elif fn.lower() in ["storm_max_wind"]:
                        Xvec.append(float(df["storm_max_wind"].max()))
                    elif fn.lower() in ["storm_min_pressure"]:
                        Xvec.append(float(df["storm_min_pressure"].min()))
                    else:
                        Xvec.append(0.0)
            Xarr = np.array([Xvec], dtype=float)
            Xs = scaler.transform(Xarr)
            predicted_national_total = float(model.predict(Xs)[0])
            print("Predicted national total (ML model) = {:.2f} kg/day".format(predicted_national_total))
        except Exception as e:
            print("Could not compute ML national prediction (fallback):", e)
            predicted_national_total = None

    # fallback national total = baseline_total_rivers_kg * mean vulnerability multiplier
    if predicted_national_total is None:
        # compute an adjusted baseline: baseline_total_rivers_kg multiplied by average vulnerability factor
        avg_vul_multiplier = 1.0 + ALPHA_PRECIP * (df["precip_mm"].mean() / PRECIP_CLAMP) \
                             + ALPHA_GWTOP * df["gwet_top"].mean() + ALPHA_GWPROF * df["gwet_prof"].mean()
        predicted_national_total = baseline_total_rivers_kg * avg_vul_multiplier
        print("Fallback national total (formula) = {:.2f} kg/day".format(predicted_national_total))

    # allocate national total to rivers by allocation_weight
    df["predicted_kg_day"] = df["allocation_weight"] * predicted_national_total
    df["predicted_tons_day"] = df["predicted_kg_day"] / 1000.0

    # Also compute discharge-based allocation as alternative
    discharge_arr = np.array([RIVER_DISCHARGE.get(r, 1.0) for r in df["river"]], dtype=float)
    discharge_weights_local = discharge_arr / discharge_arr.sum()
    df["discharge_allocated_kg_day"] = predicted_national_total * discharge_weights_local
    df["discharge_allocated_tons_day"] = df["discharge_allocated_kg_day"] / 1000.0

    # Save CSV + GeoJSON
    df_sorted = df.sort_values("predicted_kg_day", ascending=False).reset_index(drop=True)
    df_sorted.to_csv(OUT_RIVER_CSV, index=False)
    print("Saved:", OUT_RIVER_CSV)

    try:
        gdf = gpd.GeoDataFrame(df_sorted, geometry=[Point(xy) for xy in zip(df_sorted.lon, df_sorted.lat)], crs="EPSG:4326")
        gdf.to_file(OUT_RIVER_GEOJSON, driver="GeoJSON")
        print("Saved:", OUT_RIVER_GEOJSON)
    except Exception as e:
        print("GeoJSON save failed (geopandas):", e)

    # national summary
    summary = {
        "date_utc": [datetime.utcnow().isoformat()],
        "national_total_predicted_kg_day": [predicted_national_total],
        "n_rivers": [len(df_sorted)],
        "base_plastic_country_tons_per_year": [base_plastic_country],
        "baseline_total_rivers_kg_day": [baseline_total_rivers_kg]
    }
    pd.DataFrame(summary).to_csv(OUT_NATIONAL_SUMMARY, index=False)
    print("Saved:", OUT_NATIONAL_SUMMARY)

    print("\nTop rivers (by predicted_kg_day):\n")
    print(df_sorted[["river","predicted_kg_day","predicted_tons_day","discharge_allocated_kg_day"]].to_string(index=False, float_format="%.2f"))

if __name__ == "__main__":
    main()
