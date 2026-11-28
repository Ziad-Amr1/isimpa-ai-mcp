"""
I-SIMPA AI Model Context Protocol (MCP) Server
==============================================
Enables AI assistants (Google Antigravity, OpenCode, Claude Desktop, Cursor)
to configure and execute room acoustic simulations with I-SIMPA 1.3.4
with full tool annotations, strict security validations, and defensive error handling.

Complies with Glama Tool Definition Quality Score (TDQS) guidelines:
- Explicit purpose clarity and usage guidelines (prerequisites, workflow sequence, alternatives).
- Behavioral transparency (filesystem side effects, overwrites, timeout limits).
- Complete parameter semantics (units, ranges, defaults, data structures, and concrete examples).
"""

import os
import sys
import logging
from typing import Annotated, Any, Dict, List, Optional
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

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
from .validation import ValidationError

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
        "I-SIMPA Room Acoustics MCP server connects AI agents to I-SIMPA 1.3.4 acoustic simulation engines. "
        "Standard Simulation Workflow: "
        "1. Diagnostics: Call isimpa_get_status to verify installed solver binaries. "
        "2. Feasibility: Call isimpa_analytical_rt60 to estimate expected Sabine/Eyring reverberation times. "
        "3. Setup: Call isimpa_create_project to scaffold required project subdirectories, then call "
        "   isimpa_build_config with sound sources, receivers, and material absorption spectra. "
        "4. Meshing: Call isimpa_run_tetgen on exported 3D boundary geometry (.poly) to generate a tetrahedral mesh. "
        "5. Execution: Call isimpa_run_classical_theory for rapid statistical decay or isimpa_run_spps for full "
        "   3D energetic sound particle tracing. "
        "6. Analysis: Parse output files using isimpa_parse_recp or isimpa_parse_gabe, then pass time-energy arrivals "
        "   to isimpa_calculate_acoustic_parameters to extract ISO 3382 metrics (T30, T20, EDT, C50, C80, D50, Ts, SPL). "
        "7. Benchmarking: Compare simulated metrics against international standards using isimpa_evaluate_room_performance."
    )
)


