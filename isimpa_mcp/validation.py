"""
Input Validation and Path Safety Utilities for I-SIMPA MCP
==========================================================
Provides comprehensive input sanitization, path validation, physical range checks,
and data integrity verification to protect the server from invalid states and errors.
"""

import os
import math
from typing import Any, Dict, List, Optional, Tuple


class ValidationError(ValueError):
    """Raised when an input parameter fails validation."""
    pass


def validate_path(
    path: str,
    param_name: str = "path",
    must_exist: bool = False,
    is_file: bool = False,
    is_dir: bool = False
) -> str:
    """
    Validate filesystem path for safety, non-emptiness, and accessibility.
    Prevents null-byte injections and verifies existence where required.
    """
    if not isinstance(path, str):
        raise ValidationError(f"{param_name} must be a string, got {type(path).__name__}")
    
    clean = path.strip()
    if not clean:
        raise ValidationError(f"{param_name} cannot be empty")
    
    if "\0" in clean:
        raise ValidationError(f"{param_name} contains invalid null bytes")
    
    norm_path = os.path.abspath(os.path.expanduser(clean))
    
    if must_exist:
        if not os.path.exists(norm_path):
            raise FileNotFoundError(f"{param_name} does not exist: {norm_path}")
        if is_file and not os.path.isfile(norm_path):
            raise ValidationError(f"{param_name} must be a regular file: {norm_path}")
        if is_dir and not os.path.isdir(norm_path):
            raise ValidationError(f"{param_name} must be a directory: {norm_path}")
            
    return norm_path


def validate_finite_number(val: Any, param_name: str) -> float:
    """Validate that value is a finite floating point number (allows negative numbers)."""
    try:
        f = float(val)
    except (TypeError, ValueError):
        raise ValidationError(f"{param_name} must be a valid number, got {val}")
        
    if math.isnan(f) or math.isinf(f):
        raise ValidationError(f"{param_name} cannot be NaN or Infinite")
        
    return f


def validate_positive_number(val: Any, param_name: str, allow_zero: bool = False) -> float:
    """Validate that value is a finite positive number."""
    f = validate_finite_number(val, param_name)
    if allow_zero:
        if f < 0.0:
            raise ValidationError(f"{param_name} must be >= 0.0, got {f}")
    else:
        if f <= 0.0:
            raise ValidationError(f"{param_name} must be > 0.0, got {f}")
            
    return f


def validate_range(val: Any, min_val: float, max_val: float, param_name: str) -> float:
    """Validate that value falls within [min_val, max_val]."""
    f = validate_finite_number(val, param_name)
    if not (min_val <= f <= max_val):
        raise ValidationError(f"{param_name} must be between {min_val} and {max_val}, got {f}")
    return f


def validate_sources(sources: Any) -> List[Dict[str, Any]]:
    """Validate list of sound sources."""
    if not isinstance(sources, list) or len(sources) == 0:
        raise ValidationError("sources must be a non-empty list of source definitions")
        
    validated = []
    for i, s in enumerate(sources):
        if not isinstance(s, dict):
            raise ValidationError(f"source[{i}] must be a dictionary")
            
        pos = s.get("position")
        if not isinstance(pos, (list, tuple)) or len(pos) != 3:
            raise ValidationError(f"source[{i}] must have a 3-element 'position' list [x, y, z]")
            
        # Coordinates can be negative
        pos_clean = [validate_finite_number(coord, f"source[{i}].position") for coord in pos]
        power = validate_range(s.get("power_db", 94.0), 0.0, 180.0, f"source[{i}].power_db")
        
        validated.append({
            "name": str(s.get("name", f"Source_{i+1}")),
            "position": pos_clean,
            "power_db": power,
            "directivity": str(s.get("directivity", "omnidirectional"))
        })
    return validated


def validate_receivers(receivers: Any) -> List[Dict[str, Any]]:
    """Validate list of punctual receivers."""
    if not isinstance(receivers, list) or len(receivers) == 0:
        raise ValidationError("receivers must be a non-empty list of receiver definitions")
        
    validated = []
    for i, r in enumerate(receivers):
        if not isinstance(r, dict):
            raise ValidationError(f"receiver[{i}] must be a dictionary")
            
        pos = r.get("position")
        if not isinstance(pos, (list, tuple)) or len(pos) != 3:
            raise ValidationError(f"receiver[{i}] must have a 3-element 'position' list [x, y, z]")
            
        # Coordinates can be negative
        pos_clean = [validate_finite_number(coord, f"receiver[{i}].position") for coord in pos]
        
        validated.append({
            "name": str(r.get("name", f"Receiver_{i+1}")),
            "position": pos_clean
        })
    return validated


