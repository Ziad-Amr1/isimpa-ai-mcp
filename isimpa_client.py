"""
I-SIMPA 1.3.4 Python Automation Client
======================================
Interface for running I-SIMPA acoustic solvers (SPPS energetic particle tracing,
Classical Theory Sabine/Eyring, and TetGen tetrahedral volumetric meshing).
"""

import os
import sys
import subprocess
import logging
import xml.etree.ElementTree as ET
from typing import Dict, List, Any, Optional, Tuple

logger = logging.getLogger("ISIMPA.Client")


class ISIMPAClient:
    """High-level client for I-SIMPA solver suite."""

    def __init__(self, isimpa_dir: Optional[str] = None):
        self.isimpa_dir = (
            isimpa_dir
            or os.environ.get("ISIMPA_DIR")
            or r"C:\Program Files\I-SIMPA"
        )
        self.bin_dir = os.path.join(self.isimpa_dir, "bin")
        self.meshing_dir = os.path.join(self.isimpa_dir, "meshing")
        
        # Executables
        self.spps_exe = os.path.join(self.bin_dir, "spps.exe")
        self.classical_exe = os.path.join(self.bin_dir, "classicalTheory.exe")
        self.tetgen_exe = os.path.join(self.meshing_dir, "tetgen.exe")
        self.python_exe = os.path.join(self.isimpa_dir, "python.exe")

    def get_status(self) -> Dict[str, Any]:
        """Check availability of I-SIMPA installation and solver binaries."""
        return {
            "isimpa_directory": self.isimpa_dir,
            "installed": os.path.isdir(self.isimpa_dir),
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
        subdirs = [
            "Intensity animation",
            "Punctual receivers",
            "Surface receiver",
            "Particles",
            "loudspeakers"
        ]
        created = []
        os.makedirs(project_dir, exist_ok=True)
        for s in subdirs:
            p = os.path.join(project_dir, s)
            os.makedirs(p, exist_ok=True)
            created.append(s)

        return {
            "status": "success",
            "project_directory": project_dir,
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
        Flags used: -Qpq1.414An (Quiet, quality radius-edge ratio, volume constraint, preserve boundary).
        """
        if not os.path.isfile(self.tetgen_exe):
            raise FileNotFoundError(f"TetGen executable not found at: {self.tetgen_exe}")
        if not os.path.isfile(poly_path):
            raise FileNotFoundError(f"Input poly file not found: {poly_path}")

        working_dir = output_dir or os.path.dirname(poly_path)
        cmd = [self.tetgen_exe, f"-Qpq{quality}An", os.path.abspath(poly_path)]

        proc = subprocess.run(
            cmd,
            cwd=working_dir,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        base = os.path.splitext(os.path.basename(poly_path))[0]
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

    def run_classical_theory(self, project_dir: str, timeout: int = 180) -> Dict[str, Any]:
        """Execute Classical Theory solver (Sabine & Eyring)."""
        if not os.path.isfile(self.classical_exe):
            raise FileNotFoundError(f"Classical Theory solver not found at: {self.classical_exe}")
        
        cfg = os.path.join(project_dir, "config.xml")
        if not os.path.isfile(cfg):
            raise FileNotFoundError(f"config.xml missing in project directory: {project_dir}")

        proc = subprocess.run(
            [self.classical_exe],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        res_file = os.path.join(project_dir, "Main results.gabe")
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout[-1000:] if proc.stdout else "",
            "stderr": proc.stderr[-1000:] if proc.stderr else "",
            "success": proc.returncode == 0,
            "results_file_generated": os.path.isfile(res_file)
        }

    def run_spps_simulation(self, project_dir: str, timeout: int = 600) -> Dict[str, Any]:
        """Execute SPPS energetic particle tracing simulation."""
        if not os.path.isfile(self.spps_exe):
            raise FileNotFoundError(f"SPPS solver not found at: {self.spps_exe}")

        # Ensure mandatory subdirectories exist
        self.scaffold_project_directory(project_dir)

        cfg = os.path.join(project_dir, "config.xml")
        if not os.path.isfile(cfg):
            raise FileNotFoundError(f"config.xml missing in project directory: {project_dir}")

        proc = subprocess.run(
            [self.spps_exe],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        stat_file = os.path.join(project_dir, "SPPS particle statistics.gabe")
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout[-1000:] if proc.stdout else "",
            "stderr": proc.stderr[-1000:] if proc.stderr else "",
            "success": proc.returncode == 0,
            "statistics_file_generated": os.path.isfile(stat_file)
        }
