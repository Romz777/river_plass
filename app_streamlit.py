import streamlit as st
import numpy as np
import joblib

# -----------------------------------------------------------
# LOAD ARTIFACTS (MODELS, SCALER, FEATURE LIST)
# -----------------------------------------------------------
scaler = joblib.load("scaler.pkl")
feature_names = [f.strip() for f in open("feature_list.txt").read().splitlines()]

models = {
    "Linear Regression": joblib.load("LinearRegression_model.pkl"),
    "Random Forest": joblib.load("RandomForest_model.pkl"),
    "SVR": joblib.load("SVR_model.pkl"),
    "KNN": joblib.load("KNN_model.pkl"),
    "XGBoost": joblib.load("XGBoost_model.pkl"),
}

# -----------------------------------------------------------
# FRIENDLY LABELS FOR UI DISPLAY
# -----------------------------------------------------------
friendly_labels = {
    "EVPTRNS": "Evapotranspiration (mm/day)",
    "GWETPROF": "Deep Soil Moisture (0–1)",
    "GWETTOP": "Top Soil Moisture (0–1)",
    "PRECTOTCORR": "Rainfall (mm/day)",
    "storm_max_wind": "Storm Max Wind (km/h)",
    "storm_min_pressure": "Storm Min Pressure (hPa)"
}

reverse_labels = {v: k for k, v in friendly_labels.items()}

# -----------------------------------------------------------
# STREAMLIT PAGE CONFIG
# -----------------------------------------------------------
st.set_page_config(
    page_title="Plastic Leakage Predictor",
    page_icon="🌊",
    layout="centered"
)

st.title("🌊 Plastic Leakage Prediction System (India)")
st.caption("Predict daily plastic leakage into rivers/oceans using environmental & storm conditions.")

st.markdown("### Select Input Mode")
mode = st.radio("", ["Manual Entry", "Use Scenario Presets"], horizontal=True)

inputs = {}

# -----------------------------------------------------------
# SCENARIO PRESETS — REALISTIC, CLEAN
# -----------------------------------------------------------
scenarios = {
    "Normal Day": {
        "EVPTRNS": 2.5,
        "GWETPROF": 0.40,
        "GWETTOP": 0.32,
        "PRECTOTCORR": 5.2,
        "storm_max_wind": 8,
        "storm_min_pressure": 1005
    },
    "Monsoon Heavy Rain": {
        "EVPTRNS": 1.8,
        "GWETPROF": 0.68,
        "GWETTOP": 0.77,
        "PRECTOTCORR": 65.0,
        "storm_max_wind": 12,
        "storm_min_pressure": 1000
    },
    "Cyclone Event": {
        "EVPTRNS": 0.9,
        "GWETPROF": 0.85,
        "GWETTOP": 0.94,
        "PRECTOTCORR": 210.0,
        "storm_max_wind": 135,
        "storm_min_pressure": 945
    },
    "Dry Day": {
        "EVPTRNS": 4.5,
        "GWETPROF": 0.10,
        "GWETTOP": 0.05,
        "PRECTOTCORR": 0.0,
        "storm_max_wind": 3,
        "storm_min_pressure": 1012
    }
}

# -----------------------------------------------------------
# INPUT FIELDS
# -----------------------------------------------------------
st.markdown("### Environmental Parameters")

if mode == "Use Scenario Presets":
    scenario_choice = st.selectbox("Choose a preset scenario", list(scenarios.keys()))
    preset = scenarios[scenario_choice]

    for feat in feature_names:
        friendly = friendly_labels[feat]
        inputs[friendly] = st.number_input(
            friendly,
            value=float(preset[feat]),
            format="%.4f"
        )

else:  # Manual Entry
    for feat in feature_names:
        friendly = friendly_labels[feat]
        inputs[friendly] = st.number_input(
            friendly,
            value=1.0,
            min_value=0.0,
            format="%.4f"
        )

# -----------------------------------------------------------
# SELECT MODEL
# -----------------------------------------------------------
st.markdown("### Choose ML Model")
model_choice = st.selectbox("Model", list(models.keys()))

# -----------------------------------------------------------
# PREDICT
# -----------------------------------------------------------
if st.button("Predict Leakage"):
    # convert friendly labels → original feature names
    ordered_values = []
    for f in feature_names:
        friendly = friendly_labels[f]
        ordered_values.append(inputs[friendly])

    X = np.array([ordered_values])
    X_scaled = scaler.transform(X)

    model = models[model_choice]
    prediction_kg = model.predict(X_scaled)[0]

    st.markdown("---")
    st.subheader("📘 Prediction Result")

    st.success(f"**{prediction_kg:,.2f} kg/day** of plastic is estimated to leak into nearby water bodies.")

    st.caption(
        "Higher rainfall, soil moisture, storm winds, and low pressure increase leakage.\n"
        "Prediction is based on dynamically calculated environmental-risk modeling."
    )

