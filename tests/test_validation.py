"""
Tests for Input Validation Utilities
====================================
Verifies path sanitization, numerical constraints, and schema validation.
"""

import os
import math
import pytest

from isimpa_mcp.validation import (
    validate_path,
    validate_finite_number,
    validate_positive_number,
    validate_range,
    validate_sources,
    validate_receivers,
    validate_materials,
    ValidationError
)


def test_validate_path_normal(tmp_path):
    p = str(tmp_path / "valid_folder")
    res = validate_path(p)
    assert os.path.isabs(res)


def test_validate_path_empty():
    with pytest.raises(ValidationError, match="cannot be empty"):
        validate_path("   ")


def test_validate_path_null_bytes():
    with pytest.raises(ValidationError, match="null bytes"):
        validate_path("some/path\0with/null")


def test_validate_path_must_exist(tmp_path):
    missing = str(tmp_path / "non_existent.txt")
    with pytest.raises(FileNotFoundError):
        validate_path(missing, must_exist=True)

    existing = tmp_path / "file.txt"
    existing.write_text("hello")
    res = validate_path(str(existing), must_exist=True, is_file=True)
    assert os.path.isfile(res)

    with pytest.raises(ValidationError, match="must be a directory"):
        validate_path(str(existing), must_exist=True, is_dir=True)


def test_validate_finite_number():
    assert validate_finite_number(-15.5, "coord") == -15.5
    assert validate_finite_number(0.0, "coord") == 0.0
    with pytest.raises(ValidationError, match="cannot be NaN or Infinite"):
        validate_finite_number(float("nan"), "coord")
    with pytest.raises(ValidationError, match="cannot be NaN or Infinite"):
        validate_finite_number(float("inf"), "coord")


def test_validate_positive_number():
    assert validate_positive_number(5.5, "param") == 5.5
    assert validate_positive_number("10", "param") == 10.0
    assert validate_positive_number(0.0, "param", allow_zero=True) == 0.0

    with pytest.raises(ValidationError, match="must be > 0.0"):
        validate_positive_number(0.0, "param", allow_zero=False)

    with pytest.raises(ValidationError, match="must be >= 0.0"):
        validate_positive_number(-2.0, "param", allow_zero=True)

    with pytest.raises(ValidationError, match="cannot be NaN"):
        validate_positive_number(float("nan"), "param")


def test_validate_range():
    assert validate_range(50.0, 0.0, 100.0, "humidity") == 50.0
    with pytest.raises(ValidationError, match="must be between"):
        validate_range(150.0, 0.0, 100.0, "humidity")
    with pytest.raises(ValidationError, match="must be between"):
        validate_range(-5.0, 0.0, 100.0, "humidity")


def test_validate_sources_valid():
    sources = [{"name": "S1", "position": [-1.0, 2.0, -3.0], "power_db": 95.0}]
    res = validate_sources(sources)
    assert len(res) == 1
    assert res[0]["position"] == [-1.0, 2.0, -3.0]
    assert res[0]["power_db"] == 95.0


def test_validate_sources_invalid():
    with pytest.raises(ValidationError, match="non-empty list"):
        validate_sources([])

    with pytest.raises(ValidationError, match="3-element 'position'"):
        validate_sources([{"name": "S1", "position": [1.0, 2.0]}])

    with pytest.raises(ValidationError, match="power_db"):
        validate_sources([{"name": "S1", "position": [1.0, 2.0, 3.0], "power_db": 250.0}])


def test_validate_receivers_valid():
    receivers = [{"name": "R1", "position": [-10.0, 0.0, 1.2]}]
    res = validate_receivers(receivers)
    assert len(res) == 1
    assert res[0]["position"] == [-10.0, 0.0, 1.2]


def test_validate_receivers_invalid():
    with pytest.raises(ValidationError, match="non-empty list"):
        validate_receivers([])

    with pytest.raises(ValidationError, match="3-element 'position'"):
        validate_receivers([{"name": "R1", "position": [0.0, 0.0]}])


def test_validate_materials_valid():
    materials = [{
        "id": 0,
        "name": "Wall",
        "absorption": [0.1, 0.1, 0.2, 0.2, 0.3, 0.3],
        "scattering": [0.05, 0.05, 0.1, 0.1, 0.1, 0.1]
    }]
    res = validate_materials(materials)
    assert len(res) == 1
    assert res[0]["id"] == 0


