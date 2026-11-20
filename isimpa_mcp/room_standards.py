"""
Architectural Acoustic Room Standards & Benchmarks
==================================================
Reference criteria and evaluation functions based on ISO 3382, DIN 18041,
BB93, and ANSI S12.60 standards for room acoustic performance.
"""

import math
from typing import Dict, List, Any, Optional

ROOM_TYPOLOGIES: Dict[str, Dict[str, Any]] = {
    "classroom": {
        "name": "Classroom / Educational Room",
        "primary_purpose": "Speech Intelligibility",
        "recommended_rt60_formula": lambda v: round(0.32 * math.log10(max(v, 30.0)) - 0.17, 2),  # DIN 18041
        "target_rt60_range_500_1000hz": [0.55, 0.75],
        "target_c50_db": [2.0, 6.0],
        "target_d50_percent": [50.0, 75.0],
        "description": "Standard school or university classroom prioritizing clarity and low reverberance."
    },
    "lecture_hall": {
        "name": "University Lecture Hall / Auditorium",
        "primary_purpose": "Speech Intelligibility",
        "recommended_rt60_formula": lambda v: round(0.37 * math.log10(max(v, 100.0)) - 0.14, 2),
        "target_rt60_range_500_1000hz": [0.70, 1.00],
        "target_c50_db": [1.0, 4.0],
        "target_d50_percent": [45.0, 65.0],
        "description": "Medium-to-large lecture theatre for amplified and unamplified voice."
    },
    "symphony_hall": {
        "name": "Symphony Concert Hall",
        "primary_purpose": "Music Envelopment & Warmth",
        "recommended_rt60_formula": lambda v: round(0.45 * math.log10(max(v, 1000.0)) + 0.10, 2),
        "target_rt60_range_500_1000hz": [1.80, 2.20],
        "target_c80_db": [-1.0, 2.0],
        "description": "Dedicated classical concert hall requiring sustained reverberance and bass warmth."
    },
    "chamber_music": {
        "name": "Chamber Music Hall",
        "primary_purpose": "Music Intimacy & Clarity",
        "target_rt60_range_500_1000hz": [1.30, 1.70],
        "target_c80_db": [0.0, 3.0],
        "description": "Small-to-medium hall for acoustic instruments and vocal ensembles."
    },
    "opera_house": {
        "name": "Opera House",
        "primary_purpose": "Music & Vocal Balance",
        "target_rt60_range_500_1000hz": [1.30, 1.60],
        "target_c80_db": [1.0, 3.0],
        "description": "Lyric theatre balancing orchestral blend from pit with vocal clarity from stage."
    },
    "drama_theater": {
        "name": "Drama Theatre (Spoken Word)",
        "primary_purpose": "Speech Intelligibility",
        "target_rt60_range_500_1000hz": [0.80, 1.10],
        "target_c50_db": [2.0, 5.0],
        "target_d50_percent": [50.0, 70.0],
        "description": "Proscenium or thrust theatre for unamplified dramatic speech."
    },
    "conference_room": {
        "name": "Conference / Video Call Meeting Room",
        "primary_purpose": "Telecommunication & Intelligibility",
        "target_rt60_range_500_1000hz": [0.45, 0.65],
        "target_c50_db": [4.0, 8.0],
        "description": "Corporate meeting space with high speech transmission and suppressed flutter echoes."
    },
    "recording_studio": {
        "name": "Recording Studio / Control Room",
        "primary_purpose": "Neutral Critical Listening",
        "target_rt60_range_500_1000hz": [0.25, 0.35],
        "target_c50_db": [6.0, 12.0],
        "description": "Acoustically dry, highly controlled space with flat frequency decay."
    },
    "place_of_worship": {
        "name": "Place of Worship / Grand Sacred Space",
        "primary_purpose": "Spiritual Reverberance / Choral Resonance",
        "target_rt60_range_500_1000hz": [2.50, 4.50],
        "target_c50_db": [-4.0, 0.0],
        "description": "Cathedrals, historic mosques, or temples featuring voluminous prayer halls."
    },
}


def list_typologies() -> List[Dict[str, Any]]:
    """List all supported room typologies."""
    return [
        {
            "id": k,
            "name": v["name"],
            "primary_purpose": v["primary_purpose"],
            "target_rt60_mid": v.get("target_rt60_range_500_1000hz"),
            "description": v["description"]
        }
        for k, v in ROOM_TYPOLOGIES.items()
    ]


def evaluate_room_metrics(
    room_type: str,
    measured_t30: float,
    measured_c50: Optional[float] = None,
    measured_c80: Optional[float] = None,
    volume_m3: Optional[float] = None
) -> Dict[str, Any]:
    """
    Evaluate measured room acoustic metrics against international design standards.
    """
    rt_key = room_type.lower().strip()
    if rt_key not in ROOM_TYPOLOGIES:
        for k in ROOM_TYPOLOGIES:
            if rt_key in k:
                rt_key = k
                break
        else:
            raise KeyError(f"Room type '{room_type}' not found. Available: {list(ROOM_TYPOLOGIES.keys())}")

    spec = ROOM_TYPOLOGIES[rt_key]
    target_rt = spec.get("target_rt60_range_500_1000hz", [0.8, 1.2])
    
    # Calculate volume-adjusted target if formula available
    target_nominal = None
    if volume_m3 and "recommended_rt60_formula" in spec:
        target_nominal = spec["recommended_rt60_formula"](volume_m3)
        target_rt = [round(target_nominal * 0.85, 2), round(target_nominal * 1.15, 2)]

    # Reverberation assessment
    if measured_t30 < target_rt[0]:
        rt_status = "Too Dry / Overdamped"
    elif measured_t30 > target_rt[1]:
        rt_status = "Overly Reverberant / Underdamped"
    else:
        rt_status = "Optimal"

    eval_result = {
        "room_type": spec["name"],
        "primary_purpose": spec["primary_purpose"],
        "measured_T30_s": measured_t30,
        "target_T30_range_s": target_rt,
        "target_T30_nominal_s": target_nominal,
        "reverberation_status": rt_status,
        "parameters_evaluation": {}
    }

    # Clarity assessment
    if measured_c50 is not None and "target_c50_db" in spec:
        c50_range = spec["target_c50_db"]
        eval_result["parameters_evaluation"]["C50"] = {
            "measured": measured_c50,
            "target_range": c50_range,
            "status": "Good" if measured_c50 >= c50_range[0] else "Poor Clarity"
        }

    if measured_c80 is not None and "target_c80_db" in spec:
        c80_range = spec["target_c80_db"]
        eval_result["parameters_evaluation"]["C80"] = {
            "measured": measured_c80,
            "target_range": c80_range,
            "status": "Good" if c80_range[0] <= measured_c80 <= c80_range[1] else ("Too Clear" if measured_c80 > c80_range[1] else "Muffled")
        }

    return eval_result
