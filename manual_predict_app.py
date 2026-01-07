"""
manual_predict_app.py
Standalone Streamlit app for manual input predictions.

Allows users to input:
- Rainfall (mm)
- Soil moisture (top and deep)
- Wind speed (m/s)

And get instant predictions for any river.
"""

import streamlit as st
import pandas as pd

from land_plastic_config import (
    load_state_plastic,
    compute_state_river_baselines,
    get_river_total_baselines,
)

# ============================================================
# CONFIGURATION
# ============================================================
st.set_page_config(
    page_title="Manual Plastic Leakage Predictor",
    layout="centered",
    page_icon="🔮"
)

# River coordinates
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

# ============================================================
# HELPER FUNCTIONS
# ============================================================
def calculate_river_baselines():
    """Calculate baseline kg/day for each river from land plastic."""
    _, _, river_baselines = compute_state_river_baselines()
    return river_baselines

def predict_leakage(baseline_kg_day, rain_mm, soil_top, soil_deep, wind_ms):
    """
    Predict plastic leakage using physics-based formula.
    
    Formula:
    Leakage = Baseline * (1 + Rain/150) * (1 + 0.6*TopSoil + 0.4*DeepSoil) * (1 + Wind/100)
    """
    wind_kmh = wind_ms * 3.6
    rain_factor = 1 + (rain_mm / 150.0)
    soil_factor = 1 + (0.6 * soil_top + 0.4 * soil_deep)
    wind_factor = 1 + (wind_kmh / 100.0)
    predicted = baseline_kg_day * rain_factor * soil_factor * wind_factor
    return max(0.0, predicted)

# ============================================================
# MAIN APP
# ============================================================
def main():
    st.title("🔮 Manual Plastic Leakage Predictor")
    st.markdown("Input environmental conditions to predict plastic leakage for Indian rivers.")
    st.markdown("---")
    
    # Calculate baselines
    river_baselines = calculate_river_baselines()
    
    # Input form
    st.subheader("Input Parameters")
    
    col1, col2 = st.columns(2)
    
    with col1:
        river = st.selectbox(
            "Select River",
            list(RIVERS.keys()),
            help="Choose the river for prediction"
        )
        
        rain_mm = st.number_input(
            "Rainfall (mm)",
            min_value=0.0,
            value=0.0,
            step=0.1,
            help="Daily precipitation in millimeters"
        )
        
        soil_top = st.slider(
            "Top Soil Moisture (0-1 cm)",
            0.0,
            1.0,
            0.25,
            0.01,
            help="Soil moisture in top layer (0-1 scale)"
        )
    
    with col2:
        soil_deep = st.slider(
            "Deep Soil Moisture (1-3 cm)",
            0.0,
            1.0,
            0.35,
            0.01,
            help="Soil moisture in deeper layer (0-1 scale)"
        )
        
        wind_ms = st.number_input(
            "Wind Speed (m/s)",
            min_value=0.0,
            value=2.0,
            step=0.1,
            help="Maximum wind speed in meters per second"
        )
        
        # Show baseline for selected river
        baseline = river_baselines[river]
        st.info(f"**Baseline for {river}:** {baseline:,.2f} kg/day")
    
    # Prediction button
    if st.button("🚀 Predict Leakage", type="primary", use_container_width=True):
        predicted = predict_leakage(baseline, rain_mm, soil_top, soil_deep, wind_ms)
        
        st.markdown("---")
        st.subheader("Prediction Result")
        
        # Main result
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Predicted Leakage", f"{predicted:,.2f} kg/day")
        with col2:
            st.metric("Predicted Leakage", f"{predicted/1000:,.2f} tons/day")
        
        # Detailed breakdown
        st.markdown("#### Calculation Breakdown")
        
        wind_kmh = wind_ms * 3.6
        rain_factor = 1 + (rain_mm / 150.0)
        soil_factor = 1 + (0.6 * soil_top + 0.4 * soil_deep)
        wind_factor = 1 + (wind_kmh / 100.0)
        
        breakdown_df = pd.DataFrame({
            "Component": [
                "Baseline",
                "Rain Factor",
                "Soil Factor",
                "Wind Factor",
                "Final Prediction"
            ],
            "Value": [
                f"{baseline:,.2f}",
                f"{rain_factor:.4f}",
                f"{soil_factor:.4f}",
                f"{wind_factor:.4f}",
                f"{predicted:,.2f}"
            ],
            "Formula": [
                f"Discharge-weighted baseline",
                f"1 + ({rain_mm}/150)",
                f"1 + (0.6×{soil_top} + 0.4×{soil_deep})",
                f"1 + ({wind_kmh:.2f}/100)",
                "Baseline × Rain × Soil × Wind"
            ]
        })
        
        st.dataframe(breakdown_df, use_container_width=True, hide_index=True)
        
        # Formula display
        st.markdown("#### Formula Used")
        st.code(
            f"Leakage = {baseline:,.2f} × {rain_factor:.4f} × {soil_factor:.4f} × {wind_factor:.4f} = {predicted:,.2f} kg/day",
            language="text"
        )
    
    # Information section
    st.markdown("---")
    with st.expander("ℹ️ About the Prediction Formula"):
        st.markdown("""
        The prediction uses a physics-based formula that accounts for environmental factors:
        
        **Formula:**
        ```
        Leakage = Baseline × (1 + Rain/150) × (1 + 0.6×TopSoil + 0.4×DeepSoil) × (1 + Wind/100)
        ```
        
        **Where:**
        - **Baseline**: River-specific baseline calculated from discharge weights
        - **Rain Factor**: Increases with precipitation (normalized by 150 mm)
        - **Soil Factor**: Weighted combination of top and deep soil moisture
        - **Wind Factor**: Increases with wind speed (converted to km/h, normalized by 100)
        
        **Baseline Calculation:**
        - India total: 600,000 tons/year = 1,643,835 kg/day
        - Distributed across rivers based on discharge weights
        """)
    
    with st.expander("📊 River Baselines"):
        baseline_df = pd.DataFrame({
            "River": list(river_baselines.keys()),
            "Baseline (kg/day)": [f"{v:,.2f}" for v in river_baselines.values()],
            "Baseline (tons/day)": [f"{v/1000:,.2f}" for v in river_baselines.values()],
            "Discharge Weight": [DISCHARGE_WEIGHTS[r] for r in river_baselines.keys()]
        })
        st.dataframe(baseline_df, use_container_width=True, hide_index=True)

if __name__ == "__main__":
    main()