def validate_absorption_coefficient(val: Any, param_name: str) -> float:
    """
    Validate that a solver-bound absorption coefficient falls within [0.0, 1.0].
    Provides an actionable scientific diagnostic separating ISO 354 laboratory
    apparent measurements from geometric ray-tracing solver requirements.
    """
    f = validate_finite_number(val, param_name)
    if f < 0.0:
        raise ValidationError(f"{param_name} cannot be negative, got {f}")
    if f > 1.0:
        raise ValidationError(
            f"{param_name} ({f}) exceeds 1.0. While laboratory measurements per ISO 354 "
            "frequently exceed 1.0 due to edge diffraction ('area effect'), geometric acoustic solvers "
            "(SPPS / Classical Theory) require energy-conserving absorption in [0.0, 1.0] "
            "(reflection = 1.0 - alpha). To simulate this material, either convert the apparent "
            "absorption using a documented edge correction or clamp to <= 1.0, while preserving "
            "the original measurement in 'measured_absorption'."
        )
    return f


def convert_apparent_to_solver_absorption(
    apparent_coefficients: List[float],
    max_alpha: float = 0.99
) -> Tuple[List[float], Dict[str, Any]]:
    """
    Explicitly convert laboratory ISO 354 apparent absorption coefficients (> 1.0)
    into solver-compatible values in [0.0, max_alpha], preserving the original data
    in an audit record.
    """
    if not isinstance(apparent_coefficients, (list, tuple)):
        raise ValidationError("apparent_coefficients must be a list or tuple")

    solver_alpha = []
    clamped_bands = []
    original_data = []

    for idx, val in enumerate(apparent_coefficients):
        f = validate_positive_number(val, f"apparent_coefficients[{idx}]", allow_zero=True)
        original_data.append(f)
        if f > 1.0:
            solver_alpha.append(float(max_alpha))
            clamped_bands.append({"band_index": idx, "measured": f, "converted": max_alpha})
        else:
            solver_alpha.append(f)

    audit = {
        "original_measured": original_data,
        "solver_compatible": solver_alpha,
        "clamped_count": len(clamped_bands),
        "clamped_bands": clamped_bands,
        "conversion_policy": f"Clamped apparent values > 1.0 to {max_alpha} for geometric ray-tracing energy conservation"
    }
    return solver_alpha, audit


def validate_materials(materials_list: Any) -> List[Dict[str, Any]]:
    """
    Validate list of acoustic material definitions.
    Strictly distinguishes solver-compatible absorption in [0.0, 1.0] from
    original measured apparent absorption in 'measured_absorption'.
    """
    if not isinstance(materials_list, list) or len(materials_list) == 0:
        raise ValidationError("materials_list must be a non-empty list of material definitions")
        
    validated = []
    for i, m in enumerate(materials_list):
        if not isinstance(m, dict):
            raise ValidationError(f"material[{i}] must be a dictionary")
            
        mat_id = int(m.get("id", i))
        if mat_id < 0:
            raise ValidationError(f"material[{i}].id must be non-negative")
            
        name = str(m.get("name", f"Material_{mat_id}"))
        
        # Solver absorption: strictly in [0.0, 1.0]
        raw_abs = m.get("absorption", [0.05] * 6)
        if not isinstance(raw_abs, (list, tuple)):
            raise ValidationError(f"material[{i}].absorption must be a list of coefficients")
            
        abs_clean = [
            validate_absorption_coefficient(a, f"material[{i}].absorption coefficient")
            for a in raw_abs
        ]
        
        # Optional measured absorption: can exceed 1.0 (apparent laboratory data)
        raw_measured = m.get("measured_absorption")
        measured_clean = None
        if raw_measured is not None:
            if not isinstance(raw_measured, (list, tuple)):
                raise ValidationError(f"material[{i}].measured_absorption must be a list of coefficients")
            measured_clean = [
                validate_positive_number(ma, f"material[{i}].measured_absorption", allow_zero=True)
                for ma in raw_measured
            ]
        
        raw_scat = m.get("scattering", [0.10] * 6)
        if not isinstance(raw_scat, (list, tuple)):
            raise ValidationError(f"material[{i}].scattering must be a list of coefficients")
            
        scat_clean = [
            validate_range(s, 0.0, 1.0, f"material[{i}].scattering coefficient")
            for s in raw_scat
        ]
        
        mat_entry = {
            "id": mat_id,
            "name": name,
            "absorption": abs_clean,
            "scattering": scat_clean
        }
        if measured_clean is not None:
            mat_entry["measured_absorption"] = measured_clean
            
        validated.append(mat_entry)
    return validated
