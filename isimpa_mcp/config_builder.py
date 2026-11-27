"""
I-SIMPA config.xml Generator
============================
Constructs compliant XML configuration files for I-SIMPA solvers
(SPPS energetic particle tracing and Classical Theory Sabine/Eyring).
Supports arbitrary room geometries, sources, receivers, and materials with
strict schema and physical parameter validation.
"""

import os
import xml.etree.ElementTree as ET
from xml.dom import minidom
from typing import Dict, List, Any, Optional

from .validation import (
    validate_path,
    validate_sources,
    validate_receivers,
    validate_materials,
    validate_positive_number,
    validate_range,
    ValidationError
)


def build_simulation_config(
    output_xml_path: str,
    sources: List[Dict[str, Any]],
    receivers: List[Dict[str, Any]],
    materials: List[Dict[str, Any]],
    particles_per_band: int = 25000,
    temperature_c: float = 20.0,
    humidity_percent: float = 50.0,
    atmospheric_pressure_pa: float = 101325.0,
    time_step_s: float = 0.005,
    duration_s: float = 4.0
) -> str:
    """
    Build a complete, validated config.xml file for I-SIMPA solvers.
    """
    # 1. Validate inputs
    safe_xml_path = validate_path(output_xml_path, param_name="output_xml_path")
    valid_sources = validate_sources(sources)
    valid_receivers = validate_receivers(receivers)
    valid_materials = validate_materials(materials)
    
    n_particles = int(validate_positive_number(particles_per_band, "particles_per_band"))
    if n_particles < 10:
        raise ValidationError(f"particles_per_band must be >= 10, got {n_particles}")
        
    temp_c = validate_range(temperature_c, -40.0, 60.0, "temperature_c")
    hum_pct = validate_range(humidity_percent, 0.0, 100.0, "humidity_percent")
    press_pa = validate_range(atmospheric_pressure_pa, 50000.0, 150000.0, "atmospheric_pressure_pa")
    t_step = validate_range(time_step_s, 0.0001, 0.1, "time_step_s")
    dur_s = validate_range(duration_s, 0.1, 30.0, "duration_s")

    # 2. Build XML DOM
    root = ET.Element("project")
    
    # Environment
    env = ET.SubElement(root, "environment")
    ET.SubElement(env, "temperature").text = f"{temp_c:.2f}"
    ET.SubElement(env, "humidity").text = f"{hum_pct:.2f}"
    ET.SubElement(env, "pressure").text = f"{press_pa:.1f}"

    # Simulation setup
    sim = ET.SubElement(root, "simulation_parameters")
    ET.SubElement(sim, "nb_particles").text = str(n_particles)
    ET.SubElement(sim, "time_step").text = f"{t_step:.4f}"
    ET.SubElement(sim, "duration_s").text = f"{dur_s:.2f}"

    # Materials
    mat_root = ET.SubElement(root, "materials")
    for m in valid_materials:
        m_elem = ET.SubElement(mat_root, "material", id=str(m["id"]), name=m["name"])
        abs_list = m["absorption"]
        scat_list = m["scattering"]
        for i, freq in enumerate([125, 250, 500, 1000, 2000, 4000]):
            band_elem = ET.SubElement(m_elem, "band", frequency=str(freq))
            alpha_val = abs_list[i] if i < len(abs_list) else abs_list[-1]
            s_val = scat_list[i] if i < len(scat_list) else scat_list[-1]
            ET.SubElement(band_elem, "alpha").text = f"{alpha_val:.4f}"
            ET.SubElement(band_elem, "s").text = f"{s_val:.4f}"

    # Sources
    src_root = ET.SubElement(root, "sources")
    for s in valid_sources:
        s_elem = ET.SubElement(src_root, "source", name=s["name"])
        pos = s["position"]
        ET.SubElement(s_elem, "x").text = f"{pos[0]:.4f}"
        ET.SubElement(s_elem, "y").text = f"{pos[1]:.4f}"
        ET.SubElement(s_elem, "z").text = f"{pos[2]:.4f}"
        ET.SubElement(s_elem, "power_db").text = f"{s['power_db']:.2f}"
        ET.SubElement(s_elem, "directivity").text = s["directivity"]

    # Receivers
    rec_root = ET.SubElement(root, "receivers")
    for r in valid_receivers:
        r_elem = ET.SubElement(rec_root, "receiver", name=r["name"])
        pos = r["position"]
        ET.SubElement(r_elem, "x").text = f"{pos[0]:.4f}"
        ET.SubElement(r_elem, "y").text = f"{pos[1]:.4f}"
        ET.SubElement(r_elem, "z").text = f"{pos[2]:.4f}"

    # 3. Prettify and write
    xml_str = ET.tostring(root, encoding="utf-8")
    parsed = minidom.parseString(xml_str)
    pretty_xml = parsed.toprettyxml(indent="  ")

    os.makedirs(os.path.dirname(safe_xml_path), exist_ok=True)
    with open(safe_xml_path, "w", encoding="utf-8") as f:
        f.write(pretty_xml)

    return safe_xml_path
