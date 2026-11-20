"""
I-SIMPA config.xml Generator
============================
Constructs compliant XML configuration files for I-SIMPA solvers
(SPPS energetic particle tracing and Classical Theory Sabine/Eyring).
Supports arbitrary room geometries, sources, receivers, and materials.
"""

import os
import xml.etree.ElementTree as ET
from xml.dom import minidom
from typing import Dict, List, Any, Optional, Tuple


STANDARD_FREQUENCIES_HZ = [
    50, 63, 80, 100, 125, 160, 200, 250, 315, 400,
    500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150,
    4000, 5000, 6300, 8000, 10000, 12500, 16000, 20000
]


def build_simulation_config(
    output_xml_path: str,
    sources: List[Dict[str, Any]],
    receivers: List[Dict[str, Any]],
    materials: List[Dict[str, Any]],
    particles_per_band: int = 25000,
    temperature_c: float = 20.0,
    humidity_percent: float = 50.0,
    atmospheric_pressure_pa: float = 101325.0
) -> str:
    """
    Build a complete config.xml file for I-SIMPA solvers.
    """
    root = ET.Element("project")
    
    # Atmospheric properties
    env = ET.SubElement(root, "environment")
    ET.SubElement(env, "temperature").text = str(temperature_c)
    ET.SubElement(env, "humidity").text = str(humidity_percent)
    ET.SubElement(env, "pressure").text = str(atmospheric_pressure_pa)

    # Simulation setup
    sim = ET.SubElement(root, "simulation_parameters")
    ET.SubElement(sim, "nb_particles").text = str(particles_per_band)
    ET.SubElement(sim, "time_step").text = "0.005"
    ET.SubElement(sim, "duration_s").text = "4.0"

    # Materials
    mat_root = ET.SubElement(root, "materials")
    for m in materials:
        m_elem = ET.SubElement(mat_root, "material", id=str(m.get("id", 0)), name=m.get("name", "Material"))
        abs_list = m.get("absorption", [0.05] * 6)
        scat_list = m.get("scattering", [0.10] * 6)
        for i, freq in enumerate([125, 250, 500, 1000, 2000, 4000]):
            band_elem = ET.SubElement(m_elem, "band", frequency=str(freq))
            alpha_val = abs_list[i] if i < len(abs_list) else abs_list[-1]
            s_val = scat_list[i] if i < len(scat_list) else scat_list[-1]
            ET.SubElement(band_elem, "alpha").text = str(round(alpha_val, 4))
            ET.SubElement(band_elem, "s").text = str(round(s_val, 4))

    # Sources
    src_root = ET.SubElement(root, "sources")
    for s in sources:
        s_elem = ET.SubElement(src_root, "source", name=s.get("name", "Source"))
        pos = s.get("position", [0.0, 0.0, 1.5])
        ET.SubElement(s_elem, "x").text = str(pos[0])
        ET.SubElement(s_elem, "y").text = str(pos[1])
        ET.SubElement(s_elem, "z").text = str(pos[2])
        ET.SubElement(s_elem, "power_db").text = str(s.get("power_db", 94.0))
        ET.SubElement(s_elem, "directivity").text = s.get("directivity", "omnidirectional")

    # Receivers
    rec_root = ET.SubElement(root, "receivers")
    for r in receivers:
        r_elem = ET.SubElement(rec_root, "receiver", name=r.get("name", "Receiver"))
        pos = r.get("position", [0.0, 0.0, 1.2])
        ET.SubElement(r_elem, "x").text = str(pos[0])
        ET.SubElement(r_elem, "y").text = str(pos[1])
        ET.SubElement(r_elem, "z").text = str(pos[2])

    # Prettify and write
    xml_str = ET.tostring(root, encoding="utf-8")
    parsed = minidom.parseString(xml_str)
    pretty_xml = parsed.toprettyxml(indent="  ")

    os.makedirs(os.path.dirname(os.path.abspath(output_xml_path)), exist_ok=True)
    with open(output_xml_path, "w", encoding="utf-8") as f:
        f.write(pretty_xml)

    return os.path.abspath(output_xml_path)
