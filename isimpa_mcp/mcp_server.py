"""
I-SIMPA AI Model Context Protocol (MCP) Server
==============================================
Enables AI assistants (Google Antigravity, OpenCode, Claude Desktop, Cursor)
to configure and execute room acoustic simulations with I-SIMPA 1.3.4.
"""

import os
import sys
import logging
from typing import Any, Dict, List, Optional
from mcp.server.fastmcp import FastMCP

from .isimpa_client import ISIMPAClient
from .gabe_parser import parse_gabe_file, parse_recp_file
from .iso3382 import (
    compute_iso3382_metrics,
    calculate_sabine_rt60,
    calculate_eyring_rt60
)
from . import materials
from . import room_standards
from . import config_builder

# Configure logging to stderr so stdout is reserved for JSON-RPC stdio
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [ISIMPA.MCP] %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)]
)
logger = logging.getLogger("ISIMPA.MCP.Server")

client = ISIMPAClient()

mcp = FastMCP(
    name="I-SIMPA Room Acoustics",
    instructions=(
        "I-SIMPA Room Acoustics MCP server connects AI agents to I-SIMPA 1.3.4 acoustic solvers. "
        "Use isimpa_get_status to verify solver availability. "
        "Use isimpa_create_project and isimpa_build_config to initialize compliant simulation projects. "
        "Use isimpa_run_tetgen to generate volumetric tetrahedral meshes. "
        "Use isimpa_run_classical_theory and isimpa_run_spps to run acoustic solvers. "
        "Use isimpa_parse_gabe and isimpa_calculate_acoustic_parameters to extract ISO 3382 metrics. "
        "Use isimpa_get_material_library and isimpa_evaluate_room_performance to benchmark results against standards."
    )
)


@mcp.tool(name="isimpa_get_status")
async def isimpa_get_status() -> Dict[str, Any]:
    """Check I-SIMPA 1.3.4 installation status and solver executables (SPPS, Classical Theory, TetGen)."""
    return client.get_status()


@mcp.tool(name="isimpa_create_project")
async def isimpa_create_project(project_dir: str) -> Dict[str, Any]:
    """
    Initialize a compliant I-SIMPA project folder structure.
    Pre-creates all 5 mandatory subdirectories required by SPPS to prevent solver crashes.
    """
    return client.scaffold_project_directory(project_dir)


@mcp.tool(name="isimpa_build_config")
async def isimpa_build_config(
    project_dir: str,
    sources: List[Dict[str, Any]],
    receivers: List[Dict[str, Any]],
    materials_list: List[Dict[str, Any]],
    particles_per_band: int = 25000,
    temperature_c: float = 20.0,
    humidity_percent: float = 50.0
) -> Dict[str, Any]:
    """
    Generate a compliant config.xml for Classical Theory and SPPS particle tracing solvers.
    Accepts arbitrary source positions, receiver coordinates, and material absorption spectra.
    """
    cfg_path = os.path.join(project_dir, "config.xml")
    res_path = config_builder.build_simulation_config(
        cfg_path,
        sources=sources,
        receivers=receivers,
        materials=materials_list,
        particles_per_band=particles_per_band,
        temperature_c=temperature_c,
        humidity_percent=humidity_percent
    )
    return {"status": "success", "config_xml": res_path}


@mcp.tool(name="isimpa_run_tetgen")
async def isimpa_run_tetgen(
    poly_path: str,
    output_dir: Optional[str] = None,
    quality: float = 1.414
) -> Dict[str, Any]:
    """Generate 3D tetrahedral volumetric mesh from boundary .poly model using TetGen (-Qpq{quality}An)."""
    return client.run_tetgen_meshing(poly_path, output_dir=output_dir, quality=quality)


@mcp.tool(name="isimpa_run_classical_theory")
async def isimpa_run_classical_theory(project_dir: str, timeout_seconds: int = 180) -> Dict[str, Any]:
    """Run Classical Theory solver (Sabine and Eyring equations) on a project's config.xml."""
    return client.run_classical_theory(project_dir, timeout=timeout_seconds)


