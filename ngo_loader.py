"""
ngo_loader.py

NGO Database Loader Module.

Loads NGO contact information from CSV file and provides filtering by state.
"""

import pandas as pd
import os
from typing import List, Dict, Optional

# Path to NGO database CSV
NGO_CSV_PATH = os.path.join("data", "ngos_india.csv")


def load_ngos() -> pd.DataFrame:
    """
    Load NGO database from CSV file.

    Expected CSV columns:
    - name: NGO name
    - state: State where NGO operates
    - email: Contact email
    - phone: Contact phone number
    - sector: Sector/area of focus (e.g., "Environmental", "Water", "Waste Management")

    Returns:
        DataFrame with NGO information.
        Returns empty DataFrame if file not found or error occurs.

    Raises:
        FileNotFoundError: If CSV file doesn't exist
        ValueError: If CSV is missing required columns
    """
    if not os.path.exists(NGO_CSV_PATH):
        raise FileNotFoundError(
            f"NGO database not found at {NGO_CSV_PATH}. "
            "Please create the CSV file with columns: name, state, email, phone, sector"
        )

    df = pd.read_csv(NGO_CSV_PATH)

    # Validate required columns
    required_columns = ["name", "state", "email"]
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"NGO CSV missing required columns: {missing_columns}. "
            f"Required columns: {required_columns}"
        )

    return df


def get_ngos_by_states(states_list: List[str]) -> pd.DataFrame:
    """
    Get NGOs operating in the specified states.

    Args:
        states_list: List of state names to filter by

    Returns:
        DataFrame containing NGOs from the specified states.
        Returns empty DataFrame if no matches found.

    Example:
        >>> ngos = get_ngos_by_states(["Uttar Pradesh", "Bihar"])
        >>> print(ngos[["name", "state", "email"]])
    """
    if not states_list:
        return pd.DataFrame()

    try:
        df = load_ngos()
        # Filter by states (case-insensitive matching)
        df_filtered = df[df["state"].str.strip().str.title().isin(
            [s.strip().title() for s in states_list]
        )]
        return df_filtered.reset_index(drop=True)
    except (FileNotFoundError, ValueError):
        # Return empty DataFrame if file doesn't exist or has errors
        return pd.DataFrame()


def get_ngos_by_river(river_name: str) -> pd.DataFrame:
    """
    Get NGOs for states affected by a given river.

    Args:
        river_name: Name of the river

    Returns:
        DataFrame containing NGOs from states affected by the river.
    """
    from basin_mapping import get_states_for_river

    states = get_states_for_river(river_name)
    return get_ngos_by_states(states)


def get_ngo_count_by_state() -> Dict[str, int]:
    """
    Get count of NGOs per state.

    Returns:
        Dictionary mapping state names to NGO counts.
    """
    try:
        df = load_ngos()
        return df["state"].value_counts().to_dict()
    except (FileNotFoundError, ValueError):
        return {}
