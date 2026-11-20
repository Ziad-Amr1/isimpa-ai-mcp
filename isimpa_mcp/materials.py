"""
I-SIMPA General Architectural Acoustics Material Database
=========================================================
Frequency-dependent absorption (alpha) and scattering (s) coefficients
across octave bands: [125 Hz, 250 Hz, 500 Hz, 1000 Hz, 2000 Hz, 4000 Hz].
Covers performance spaces, educational facilities, commercial, and religious buildings.
"""

from typing import Dict, List, Any, Optional

OCTAVE_BANDS: List[int] = [125, 250, 500, 1000, 2000, 4000]

STANDARD_MATERIALS: Dict[str, Dict[str, Any]] = {
    # Flooring
    "carpet_heavy_underlay": {
        "name": "Heavy Wool/Synthetic Carpet on Underlay",
        "category": "Flooring",
        "description": "Heavy tufted carpet with resilient felt underlayment (high mid-to-high absorption)",
        "absorption": [0.08, 0.20, 0.45, 0.65, 0.70, 0.75],
        "scattering": [0.10, 0.15, 0.20, 0.25, 0.30, 0.35],
    },
    "carpet_thin_concrete": {
        "name": "Thin Commercial Carpet on Concrete",
        "category": "Flooring",
        "description": "Short-pile commercial carpet glued directly to hard subfloor",
        "absorption": [0.02, 0.06, 0.14, 0.37, 0.60, 0.65],
        "scattering": [0.05, 0.10, 0.15, 0.20, 0.25, 0.25],
    },
    "parquet_wood_floor": {
        "name": "Wood Parquet on Subfloor",
        "category": "Flooring",
        "description": "Hardwood timber flooring on battens or screed",
        "absorption": [0.04, 0.04, 0.07, 0.06, 0.06, 0.07],
        "scattering": [0.05, 0.05, 0.08, 0.10, 0.10, 0.12],
    },
    "terrazzo_marble_floor": {
        "name": "Polished Terrazzo / Marble Tile",
        "category": "Flooring",
        "description": "Hard, non-porous polished stone surface (highly reverberant)",
        "absorption": [0.01, 0.01, 0.01, 0.02, 0.02, 0.02],
        "scattering": [0.05, 0.05, 0.05, 0.05, 0.05, 0.05],
    },

    # Walls & Ceilings
    "smooth_gypsum_plaster": {
        "name": "Smooth Plaster on Solid Masonry",
        "category": "Walls & Ceilings",
        "description": "Lime or gypsum plaster directly over solid brick or masonry",
        "absorption": [0.02, 0.02, 0.03, 0.04, 0.05, 0.05],
        "scattering": [0.05, 0.05, 0.08, 0.10, 0.10, 0.12],
    },
    "plasterboard_cavity": {
        "name": "Gypsum Board with Cavity (12.5mm on Studs)",
        "category": "Walls & Ceilings",
        "description": "Drywall partition providing low-frequency diaphragmatic resonance",
        "absorption": [0.29, 0.10, 0.05, 0.04, 0.07, 0.09],
        "scattering": [0.05, 0.05, 0.08, 0.10, 0.10, 0.10],
    },
    "ornamented_dome_coffered": {
        "name": "Coffered Ceiling / Ornamented Dome Plaster",
        "category": "Walls & Ceilings",
        "description": "Relief plaster, coffered vaults, or moldings providing high acoustic diffusion",
        "absorption": [0.03, 0.04, 0.06, 0.08, 0.09, 0.10],
        "scattering": [0.25, 0.35, 0.50, 0.65, 0.75, 0.80],
    },

    # Acoustic Absorbers
    "acoustic_perforated_panel": {
        "name": "Perforated Acoustic Timber Panel (with Mineral Wool)",
        "category": "Acoustic Absorbers",
        "description": "Perforated Helmholtz resonator panel for speech clarity control",
        "absorption": [0.40, 0.75, 0.85, 0.80, 0.70, 0.60],
        "scattering": [0.15, 0.20, 0.25, 0.30, 0.35, 0.40],
    },
    "suspended_acoustic_ceiling": {
        "name": "Mineral Fiber Acoustic Ceiling Tiles (T-Bar)",
        "category": "Acoustic Absorbers",
        "description": "Standard suspended mineral wool ceiling grid (15-20mm tile)",
        "absorption": [0.35, 0.55, 0.75, 0.85, 0.85, 0.80],
        "scattering": [0.10, 0.15, 0.20, 0.25, 0.30, 0.30],
    },
    "heavy_drapery_curtain": {
        "name": "Heavy Velour Drapery (100% Fullness)",
        "category": "Acoustic Absorbers",
        "description": "Acoustic stage or theater curtains hung away from boundary wall",
        "absorption": [0.14, 0.35, 0.55, 0.72, 0.70, 0.65],
        "scattering": [0.20, 0.30, 0.40, 0.50, 0.55, 0.60],
    },

    # Masonry & Concrete
    "fair_faced_concrete": {
        "name": "Poured Smooth Structural Concrete",
        "category": "Masonry & Concrete",
        "description": "Smooth architectural concrete surfaces",
        "absorption": [0.01, 0.01, 0.02, 0.02, 0.02, 0.03],
        "scattering": [0.05, 0.08, 0.10, 0.12, 0.15, 0.18],
    },
    "exposed_brickwork": {
        "name": "Unpainted Exposed Brickwork",
        "category": "Masonry & Concrete",
        "description": "Fair-faced brick wall with recessed mortar joints",
        "absorption": [0.03, 0.03, 0.03, 0.04, 0.05, 0.07],
        "scattering": [0.15, 0.20, 0.25, 0.30, 0.35, 0.40],
    },
    "polished_stone_piers": {
        "name": "Polished Stone / Marble Structural Piers",
        "category": "Masonry & Concrete",
        "description": "Dense load-bearing columns and piers",
        "absorption": [0.01, 0.01, 0.01, 0.01, 0.02, 0.02],
        "scattering": [0.05, 0.05, 0.08, 0.10, 0.10, 0.10],
    },

    # Glass & Glazing
    "architectural_glazing": {
        "name": "Architectural Double Glazing",
        "category": "Glass & Glazing",
        "description": "Insulated glass units (IGU) in window frames",
        "absorption": [0.15, 0.05, 0.03, 0.03, 0.02, 0.02],
        "scattering": [0.05, 0.05, 0.05, 0.05, 0.05, 0.05],
    },
    "large_window_panes": {
        "name": "Large Single Glass Panes (Thickness >= 6mm)",
        "category": "Glass & Glazing",
        "description": "Large storefront or clerestory window panels",
        "absorption": [0.18, 0.06, 0.04, 0.03, 0.02, 0.02],
        "scattering": [0.05, 0.05, 0.05, 0.05, 0.05, 0.05],
    },

    # Wood & Joinery
    "wood_wall_paneling": {
        "name": "Wood Wall Paneling on Cavity",
        "category": "Wood & Joinery",
        "description": "Plywood or tongue-and-groove boards on timber battens",
        "absorption": [0.28, 0.22, 0.17, 0.09, 0.10, 0.11],
        "scattering": [0.10, 0.10, 0.12, 0.15, 0.15, 0.15],
    },

    # Occupants & Audience
    "audience_upholstered_seats": {
        "name": "Occupied Upholstered Audience Seating",
        "category": "Occupants & Seating",
        "description": "Auditorium / theater seats occupied by audience",
        "absorption": [0.39, 0.57, 0.69, 0.74, 0.77, 0.72],
        "scattering": [0.30, 0.40, 0.50, 0.60, 0.65, 0.70],
    },
    "audience_floor_seated": {
        "name": "Congregation / Audience Seated on Floor",
        "category": "Occupants & Seating",
        "description": "Occupants seated directly on floor / carpet",
        "absorption": [0.15, 0.35, 0.60, 0.75, 0.80, 0.80],
        "scattering": [0.30, 0.40, 0.50, 0.60, 0.65, 0.70],
    },
    "audience_standing_crowd": {
        "name": "Standing Audience / Crowd",
        "category": "Occupants & Seating",
        "description": "High-density standing crowd in hall or foyer",
        "absorption": [0.20, 0.40, 0.65, 0.80, 0.85, 0.80],
        "scattering": [0.35, 0.45, 0.55, 0.65, 0.70, 0.75],
    },
}


def get_material(key: str) -> Dict[str, Any]:
    """Retrieve material properties by key, with case-insensitive search."""
    k = key.lower().strip()
    if k in STANDARD_MATERIALS:
        return STANDARD_MATERIALS[k]
    for m_key, m_val in STANDARD_MATERIALS.items():
        if k in m_key or k in m_val["name"].lower():
            return m_val
    raise KeyError(f"Material '{key}' not found in database. Available keys: {list(STANDARD_MATERIALS.keys())}")


def list_materials(category: Optional[str] = None) -> List[Dict[str, Any]]:
    """List materials, optionally filtered by category."""
    items = [{"id": k, **v} for k, v in STANDARD_MATERIALS.items()]
    if category:
        items = [i for i in items if category.lower() in i["category"].lower()]
    return items