def test_validate_materials_invalid():
    with pytest.raises(ValidationError, match="non-empty list"):
        validate_materials([])

    # Negative absorption
    with pytest.raises(ValidationError, match="cannot be negative"):
        validate_materials([{
            "id": 0,
            "absorption": [-0.1, 0.1, 0.2, 0.2, 0.3, 0.3]
        }])

    # Apparent absorption > 1.0 rejected with diagnostic
    with pytest.raises(ValidationError, match="exceeds 1.0"):
        validate_materials([{
            "id": 0,
            "absorption": [1.15, 0.1, 0.2, 0.2, 0.3, 0.3]
        }])


def test_validate_absorption_boundaries():
    # Exactly 0.0 and exactly 1.0 are valid solver boundaries
    mat_boundary = [{
        "id": 1,
        "name": "BoundaryTest",
        "absorption": [0.0, 1.0, 0.0, 1.0, 0.5, 0.5],
        "scattering": [0.0, 1.0, 0.0, 1.0, 0.2, 0.2]
    }]
    res = validate_materials(mat_boundary)
    assert res[0]["absorption"][0] == 0.0
    assert res[0]["absorption"][1] == 1.0


def test_convert_apparent_to_solver_absorption():
    from isimpa_mcp.validation import convert_apparent_to_solver_absorption
    apparent = [0.80, 0.95, 1.15, 1.25, 0.90, 0.75]
    solver_alpha, audit = convert_apparent_to_solver_absorption(apparent, max_alpha=0.99)

    assert solver_alpha[0] == 0.80
    assert solver_alpha[1] == 0.95
    assert solver_alpha[2] == 0.99  # Clamped from 1.15
    assert solver_alpha[3] == 0.99  # Clamped from 1.25
    assert audit["clamped_count"] == 2
    assert audit["original_measured"] == apparent


def test_absorption_conversion_and_serialization_preservation():
    """
    Test Requirement 5:
    1. Proves original measured apparent coefficients survive conversion.
    2. Proves solver receives strictly valid values <= 1.0.
    3. Proves full preservation across JSON serialization and deserialization.
    """
    import json
    from isimpa_mcp.validation import convert_apparent_to_solver_absorption

    # Original laboratory ISO 354 measurements with edge diffraction (> 1.0)
    original_apparent = [0.70, 0.85, 1.18, 1.32, 0.95, 0.80]
    solver_alpha, audit = convert_apparent_to_solver_absorption(original_apparent, max_alpha=0.99)

    # 1. Verify solver constraints satisfied
    assert all(0.0 <= a <= 0.99 for a in solver_alpha)
    assert solver_alpha[2] == 0.99
    assert solver_alpha[3] == 0.99

    # 2. Verify original measured data survives in audit record
    assert audit["original_measured"] == original_apparent

    # 3. Construct material entry with both solver absorption and measured apparent data
    mat_def = [{
        "id": 10,
        "name": "DiffractiveAcousticBaffle",
        "absorption": solver_alpha,
        "measured_absorption": original_apparent,
        "scattering": [0.15] * 6
    }]
    validated = validate_materials(mat_def)
    assert validated[0]["absorption"] == solver_alpha
    assert validated[0]["measured_absorption"] == original_apparent

    # 4. Serialize to JSON and deserialize back
    serialized = json.dumps(validated)
    restored = json.loads(serialized)

    # 5. Verify integrity after persistence cycle
    assert restored[0]["absorption"] == solver_alpha
    assert all(a <= 1.0 for a in restored[0]["absorption"])
    assert restored[0]["measured_absorption"] == original_apparent
    assert restored[0]["measured_absorption"][2] == 1.18
    assert restored[0]["measured_absorption"][3] == 1.32


def test_tetgen_quality_boundary_validation():
    # Boundary validation for TetGen quality setting
    assert validate_range(1.0, 1.0, 5.0, "quality") == 1.0
    assert validate_range(1.414, 1.0, 5.0, "quality") == 1.414
    assert validate_range(5.0, 1.0, 5.0, "quality") == 5.0

    with pytest.raises(ValidationError, match="between 1.0 and 5.0"):
        validate_range(0.9, 1.0, 5.0, "quality")

    with pytest.raises(ValidationError, match="between 1.0 and 5.0"):
        validate_range(5.1, 1.0, 5.0, "quality")

    with pytest.raises(ValidationError, match="between 1.0 and 5.0"):
        validate_range(-1.0, 1.0, 5.0, "quality")

    with pytest.raises(ValidationError, match="valid number"):
        validate_range("invalid", 1.0, 5.0, "quality")
