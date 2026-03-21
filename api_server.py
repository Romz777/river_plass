"""
api_server.py

FastAPI server for Plastic Leakage Prediction API.

Provides REST endpoint for triggering predictions and receiving risk assessments.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
import os

from land_plastic_config import get_river_total_baselines
from risk_engine import compute_risk_score, is_high_risk, get_risk_level
from basin_mapping import get_states_for_river
from alert_engine import notify_ngos
from land_plastic_config import load_state_plastic

app = FastAPI(
    title="Plastic Leakage Prediction API",
    description="Early-Warning Response System API for plastic leakage predictions",
    version="1.0.0"
)

# River coordinates (same as dashboard)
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


class PredictionRequest(BaseModel):
    """Request model for prediction endpoint."""
    river: str = Field(..., description="River name (e.g., 'Ganga', 'Brahmaputra')")
    rainfall: float = Field(..., ge=0, description="Rainfall in mm")
    soil: float = Field(..., ge=0, le=1, description="Soil moisture (0-1)")
    wind: float = Field(..., ge=0, description="Wind speed in m/s")


class PredictionResponse(BaseModel):
    """Response model for prediction endpoint."""
    river: str
    predicted_leakage_kg_day: float
    predicted_leakage_tons_day: float
    baseline_kg_day: float
    risk_score: float
    risk_level: str
    is_high_risk: bool
    alert_sent: bool
    alert_details: Optional[dict] = None


def predict_leakage(baseline_kg_day: float, rain_mm: float, soil_top: float, soil_deep: float, wind_ms: float) -> float:
    """
    Predict plastic leakage using physics-based formula.
    (Same as dashboard implementation)
    """
    wind_kmh = wind_ms * 3.6
    rain_factor = 1 + (rain_mm / 150.0)
    soil_factor = 1 + (0.6 * soil_top + 0.4 * soil_deep)
    wind_factor = 1 + (wind_kmh / 100.0)
    predicted = baseline_kg_day * rain_factor * soil_factor * wind_factor
    return max(0.0, predicted)


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Plastic Leakage Prediction API",
        "version": "1.0.0",
        "endpoints": {
            "POST /predict": "Get prediction and risk assessment for a river",
            "GET /rivers": "List all available rivers"
        }
    }


@app.get("/rivers")
async def get_rivers():
    """Get list of all available rivers."""
    return {
        "rivers": list(RIVERS.keys()),
        "count": len(RIVERS)
    }


@app.post("/predict", response_model=PredictionResponse)
async def predict(request: PredictionRequest):
    """
    Predict plastic leakage and assess risk for a given river.

    Returns:
        PredictionResponse with:
        - Predicted leakage (kg/day and tons/day)
        - Risk score and level
        - Whether alert was sent
        - Alert details if sent
    """
    # Validate river name
    if request.river not in RIVERS:
        raise HTTPException(
            status_code=400,
            detail=f"River '{request.river}' not found. Available rivers: {list(RIVERS.keys())}"
        )

    # Get baseline
    river_baselines = get_river_total_baselines()
    baseline = river_baselines.get(request.river, 0.0)

    if baseline == 0.0:
        raise HTTPException(
            status_code=500,
            detail=f"No baseline data available for {request.river}"
        )

    # Predict leakage
    # Use same soil value for top and deep layers (simplified for API)
    predicted_kg_day = predict_leakage(
        baseline,
        request.rainfall,
        request.soil,
        request.soil,
        request.wind
    )

    # Calculate land plastic for affected states
    affected_states = get_states_for_river(request.river)
    state_df = load_state_plastic()
    max_land_plastic = state_df["plastic_kg_day"].max() if not state_df.empty else 1.0
    
    land_plastic_kg_day = state_df[
        state_df["state"].isin(affected_states)
    ]["plastic_kg_day"].sum() if affected_states else 0.0

    # Calculate risk score
    risk_score = compute_risk_score(
        predicted_kg_day,
        baseline,
        land_plastic_kg_day,
        request.rainfall,
        max_land_plastic
    )

    # Determine risk level and high-risk status
    risk_level = get_risk_level(risk_score)
    is_high = is_high_risk(risk_score)

    # Send alerts if high risk
    alert_sent = False
    alert_details = None

    if is_high:
        try:
            alert_details = notify_ngos(
                request.river,
                predicted_kg_day,
                risk_score
            )
            alert_sent = (alert_details.get("emails_sent", 0) > 0) or (alert_details.get("sms_sent", 0) > 0)
        except Exception as e:
            # Log error but don't fail the request
            alert_details = {
                "error": str(e),
                "emails_sent": 0
            }

    return PredictionResponse(
        river=request.river,
        predicted_leakage_kg_day=round(predicted_kg_day, 2),
        predicted_leakage_tons_day=round(predicted_kg_day / 1000.0, 2),
        baseline_kg_day=round(baseline, 2),
        risk_score=round(risk_score, 2),
        risk_level=risk_level,
        is_high_risk=is_high,
        alert_sent=alert_sent,
        alert_details=alert_details
    )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
