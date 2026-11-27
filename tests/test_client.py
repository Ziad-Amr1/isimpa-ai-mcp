"""
Tests for ISIMPAClient
======================
Verifies status checks, project scaffolding, and solver execution handling (with mocks).
"""

import os
import subprocess
from unittest.mock import patch, MagicMock
import pytest

from isimpa_mcp.isimpa_client import ISIMPAClient
from isimpa_mcp.validation import ValidationError


def test_client_status_structure():
    client = ISIMPAClient(isimpa_dir="/non/existent/path")
    status = client.get_status()
    assert "installed" in status
    assert "executables" in status
    assert status["installed"] is False
    assert status["executables"]["spps"] is False


def test_scaffold_project_directory(tmp_path):
    client = ISIMPAClient()
    proj_dir = str(tmp_path / "test_project")
    res = client.scaffold_project_directory(proj_dir)
    assert res["status"] == "success"
    assert len(res["subdirectories_created"]) == 5
    for s in res["subdirectories_created"]:
        assert os.path.isdir(os.path.join(proj_dir, s))


def test_scaffold_project_invalid_path():
    client = ISIMPAClient()
    with pytest.raises(ValidationError):
        client.scaffold_project_directory("   ")


def test_run_tetgen_meshing_missing_poly():
    client = ISIMPAClient()
    with pytest.raises(FileNotFoundError):
        client.run_tetgen_meshing("/non/existent/mesh.poly")


def test_run_tetgen_missing_executable(sample_poly_file):
    client = ISIMPAClient(isimpa_dir="/non/existent")
    res = client.run_tetgen_meshing(sample_poly_file)
    assert res["success"] is False
    assert res.get("executable_missing") is True


@patch("subprocess.run")
def test_run_tetgen_success(mock_subproc, sample_poly_file, tmp_path):
    mock_subproc.return_value = MagicMock(returncode=0, stdout="Done", stderr="")
    client = ISIMPAClient()
    client.tetgen_exe = sample_poly_file  # points to an existing file so it passes check
    res = client.run_tetgen_meshing(sample_poly_file, output_dir=str(tmp_path))
    assert res["success"] is True
    assert res["returncode"] == 0


@patch("subprocess.run")
def test_run_tetgen_timeout(mock_subproc, sample_poly_file, tmp_path):
    mock_subproc.side_effect = subprocess.TimeoutExpired(cmd=["tetgen"], timeout=10)
    client = ISIMPAClient()
    client.tetgen_exe = sample_poly_file
    res = client.run_tetgen_meshing(sample_poly_file, output_dir=str(tmp_path), timeout=10)
    assert res["success"] is False
    assert res.get("timeout") is True
    assert "timed out" in res["error"]


def test_real_tetgen_meshing_integration(sample_poly_file, tmp_path):
    """Real live TetGen meshing integration test if binary is present on host."""
    client = ISIMPAClient()
    if not os.path.isfile(client.tetgen_exe):
        pytest.skip(f"TetGen binary not available at {client.tetgen_exe}")
    out_dir = str(tmp_path / "mesh_out")
    res = client.run_tetgen_meshing(sample_poly_file, output_dir=out_dir, quality=1.414)
    assert res["success"] is True
    assert res["returncode"] == 0
    assert res["node_file_exists"] is True
    assert res["ele_file_exists"] is True
    assert os.path.isfile(os.path.join(out_dir, "box.1.node"))
    assert os.path.isfile(os.path.join(out_dir, "box.1.ele"))


def test_run_classical_theory_missing_cfg(tmp_path):
    client = ISIMPAClient()
    fake_exe = str(tmp_path / "fake_tc.exe")
    with open(fake_exe, "w") as f:
        f.write("")
    client.classical_exe = fake_exe

    proj_dir = str(tmp_path / "empty_project")
    os.makedirs(proj_dir, exist_ok=True)
    res = client.run_classical_theory(proj_dir)
    assert res["success"] is False
    assert "config.xml missing" in res["error"]


@patch("subprocess.run")
def test_run_classical_theory_success(mock_subproc, tmp_path):
    mock_subproc.return_value = MagicMock(returncode=0, stdout="Sabine computed", stderr="")
    client = ISIMPAClient()
    fake_exe = str(tmp_path / "fake_tc.exe")
    with open(fake_exe, "w") as f:
        f.write("")
    client.classical_exe = fake_exe

    proj_dir = str(tmp_path / "valid_project")
    os.makedirs(proj_dir, exist_ok=True)
    with open(os.path.join(proj_dir, "config.xml"), "w") as f:
        f.write("<project/>")

    res = client.run_classical_theory(proj_dir)
    assert res["success"] is True
    assert res["returncode"] == 0


@patch("subprocess.run")
def test_run_classical_theory_timeout(mock_subproc, tmp_path):
    mock_subproc.side_effect = subprocess.TimeoutExpired(cmd=["classicalTheory"], timeout=5)
    client = ISIMPAClient()
    fake_exe = str(tmp_path / "fake_tc.exe")
    with open(fake_exe, "w") as f:
        f.write("")
    client.classical_exe = fake_exe

    proj_dir = str(tmp_path / "valid_project")
    os.makedirs(proj_dir, exist_ok=True)
    with open(os.path.join(proj_dir, "config.xml"), "w") as f:
        f.write("<project/>")

    res = client.run_classical_theory(proj_dir, timeout=5)
    assert res["success"] is False
    assert res.get("timeout") is True


@patch("subprocess.run")
def test_run_spps_success(mock_subproc, tmp_path):
    mock_subproc.return_value = MagicMock(returncode=0, stdout="SPPS finished", stderr="")
    client = ISIMPAClient()
    fake_exe = str(tmp_path / "fake_spps.exe")
    with open(fake_exe, "w") as f:
        f.write("")
    client.spps_exe = fake_exe

    proj_dir = str(tmp_path / "spps_project")
    os.makedirs(proj_dir, exist_ok=True)
    with open(os.path.join(proj_dir, "config.xml"), "w") as f:
        f.write("<project/>")

    res = client.run_spps_simulation(proj_dir)
    assert res["success"] is True
    # Verify the 5 subdirectories were created
    assert os.path.isdir(os.path.join(proj_dir, "Intensity animation"))
    assert os.path.isdir(os.path.join(proj_dir, "Punctual receivers"))
