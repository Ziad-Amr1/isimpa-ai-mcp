"""
I-SIMPA Acoustic Materials Library
==================================
Standard frequency-dependent absorption (alpha) and scattering (s) coefficients
across octave bands: [125 Hz, 250 Hz, 500 Hz, 1000 Hz, 2000 Hz, 4000 Hz].
"""

from typing import Dict, List, Any

# Octave frequency bands in Hz
OCTAVE_BANDS: List[int] = [125, 250, 500, 1000, 2000, 4000]

# Standard architectural acoustic material database
STANDARD_MATERIALS: Dict[str, Dict[str, Any]] = {
    "carpet_prayer_thick": {
        "name": "Thick Prayer Carpet on Felt Underlay",
        "category": "Flooring",
        "description": "Heavy wool/synthetic prayer carpet on underlayment common in mosques",
        "absorption": [0.08, 0.20, 0.45, 0.65, 0.70, 0.75],
        "scattering": [0.10, 0.15, 0.20, 0.25, 0.30, 0.35],
    },
    "carpet_thin": {
        "name": "Thin Commercial Carpet on Concrete",
        "category": "Flooring",
        "description": "Thin tufted commercial carpet bonded directly to concrete",
        "absorption": [0.02, 0.06, 0.14, 0.37, 0.60, 0.65],
        "scattering": [0.05, 0.10, 0.15, 0.20, 0.25, 0.25],
    },
    "marble_limestone": {
        "name": "Polished Marble / Limestone / Alabaster",
        "category": "Masonry & Stone",
        "description": "Dense, smooth polished stone or marble cladding (highly reflective)",
        "absorption": [0.01, 0.01, 0.01, 0.02, 0.02, 0.02],
        "scattering": [0.05, 0.05, 0.05, 0.05, 0.05, 0.05],
    },
    "smooth_plaster": {
        "name": "Smooth Gypsum / Lime Plaster on Masonry",
        "category": "Plaster & Wall",
        "description": "Hard interior plaster applied directly over solid brick or masonry",
        "absorption": [0.02, 0.02, 0.03, 0.04, 0.05, 0.05],
        "scattering": [0.05, 0.05, 0.08, 0.10, 0.10, 0.12],
    },
    "dome_ornamented_plaster": {
        "name": "Ornamented Dome Plaster (Muqarnas / Moldings)",
        "category": "Ceilings & Domes",
        "description": "Carved plaster with ornamental relief causing diffuse acoustic scattering",
        "absorption": [0.03, 0.04, 0.06, 0.08, 0.09, 0.10],
        "scattering": [0.25, 0.35, 0.50, 0.65, 0.75, 0.80],
    },
    "glazing_windows": {
        "name": "Glass Windows / Architectural Glazing",
        "category": "Glass",
        "description": "Standard large architectural window panels (low-frequency diaphragmatic absorption)",
        "absorption": [0.18, 0.06, 0.04, 0.03, 0.02, 0.02],
        "scattering": [0.05, 0.05, 0.05, 0.05, 0.05, 0.05],
    },
    "wood_paneling": {
        "name": "Wood Paneling (Plywood / Solid Wood on Battens)",
        "category": "Wood",
        "description": "Interior timber cladding with cavity providing low-frequency absorption",
        "absorption": [0.28, 0.22, 0.17, 0.09, 0.10, 0.11],
        "scattering": [0.10, 0.10, 0.12, 0.15, 0.15, 0.15],
    },
    "concrete_unpainted": {
        "name": "Unpainted Cast Concrete",
        "category": "Concrete",
        "description": "Poured rough or smooth structural concrete",
        "absorption": [0.01, 0.01, 0.02, 0.02, 0.02, 0.03],
        "scattering": [0.05, 0.08, 0.10, 0.12, 0.15, 0.18],
    },
    "audience_seated": {
        "name": "Congregation / Audience Seated on Floor",
        "category": "Occupants",
        "description": "Seated people in prayer posture on carpeted floor",
        "absorption": [0.15, 0.35, 0.60, 0.75, 0.80, 0.80],
        "scattering": [0.30, 0.40, 0.50, 0.60, 0.65, 0.70],
    },
}


def get_material(key: str) -> Dict[str, Any]:
    """Retrieve material properties by key, with case-insensitive lookup."""
    k = key.lower().strip()
    if k in STANDARD_MATERIALS:
        return STANDARD_MATERIALS[k]
    for m_key, m_val in STANDARD_MATERIALS.items():
        if k in m_key or k in m_val["name"].lower():
            return m_val
    raise KeyError(f"Material '{key}' not found in database. Available keys: {list(STANDARD_MATERIALS.keys())}")


def list_materials() -> List[Dict[str, Any]]:
    """List all available acoustic materials in standard format."""
    return [{"id": k, **v} for k, v in STANDARD_MATERIALS.items()]
