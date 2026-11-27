"""
Pytest Fixtures for I-SIMPA MCP Test Suite
==========================================
Provides temporary directory fixtures, synthetic binary fixtures,
and mock environments for testing without external solver installations.
"""

import os
import struct
import pytest
from typing import List, Dict, Any


@pytest.fixture
def sample_sources() -> List[Dict[str, Any]]:
    return [
        {
            "name": "Omni_Speaker",
            "position": [0.0, 5.0, 1.5],
            "power_db": 94.0,
            "directivity": "omnidirectional"
        }
    ]


@pytest.fixture
def sample_receivers() -> List[Dict[str, Any]]:
    return [
        {
            "name": "Receiver_Center",
            "position": [0.0, 0.0, 1.2]
        },
        {
            "name": "Receiver_Rear",
            "position": [0.0, -10.0, 1.2]
        }
    ]


@pytest.fixture
def sample_materials() -> List[Dict[str, Any]]:
    return [
        {
            "id": 0,
            "name": "Acoustic Plaster",
            "absorption": [0.05, 0.08, 0.12, 0.15, 0.20, 0.22],
            "scattering": [0.10, 0.15, 0.20, 0.25, 0.30, 0.35]
        },
        {
            "id": 1,
            "name": "Carpet",
            "absorption": [0.08, 0.20, 0.45, 0.65, 0.70, 0.75],
            "scattering": [0.10, 0.15, 0.20, 0.25, 0.30, 0.35]
        }
    ]


@pytest.fixture
def sample_recp_file(tmp_path) -> str:
    """Create a synthetic valid RECP file with a 32-byte header followed by float energy samples."""
    recp_path = str(tmp_path / "test_energy.recp")
    header = b"\x00" * 32
    # Simulate a 100-sample exponential decay
    samples = [1.0 * (0.95 ** i) for i in range(100)]
    payload = struct.pack(f"<{len(samples)}f", *samples)
    with open(recp_path, "wb") as f:
        f.write(header + payload)
    return recp_path


@pytest.fixture
def sample_truncated_recp(tmp_path) -> str:
    """Create an invalid truncated RECP file (< 32 bytes)."""
    recp_path = str(tmp_path / "truncated.recp")
    with open(recp_path, "wb") as f:
        f.write(b"SHORT_DATA_12345")
    return recp_path


@pytest.fixture
def sample_gabe_file(tmp_path) -> str:
    """Create a synthetic GABE file with ASCII tokens."""
    gabe_path = str(tmp_path / "Main results.gabe")
    content = (
        b"\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x07\x00\x00\x00"
        b"TC\x00\x00\x00A_Sabine\x00\x00TR_Sabine\x00\x00L_Sabine\x00"
        b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    )
    with open(gabe_path, "wb") as f:
        f.write(content)
    return gabe_path


@pytest.fixture
def sample_poly_file(tmp_path) -> str:
    """Create a minimal valid .poly file."""
    poly_path = str(tmp_path / "box.poly")
    content = (
        "# Minimal box.poly\n"
        "8 3 0 0\n"
        "1  0 0 0\n"
        "2  1 0 0\n"
        "3  1 1 0\n"
        "4  0 1 0\n"
        "5  0 0 1\n"
        "6  1 0 1\n"
        "7  1 1 1\n"
        "8  0 1 1\n"
        "6 0\n"
        "1 0 1\n4 1 2 3 4\n"
        "1 0 2\n4 5 6 7 8\n"
        "1 0 3\n4 1 2 6 5\n"
        "1 0 4\n4 2 3 7 6\n"
        "1 0 5\n4 3 4 8 7\n"
        "1 0 6\n4 4 1 5 8\n"
        "0\n"
    )
    with open(poly_path, "w", encoding="utf-8") as f:
        f.write(content)
    return poly_path
