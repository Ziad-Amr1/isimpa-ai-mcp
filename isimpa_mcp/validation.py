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


def validate_materials(materials_list: Any) -> List[Dict[str, Any]]:
    """Validate list of acoustic material definitions."""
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
        
        raw_abs = m.get("absorption", [0.05] * 6)
        if not isinstance(raw_abs, (list, tuple)):
            raise ValidationError(f"material[{i}].absorption must be a list of coefficients")
            
        abs_clean = [
            validate_range(a, 0.0, 1.0, f"material[{i}].absorption coefficient")
            for a in raw_abs
        ]
        
        raw_scat = m.get("scattering", [0.10] * 6)
        if not isinstance(raw_scat, (list, tuple)):
            raise ValidationError(f"material[{i}].scattering must be a list of coefficients")
            
        scat_clean = [
            validate_range(s, 0.0, 1.0, f"material[{i}].scattering coefficient")
            for s in raw_scat
        ]
        
        validated.append({
            "id": mat_id,
            "name": name,
            "absorption": abs_clean,
            "scattering": scat_clean
        })
    return validated
