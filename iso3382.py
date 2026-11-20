"""
ISO 3382 Room Acoustics Parameter Calculator
===========================================
Pure-Python library for room acoustic parameters calculation:
T30, T20, EDT, C50, C80, D50, Ts, SPL, Sabine RT60, and Eyring RT60.
"""

import math
from typing import Dict, List, Optional, Tuple, Union
import numpy as np


def schroeder_decay(time: np.ndarray, energy: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Compute backwards Schroeder integration of energy echogram or squared impulse response.
    Returns:
        time: array of time steps
        decay_db: decay curve normalized to 0 dB at t=0
    """
    energy = np.asarray(energy, dtype=np.float64)
    time = np.asarray(time, dtype=np.float64)
    
    # Backwards cumulative integration
    integrated = np.cumsum(energy[::-1])[::-1]
    
    # Avoid zero or negative values
    max_val = integrated[0] if len(integrated) > 0 and integrated[0] > 0 else 1.0
    with np.errstate(divide='ignore', invalid='ignore'):
        decay_db = 10.0 * np.log10(np.maximum(integrated / max_val, 1e-12))
    
    return time, decay_db


def fit_decay(time: np.ndarray, decay_db: np.ndarray, start_db: float, end_db: float) -> Optional[float]:
    """
    Linear regression fit of the decay curve between start_db and end_db.
    Calculates the extrapolated 60 dB decay time (RT60).
    """
    mask = (decay_db <= start_db) & (decay_db >= end_db)
    if np.sum(mask) < 3:
        # Fallback: find nearest indices
        idx_start = np.argmax(decay_db <= start_db) if np.any(decay_db <= start_db) else 0
        idx_end = np.argmax(decay_db <= end_db) if np.any(decay_db <= end_db) else len(decay_db) - 1
        if idx_end > idx_start:
            indices = np.arange(idx_start, idx_end + 1)
        else:
            return None
    else:
        indices = np.where(mask)[0]
    
    t_fit = time[indices]
    y_fit = decay_db[indices]
    
    if len(t_fit) < 2 or (t_fit[-1] - t_fit[0]) <= 0:
        return None
        
    slope, intercept = np.polyfit(t_fit, y_fit, 1)
    if slope >= 0:
        return None  # Decay curve must have negative slope
        
    # Extrapolate to 60 dB drop
    rt = -60.0 / slope
    return float(rt)


def compute_iso3382_metrics(
    time_series: List[float],
    energy_series: List[float],
    power_watts: Optional[float] = None
) -> Dict[str, Optional[float]]:
    """
    Calculate all standard ISO 3382 room acoustic metrics from energy arrival history.
    """
    t = np.array(time_series, dtype=np.float64)
    e = np.array(energy_series, dtype=np.float64)
    
    if len(t) == 0 or len(e) == 0 or np.sum(e) <= 0:
        return {
            "T30": None, "T20": None, "EDT": None,
            "C50": None, "C80": None, "D50": None,
            "Ts": None, "SPL": None
        }

    # Filter out direct sound delay if any
    t_sch, decay_db = schroeder_decay(t, e)
    
    # 1. T30 (-5 dB to -35 dB)
    t30 = fit_decay(t_sch, decay_db, start_db=-5.0, end_db=-35.0)
    
    # 2. T20 (-5 dB to -25 dB)
    t20 = fit_decay(t_sch, decay_db, start_db=-5.0, end_db=-25.0)
    
    # 3. EDT (0 dB to -10 dB)
    edt = fit_decay(t_sch, decay_db, start_db=0.0, end_db=-10.0)
    
    # 4. Clarity C50 (50 ms threshold)
    e_early_50 = np.sum(e[t <= 0.050])
    e_late_50 = np.sum(e[t > 0.050])
    c50 = 10.0 * np.log10(e_early_50 / e_late_50) if (e_late_50 > 0 and e_early_50 > 0) else None
    
    # 5. Clarity C80 (80 ms threshold)
    e_early_80 = np.sum(e[t <= 0.080])
    e_late_80 = np.sum(e[t > 0.080])
    c80 = 10.0 * np.log10(e_early_80 / e_late_80) if (e_late_80 > 0 and e_early_80 > 0) else None
    
    # 6. Definition D50 (0 to 100%)
    total_energy = np.sum(e)
    d50 = (e_early_50 / total_energy) * 100.0 if total_energy > 0 else None
    
    # 7. Center Time Ts (seconds)
    ts = np.sum(t * e) / total_energy if total_energy > 0 else None
    
    # 8. Sound Pressure Level SPL (relative dB)
    spl = 10.0 * np.log10(total_energy / 1e-12) if total_energy > 0 else None
    
    return {
        "T30": round(t30, 3) if t30 is not None else None,
        "T20": round(t20, 3) if t20 is not None else None,
        "EDT": round(edt, 3) if edt is not None else None,
        "C50": round(c50, 2) if c50 is not None else None,
        "C80": round(c80, 2) if c80 is not None else None,
        "D50": round(d50, 1) if d50 is not None else None,
        "Ts": round(ts, 4) if ts is not None else None,
        "SPL": round(spl, 1) if spl is not None else None,
    }


def calculate_sabine_rt60(volume_m3: float, absorption_area_m2: float) -> float:
    """
    Standard Sabine equation: T60 = (0.161 * V) / A
    """
    if absorption_area_m2 <= 0 or volume_m3 <= 0:
        return 0.0
    return (0.161 * volume_m3) / absorption_area_m2


def calculate_eyring_rt60(
    volume_m3: float,
    surface_area_m2: float,
    mean_absorption_alpha: float,
    air_attenuation_m: float = 0.0
) -> float:
    """
    Standard Eyring-Norris equation with optional air attenuation:
    T60 = (0.161 * V) / (-S * ln(1 - alpha) + 4 * m * V)
    """
    if volume_m3 <= 0 or surface_area_m2 <= 0:
        return 0.0
    alpha = min(max(mean_absorption_alpha, 1e-6), 0.999)
    denominator = -surface_area_m2 * math.log(1.0 - alpha) + (4.0 * air_attenuation_m * volume_m3)
    if denominator <= 0:
        return 0.0
    return (0.161 * volume_m3) / denominator
