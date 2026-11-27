"""
ISO 3382 Room Acoustics Parameter Calculator
===========================================
Pure-Python library for room acoustic parameters calculation:
T30, T20, EDT, C50, C80, D50, Ts, SPL, Sabine RT60, and Eyring RT60
with numerical stability checks, NaN protection, and array bounds validation.
"""

import math
from typing import Dict, List, Optional, Tuple, Union
import numpy as np

from .validation import validate_positive_number, ValidationError


def schroeder_decay(time: np.ndarray, energy: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    Compute backwards Schroeder integration of energy echogram or squared impulse response.
    Returns:
        time: array of time steps
        decay_db: decay curve normalized to 0 dB at t=0
    """
    energy = np.asarray(energy, dtype=np.float64)
    time = np.asarray(time, dtype=np.float64)
    
    # Ensure strictly non-negative energy
    energy = np.maximum(energy, 0.0)
    
    # Backwards cumulative integration
    integrated = np.cumsum(energy[::-1])[::-1]
    
    max_val = integrated[0] if len(integrated) > 0 and integrated[0] > 0 else 0.0
    if max_val <= 0.0:
        return time, np.full_like(time, -120.0)

    with np.errstate(divide='ignore', invalid='ignore'):
        decay_db = 10.0 * np.log10(np.maximum(integrated / max_val, 1e-12))
    
    return time, decay_db


def fit_decay(
    time: np.ndarray,
    decay_db: np.ndarray,
    start_db: float,
    end_db: float,
    max_rt60: Optional[float] = None,
    min_r2: float = 0.80,
    min_samples: int = 3
) -> Optional[float]:
    """
    Linear regression fit of the decay curve between start_db and end_db.
    Calculates the extrapolated 60 dB decay time (RT60) per ISO 3382-1 Section 6.

    Units:
    - time: seconds (s)
    - decay_db: decibels (dB)
    - slope: dB/s
    - rt = -60.0 / slope: seconds (s)

    ISO 3382-1 Normative Evaluation Ranges:
    - T20: -5.0 dB to -25.0 dB (20 dB decay range, extrapolated to 60 dB)
    - T30: -5.0 dB to -35.0 dB (30 dB decay range, extrapolated to 60 dB)
    - EDT:  0.0 dB to -10.0 dB (10 dB decay range, extrapolated to 60 dB)

    Validation Criteria & Heuristic Behavior:
    1. Dynamic Range Coverage: The decay curve must reach start_db and drop down to end_db.
       If the signal fails to reach end_db (e.g. noise floor contamination or
       insufficient duration), evaluation returns None.
    2. Minimum Sample Count (min_samples, default 3):
       At least min_samples discrete points must fall within [end_db, start_db].
       The default of 3 represents the absolute mathematical lower bound for linear regression
       with degrees of freedom N - 2 >= 1. Valid sparse decay curves (e.g. coarse simulation
       echograms with 4 to 8 samples across the interval) are not rejected solely because of
       lower sample density.
    3. Slope Stability Guard: Slope must be negative (energy dissipation) and steeper than
       -1e-5 dB/s (rejecting flat noise or amplifying curves, corresponding to RT60 >= 6,000,000 s).
    4. Linearity Application Heuristic (r^2 >= min_r2, default 0.80):
       NOTE: r^2 >= 0.80 is an APPLICATION HEURISTIC, NOT an ISO 3382 normative requirement.
       ISO 3382-1 Section 6 cautions against evaluating non-linear or multi-slope decays with
       single-slope regression, but does not specify a mandatory coefficient of determination.
       Expected Trade-offs & Error Behavior:
       - False Negatives (Valid decays rejected):
         Physically valid room decays in spaces with low modal density, prominent discrete
         reflections, or mild coupled acoustic feedback can exhibit minor curvature or modal
         ripple where r^2 falls into 0.70 - 0.79, leading to rejection under this heuristic.
       - False Positives (Invalid or multi-slope decays accepted):
         Multi-slope or curved decays evaluated over narrow intervals (e.g. EDT 10 dB range)
         or decays where an inflection knee occurs outside the evaluated interval can still
         produce r^2 >= 0.80 despite departing from ideal single-exponential decay.
    5. Extrapolated RT Bounds: rt >= 0.001 s and (if specified) rt <= max_rt60.
    """
    if len(time) < min_samples or len(decay_db) < min_samples:
        return None

    # 1. Dynamic range check: ensure curve actually spans the evaluation window
    if np.min(decay_db) > (end_db + 0.5) or np.max(decay_db) < (start_db - 0.5):
        return None  # Insufficient dynamic range to evaluate interval

    mask = (decay_db <= start_db) & (decay_db >= end_db)
    indices = np.where(mask)[0]
    
    # 2. Sample density check (min_samples)
    if len(indices) < min_samples:
        return None
    
    t_fit = time[indices]
    y_fit = decay_db[indices]
    
    if len(t_fit) < 2 or (t_fit[-1] - t_fit[0]) <= 0:
        return None
        
    try:
        slope, intercept = np.polyfit(t_fit, y_fit, 1)
    except (np.linalg.LinAlgError, FloatingPointError):
        return None

    # 3. Slope check: reject flat, rising, or near-zero slopes
    # slope >= -1e-5 dB/s corresponds to RT60 >= 6,000,000 seconds
    if slope >= -1e-5:
        return None

    # 4. Linearity application heuristic check (r^2 >= min_r2)
    y_pred = slope * t_fit + intercept
    ss_res = float(np.sum((y_fit - y_pred) ** 2))
    ss_tot = float(np.sum((y_fit - np.mean(y_fit)) ** 2))
    if ss_tot > 1e-9:
        r2 = 1.0 - (ss_res / ss_tot)
        if r2 < min_r2:
            return None  # Fails linearity heuristic (curved, multi-slope, or noisy decay)
        
    # 5. Extrapolate to 60 dB drop
    rt = -60.0 / slope
    if rt < 0.001:
        return None  # Unphysical instantaneous drop

    if max_rt60 is not None and rt > max_rt60:
        return None  # Optional application-specific cap
        
    return float(rt)


def compute_iso3382_metrics(
    time_series: List[float],
    energy_series: List[float],
    power_watts: Optional[float] = None,
    max_rt60: Optional[float] = None,
    min_samples: int = 3
) -> Dict[str, Optional[float]]:
    """
    Calculate all standard ISO 3382 room acoustic metrics from energy arrival history.
    """
    if not isinstance(time_series, (list, tuple, np.ndarray)) or not isinstance(energy_series, (list, tuple, np.ndarray)):
        raise ValidationError("time_series and energy_series must be list or array sequences")

    if len(time_series) != len(energy_series):
        raise ValidationError(
            f"time_series and energy_series must have identical length (got {len(time_series)} vs {len(energy_series)})"
        )
        
    t = np.array(time_series, dtype=np.float64)
    e = np.array(energy_series, dtype=np.float64)
    
    # Filter out NaNs and Infs
    valid_mask = np.isfinite(t) & np.isfinite(e) & (e >= 0.0)
    t = t[valid_mask]
    e = e[valid_mask]
    
    if len(t) < 3 or len(e) < 3 or np.sum(e) <= 0.0:
        return {
            "T30": None, "T20": None, "EDT": None,
            "C50": None, "C80": None, "D50": None,
            "Ts": None, "SPL": None
        }

    t_sch, decay_db = schroeder_decay(t, e)
    
    # 1. T30 (-5 dB to -35 dB)
    t30 = fit_decay(t_sch, decay_db, start_db=-5.0, end_db=-35.0, max_rt60=max_rt60, min_samples=min_samples)
    
    # 2. T20 (-5 dB to -25 dB)
    t20 = fit_decay(t_sch, decay_db, start_db=-5.0, end_db=-25.0, max_rt60=max_rt60, min_samples=min_samples)
    
    # 3. EDT (0 dB to -10 dB)
    edt = fit_decay(t_sch, decay_db, start_db=0.0, end_db=-10.0, max_rt60=max_rt60, min_samples=min_samples)
    
    # 4. Clarity C50 (50 ms threshold)
    e_early_50 = float(np.sum(e[t <= 0.050]))
    e_late_50 = float(np.sum(e[t > 0.050]))
    c50 = 10.0 * np.log10(e_early_50 / e_late_50) if (e_late_50 > 0.0 and e_early_50 > 0.0) else None
    
    # 5. Clarity C80 (80 ms threshold)
    e_early_80 = float(np.sum(e[t <= 0.080]))
    e_late_80 = float(np.sum(e[t > 0.080]))
    c80 = 10.0 * np.log10(e_early_80 / e_late_80) if (e_late_80 > 0.0 and e_early_80 > 0.0) else None
    
    # 6. Definition D50 (0 to 100%)
    total_energy = float(np.sum(e))
    d50 = (e_early_50 / total_energy) * 100.0 if total_energy > 0.0 else None
    
    # 7. Center Time Ts (seconds)
    ts = float(np.sum(t * e) / total_energy) if total_energy > 0.0 else None
    
    # 8. Sound Pressure Level SPL (relative dB)
    spl = 10.0 * np.log10(total_energy / 1e-12) if total_energy > 0.0 else None
    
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
    Standard Sabine equation: T60 = (0.161 * V) / A.
    Raises ValidationError on non-positive volume or absorption area.
    """
    v = validate_positive_number(volume_m3, "volume_m3")
    a = validate_positive_number(absorption_area_m2, "absorption_area_m2")
    return (0.161 * v) / a


def calculate_eyring_rt60(
    volume_m3: float,
    surface_area_m2: float,
    mean_absorption_alpha: float,
    air_attenuation_m: float = 0.0
) -> float:
    """
    Standard Eyring-Norris equation with air attenuation:
    T60 = (0.161 * V) / (-S * ln(1 - alpha) + 4 * m * V).
    """
    v = validate_positive_number(volume_m3, "volume_m3")
    s = validate_positive_number(surface_area_m2, "surface_area_m2")
    m_val = validate_positive_number(air_attenuation_m, "air_attenuation_m", allow_zero=True)
    
    alpha = min(max(float(mean_absorption_alpha), 1e-5), 0.999)
    denominator = -s * math.log(1.0 - alpha) + (4.0 * m_val * v)
    if denominator <= 0.0:
        raise ValidationError("Invalid Eyring denominator (non-positive total absorption)")
    return (0.161 * v) / denominator
