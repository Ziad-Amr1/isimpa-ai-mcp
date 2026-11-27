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

    with pytest.raises(ValidationError, match="absorption coefficient"):
        validate_materials([{
            "id": 0,
            "absorption": [1.5, 0.1, 0.2, 0.2, 0.3, 0.3]
        }])
