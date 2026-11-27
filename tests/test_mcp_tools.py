"""
Tests for Registered MCP Tools and Metadata Annotations
======================================================
Verifies that all 13 MCP tools are properly registered, possess valid
ToolAnnotations metadata, and execute with expected behavior and error handling.
"""

import asyncio
from unittest.mock import patch, MagicMock
import pytest

from isimpa_mcp.mcp_server import (
    mcp,
    isimpa_get_status,
    isimpa_create_project,
    isimpa_build_config,
    isimpa_run_tetgen,
    isimpa_run_classical_theory,
    isimpa_run_spps,
    isimpa_parse_gabe,
    isimpa_parse_recp,
    isimpa_calculate_acoustic_parameters,
    isimpa_get_material_library,
    isimpa_get_room_typologies,
    isimpa_evaluate_room_performance,
    isimpa_analytical_rt60
)


def test_all_13_tools_registered_with_annotations():
    tools = asyncio.run(mcp.list_tools())
    assert len(tools) == 13

    tool_dict = {t.name: t for t in tools}
    expected_tools = [
        "isimpa_get_status",
        "isimpa_create_project",
        "isimpa_build_config",
        "isimpa_run_tetgen",
        "isimpa_run_classical_theory",
        "isimpa_run_spps",
        "isimpa_parse_gabe",
        "isimpa_parse_recp",
        "isimpa_calculate_acoustic_parameters",
        "isimpa_get_material_library",
        "isimpa_get_room_typologies",
        "isimpa_evaluate_room_performance",
        "isimpa_analytical_rt60",
    ]

    for name in expected_tools:
        assert name in tool_dict, f"Missing expected tool: {name}"
        tool = tool_dict[name]
        assert tool.annotations is not None, f"Tool {name} missing ToolAnnotations"

    # Verify classification
    assert tool_dict["isimpa_get_status"].annotations.readOnlyHint is True
    assert tool_dict["isimpa_create_project"].annotations.readOnlyHint is False
    assert tool_dict["isimpa_create_project"].annotations.destructiveHint is False
    assert tool_dict["isimpa_build_config"].annotations.destructiveHint is True
    assert tool_dict["isimpa_run_tetgen"].annotations.destructiveHint is True
    assert tool_dict["isimpa_run_classical_theory"].annotations.destructiveHint is True
    assert tool_dict["isimpa_run_classical_theory"].annotations.idempotentHint is True
    assert tool_dict["isimpa_run_spps"].annotations.destructiveHint is True
    assert tool_dict["isimpa_run_spps"].annotations.idempotentHint is False
    assert tool_dict["isimpa_parse_gabe"].annotations.readOnlyHint is True
    assert tool_dict["isimpa_parse_recp"].annotations.readOnlyHint is True
    assert tool_dict["isimpa_calculate_acoustic_parameters"].annotations.readOnlyHint is True
    assert tool_dict["isimpa_get_material_library"].annotations.readOnlyHint is True
    assert tool_dict["isimpa_get_room_typologies"].annotations.readOnlyHint is True
    assert tool_dict["isimpa_evaluate_room_performance"].annotations.readOnlyHint is True
    assert tool_dict["isimpa_analytical_rt60"].annotations.readOnlyHint is True


def test_tool_get_status():
    res = asyncio.run(isimpa_get_status())
    assert "installed" in res
    assert "executables" in res


def test_tool_create_project(tmp_path):
    p = str(tmp_path / "new_project")
    res = asyncio.run(isimpa_create_project(p))
    assert res["status"] == "success"
    assert len(res["subdirectories_created"]) == 5


def test_tool_build_config(tmp_path, sample_sources, sample_receivers, sample_materials):
    p = str(tmp_path / "cfg_project")
    res = asyncio.run(isimpa_build_config(
        p,
        sources=sample_sources,
        receivers=sample_receivers,
        materials_list=sample_materials
    ))
    assert res["status"] == "success"
    assert "config_xml" in res


def test_tool_run_tetgen_error_handling():
    res = asyncio.run(isimpa_run_tetgen("/non/existent/mesh.poly"))
    assert res["success"] is False
    assert "error" in res


def test_tool_run_classical_theory_error_handling():
    res = asyncio.run(isimpa_run_classical_theory("/non/existent/dir"))
    assert res["success"] is False


def test_tool_run_spps_error_handling():
    res = asyncio.run(isimpa_run_spps("/non/existent/dir"))
    assert res["success"] is False


def test_tool_parse_gabe(sample_gabe_file):
    res = asyncio.run(isimpa_parse_gabe(sample_gabe_file))
    assert "columns" in res


def test_tool_parse_recp(sample_recp_file):
    res = asyncio.run(isimpa_parse_recp(sample_recp_file))
    assert res["samples_count"] == 100


def test_tool_calculate_acoustic_parameters():
    t = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    e = [1.0, 0.6, 0.3, 0.1, 0.05, 0.01]
    res = asyncio.run(isimpa_calculate_acoustic_parameters(t, e))
    assert "T30" in res
    assert "SPL" in res


def test_tool_get_material_library():
    res_all = asyncio.run(isimpa_get_material_library())
    assert isinstance(res_all, list)
    assert len(res_all) > 5

    res_single = asyncio.run(isimpa_get_material_library(material_id="carpet_heavy_underlay"))
    assert isinstance(res_single, dict)
    assert res_single["name"] == "Heavy Wool/Synthetic Carpet on Underlay"


def test_tool_get_room_typologies():
    res = asyncio.run(isimpa_get_room_typologies())
    assert isinstance(res, list)
    assert len(res) >= 5


def test_tool_evaluate_room_performance():
    res = asyncio.run(isimpa_evaluate_room_performance(
        room_type="classroom",
        measured_t30=0.62,
        measured_c50=3.2
    ))
    assert res["reverberation_status"] == "Optimal"
    assert "C50" in res["parameters_evaluation"]


def test_tool_analytical_rt60():
    res = asyncio.run(isimpa_analytical_rt60(
        volume_m3=1000.0,
        surface_area_m2=600.0,
        mean_absorption_alpha=0.25
    ))
    assert "Sabine_RT60_s" in res
    assert "Eyring_RT60_s" in res
    assert res["Sabine_RT60_s"] > 0
    assert res["Eyring_RT60_s"] > 0
