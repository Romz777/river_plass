"""
basin_mapping.py

River-to-State Mapping Module.

Maps major Indian rivers to the states they flow through or affect.
Used to identify which NGOs should be alerted for a given river basin.
"""

from typing import List, Dict

# River to affected states mapping
RIVER_STATE_MAPPING: Dict[str, List[str]] = {
    "Ganga": [
        "Uttar Pradesh",
        "Bihar",
        "West Bengal",
        "Uttarakhand"
    ],
    "Brahmaputra": [
        "Assam",
        "Arunachal Pradesh"
    ],
    "Godavari": [
        "Maharashtra",
        "Telangana",
        "Andhra Pradesh"
    ],
    "Krishna": [
        "Maharashtra",
        "Karnataka",
        "Andhra Pradesh"
    ],
    "Narmada": [
        "Madhya Pradesh",
        "Gujarat"
    ],
    "Mahanadi": [
        "Chhattisgarh",
        "Odisha"
    ],
    "Cauvery": [
        "Karnataka",
        "Tamil Nadu"
    ],
    "Tapti": [
        "Madhya Pradesh",
        "Maharashtra",
        "Gujarat"
    ],
    "Sabarmati": [
        "Rajasthan",
        "Gujarat"
    ]
}


def get_states_for_river(river_name: str) -> List[str]:
    """
    Get list of states affected by a given river.

    Args:
        river_name: Name of the river (e.g., "Ganga", "Brahmaputra")

    Returns:
        List of state names affected by the river.
        Returns empty list if river not found.

    Example:
        >>> get_states_for_river("Ganga")
        ['Uttar Pradesh', 'Bihar', 'West Bengal', 'Uttarakhand']
    """
    return RIVER_STATE_MAPPING.get(river_name, [])


def get_rivers_for_state(state_name: str) -> List[str]:
    """
    Get list of rivers that affect a given state.

    Args:
        state_name: Name of the state

    Returns:
        List of river names affecting the state.
        Returns empty list if state not found.

    Example:
        >>> get_rivers_for_state("Uttar Pradesh")
        ['Ganga']
    """
    rivers = []
    for river, states in RIVER_STATE_MAPPING.items():
        if state_name in states:
            rivers.append(river)
    return rivers


def get_all_rivers() -> List[str]:
    """
    Get list of all mapped rivers.

    Returns:
        List of all river names in the mapping.
    """
    return list(RIVER_STATE_MAPPING.keys())