@mcp.tool(
    name="isimpa_get_status",
    description=(
        "Check I-SIMPA 1.3.4 installation status and verify availability of all simulation solver binaries "
        "(SPPS energetic particle tracer, Classical Theory statistical solver, TetGen tetrahedral mesher, "
        "and embedded Python runtime).\n\n"
        "Usage Guidelines:\n"
        "- When to use: Always run this as the very first diagnostic step before attempting to build configs or run simulations.\n"
        "- Alternatives: If I-SIMPA executables are missing, analytical calculations (isimpa_analytical_rt60), "
        "material lookups (isimpa_get_material_library), standards benchmarking (isimpa_evaluate_room_performance), "
        "and parsing of existing files (isimpa_parse_gabe, isimpa_parse_recp) remain fully functional."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_get_status() -> Dict[str, Any]:
    """
    Check I-SIMPA 1.3.4 installation status and verify availability of all simulation solver binaries.
    
    Returns a dictionary indicating whether I-SIMPA is installed, the root directory path,
    and individual boolean availability flags for spps, classical_theory, tetgen, and embedded_python.
    """
    return client.get_status()


@mcp.tool(
    name="isimpa_create_project",
    description=(
        "Initialize a compliant I-SIMPA project folder structure with all required subdirectories.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Call before isimpa_build_config to prepare a clean project directory.\n"
        "- Prerequisites: Provide a writable folder path.\n"
        "- Side Effects: Creates the root directory if it does not exist, plus 5 mandatory subdirectories "
        "('Mesh', 'Intensity animation', 'Punctual receivers', 'Surface receivers', 'Source directivity'). "
        "Pre-creating these folders prevents silent crash bugs in SPPS particle tracing."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_create_project(
    project_dir: Annotated[
        str,
        Field(
            description=(
                "Target filesystem path where the I-SIMPA project will be initialized. "
                "Can be absolute (e.g. 'C:/simulations/classroom_01') or relative. "
                "All mandatory solver subdirectories will be created inside this path."
            )
        )
    ]
) -> Dict[str, Any]:
    """
    Initialize a compliant I-SIMPA project folder structure.
    Pre-creates all 5 mandatory subdirectories required by SPPS to prevent solver crashes.
    """
    try:
        return client.scaffold_project_directory(project_dir)
    except Exception as e:
        return {"status": "error", "error": str(e)}


@mcp.tool(
    name="isimpa_build_config",
    description=(
        "Generate a compliant config.xml simulation configuration file for I-SIMPA Classical Theory and SPPS solvers.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Run after isimpa_create_project to define simulation geometry elements, sound sources, "
        "microphones (receivers), surface materials with frequency-dependent absorption/scattering, and atmospheric settings.\n"
        "- Prerequisites: Project directory must be initialized. Sources, receivers, and materials lists must be non-empty.\n"
        "- Side Effects: Overwrites any existing 'config.xml' inside project_dir.\n"
        "- Subsequent Step: Proceed to isimpa_run_tetgen (if meshing is needed) or isimpa_run_classical_theory / isimpa_run_spps."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_build_config(
    project_dir: Annotated[
        str,
        Field(
            description="Path to the initialized project directory where 'config.xml' will be written."
        )
    ],
    sources: Annotated[
        List[Dict[str, Any]],
        Field(
            description=(
                "List of acoustic sound source definitions. Each dict must include:\n"
                "- 'name' (str): Unique identifier (e.g. 'Omni_Speaker_1').\n"
                "- 'position' (list of 3 floats [x, y, z]): Coordinates in meters relative to room origin (e.g. [0.0, 5.0, 1.5]).\n"
                "- 'power_db' (float, optional): Sound power level in decibels (dB), default 94.0 dB.\n"
                "- 'directivity' (str, optional): Emission pattern (default 'omnidirectional').\n"
                "Example: [{'name': 'Stage_Speaker', 'position': [0.0, 4.0, 1.6], 'power_db': 95.0}]"
            )
        )
    ],
    receivers: Annotated[
        List[Dict[str, Any]],
        Field(
            description=(
                "List of punctual acoustic receiver (microphone) positions. Each dict must include:\n"
                "- 'name' (str): Unique identifier (e.g. 'Rec_Center', 'Seat_Row10').\n"
                "- 'position' (list of 3 floats [x, y, z]): Coordinates in meters (e.g. [0.0, 0.0, 1.2]).\n"
                "Example: [{'name': 'Receiver_Audience_Center', 'position': [0.0, -2.0, 1.2]}]"
            )
        )
    ],
    materials_list: Annotated[
        List[Dict[str, Any]],
        Field(
            description=(
                "List of surface material acoustic properties across 6 standard octave bands "
                "[125 Hz, 250 Hz, 500 Hz, 1000 Hz, 2000 Hz, 4000 Hz]. Each dict must include:\n"
                "- 'id' (int >= 0): Unique material index matching boundary face face_material IDs.\n"
                "- 'name' (str): Descriptive label (e.g. 'Acoustic_Plaster', 'Carpet_Tile').\n"
                "- 'absorption' (list of 6 floats in [0.0, 1.0]): Absorption coefficients per band.\n"
                "- 'scattering' (list of 6 floats in [0.0, 1.0]): Diffusion/scattering coefficients per band.\n"
                "Example: [{'id': 0, 'name': 'Acoustic_Plaster', 'absorption': [0.05, 0.08, 0.12, 0.15, 0.20, 0.22], 'scattering': [0.1, 0.15, 0.2, 0.25, 0.3, 0.35]}]. "
                "Use isimpa_get_material_library to retrieve standard empirical materials."
            )
        )
    ],
    particles_per_band: Annotated[
        int,
        Field(
            default=25000,
            description=(
                "Number of sound energy particles simulated per octave band for SPPS particle tracing. "
                "Valid range: 1,000 to 10,000,000. Higher counts provide smoother Schroeder decay curves "
                "and greater statistical precision at the expense of simulation runtime. "
                "Recommended: 10,000 for fast preliminary drafts; 25,000 for standard engineering design; "
                "100,000+ for high-accuracy research publications. Default: 25,000."
            )
        )
    ] = 25000,
    temperature_c: Annotated[
        float,
        Field(
            default=20.0,
            description=(
                "Ambient room air temperature in degrees Celsius (°C). Valid range: -20.0 to 50.0 °C. "
                "Directly affects the speed of sound and atmospheric air absorption attenuation across frequency bands. Default: 20.0 °C."
            )
        )
    ] = 20.0,
    humidity_percent: Annotated[
        float,
        Field(
            default=50.0,
            description=(
                "Relative air humidity percentage (%). Valid range: 0.0 to 100.0%. "
                "Combined with temperature, determines ISO 9613-1 air dissipation at 2 kHz and 4 kHz octave bands. Default: 50.0%."
            )
        )
    ] = 50.0
) -> Dict[str, Any]:
    """
    Generate a compliant config.xml for Classical Theory and SPPS particle tracing solvers.
    Accepts arbitrary source positions, receiver coordinates, and material absorption spectra.
    """
    try:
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
    except Exception as e:
        return {"status": "error", "error": str(e)}


@mcp.tool(
    name="isimpa_run_tetgen",
    description=(
        "Execute TetGen 1.5 Delaunay tetrahedral volumetric mesh generator on a 3D boundary model (.poly file).\n\n"
        "Usage Guidelines:\n"
        "- When to use: Required prior to running SPPS 3D particle tracing. Generates 3D tetrahedral volumetric cells "
        "inside the room boundary for particle ray tracing, energetic collision detection, and surface mapping.\n"
        "- Distinction: Classical Theory does NOT require TetGen meshing; SPPS energetic tracing DOES require TetGen meshing.\n"
        "- Prerequisites: Requires an existing Piecewise Linear Complex (.poly) surface file representing closed room geometry.\n"
        "- Side Effects: Generates volumetric mesh files (<base>.1.node, <base>.1.ele, <base>.1.face, <base>.1.edge, <base>.1.neigh) "
        "in output_dir or adjacent to poly_path. Overwrites previous mesh files with the same base name."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=False
    )
)
async def isimpa_run_tetgen(
    poly_path: Annotated[
        str,
        Field(
            description=(
                "Filesystem path to the input 3D boundary model file in Piecewise Linear Complex (.poly or .smesh) format. "
                "Must represent a watertight or well-formed closed volumetric room envelope."
            )
        )
    ],
    output_dir: Annotated[
        Optional[str],
        Field(
            default=None,
            description=(
                "Destination directory for generated mesh files. Typically the 'Mesh' subfolder inside your project directory "
                "(e.g. 'C:/simulations/project/Mesh'). If omitted, files are written directly into poly_path's parent folder."
            )
        )
    ] = None,
    quality: Annotated[
        float,
        Field(
            default=1.414,
            description=(
                "TetGen maximum radius-edge ratio bound B = R / L_min (CLI switch -q{quality}). "
                "Valid application range: [1.0, 5.0]. "
                "A lower ratio (e.g. 1.2 or 1.414) represents a STRICTER quality constraint, producing finer tetrahedral elements. "
                "A higher ratio (e.g. 2.0 or 5.0) represents a LESS RESTRICTIVE constraint, producing coarser meshes. "
                "Theoretical lower bound for an equilateral tetrahedron is ~0.612; Delaunay refinement terminates reliably for B >= 1.414. "
                "Default: 1.414 (standard engineering setting)."
            )
        )
    ] = 1.414,
    timeout_seconds: Annotated[
        int,
        Field(
            default=180,
            description="Process execution timeout limit in seconds. Range: 1 to 3600 seconds. Default: 180 s."
        )
    ] = 180
) -> Dict[str, Any]:
    """
    Generate 3D tetrahedral volumetric mesh from boundary .poly model using TetGen.
    Produces .node, .ele, .face, .edge, and .neigh files.
    """
    try:
        return client.run_tetgen_meshing(poly_path, output_dir=output_dir, quality=quality, timeout=timeout_seconds)
    except Exception as e:
        return {"success": False, "returncode": -1, "error": str(e)}


@mcp.tool(
    name="isimpa_run_classical_theory",
    description=(
        "Execute the I-SIMPA Classical Theory statistical acoustic solver on project config.xml.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Use for rapid, preliminary estimation of global reverberation times (Sabine, Eyring, Millington) "
        "and total equivalent absorption areas across octave bands (125 Hz - 4000 Hz).\n"
        "- Distinction vs SPPS: Extremely fast (< 1 second) and requires NO 3D mesh. However, it assumes an ideal diffuse sound "
        "field and cannot predict spatial sound distribution, punctual echograms, or room geometry shadowing.\n"
        "- Prerequisites: Must have a valid 'config.xml' built by isimpa_build_config in project_dir.\n"
        "- Side Effects: Writes simulation results ('Main results.gabe', 'Absorption by surface.gabe') inside project_dir."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_run_classical_theory(
    project_dir: Annotated[
        str,
        Field(
            description="Path to the I-SIMPA project directory containing a valid 'config.xml' configuration file."
        )
    ],
    timeout_seconds: Annotated[
        int,
        Field(
            default=180,
            description="Solver execution timeout limit in seconds. Range: 1 to 3600 seconds. Default: 180 s."
        )
    ] = 180
) -> Dict[str, Any]:
    """
    Run Classical Theory solver (Sabine and Eyring equations) on a project's config.xml.
    Fast statistical approximation suitable for early stage feasibility studies.
    """
    try:
        return client.run_classical_theory(project_dir, timeout=timeout_seconds)
    except Exception as e:
        return {"success": False, "returncode": -1, "error": str(e)}


@mcp.tool(
    name="isimpa_run_spps",
    description=(
        "Execute the I-SIMPA SPPS (Energetic Particle Tracing) advanced 3D room acoustic simulation solver.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Use for detailed room acoustic simulation capturing 3D shape, early reflections, surface scattering, "
        "shadowing behind piers/columns, coupled spaces, and receiver-specific sound arrivals.\n"
        "- Distinction vs Classical Theory: SPPS is a full 3D stochastic particle engine that outputs punctual receiver "
        "energy impulse responses (.recp files) required for calculating ISO 3382 acoustic parameters (EDT, T20, T30, C50, C80).\n"
        "- Prerequisites: Requires 'config.xml' (from isimpa_build_config) and a tetrahedral volumetric mesh in the project's 'Mesh' "
        "directory (from isimpa_run_tetgen).\n"
        "- Side Effects: Writes simulation results into 'Punctual receivers/', 'Surface receivers/', and 'Intensity animation/' subfolders.\n"
        "- Execution Time: Depending on room volume and particles_per_band, simulation typically takes between 10 seconds to several minutes."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=False,
        openWorldHint=False
    )
)
async def isimpa_run_spps(
    project_dir: Annotated[
        str,
        Field(
            description=(
                "Path to the I-SIMPA project directory containing 'config.xml' and pre-generated tetrahedral mesh files "
                "inside the 'Mesh/' subfolder."
            )
        )
    ],
    timeout_seconds: Annotated[
        int,
        Field(
            default=600,
            description=(
                "Simulation timeout limit in seconds. Range: 1 to 7200 seconds. "
                "Particle tracing in large or highly scattering geometries can take several minutes. Default: 600 s (10 minutes)."
            )
        )
    ] = 600
) -> Dict[str, Any]:
    """
    Run SPPS (Energetic Particle Tracing) acoustic simulation on project config.xml.
    Produces punctual receiver energy decay files (.recp) and surface receiver maps.
    """
    try:
        return client.run_spps_simulation(project_dir, timeout=timeout_seconds)
    except Exception as e:
        return {"success": False, "returncode": -1, "error": str(e)}


@mcp.tool(
    name="isimpa_parse_gabe",
    description=(
        "Parse an I-SIMPA tabular data file (.gabe format, binary or ASCII) into a structured JSON object.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Call to inspect global simulation outputs such as 'Main results.gabe' (global Sabine/Eyring RT, "
        "mean absorption, total surface area) or 'Absorption by surface.gabe' (per-material absorption contributions).\n"
        "- Distinction vs isimpa_parse_recp: GABE files store structured multi-column tabular data across frequency bands. "
        "RECP files store time-series sound particle energy arrival histories for individual punctual receivers.\n"
        "- Prerequisites: Target .gabe file must exist on disk.\n"
        "- Return Structure: Returns a dictionary with 'columns' (names and units), 'rows_count', and parsed column values."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_parse_gabe(
    filepath: Annotated[
        str,
        Field(
            description=(
                "Filesystem path to the .gabe file to parse. "
                "Example: 'C:/simulations/classroom/Main results.gabe' or 'C:/simulations/classroom/Absorption by surface.gabe'."
            )
        )
    ]
) -> Dict[str, Any]:
    """Parse an I-SIMPA binary or ASCII .gabe file into structured tabular JSON data."""
    try:
        return parse_gabe_file(filepath)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="isimpa_parse_recp",
    description=(
        "Parse an I-SIMPA punctual receiver impulse response energy arrival file (.recp binary format).\n\n"
        "Usage Guidelines:\n"
        "- When to use: Call after running SPPS simulation to extract the raw energy arrival time history for a receiver.\n"
        "- Distinction vs isimpa_parse_gabe: RECP files contain high-resolution time-energy samples. The returned time_series "
        "and energy_series are designed specifically to be passed directly into isimpa_calculate_acoustic_parameters.\n"
        "- Prerequisites: SPPS simulation must have completed and generated punctual receiver files in 'Punctual receivers/<name>/'.\n"
        "- Return Structure: Returns 'header' (sample count, time step, frequency band), 'time_series' (list of time in seconds), "
        "and 'energy_series' (list of energy arrivals in sound particle units)."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_parse_recp(
    filepath: Annotated[
        str,
        Field(
            description=(
                "Filesystem path to the .recp file for a punctual receiver. "
                "Example: 'C:/simulations/project/Punctual receivers/Rec_Center/Cumulative energy.recp'."
            )
        )
    ]
) -> Dict[str, Any]:
    """Parse an I-SIMPA receiver impulse response / energy history (.recp file)."""
    try:
        return parse_recp_file(filepath)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="isimpa_calculate_acoustic_parameters",
    description=(
        "Compute standard ISO 3382-1 room acoustic parameters from energy arrival histories via Schroeder backward integration.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Run immediately after parsing a .recp file with isimpa_parse_recp to obtain standard physical acoustic indices.\n"
        "- Output Metrics:\n"
        "  * T30 (s): Reverberation Time evaluated between -5 dB and -35 dB decay.\n"
        "  * T20 (s): Reverberation Time evaluated between -5 dB and -25 dB decay.\n"
        "  * EDT (s): Early Decay Time evaluated between 0 dB and -10 dB decay (sensitive to early reflections).\n"
        "  * C50 (dB): Speech Clarity index (early 50 ms energy vs late energy; optimal for classrooms/conference: >= +2 dB).\n"
        "  * C80 (dB): Music Clarity index (early 80 ms energy vs late energy; optimal for symphonic halls: -2 to +2 dB).\n"
        "  * D50 (%): Definition index (early 50 ms energy relative to total energy).\n"
        "  * Ts (ms): Center Time (first moment / center of gravity of the squared impulse response).\n"
        "  * SPL (dB): Relative sound pressure level.\n"
        "- Linearity Heuristic: Applies an application heuristic check (r² >= 0.80) to ensure decay linearity, and accepts "
        "sparse simulation decay curves with >= 3 points across the evaluation interval.\n"
        "- Subsequent Step: Pass the resulting T30, C50, C80 into isimpa_evaluate_room_performance for standards compliance analysis."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_calculate_acoustic_parameters(
    time_series: Annotated[
        List[float],
        Field(
            description=(
                "Monotonically increasing time values in seconds (s) representing arrival bins. "
                "Must contain at least 3 discrete samples. Example: [0.0, 0.005, 0.010, 0.015, ...]. "
                "Typically obtained from isimpa_parse_recp."
            )
        )
    ],
    energy_series: Annotated[
        List[float],
        Field(
            description=(
                "Non-negative sound energy arrival values corresponding sample-by-sample to time_series. "
                "Schroeder backward cumulative integration is performed over these values to generate the decay curve."
            )
        )
    ]
) -> Dict[str, Any]:
    """
    Compute standard ISO 3382 room acoustic metrics from energy arrival history:
    T30 (Reverberation Time), T20, EDT (Early Decay Time), C50 (Speech Clarity),
    C80 (Music Clarity), D50 (Definition), Ts (Center Time), and relative SPL.
    """
    try:
        return compute_iso3382_metrics(time_series, energy_series)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="isimpa_get_material_library",
    description=(
        "Query the built-in acoustic material library containing laboratory-measured absorption and scattering spectra.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Use when preparing material parameters for isimpa_build_config or for preliminary Sabine/Eyring calculations.\n"
        "- Spectral Data: Provides frequency-dependent absorption coefficients (alpha) and scattering coefficients across "
        "6 standard octave bands: 125 Hz, 250 Hz, 500 Hz, 1000 Hz, 2000 Hz, and 4000 Hz.\n"
        "- Filtering: Filter by broad category (e.g. 'plaster', 'carpet', 'concrete', 'wood', 'glass', 'seating') "
        "or request a specific material by its exact ID (e.g. 'acoustic_plaster', 'carpet_thin', 'concrete_smooth')."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_get_material_library(
    category: Annotated[
        Optional[str],
        Field(
            default=None,
            description=(
                "Optional category filter to narrow down results. "
                "Available categories: 'plaster', 'concrete', 'masonry', 'wood', 'glass', 'carpet', 'curtains', 'doors', 'ceiling', 'seating'. "
                "If omitted and material_id is None, returns the entire material catalog."
            )
        )
    ] = None,
    material_id: Annotated[
        Optional[str],
        Field(
            default=None,
            description=(
                "Specific unique material identifier to inspect in detail (e.g. 'acoustic_plaster', 'carpet_heavy_underlay', "
                "'glass_window', 'concrete_smooth', 'gypsum_board_13mm'). If provided, returns the single matching material."
            )
        )
    ] = None
) -> Any:
    """
    Retrieve acoustic absorption (alpha) and scattering coefficients across octave bands
    (125 Hz to 4000 Hz) for standard architectural materials.
    """
    try:
        if material_id:
            return materials.get_material(material_id)
        return materials.list_materials(category=category)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="isimpa_get_room_typologies",
    description=(
        "List supported architectural room typologies and their normative target acoustic criteria.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Query before designing or evaluating a space to discover normative target reverberation times (T60) "
        "and clarity indices according to international design codes (ISO 3382, DIN 18041, BB93, ANSI S12.60).\n"
        "- Available Typologies: 'classroom', 'conference_room', 'lecture_hall', 'concert_hall_symphonic', 'opera_house', "
        "'drama_theatre', 'recording_studio_control', 'recording_studio_live', 'worship_traditional', 'worship_contemporary', 'sports_hall'.\n"
        "- Return Data: Target mid-frequency RT60 ranges (s), minimum recommended C50/C80 clarity thresholds (dB), and code citations."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_get_room_typologies() -> List[Dict[str, Any]]:
    """List international acoustic standards and target RT60 ranges across room typologies."""
    return room_standards.list_typologies()


@mcp.tool(
    name="isimpa_evaluate_room_performance",
    description=(
        "Benchmark simulated or measured room acoustic parameters against international building codes and design standards.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Run as the final evaluation phase after obtaining T30, C50, or C80 from isimpa_calculate_acoustic_parameters.\n"
        "- Standard References: Evaluates compliance against ISO 3382, DIN 18041 (Hörsamkeit in Räumen), UK BB93 (Acoustic design of schools), "
        "and ANSI/ASA S12.60 (Acoustical Performance Criteria for Schools).\n"
        "- Output Details: Returns acoustic status ('Optimal', 'Underdamped / Reverberant', 'Overdamped / Dead'), "
        "target RT bounds, tolerance deltas, clarity parameter compliance, and actionable architectural remediation recommendations."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_evaluate_room_performance(
    room_type: Annotated[
        str,
        Field(
            description=(
                "Architectural room typology identifier. Allowed values: 'classroom', 'conference_room', 'lecture_hall', "
                "'concert_hall_symphonic', 'opera_house', 'drama_theatre', 'recording_studio_control', 'recording_studio_live', "
                "'worship_traditional', 'worship_contemporary', 'sports_hall'. "
                "Use isimpa_get_room_typologies to view detailed criteria for each typology."
            )
        )
    ],
    measured_t30: Annotated[
        float,
        Field(
            description=(
                "Simulated or experimentally measured mid-frequency reverberation time T30 in seconds (s) "
                "(average of 500 Hz and 1000 Hz octave bands). Valid range: 0.01 to 20.0 seconds."
            )
        )
    ],
    measured_c50: Annotated[
        Optional[float],
        Field(
            default=None,
            description=(
                "Optional simulated or measured Speech Clarity index C50 in decibels (dB). "
                "Particularly critical for speech spaces (classrooms, lecture halls, conference rooms) where C50 >= +2.0 dB is targeted."
            )
        )
    ] = None,
    measured_c80: Annotated[
        Optional[float],
        Field(
            default=None,
            description=(
                "Optional simulated or measured Music Clarity index C80 in decibels (dB). "
                "Critical for symphonic halls and performance venues where C80 between -2.0 dB and +2.0 dB is targeted."
            )
        )
    ] = None,
    volume_m3: Annotated[
        Optional[float],
        Field(
            default=None,
            description=(
                "Optional room internal volume in cubic meters (m³). When provided, standards that define volume-dependent "
                "target formulas (such as DIN 18041 Group A spaces and BB93) will dynamically compute exact customized target bounds."
            )
        )
    ] = None
) -> Dict[str, Any]:
    """
    Benchmark simulated or measured acoustic metrics against international design standards
    (ISO 3382, DIN 18041, BB93, ANSI S12.60).
    """
    try:
        return room_standards.evaluate_room_metrics(
            room_type=room_type,
            measured_t30=measured_t30,
            measured_c50=measured_c50,
            measured_c80=measured_c80,
            volume_m3=volume_m3
        )
    except Exception as e:
        return {"error": str(e)}


@mcp.tool(
    name="isimpa_analytical_rt60",
    description=(
        "Rapid analytical calculation of Sabine and Eyring reverberation times (T60) for room feasibility studies.\n\n"
        "Usage Guidelines:\n"
        "- When to use: Use in early concept design to calculate baseline reverberation times without requiring 3D models, "
        "config files, or mesh generation.\n"
        "- Formulas Evaluated:\n"
        "  * Sabine equation: T60 = 0.161 * V / A_sabine (accurate for low-absorption diffuse spaces, alpha < 0.25).\n"
        "  * Eyring equation: T60 = 0.161 * V / (-S * ln(1 - alpha) + 4mV) (more accurate for dead/acoustically treated rooms).\n"
        "- Distinction vs simulation: Instantaneous theoretical calculation (< 1 ms). Does not model room shape, spatial "
        "energy decay, or localized echoes."
    ),
    annotations=ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False
    )
)
async def isimpa_analytical_rt60(
    volume_m3: Annotated[
        float,
        Field(
            description="Total internal volume of the enclosure in cubic meters (m³). Must be strictly positive (> 0.0)."
        )
    ],
    surface_area_m2: Annotated[
        float,
        Field(
            description="Total interior boundary surface area in square meters (m²). Must be strictly positive (> 0.0)."
        )
    ],
    mean_absorption_alpha: Annotated[
        float,
        Field(
            description=(
                "Area-weighted average acoustic absorption coefficient of all interior boundaries (dimensionless). "
                "Valid range: 0.0 < alpha < 1.0 (Eyring equation requires alpha < 1.0 to prevent mathematical singularity ln(0))."
            )
        )
    ],
    air_attenuation_m: Annotated[
        float,
        Field(
            default=0.0,
            description=(
                "Optional atmospheric sound absorption attenuation coefficient in inverse meters (1/m). "
                "Typically 0.001 to 0.01 1/m at 2 kHz to 4 kHz; default is 0.0 (neglecting atmospheric damping in small rooms)."
            )
        )
    ] = 0.0
) -> Dict[str, Any]:
    """Analytical calculation of Sabine and Eyring reverberation times (T60) for preliminary feasibility."""
    try:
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
    except Exception as e:
        return {"error": str(e)}


def main():
    """CLI entry point for running the I-SIMPA MCP stdio server."""
    mcp.run()


if __name__ == "__main__":
    main()
