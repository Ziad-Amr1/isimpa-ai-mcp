"""
I-SIMPA 1.3.4 Python Automation Client
======================================
Interface for running I-SIMPA acoustic solvers (SPPS energetic particle tracing,
Classical Theory Sabine/Eyring, and TetGen tetrahedral volumetric meshing)
with comprehensive error handling, path validation, and timeout protection.
"""

import os
import sys
import subprocess
import logging
from typing import Dict, List, Any, Optional

from .validation import (
    validate_path,
    validate_range,
    validate_positive_number,
    ValidationError
)

logger = logging.getLogger("ISIMPA.Client")


class ISIMPAClient:
    """High-level client for I-SIMPA solver suite."""

    def __init__(self, isimpa_dir: Optional[str] = None):
        raw_dir = (
            isimpa_dir
            or os.environ.get("ISIMPA_DIR")
            or r"C:\Program Files\I-SIMPA"
        )
        self.isimpa_dir = os.path.abspath(os.path.expanduser(raw_dir)) if raw_dir else ""
        self.bin_dir = os.path.join(self.isimpa_dir, "bin")
        self.meshing_dir = os.path.join(self.isimpa_dir, "meshing")
        
        # Executables (supports official I-SIMPA subfolder and legacy layouts)
        spps_core = os.path.join(self.isimpa_dir, "core", "spps", "spps.exe")
        self.spps_exe = spps_core if os.path.isfile(spps_core) else os.path.join(self.bin_dir, "spps.exe")
        
        classical_core = os.path.join(self.isimpa_dir, "core", "classical_theory", "classicalTheory.exe")
        self.classical_exe = classical_core if os.path.isfile(classical_core) else os.path.join(self.bin_dir, "classicalTheory.exe")
        
        tetgen_sub = os.path.join(self.meshing_dir, "tetgen", "tetgen.exe")
        self.tetgen_exe = tetgen_sub if os.path.isfile(tetgen_sub) else os.path.join(self.meshing_dir, "tetgen.exe")
        
        self.python_exe = os.path.join(self.isimpa_dir, "python.exe")

    def get_status(self) -> Dict[str, Any]:
        """Check availability of I-SIMPA installation and solver binaries."""
        is_installed = os.path.isdir(self.isimpa_dir)
        return {
            "isimpa_directory": self.isimpa_dir,
            "installed": is_installed,
            "executables": {
                "spps": os.path.isfile(self.spps_exe),
                "classical_theory": os.path.isfile(self.classical_exe),
                "tetgen": os.path.isfile(self.tetgen_exe),
                "embedded_python": os.path.isfile(self.python_exe),
            }
        }

    def scaffold_project_directory(self, project_dir: str) -> Dict[str, Any]:
        """
        Create the mandatory directory structure required by I-SIMPA solvers.
        SPPS strictly requires 5 pre-existing subfolders to avoid segfaults.
        """
        safe_dir = validate_path(project_dir, param_name="project_dir")
        if os.path.exists(safe_dir) and not os.path.isdir(safe_dir):
            raise ValidationError(f"project_dir exists and is not a directory: {safe_dir}")

        subdirs = [
            "Intensity animation",
            "Punctual receivers",
            "Surface receiver",
            "Particles",
            "loudspeakers"
        ]
        created = []
        os.makedirs(safe_dir, exist_ok=True)
        for s in subdirs:
            p = os.path.join(safe_dir, s)
            os.makedirs(p, exist_ok=True)
            created.append(s)

        return {
            "status": "success",
            "project_directory": safe_dir,
            "subdirectories_created": created
        }

    def run_tetgen_meshing(
        self,
        poly_path: str,
        output_dir: Optional[str] = None,
        quality: float = 1.414,
        timeout: int = 180
    ) -> Dict[str, Any]:
        """
        Run TetGen on a .poly file to generate a 3D tetrahedral volumetric mesh.
        
        TetGen CLI switches passed by this wrapper: -Qpq{quality}An
        Official TetGen Manual Reference:
        - -Q: Quiet mode (suppresses routine terminal output, reports errors only).
        - -p: Tetrahedralizes a Piecewise Linear Complex (PLC) (.poly or .smesh file).
        - -q: Quality mesh generation using Delaunay refinement. Enforces an upper bound B on the
              radius-edge ratio: R / L_min <= quality.
              * A lower value of B (e.g. 1.2 or 1.414) represents a STRICTER quality constraint,
                forcing finer subdivision and producing more tetrahedra.
              * A higher value of B (e.g. 2.0 or 5.0) represents a LESS RESTRICTIVE constraint,
                producing a coarser mesh and allowing higher aspect ratio elements.
              * Theoretical Euclidean lower bound for an equilateral tetrahedron is sqrt(6)/4 ~= 0.612.
              * Delaunay refinement termination is provably guaranteed for B >= 2.0 (Shewchuk 1998)
                and empirically terminates for B >= 1.414 on typical domains (Si 2015).
        - -A: Assigns regional attributes to tetrahedra in different regions defined in the PLC.
        - -n: Outputs tetrahedra neighbor adjacency list (.neigh file).

        Quality Parameter Range & Application Policy:
        - The quality range [1.0, 5.0] enforced by validate_range() is an APPLICATION POLICY:
          * Lower limit (1.0): Prevents requesting ratios approaching the theoretical equilateral
            bound (0.612), avoiding refinement non-termination, memory exhaustion, or crashes.
          * Upper limit (5.0): Serves as an arbitrary ceiling on allowable user input to limit
            the coarseness of the refinement constraint in this API. It does NOT prevent needle-like
            elements; rather, higher values permit more elongated elements than stricter settings.
        - Note on Slivers:
          Because this wrapper invokes -q without minimum dihedral angle constraints (-q.../angle),
          radius-edge ratio refinement alone does not eliminate slivers (elements with vertices near
          the equator of their circumsphere, having small circumradius, small volume, and dihedral
          angles near 0 or 180 degrees).
        """
        safe_poly = validate_path(poly_path, param_name="poly_path", must_exist=True, is_file=True)
        
        q_val = validate_range(quality, 1.0, 5.0, param_name="quality")
        t_val = int(validate_positive_number(timeout, param_name="timeout"))

        input_dir = os.path.dirname(safe_poly)
        if output_dir:
            working_dir = validate_path(output_dir, param_name="output_dir")
            os.makedirs(working_dir, exist_ok=True)
        else:
            working_dir = input_dir

        if not os.path.isfile(self.tetgen_exe):
            return {
                "returncode": -1,
                "success": False,
                "error": f"TetGen executable not found at: {self.tetgen_exe}",
                "executable_missing": True
            }

        cmd = [self.tetgen_exe, f"-Qpq{q_val:.3f}An", safe_poly]

        try:
            proc = subprocess.run(
                cmd,
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=t_val
            )
            base = os.path.splitext(os.path.basename(safe_poly))[0]
            # TetGen writes output files in the directory containing the input .poly file.
            # If an explicit output_dir was requested, move the generated mesh files there.
            if working_dir != input_dir:
                import shutil
                for ext in [".1.node", ".1.ele", ".1.face", ".1.edge", ".1.neigh"]:
                    src_f = os.path.join(input_dir, f"{base}{ext}")
                    dst_f = os.path.join(working_dir, f"{base}{ext}")
                    if os.path.isfile(src_f):
                        shutil.move(src_f, dst_f)

            node_file = os.path.join(working_dir, f"{base}.1.node")
            ele_file = os.path.join(working_dir, f"{base}.1.ele")

            return {
                "returncode": proc.returncode,
                "stdout": proc.stdout[-500:] if proc.stdout else "",
                "stderr": proc.stderr[-500:] if proc.stderr else "",
                "success": proc.returncode == 0,
                "node_file_exists": os.path.isfile(node_file),
                "ele_file_exists": os.path.isfile(ele_file),
            }
        except subprocess.TimeoutExpired:
            return {
                "returncode": -1,
                "success": False,
                "error": f"TetGen meshing timed out after {t_val} seconds",
                "timeout": True
            }
        except Exception as e:
            return {
                "returncode": -1,
                "success": False,
                "error": f"Failed to execute TetGen: {str(e)}"
            }

    def run_classical_theory(self, project_dir: str, timeout: int = 180) -> Dict[str, Any]:
        """Execute Classical Theory solver (Sabine & Eyring)."""
        safe_dir = validate_path(project_dir, param_name="project_dir", must_exist=True, is_dir=True)
        t_val = int(validate_positive_number(timeout, param_name="timeout"))

        if not os.path.isfile(self.classical_exe):
            return {
                "returncode": -1,
                "success": False,
                "error": f"Classical Theory solver not found at: {self.classical_exe}",
                "executable_missing": True
            }
        
        cfg = os.path.join(safe_dir, "config.xml")
        if not os.path.isfile(cfg):
            return {
                "returncode": -1,
                "success": False,
                "error": f"config.xml missing in project directory: {safe_dir}"
            }

        try:
            proc = subprocess.run(
                [self.classical_exe],
                cwd=safe_dir,
                capture_output=True,
                text=True,
                timeout=t_val
            )
            res_file = os.path.join(safe_dir, "Main results.gabe")
            return {
                "returncode": proc.returncode,
                "stdout": proc.stdout[-1000:] if proc.stdout else "",
                "stderr": proc.stderr[-1000:] if proc.stderr else "",
                "success": proc.returncode == 0,
                "results_file_generated": os.path.isfile(res_file)
            }
        except subprocess.TimeoutExpired:
            return {
                "returncode": -1,
                "success": False,
                "error": f"Classical Theory solver timed out after {t_val} seconds",
                "timeout": True
            }
        except Exception as e:
            return {
                "returncode": -1,
                "success": False,
                "error": f"Failed to execute Classical Theory: {str(e)}"
            }

    def run_spps_simulation(self, project_dir: str, timeout: int = 600) -> Dict[str, Any]:
        """Execute SPPS energetic particle tracing simulation."""
        safe_dir = validate_path(project_dir, param_name="project_dir")
        t_val = int(validate_positive_number(timeout, param_name="timeout"))

        if not os.path.isfile(self.spps_exe):
            return {
                "returncode": -1,
                "success": False,
                "error": f"SPPS solver not found at: {self.spps_exe}",
                "executable_missing": True
            }

        # Ensure mandatory subdirectories exist
        self.scaffold_project_directory(safe_dir)

        cfg = os.path.join(safe_dir, "config.xml")
        if not os.path.isfile(cfg):
            return {
                "returncode": -1,
                "success": False,
                "error": f"config.xml missing in project directory: {safe_dir}"
            }

        try:
            proc = subprocess.run(
                [self.spps_exe],
                cwd=safe_dir,
                capture_output=True,
                text=True,
                timeout=t_val
            )
            stat_file = os.path.join(safe_dir, "SPPS particle statistics.gabe")
            return {
                "returncode": proc.returncode,
                "stdout": proc.stdout[-1000:] if proc.stdout else "",
                "stderr": proc.stderr[-1000:] if proc.stderr else "",
                "success": proc.returncode == 0,
                "statistics_file_generated": os.path.isfile(stat_file)
            }
        except subprocess.TimeoutExpired:
            return {
                "returncode": -1,
                "success": False,
                "error": f"SPPS simulation timed out after {t_val} seconds",
                "timeout": True
            }
        except Exception as e:
            return {
                "returncode": -1,
                "success": False,
                "error": f"Failed to execute SPPS: {str(e)}"
            }
