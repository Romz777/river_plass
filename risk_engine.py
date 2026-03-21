"""
risk_engine.py

Hotspot Risk Detection Module for Plastic Leakage Early-Warning System.

This module calculates risk scores based on:
- Predicted river leakage vs baseline
- Land plastic generation
- Rainfall intensity

Risk scores range from 0-3, with scores >= 1.4 indicating high-risk events.
"""

from typing import Optional


def compute_risk_score(
    predicted_kg_day: float,
    baseline_kg_day: float,
    land_plastic_kg_day: float,
    rainfall_mm: float,
    max_land_plastic: Optional[float] = None
) -> float:
    """
    Calculate normalized risk score for plastic leakage event.

    Args:
        predicted_kg_day: Predicted plastic leakage in kg/day
        baseline_kg_day: Baseline leakage in kg/day (from land plastic)
        land_plastic_kg_day: Land plastic generation in kg/day for affected states
        rainfall_mm: Rainfall in mm
        max_land_plastic: Maximum land plastic value for normalization.
                         If None, uses land_plastic_kg_day as max (normalized to 1.0)

    Returns:
        Risk score (0-3 scale)
    """
    # Normalize river ratio (predicted vs baseline)
    if baseline_kg_day > 0:
        river_ratio = predicted_kg_day / baseline_kg_day
    else:
        river_ratio = 0.0

    # Normalize land plastic ratio
    if max_land_plastic is None:
        max_land_plastic = land_plastic_kg_day if land_plastic_kg_day > 0 else 1.0
    
    if max_land_plastic > 0:
        land_ratio = land_plastic_kg_day / max_land_plastic
    else:
        land_ratio = 0.0

    # Rainfall factor (capped at 2.0)
    rain_factor = min(2.0, rainfall_mm / 50.0)

    # Combined risk score with weighted components
    risk_score = 0.5 * river_ratio + 0.3 * land_ratio + 0.2 * rain_factor

    return max(0.0, risk_score)


def is_high_risk(risk_score: float, threshold: float = 1.4) -> bool:
    """
    Determine if risk score indicates a high-risk event.

    Args:
        risk_score: Computed risk score
        threshold: Risk threshold (default: 1.4)

    Returns:
        True if risk_score >= threshold, False otherwise
    """
    return risk_score >= threshold


def get_risk_level(risk_score: float) -> str:
    """
    Get human-readable risk level label.

    Args:
        risk_score: Computed risk score

    Returns:
        Risk level string: "Low", "Medium", "High", or "Critical"
    """
    if risk_score >= 2.0:
        return "Critical"
    elif risk_score >= 1.2:
        return "High"
    elif risk_score >= 0.8:
        return "Medium"
    else:
        return "Low"
