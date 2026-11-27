"""
Tests for Materials Library and Room Standards
==============================================
Verifies acoustic material database queries and room performance evaluation.
"""

import pytest

from isimpa_mcp import materials
from isimpa_mcp import room_standards
from isimpa_mcp.validation import ValidationError


def test_get_material_valid():
    m = materials.get_material("carpet_heavy_underlay")
    assert "name" in m
    assert len(m["absorption"]) == 6
    assert len(m["scattering"]) == 6
    assert m["category"] == "Flooring"


def test_get_material_case_insensitive():
    m1 = materials.get_material("CARPET_HEAVY_UNDERLAY")
    m2 = materials.get_material("carpet_heavy_underlay")
    assert m1["name"] == m2["name"]


def test_get_material_invalid():
    with pytest.raises(KeyError, match="not found in database"):
        materials.get_material("unobtainium_foam_xyz")


def test_list_materials_all_and_filtered():
    all_mats = materials.list_materials()
    assert len(all_mats) >= 10

    flooring_mats = materials.list_materials(category="Flooring")
    assert len(flooring_mats) > 0
    for m in flooring_mats:
        assert m["category"] == "Flooring"


def test_list_typologies():
    typologies = room_standards.list_typologies()
    assert len(typologies) >= 5
    ids = [t["id"] for t in typologies]
    assert "classroom" in ids
    assert "symphony_hall" in ids


def test_evaluate_room_metrics_classroom_optimal():
    res = room_standards.evaluate_room_metrics("classroom", measured_t30=0.65, measured_c50=3.5)
    assert res["reverberation_status"] == "Optimal"
    assert "C50" in res["parameters_evaluation"]
    assert res["parameters_evaluation"]["C50"]["status"] == "Good"


def test_evaluate_room_metrics_classroom_underdamped():
    res = room_standards.evaluate_room_metrics("classroom", measured_t30=1.8)
    assert res["reverberation_status"] == "Overly Reverberant / Underdamped"


def test_evaluate_room_metrics_classroom_overdamped():
    res = room_standards.evaluate_room_metrics("classroom", measured_t30=0.3)
    assert res["reverberation_status"] == "Too Dry / Overdamped"


def test_evaluate_room_metrics_with_volume():
    res = room_standards.evaluate_room_metrics("classroom", measured_t30=0.6, volume_m3=200.0)
    assert res["target_T30_nominal_s"] is not None


def test_evaluate_room_metrics_invalid_type():
    with pytest.raises(ValidationError, match="not found"):
        room_standards.evaluate_room_metrics("submarine_cabin", measured_t30=0.5)


def test_evaluate_room_metrics_invalid_t30():
    with pytest.raises(ValidationError, match="must be > 0.0"):
        room_standards.evaluate_room_metrics("classroom", measured_t30=-0.5)
