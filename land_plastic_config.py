"""
land_plastic_config.py

Shared configuration for land-based plastic generation and
state→river allocation for India.

This module provides:
- A small, explicit state-level plastic generation table (tons/year)
- A mapping from states to major rivers (fractions summing to 1)
- Utility functions to compute:
    * per-state plastic in kg/day
    * per-(state, river) baseline in kg/day
    * per-river total land-plastic baseline in kg/day

NOTE:
- The numeric values here are **illustrative but conservative** and
  sum to ~600,000 tons/year to stay consistent with the national
  plastic context used elsewhere in the project.
- In a real deployment, replace `india_state_plastic.csv` with
  official CPCB / government values.
"""

from __future__ import annotations

import pandas as pd
from typing import Dict, List, Tuple

# CSV file containing state-level plastic generation
STATE_PLASTIC_CSV = "india_state_plastic.csv"


# -------------------------------------------------------------------
# STATE → RIVER ALLOCATION
# -------------------------------------------------------------------
"""
STATE_RIVER_WEIGHTS maps each state to a dictionary of rivers and
fractions. Fractions for each state MUST sum to 1.0.

These are simplified, hydrologically-inspired allocations:
- Indo-Gangetic belt → Ganga
- Eastern Himalayan states → Brahmaputra
- Central-east → Mahanadi / Ganga
- Central-west → Narmada / Tapti / Sabarmati
- South-east → Godavari / Krishna / Cauvery
"""

STATE_RIVER_WEIGHTS: Dict[str, Dict[str, float]] = {
    # North / Ganga basin
    "Uttar Pradesh":   {"Ganga": 1.0},
    "Bihar":           {"Ganga": 1.0},
    "West Bengal":     {"Ganga": 0.7, "Mahanadi": 0.3},
    "Uttarakhand":     {"Ganga": 1.0},
    "Haryana":         {"Ganga": 1.0},
    "Delhi":           {"Ganga": 1.0},

    # North-east / Brahmaputra
    "Assam":           {"Brahmaputra": 1.0},
    "Arunachal Pradesh": {"Brahmaputra": 1.0},

    # Central-east / east coast
    "Odisha":          {"Mahanadi": 1.0},
    "Chhattisgarh":    {"Mahanadi": 0.6, "Godavari": 0.4},
    "Jharkhand":       {"Ganga": 0.5, "Mahanadi": 0.5},

    # Central / west
    "Madhya Pradesh":  {"Narmada": 0.6, "Tapti": 0.4},
    "Gujarat":         {"Narmada": 0.4, "Tapti": 0.3, "Sabarmati": 0.3},
    "Rajasthan":       {"Sabarmati": 0.5, "Ganga": 0.5},

    # South / peninsular
    "Maharashtra":     {"Godavari": 0.5, "Krishna": 0.3, "Tapti": 0.2},
    "Telangana":       {"Godavari": 0.7, "Krishna": 0.3},
    "Andhra Pradesh":  {"Godavari": 0.6, "Krishna": 0.4},
    "Karnataka":       {"Krishna": 0.6, "Cauvery": 0.4},
    "Tamil Nadu":      {"Cauvery": 1.0},
    "Kerala":          {"Cauvery": 1.0},
}


def load_state_plastic() -> pd.DataFrame:
    """
    Load state-level plastic generation (tons/year) and compute kg/day.

    Expected CSV columns:
    - state
    - plastic_tons_year
    """
    df = pd.read_csv(STATE_PLASTIC_CSV)
    if "state" not in df.columns or "plastic_tons_year" not in df.columns:
        raise ValueError(
            "india_state_plastic.csv must contain 'state' and 'plastic_tons_year' columns"
        )

    df["plastic_kg_day"] = df["plastic_tons_year"] * 1000.0 / 365.0
    return df


def compute_state_river_baselines() -> Tuple[pd.DataFrame, Dict[str, List[Dict]], Dict[str, float]]:
    """
    Compute per-(state, river) and per-river baselines from land plastic.

    Returns:
        state_df: DataFrame with columns [state, plastic_tons_year, plastic_kg_day]
        river_state_baselines: dict[river] = list of {state, baseline_kg_day}
        river_total_baseline:  dict[river] = total baseline_kg_day (sum over states)
    """
    state_df = load_state_plastic()

    river_state_baselines: Dict[str, List[Dict]] = {}
    river_total_baseline: Dict[str, float] = {}

    for _, row in state_df.iterrows():
        state = row["state"]
        plastic_kg_day = row["plastic_kg_day"]

        weights = STATE_RIVER_WEIGHTS.get(state, {})
        if not weights:
            # State not mapped to any major river → ignore for now (document as limitation)
            continue

        # Normalize in case of rounding
        total_w = sum(weights.values())
        if total_w <= 0:
            continue

        for river, w in weights.items():
            frac = w / total_w
            baseline = plastic_kg_day * frac

            river_state_baselines.setdefault(river, []).append(
                {"state": state, "baseline_kg_day": baseline}
            )
            river_total_baseline[river] = river_total_baseline.get(river, 0.0) + baseline

    return state_df, river_state_baselines, river_total_baseline


def get_river_total_baselines() -> Dict[str, float]:
    """
    Convenience helper: return per-river total land-plastic baselines (kg/day).
    """
    _, _, river_total_baseline = compute_state_river_baselines()
    return river_total_baseline


