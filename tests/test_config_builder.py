"""
Tests for Config XML Builder
============================
Verifies simulation XML generation, schema compliance, and parameter validation.
"""

import os
import xml.etree.ElementTree as ET
import pytest

from isimpa_mcp.config_builder import build_simulation_config
from isimpa_mcp.validation import ValidationError


def test_build_simulation_config_valid(tmp_path, sample_sources, sample_receivers, sample_materials):
    xml_path = str(tmp_path / "config.xml")
    out_path = build_simulation_config(
        xml_path,
        sources=sample_sources,
        receivers=sample_receivers,
        materials=sample_materials,
        particles_per_band=15000,
        temperature_c=22.5,
        humidity_percent=55.0
    )

    assert os.path.isfile(out_path)
    tree = ET.parse(out_path)
    root = tree.getroot()
    assert root.tag == "project"

    # Check environment
    env = root.find("environment")
    assert env is not None
    assert env.find("temperature").text == "22.50"
    assert env.find("humidity").text == "55.00"

    # Check particles
    sim = root.find("simulation_parameters")
    assert sim is not None
    assert sim.find("nb_particles").text == "15000"

    # Check materials
    materials_node = root.find("materials")
    assert materials_node is not None
    assert len(materials_node.findall("material")) == 2

    # Check sources and receivers
    sources_node = root.find("sources")
    assert sources_node is not None
    assert len(sources_node.findall("source")) == 1

    receivers_node = root.find("receivers")
    assert receivers_node is not None
    assert len(receivers_node.findall("receiver")) == 2


def test_build_simulation_config_invalid_particles(tmp_path, sample_sources, sample_receivers, sample_materials):
    xml_path = str(tmp_path / "config.xml")
    with pytest.raises(ValidationError, match="particles_per_band"):
        build_simulation_config(
            xml_path,
            sources=sample_sources,
            receivers=sample_receivers,
            materials=sample_materials,
            particles_per_band=0
        )


def test_build_simulation_config_invalid_temperature(tmp_path, sample_sources, sample_receivers, sample_materials):
    xml_path = str(tmp_path / "config.xml")
    with pytest.raises(ValidationError, match="temperature_c"):
        build_simulation_config(
            xml_path,
            sources=sample_sources,
            receivers=sample_receivers,
            materials=sample_materials,
            temperature_c=100.0  # above max 60°C
        )


def test_build_simulation_config_empty_sources(tmp_path, sample_receivers, sample_materials):
    xml_path = str(tmp_path / "config.xml")
    with pytest.raises(ValidationError, match="sources must be a non-empty list"):
        build_simulation_config(
            xml_path,
            sources=[],
            receivers=sample_receivers,
            materials=sample_materials
        )