@mcp.tool(name="isimpa_run_spps")
async def isimpa_run_spps(project_dir: str, timeout_seconds: int = 600) -> Dict[str, Any]:
    """Run SPPS (Energetic Particle Tracing) acoustic simulation on project config.xml."""
    return client.run_spps_simulation(project_dir, timeout=timeout_seconds)


@mcp.tool(name="isimpa_parse_gabe")
async def isimpa_parse_gabe(filepath: str) -> Dict[str, Any]:
    """Parse an I-SIMPA binary .gabe file into structured tabular JSON data (columns, rows, headers)."""
    return parse_gabe_file(filepath)


@mcp.tool(name="isimpa_parse_recp")
async def isimpa_parse_recp(filepath: str) -> Dict[str, Any]:
    """Parse an I-SIMPA receiver impulse response / energy history (.recp file)."""
    return parse_recp_file(filepath)


@mcp.tool(name="isimpa_calculate_acoustic_parameters")
async def isimpa_calculate_acoustic_parameters(
    time_series: List[float],
    energy_series: List[float]
) -> Dict[str, Any]:
    """
    Compute standard ISO 3382 room acoustic metrics from energy arrival history:
    T30 (Reverberation Time), T20, EDT (Early Decay Time), C50 (Speech Clarity),
    C80 (Music Clarity), D50 (Definition), Ts (Center Time), and relative SPL.
    """
    return compute_iso3382_metrics(time_series, energy_series)


@mcp.tool(name="isimpa_get_material_library")
async def isimpa_get_material_library(category: Optional[str] = None, material_id: Optional[str] = None) -> Any:
    """
    Retrieve acoustic absorption (alpha) and scattering coefficients across octave bands
    (125 Hz to 4000 Hz) for standard architectural materials.
    """
    if material_id:
        return materials.get_material(material_id)
    return materials.list_materials(category=category)


@mcp.tool(name="isimpa_get_room_typologies")
async def isimpa_get_room_typologies() -> List[Dict[str, Any]]:
    """List international acoustic standards and target RT60 ranges across room typologies."""
    return room_standards.list_typologies()


@mcp.tool(name="isimpa_evaluate_room_performance")
async def isimpa_evaluate_room_performance(
    room_type: str,
    measured_t30: float,
    measured_c50: Optional[float] = None,
    measured_c80: Optional[float] = None,
    volume_m3: Optional[float] = None
) -> Dict[str, Any]:
    """
    Benchmark simulated or measured acoustic metrics against international design standards
    (ISO 3382, DIN 18041, BB93, ANSI S12.60).
    """
    return room_standards.evaluate_room_metrics(
        room_type=room_type,
        measured_t30=measured_t30,
        measured_c50=measured_c50,
        measured_c80=measured_c80,
        volume_m3=volume_m3
    )


@mcp.tool(name="isimpa_analytical_rt60")
async def isimpa_analytical_rt60(
    volume_m3: float,
    surface_area_m2: float,
    mean_absorption_alpha: float,
    air_attenuation_m: float = 0.0
) -> Dict[str, float]:
    """Analytical calculation of Sabine and Eyring reverberation times (T60) for preliminary feasibility."""
    a_sabine = surface_area_m2 * mean_absorption_alpha
    t_sabine = calculate_sabine_rt60(volume_m3, a_sabine)
    t_eyring = calculate_eyring_rt60(volume_m3, surface_area_m2, mean_absorption_alpha, air_attenuation_m)
    return {
        "volume_m3": volume_m3,
        "surface_area_m2": surface_area_m2,
        "mean_absorption_alpha": mean_absorption_alpha,
        "absorption_area_m2": round(a_sabine, 2),
        "Sabine_RT60_s": round(t_sabine, 3),
        "Eyring_RT60_s": round(t_eyring, 3),
    }


def main():
    """CLI entry point for running the I-SIMPA MCP stdio server."""
    mcp.run()


if __name__ == "__main__":
    main()
